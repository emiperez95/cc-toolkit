#!/usr/bin/env python3
"""
Topic sweep across several sources at once, deduped, with what you already own marked.

Searching one source at a time and merging the results by hand is the part of a
literature sweep that is pure clerical work, and it is where duplicates and
already-owned papers slip through. This runs the query against OpenAlex, arXiv and
DBLP, merges on identifier, and annotates every row against the corpus index.

    HAVE  already in the corpus (with the stem, so you can go read it)
    BIB   in the bibliography but not downloaded
    new   neither

Usage
-----
    python3 find_papers.py "UML diagram code generation LLM" --email you@x.tld
    python3 find_papers.py "living documentation" --since 2024 --category cs.SE --email ...
    python3 find_papers.py "model driven engineering LLM" --new-only --json hits.json --email ...

    # feed straight into ingest
    python3 find_papers.py "..." --new-only --json hits.json --email ...
    python3 -c "import json;[print(h['arxiv']) for h in json.load(open('hits.json')) if h.get('arxiv')]"

Query notes, each learned the hard way:

  * OpenAlex searches every discipline. "diagram code generation" returns metasurface
    and astronomy papers alongside the software ones. Anchor the query with domain
    words ("software", "UML", "model-driven") or restrict arXiv with --category cs.SE.
  * arXiv treats a quoted string as an exact phrase, so this sends ANDed terms instead.
  * DBLP ANDs every term: six words returned 0 hits where three returned 65. A full
    query that comes back empty is retried narrowed, with a message -- never silently.

Cost note: the OpenAlex search filter is metered at $0.001 per call against a $0.10/day
anonymous budget (~100 searches/day). arXiv and DBLP are free but rate-limited; this
runs them serially with the required pauses.
"""

import argparse
import json
import os
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import index_corpus as ic  # noqa: E402

UA = "paper-hunt/0.1 (+https://github.com/emiperez95; mailto:{email})"
OPENALEX_KEY = os.environ.get("OPENALEX_API_KEY", "")
ARXIV_DELAY = 3.0
DBLP = "https://dblp.uni-trier.de/search/publ/api"   # dblp.org has been unreliable

# Dropped from term-ANDed queries (arXiv, DBLP), which otherwise return zero.
STOPWORDS = {"a", "an", "the", "of", "for", "and", "or", "in", "on", "to", "with",
             "from", "using", "via", "towards", "into", "by", "at", "as", "is", "are"}


def get(url, email, accept="application/json", timeout=30):
    req = urllib.request.Request(
        url, headers={"User-Agent": UA.format(email=email), "Accept": accept})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return r.status, r.read().decode("utf-8", "replace")
    except urllib.error.HTTPError as e:
        return e.code, ""
    except Exception:  # noqa: BLE001
        return 0, ""


def norm_title(t):
    return re.sub(r"[^a-z0-9]+", " ", (t or "").lower()).strip()


# --------------------------------------------------------------------------- #
# sources
# --------------------------------------------------------------------------- #

def from_openalex(query, email, since, limit):
    flt = f"title_and_abstract.search:{query}"
    if since:
        flt += f",from_publication_date:{since}-01-01"
    url = ("https://api.openalex.org/works?filter=" + urllib.parse.quote(flt, safe=":,")
           + f"&per-page={min(limit, 50)}&sort=cited_by_count:desc"
           + "&select=id,doi,display_name,publication_year,cited_by_count,primary_location")
    if OPENALEX_KEY:
        url += f"&api_key={OPENALEX_KEY}"
    status, body = get(url, email)
    if status != 200:
        print(f"  openalex: HTTP {status}", file=sys.stderr)
        return []
    try:
        results = json.loads(body).get("results", [])
    except json.JSONDecodeError:
        return []
    out = []
    for w in results:
        doi = (w.get("doi") or "").replace("https://doi.org/", "") or None
        ax = None
        if doi and "arxiv" in doi.lower():
            m = re.search(r"arxiv\.(\d{4}\.\d{4,5})", doi, re.I)
            ax = m.group(1) if m else None
        loc = (w.get("primary_location") or {}).get("source") or {}
        out.append({"title": w.get("display_name"), "year": w.get("publication_year"),
                    "doi": doi, "arxiv": ax, "cites": w.get("cited_by_count") or 0,
                    "venue": loc.get("display_name"), "source": "openalex"})
    return out


