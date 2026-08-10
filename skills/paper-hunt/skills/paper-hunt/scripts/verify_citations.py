#!/usr/bin/env python3
"""
Verify that cited papers actually exist.

Runs the two-oracle existence protocol (OpenAlex, then arXiv as fallback) over a
BibTeX file or a list of titles, and — where the citation already carries a DOI or
arXiv ID — checks that the identifier points at the paper the citation claims.

That second check is the one that catches the nastiest failure: a real identifier
attached to the wrong title. In this corpus, six citations carried arXiv IDs that
resolved to unrelated physics, math, and biology papers.

Usage
-----
    python3 verify_citations.py --bib refs.bib --email you@x.tld
    python3 verify_citations.py --titles titles.txt --email you@x.tld
    python3 verify_citations.py --title "Attention Is All You Need" --email you@x.tld

    # only re-check entries whose verdict was not CONFIRMED last time
    python3 verify_citations.py --bib refs.bib --email you@x.tld --json out.json
    python3 verify_citations.py --bib refs.bib --email you@x.tld --only-suspect out.json

Verdicts
--------
    CONFIRMED           OpenAlex found it; title matches
    CONFIRMED_PREPRINT  OpenAlex missed it, arXiv has it (recent preprint)
    ID_MISMATCH         the DOI/arXiv ID resolves, but to a different paper
    ID_DEAD             the DOI/arXiv ID does not resolve at all
    AMBIGUOUS           hits exist but none match the title well enough
    NOT_FOUND           neither oracle found it — presume hallucinated

Stdlib only. Serial by design: these APIs are run by universities on small budgets,
and parallel calls earn a 429 or an IP ban.
"""

import argparse
import difflib
import json
import os
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request

OPENALEX = "https://api.openalex.org/works"
OPENALEX_AC = "https://api.openalex.org/autocomplete/works"
OPENALEX_KEY = os.environ.get("OPENALEX_API_KEY", "")
ARXIV = "https://export.arxiv.org/api/query"
UA = "paper-hunt/0.1 (+https://github.com/emiperez95; mailto:{email})"

# arXiv asks for 1 request per 3 seconds. OpenAlex is far more permissive with a
# mailto, but a small pause keeps the whole run inside the polite pool.
ARXIV_DELAY = 3.0
OPENALEX_DELAY = 0.2

# Below this ratio, a returned title is a different paper than the one claimed.
# 0.75 was chosen to tolerate subtitle drift and punctuation noise while still
# separating "same paper, formatted differently" from "unrelated paper".
TITLE_MATCH = 0.75


def norm(s):
    """Lowercase, strip punctuation and LaTeX braces, collapse whitespace."""
    s = re.sub(r"[{}\\$]", "", s or "")
    s = re.sub(r"[^a-z0-9 ]+", " ", s.lower())
    return re.sub(r"\s+", " ", s).strip()


def similar(a, b):
    """Similarity, tolerant of truncated index metadata.

    Indexes routinely store a shortened title — OpenAlex holds Aghajani et al.'s
    ICSE 2020 paper as plain "Software documentation". A raw ratio scores that 0.59
    against the full title and would flag a perfectly good DOI as a mismatch. When
    one normalized title fully contains the other, treat it as a match.
    """
    na, nb = norm(a), norm(b)
    if not na or not nb:
        return 0.0
    if na in nb or nb in na:
        return 1.0
    return difflib.SequenceMatcher(None, na, nb).ratio()


def shared_prefix_ratio(a, b):
    """Fraction of the shorter title covered by a common word-prefix.

    Distinguishes "this ID points at an unrelated paper" from "this paper was
    retitled in a later version". arXiv 2409.18048 went from '...Developing it
    Further Towards AI-assisted MDE' to '...The ai4se taxonomy and its use' — same
    work, new title, and the citation is stale rather than wrong.
    """
    wa, wb = norm(a).split(), norm(b).split()
    n = 0
    for x, y in zip(wa, wb):
        if x != y:
            break
        n += 1
    return n / max(1, min(len(wa), len(wb)))