def from_arxiv(query, email, category, limit):
    # Do NOT quote the whole query. arXiv treats all:"a b c d" as an exact phrase, so a
    # natural-language query returns 0 hits -- silently, which reads as "nothing exists".
    # Measured: quoted 0, the same words ANDed 5.
    words = [w for w in re.findall(r"[A-Za-z0-9][\w\-]+", query)
             if w.lower() not in STOPWORDS]
    terms = " AND ".join(f"all:{w}" for w in words) or f"all:{query}"
    if category:
        terms = f"cat:{category} AND {terms}"
    url = ("https://export.arxiv.org/api/query?search_query="
           + urllib.parse.quote(terms)
           + f"&start=0&max_results={min(limit, 50)}&sortBy=submittedDate&sortOrder=descending")
    time.sleep(ARXIV_DELAY)
    status, body = get(url, email, accept="application/atom+xml")
    if status != 200:
        print(f"  arxiv: HTTP {status} (429 means throttled, not empty)", file=sys.stderr)
        return []
    out = []
    for entry in re.findall(r"<entry>(.*?)</entry>", body, re.S):
        t = re.search(r"<title>(.*?)</title>", entry, re.S)
        i = re.search(r"<id>https?://arxiv\.org/abs/([\w.\-/]+)</id>", entry)
        y = re.search(r"<published>(\d{4})", entry)
        if not t:
            continue
        out.append({"title": re.sub(r"\s+", " ", t.group(1)).strip(),
                    "year": int(y.group(1)) if y else None,
                    "doi": None,
                    "arxiv": re.sub(r"v\d+$", "", i.group(1)) if i else None,
                    "cites": None, "venue": "arXiv", "source": "arxiv"})
    return out


def _dblp_once(query, email, limit):
    url = f"{DBLP}?q={urllib.parse.quote(query)}&format=json&h={min(limit, 50)}"
    status, body = get(url, email)
    if status != 200:
        print(f"  dblp: HTTP {status} (5xx means unknown, not empty)", file=sys.stderr)
        return None
    try:
        return json.loads(body)["result"]["hits"].get("hit", [])
    except (json.JSONDecodeError, KeyError):
        return []


def from_dblp(query, email, limit):
    # DBLP ANDs every term, so a natural-language query returns nothing: measured 0 hits
    # for six words and 65 for three. Retry narrowed rather than reporting a silent zero.
    hits = _dblp_once(query, email, limit)
    if hits is None:
        return []
    if not hits:
        words = [w for w in re.findall(r"[A-Za-z0-9][\w\-]+", query)
                 if w.lower() not in STOPWORDS]
        if len(words) > 3:
            narrowed = " ".join(words[:3])
            print(f"  dblp: 0 for the full query (it ANDs all terms); "
                  f"retrying as {narrowed!r}", file=sys.stderr)
            time.sleep(1.0)
            hits = _dblp_once(narrowed, email, limit) or []
    out = []
    for h in hits:
        info = h.get("info", {})
        out.append({"title": (info.get("title") or "").rstrip("."),
                    "year": int(info["year"]) if info.get("year", "").isdigit() else None,
                    "doi": info.get("doi"), "arxiv": None, "cites": None,
                    "venue": info.get("venue"), "source": "dblp"})
    return out


# --------------------------------------------------------------------------- #

def merge(rows):
    """Collapse duplicates across sources, keyed on arXiv > DOI > normalised title."""
    by = {}
    for r in rows:
        key = (("ax:" + r["arxiv"]) if r.get("arxiv")
               else ("doi:" + r["doi"].lower()) if r.get("doi")
               else "t:" + norm_title(r["title"]))
        if key in by:
            cur = by[key]
            for f in ("doi", "arxiv", "year", "venue"):
                cur[f] = cur.get(f) or r.get(f)
            if r.get("cites") is not None:
                cur["cites"] = max(cur.get("cites") or 0, r["cites"])
            if r["source"] not in cur["sources"]:
                cur["sources"].append(r["source"])
        else:
            r = dict(r)
            r["sources"] = [r.pop("source")]
            by[key] = r
    return list(by.values())


def annotate(rows, idx):
    """Mark each hit against the corpus: HAVE / BIB / new."""
    for r in rows:
        r["owned"] = "new"
        r["stem"] = None
        for probe in (r.get("arxiv"), r.get("doi"), r.get("title")):
            if not probe:
                continue
            hits = ic.have(idx, probe)
            if hits:
                rec, _ = hits[0]
                r["stem"] = rec["stem"]
                r["owned"] = "BIB" if rec.get("collection") == "bib-only" else "HAVE"
                break
    return rows


def main():
    p = argparse.ArgumentParser(description=__doc__,
                                formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("query")
    p.add_argument("--email", required=True)
    p.add_argument("--since", type=int, help="earliest publication year")
    p.add_argument("--category", help="arXiv category, e.g. cs.SE")
    p.add_argument("--limit", type=int, default=25, help="per source")
    p.add_argument("--sources", default="openalex,arxiv,dblp")
    p.add_argument("--new-only", action="store_true", help="hide what you already have")
    p.add_argument("--json", help="write the merged hits here")
    args = p.parse_args()

    want = {s.strip() for s in args.sources.split(",")}
    rows = []
    print(f"searching: {args.query!r}", file=sys.stderr)
    if "openalex" in want:
        r = from_openalex(args.query, args.email, args.since, args.limit)
        print(f"  openalex : {len(r)}", file=sys.stderr); rows += r
    if "arxiv" in want:
        r = from_arxiv(args.query, args.email, args.category, args.limit)
        print(f"  arxiv    : {len(r)}", file=sys.stderr); rows += r
    if "dblp" in want:
        r = from_dblp(args.query, args.email, args.limit)
        print(f"  dblp     : {len(r)}", file=sys.stderr); rows += r

    merged = merge(rows)
    try:
        merged = annotate(merged, ic.load())
    except SystemExit:
        print("  (no corpus index — nothing marked as owned)", file=sys.stderr)
        for m in merged:
            m["owned"], m["stem"] = "?", None

    if args.since:
        merged = [m for m in merged if not m.get("year") or m["year"] >= args.since]
    if args.new_only:
        merged = [m for m in merged if m["owned"] == "new"]

    merged.sort(key=lambda m: (-(m.get("cites") or 0), -(m.get("year") or 0)))

    have = sum(1 for m in merged if m["owned"] == "HAVE")
    print(f"\n{len(rows)} raw -> {len(merged)} unique"
          f"{'' if args.new_only else f' ({have} already owned)'}\n", file=sys.stderr)

    print(f"{'own':<5} {'cites':>6} {'year':>5}  title")
    print("-" * 100)
    for m in merged:
        flag = {"HAVE": "HAVE", "BIB": "BIB", "new": "", "?": "?"}[m["owned"]]
        print(f"{flag:<5} {m.get('cites') if m.get('cites') is not None else '-':>6} "
              f"{m.get('year') or '-':>5}  {(m.get('title') or '')[:80]}")
        tail = []
        if m.get("arxiv"):
            tail.append(f"arXiv:{m['arxiv']}")
        elif m.get("doi"):
            tail.append(m["doi"])
        if m.get("venue"):
            tail.append(m["venue"][:44])
        tail.append("+".join(m["sources"]))
        if m.get("stem"):
            tail.append(f"-> {m['stem']}")
        print(f"{'':<5} {'':>6} {'':>5}  {' · '.join(tail)}")

    if args.json:
        with open(args.json, "w", encoding="utf-8") as f:
            json.dump(merged, f, indent=1, ensure_ascii=False)
        print(f"\nwrote {args.json}", file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main())