# BibTeX types that are not expected to appear in scholarly indexes. A book, a
# standard, a product page, or a blog post is a legitimate citation that OpenAlex
# and arXiv will never hold; reporting those as "presume hallucinated" is noise
# that trains the reader to ignore the tool.
NON_PAPER_TYPES = {"misc", "book", "online", "manual", "booklet", "unpublished"}


def get(url, email, accept="application/json", timeout=30):
    req = urllib.request.Request(
        url,
        headers={"User-Agent": UA.format(email=email), "Accept": accept},
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return r.status, r.read().decode("utf-8", "replace")
    except urllib.error.HTTPError as e:
        return e.code, e.read().decode("utf-8", "replace")[:400]
    except Exception as e:  # noqa: BLE001 — network failures are data here
        return 0, str(e)


# --------------------------------------------------------------------------- #
# oracles
# --------------------------------------------------------------------------- #

def openalex_title(title, email):
    """Oracle 1 — OpenAlex autocomplete. Returns (count, [titles]), or (None, …) if unusable.

    Deliberately uses /autocomplete/works rather than /works?filter=title.search:.
    Since February 2026 OpenAlex meters by USD, not by call count, and the two
    endpoints are priced very differently:

        /works/{id}                 $0      (single-entity GET, unmetered)
        /autocomplete/works         $0      (measured: x-ratelimit-cost-usd: 0)
        /works?filter=*.search:     $0.001  (10 credits)
        /works?search=              $0.001

    An anonymous caller gets $0.10/day, so the filter form allows only ~100 title
    checks per day while autocomplete is unlimited. Autocomplete also had *better*
    recall in testing: it found MAAD, which filter=title.search: returned count=0
    for. Cheaper and more accurate — there is no reason to use the metered form here.

    Note `mailto=` no longer buys anything on OpenAlex — verified by comparing
    rate-limit headers with and without it. Only a real `api_key=` raises the
    budget (to $1.00/day, free at openalex.org/settings/api).
    """
    url = f"{OPENALEX_AC}?q=" + urllib.parse.quote(title)
    if OPENALEX_KEY:
        url += f"&api_key={OPENALEX_KEY}"
    status, body = get(url, email)
    time.sleep(OPENALEX_DELAY)
    if status != 200:
        return None, [f"HTTP {status}"]
    try:
        d = json.loads(body)
    except json.JSONDecodeError:
        return None, ["unparseable response"]
    results = d.get("results", [])
    return len(results), [w.get("display_name", "") for w in results]


def arxiv_title(title, email):
    """Oracle 2. Returns (total, titles, ids); total is None when the API was UNUSABLE.

    The distinction is load-bearing. arXiv answers a rate-limit rejection with HTTP
    429 and an EMPTY BODY — a parser that only looks at the body cannot tell "this
    paper does not exist" from "you were throttled", and will report a real paper as
    fabricated. Never collapse these two cases.
    """
    time.sleep(ARXIV_DELAY)
    q = urllib.parse.quote(f'"{title}"')
    status, body = get(f"{ARXIV}?search_query=ti:{q}&max_results=5", email,
                       accept="application/atom+xml")
    if status != 200:
        return None, [], []          # UNUSABLE — not zero
    # arXiv also reports errors in-band inside an HTTP 200 feed.
    if "<summary>" in body and "must be in:" in body:
        return None, [], []
    total = re.search(r"opensearch:totalResults[^>]*>(\d+)<", body)
    if total is None:
        return None, [], []          # malformed/empty feed — also unusable
    titles = [re.sub(r"\s+", " ", t).strip()
              for t in re.findall(r"<entry>.*?<title>(.*?)</title>", body, re.S)]
    ids = re.findall(r"<id>https?://arxiv\.org/abs/([^<]+)</id>", body)
    return int(total.group(1)), titles, ids


def s2_match(title, email):
    """Oracle 3 — tie-breaker only.

    Semantic Scholar's /paper/search/match returns an explicit
    404 {"error":"Title match not found"} for a title that does not exist, which is
    a stronger signal than a zero count. Note this is a *different route* from
    /paper/search, which is hard-blocked at 429 for unauthenticated callers.

    Returns True (exists), False (explicitly not found), or None (unusable — 429 or
    network trouble). None must never change a verdict.
    """
    url = ("https://api.semanticscholar.org/graph/v1/paper/search/match?query="
           + urllib.parse.quote(title) + "&fields=title")
    status, body = get(url, email)
    time.sleep(1.0)
    if status == 404 and "not found" in body.lower():
        return False
    if status == 200:
        try:
            data = json.loads(body).get("data") or []
        except json.JSONDecodeError:
            return None
        return bool(data) and similar(title, data[0].get("title", "")) >= TITLE_MATCH
    return None  # 429 or anything else: no information


def resolve_arxiv_id(axid, email):
    """arXiv ID -> its real title, for the identifier-vs-title check."""
    time.sleep(ARXIV_DELAY)
    axid = re.sub(r"v\d+$", "", axid.strip())
    status, body = get(f"{ARXIV}?id_list={urllib.parse.quote(axid)}", email,
                       accept="application/atom+xml")
    if status != 200:
        return None
    titles = re.findall(r"<entry>.*?<title>(.*?)</title>", body, re.S)
    if not titles:
        return None
    t = re.sub(r"\s+", " ", titles[0]).strip()
    # arXiv returns an entry with this title for IDs that do not exist.
    return None if t.lower().startswith("error") else t


def doi_is_registered(doi, email):
    """Is this DOI registered with ANY agency? True / False / None (unknown).

    Uses the DOI Handle API, which is registry-agnostic. This matters: arXiv DOIs
    (10.48550/*) are DataCite, and api.crossref.org returns 404 for them — checking
    a real arXiv DOI against Crossref alone would mark it dead.

    Note /ra/ answers HTTP 200 even for a DOI that does not exist, signalling it in
    the body as {"status": "DOI does not exist"}. Read the body, not the code.
    """
    status, body = get(f"https://doi.org/ra/{urllib.parse.quote(doi.strip())}", email)
    if status != 200:
        return None
    try:
        rec = json.loads(body)
    except json.JSONDecodeError:
        return None
    if isinstance(rec, list) and rec:
        if "status" in rec[0]:
            return False
        return bool(rec[0].get("RA"))
    return None


def resolve_doi(doi, email):
    """DOI -> its real title.

    OpenAlex first (free single-entity lookup). If it has no record, fall back to
    content negotiation on doi.org, which reaches DataCite-registered DOIs OpenAlex
    may not hold — so that a registered-but-unindexed DOI is not reported as dead.
    """
    url = f"{OPENALEX}/doi:{urllib.parse.quote(doi.strip())}"
    if OPENALEX_KEY:
        url += f"?api_key={OPENALEX_KEY}"
    status, body = get(url, email)
    time.sleep(OPENALEX_DELAY)
    if status == 200:
        try:
            name = json.loads(body).get("display_name")
            if name:
                return name
        except json.JSONDecodeError:
            pass

    if doi_is_registered(doi, email) is False:
        return None                      # genuinely unregistered -> ID_DEAD

    status, body = get(f"https://doi.org/{urllib.parse.quote(doi.strip())}", email,
                       accept="application/vnd.citationstyles.csl+json")
    if status != 200:
        return None
    try:
        return json.loads(body).get("title")
    except json.JSONDecodeError:
        return None


# --------------------------------------------------------------------------- #
# bibtex
# --------------------------------------------------------------------------- #

def parse_bib(text):
    """Minimal BibTeX reader: key, title, eprint, doi, year. Good enough to audit."""
    entries = []
    for m in re.finditer(r"@(\w+)\s*\{\s*([^,]+),(.*?)\n\}", text, re.S):
        etype, key, body = m.group(1).strip().lower(), m.group(2).strip(), m.group(3)

        def field(name):
            f = re.search(rf"\b{name}\s*=\s*[{{\"](.*?)[}}\"]\s*,?\s*(?:\n|$)", body,
                          re.S | re.I)
            return re.sub(r"\s+", " ", f.group(1)).strip() if f else None

        entries.append({
            "key": key,
            "type": etype,
            "title": field("title"),
            "eprint": field("eprint"),
            "doi": field("doi"),
            "year": field("year"),
        })
    return entries


# --------------------------------------------------------------------------- #
# the protocol
# --------------------------------------------------------------------------- #

def verify(entry, email):
    title = entry.get("title")
    out = dict(entry)
    if not title:
        out["verdict"] = "AMBIGUOUS"
        out["evidence"] = "entry has no title field"
        return out

    # Step 1 — if an identifier is claimed, check it points at THIS paper.
    for kind, value in (("arxiv", entry.get("eprint")), ("doi", entry.get("doi"))):
        if not value:
            continue
        real = resolve_arxiv_id(value, email) if kind == "arxiv" else resolve_doi(value, email)
        if real is None:
            out["verdict"] = "ID_DEAD"
            out["evidence"] = f"{kind}:{value} does not resolve"
            return out
        ratio = similar(title, real)
        if ratio < TITLE_MATCH:
            out["resolved_title"] = real
            # A substantial shared word-prefix means the work was retitled between
            # versions, not that the identifier points somewhere else. Different
            # verdict, different fix: update the title, keep the ID.
            if shared_prefix_ratio(title, real) >= 0.4:
                out["verdict"] = "TITLE_STALE"
                out["evidence"] = (f"{kind}:{value} resolves to {real!r} — shared prefix, "
                                   f"likely retitled in a later version; update the title")
            else:
                out["verdict"] = "ID_MISMATCH"
                out["evidence"] = (f"{kind}:{value} resolves to {real!r} "
                                   f"(similarity {ratio:.2f} < {TITLE_MATCH})")
            return out
        out["verdict"] = "CONFIRMED"
        out["evidence"] = f"{kind}:{value} resolves to matching title ({ratio:.2f})"
        return out

    # Step 2 — no identifier: two-oracle existence check.
    count, titles = openalex_title(title, email)
    if count is None:
        out["verdict"] = "AMBIGUOUS"
        out["evidence"] = f"OpenAlex unavailable: {titles[0] if titles else '?'}"
        return out
    if count:
        best = max(titles, key=lambda t: similar(title, t)) if titles else ""
        ratio = similar(title, best)
        if ratio >= TITLE_MATCH:
            out["verdict"] = "CONFIRMED"
            out["evidence"] = f"OpenAlex count={count}, best match {ratio:.2f}: {best!r}"
        else:
            out["verdict"] = "AMBIGUOUS"
            out["evidence"] = (f"OpenAlex count={count} but best match only "
                               f"{ratio:.2f}: {best!r}")
        return out

    total, atitles, aids = arxiv_title(title, email)
    if total:
        best = max(atitles, key=lambda t: similar(title, t)) if atitles else ""
        if similar(title, best) >= TITLE_MATCH:
            out["verdict"] = "CONFIRMED_PREPRINT"
            out["evidence"] = f"arXiv {aids[0] if aids else '?'}: {best!r}"
            out["arxiv_id"] = aids[0] if aids else None
            return out

    # Both oracles empty. Before calling it hallucinated, ask whether this is even
    # the kind of thing an index would hold — a book, a standard, a product page or
    # a blog post is a legitimate citation that will never appear in OpenAlex.
    if entry.get("type") in NON_PAPER_TYPES:
        out["verdict"] = "NON_PAPER"
        out["evidence"] = (f"@{entry['type']} — not indexed by OpenAlex/arXiv by nature; "
                           f"verify the URL by hand instead")
        return out

    third = s2_match(title, email)
    if third is True:
        out["verdict"] = "CONFIRMED"
        out["evidence"] = "Semantic Scholar /paper/search/match found it (oracles 1-2 missed)"
        return out

    # NOT_FOUND is an accusation. Only make it when an oracle actually answered
    # "no" — never when one was throttled or unreachable. A 429 that gets read as
    # zero results turns a real paper into a hallucination verdict, which is the
    # most damaging error this tool can make.
    if total is None and third is None:
        out["verdict"] = "AMBIGUOUS"
        out["evidence"] = ("OpenAlex found nothing, but arXiv and Semantic Scholar were "
                           "both unusable (throttled or unreachable) — no verdict; re-run later")
        return out

    out["verdict"] = "NOT_FOUND"
    out["evidence"] = ("OpenAlex 0"
                       + (", arXiv 0" if total == 0 else ", arXiv unusable")
                       + (", S2 match 404" if third is False else ", S2 unusable")
                       + " — presume hallucinated")
    return out


ORDER = ["NOT_FOUND", "ID_MISMATCH", "ID_DEAD", "TITLE_STALE", "AMBIGUOUS",
         "NON_PAPER", "CONFIRMED_PREPRINT", "CONFIRMED"]

# Verdicts that need no further action. NON_PAPER is here deliberately: the entry is
# fine, it simply cannot be machine-verified, and re-flagging it every run would
# train the reader to skim past the report.
PASSING = {"CONFIRMED", "CONFIRMED_PREPRINT", "NON_PAPER"}


def main():
    p = argparse.ArgumentParser(description=__doc__,
                                formatter_class=argparse.RawDescriptionHelpFormatter)
    src = p.add_mutually_exclusive_group(required=True)
    src.add_argument("--bib", help="BibTeX file to audit")
    src.add_argument("--titles", help="file with one title per line")
    src.add_argument("--title", help="a single title")
    p.add_argument("--email", required=True,
                   help="real address; buys the polite rate-limit pool")
    p.add_argument("--json", help="write full results here")
    p.add_argument("--only-suspect", metavar="PRIOR_JSON",
                   help="re-check only entries that were not CONFIRMED in a prior run")
    p.add_argument("--limit", type=int, help="stop after N entries")
    args = p.parse_args()

    if args.bib:
        with open(args.bib, encoding="utf-8") as f:
            entries = parse_bib(f.read())
    elif args.titles:
        with open(args.titles, encoding="utf-8") as f:
            entries = [{"key": f"line{i+1}", "title": t.strip()}
                       for i, t in enumerate(f) if t.strip()]
    else:
        entries = [{"key": "cli", "title": args.title}]

    if args.only_suspect:
        with open(args.only_suspect, encoding="utf-8") as f:
            prior = {r["key"]: r["verdict"] for r in json.load(f)}
        entries = [e for e in entries
                   if prior.get(e["key"], "NOT_FOUND") not in PASSING]
    if args.limit:
        entries = entries[:args.limit]

    print(f"auditing {len(entries)} entries — serial, ~{ARXIV_DELAY:.0f}s per arXiv call\n",
          file=sys.stderr)

    results = []
    for i, e in enumerate(entries, 1):
        r = verify(e, args.email)
        results.append(r)
        print(f"[{i}/{len(entries)}] {r['verdict']:<19} {(r.get('title') or '')[:64]}",
              file=sys.stderr)

    counts = {}
    for r in results:
        counts[r["verdict"]] = counts.get(r["verdict"], 0) + 1
    print("\n--- summary ---", file=sys.stderr)
    for v in ORDER:
        if v in counts:
            print(f"  {v:<19} {counts[v]}", file=sys.stderr)

    if args.json:
        with open(args.json, "w", encoding="utf-8") as f:
            json.dump(results, f, indent=2, ensure_ascii=False)
        print(f"\nwrote {args.json}", file=sys.stderr)

    suspect = [r for r in results if r["verdict"] not in PASSING]
    if suspect:
        print("\n--- needs attention ---", file=sys.stderr)
        for r in sorted(suspect, key=lambda x: ORDER.index(x["verdict"])):
            print(f"  {r['verdict']:<19} {r['key']}\n"
                  f"    {(r.get('title') or '')[:78]}\n"
                  f"    {r['evidence'][:110]}", file=sys.stderr)
    return 1 if suspect else 0


if __name__ == "__main__":
    sys.exit(main())
