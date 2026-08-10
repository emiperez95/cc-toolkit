#!/usr/bin/env python3
"""
Fetch abstracts for papers you cannot download.

A paywalled paper is not an opaque paper. Publishers restrict the full text, but
the abstract is nearly always retrievable from a metadata API — which is enough to
run triage and decide whether the paper is worth an entitled fetch at all.

No single source is sufficient. Measured across six real DOIs, coverage was
complementary rather than overlapping: OpenAlex carried the IEEE records, Semantic
Scholar carried a recent Springer one where OpenAlex had nothing, and Crossref
carried the Wiley one. So this walks a cascade and reports which source answered.

Cascade
-------
    1. OpenAlex          abstract_inverted_index, reconstructed (free, unmetered)
    2. Semantic Scholar  /paper/DOI:{doi}?fields=abstract
    3. Crossref          message.abstract (JATS XML, tags stripped)
    4. arXiv             if the work has a preprint - often the full text too
    5. MISSING           report the landing page and, if configured, a proxy URL

Usage
-----
    python3 get_abstract.py --doi 10.1145/3510003.3510203 --email you@x.tld
    python3 get_abstract.py --bib corpus.bib --email you@x.tld --missing-only
    python3 get_abstract.py --dois dois.txt --email you@x.tld --json out.json
    python3 get_abstract.py --bib corpus.bib --email you@x.tld \
        --proxy 'proxy.your-university.edu'   # entitled-access URLs for the misses

Stdlib only. Serial by design.
"""

import argparse
import html
import json
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request

UA = "paper-hunt/0.1 (+https://github.com/emiperez95; mailto:{email})"
ARXIV_DELAY = 3.0
POLITE_DELAY = 0.3
MIN_USEFUL = 80          # shorter than this is a stub, not an abstract


def get(url, email, accept="application/json", timeout=30):
    req = urllib.request.Request(
        url, headers={"User-Agent": UA.format(email=email), "Accept": accept})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return r.status, r.read().decode("utf-8", "replace")
    except urllib.error.HTTPError as e:
        return e.code, e.read().decode("utf-8", "replace")[:300]
    except Exception as e:  # noqa: BLE001
        return 0, str(e)


def clean(text):
    """Strip JATS/HTML markup and normalise whitespace."""
    if not text:
        return ""
    text = re.sub(r"<[^>]+>", " ", text)
    text = html.unescape(text)
    return re.sub(r"\s+", " ", text).strip()


# --------------------------------------------------------------------------- #
# sources
# --------------------------------------------------------------------------- #

def from_openalex(doi, email):
    """OpenAlex stores abstracts as an inverted index: {word: [positions]}.

    Reconstruction is exact for word order but loses original punctuation spacing,
    which is irrelevant for triage and unacceptable for quoting. Never paste this
    into a write-up as a quotation.
    """
    status, body = get(f"https://api.openalex.org/works/doi:{urllib.parse.quote(doi)}", email)
    time.sleep(POLITE_DELAY)
    if status != 200:
        return None, None
    try:
        d = json.loads(body)
    except json.JSONDecodeError:
        return None, None
    inv = d.get("abstract_inverted_index")
    meta = {"oa_status": d.get("open_access", {}).get("oa_status"),
            "title": d.get("display_name"),
            "arxiv": None}
    ids = d.get("ids", {}) or {}
    m = re.search(r"arxiv\.org/abs/([\w.\-/]+)", json.dumps(ids), re.I)
    if m:
        meta["arxiv"] = m.group(1)
    if not inv:
        return None, meta
    pos = {}
    for word, places in inv.items():
        for p in places:
            pos[p] = word
    return " ".join(pos[k] for k in sorted(pos)), meta


def from_s2(doi, email):
    """Semantic Scholar. Also surfaces externalIds.ArXiv even when the DOI is closed."""
    url = ("https://api.semanticscholar.org/graph/v1/paper/DOI:"
           + urllib.parse.quote(doi) + "?fields=abstract,externalIds,title")
    status, body = get(url, email)
    time.sleep(1.0)
    if status != 200:
        return None, None
    try:
        d = json.loads(body)
    except json.JSONDecodeError:
        return None, None
    ext = d.get("externalIds") or {}
    return d.get("abstract"), {"arxiv": ext.get("ArXiv"), "title": d.get("title")}


def from_crossref(doi, email):
    """Crossref. Abstracts arrive as JATS XML when present at all."""
    status, body = get(f"https://api.crossref.org/works/{urllib.parse.quote(doi)}", email)
    time.sleep(POLITE_DELAY)
    if status != 200:
        return None
    try:
        return clean(json.loads(body)["message"].get("abstract"))
    except (json.JSONDecodeError, KeyError):
        return None


def from_arxiv(axid, email):
    """arXiv. When a closed paper has a preprint, this is both abstract and full text."""
    time.sleep(ARXIV_DELAY)
    axid = re.sub(r"v\d+$", "", axid.strip())
    status, body = get(
        f"https://export.arxiv.org/api/query?id_list={urllib.parse.quote(axid)}",
        email, accept="application/atom+xml")
    if status != 200:
        return None
    m = re.search(r"<entry>.*?<summary>(.*?)</summary>", body, re.S)
    return clean(m.group(1)) if m else None


def proxy_url(doi, proxy_host):
    """Entitled-access URL for a proxy that rewrites host dots to dashes (EZproxy)."""
    if not proxy_host:
        return None
    return f"https://doi-org.{proxy_host}/{doi}"


def resolve(doi, email, proxy_host=None):
    out = {"doi": doi, "abstract": None, "source": None,
           "oa_status": None, "arxiv": None, "title": None}

    text, meta = from_openalex(doi, email)
    if meta:
        out["oa_status"] = meta.get("oa_status")
        out["title"] = meta.get("title")
        out["arxiv"] = meta.get("arxiv")
    if text and len(text) >= MIN_USEFUL:
        out.update(abstract=text, source="openalex")
        return out

    text, meta2 = from_s2(doi, email)
    if meta2:
        out["arxiv"] = out["arxiv"] or meta2.get("arxiv")
        out["title"] = out["title"] or meta2.get("title")
    if text and len(text) >= MIN_USEFUL:
        out.update(abstract=clean(text), source="semantic-scholar")
        return out

    text = from_crossref(doi, email)
    if text and len(text) >= MIN_USEFUL:
        out.update(abstract=text, source="crossref")
        return out

    if out["arxiv"]:
        text = from_arxiv(out["arxiv"], email)
        if text and len(text) >= MIN_USEFUL:
            out.update(abstract=text, source=f"arxiv:{out['arxiv']}")
            return out

    out["source"] = "MISSING"
    out["landing"] = f"https://doi.org/{doi}"
    # Only route to entitled access when the work is genuinely closed. Anything
    # green/gold/hybrid/bronze has a free copy somewhere, and sending the reader
    # through a paywall proxy for a paper that is already open wastes an
    # interactive login and, worse, teaches them to reach for the proxy first.
    if out.get("oa_status") in (None, "closed"):
        pu = proxy_url(doi, proxy_host)
        if pu:
            out["entitled_url"] = pu
    else:
        out["hint"] = (f"oa_status={out['oa_status']}: a free copy exists — "
                       f"run the access ladder before reaching for entitlement")
    return out


def parse_bib_dois(text):
    entries = []
    for m in re.finditer(r"@(\w+)\s*\{\s*([^,]+),(.*?)\n\}", text, re.S):
        key, body = m.group(2).strip(), m.group(3)

        def field(name):
            f = re.search(rf"\b{name}\s*=\s*[{{\"](.*?)[}}\"]\s*,?\s*(?:\n|$)", body, re.S | re.I)
            return re.sub(r"\s+", " ", f.group(1)).strip() if f else None

        doi, eprint = field("doi"), field("eprint")
        if doi:
            entries.append({"key": key, "doi": doi})
        elif eprint:
            entries.append({"key": key, "doi": f"10.48550/arXiv.{eprint}"})
    return entries


def main():
    p = argparse.ArgumentParser(description=__doc__,
                                formatter_class=argparse.RawDescriptionHelpFormatter)
    src = p.add_mutually_exclusive_group(required=True)
    src.add_argument("--doi")
    src.add_argument("--dois", help="file with one DOI per line")
    src.add_argument("--bib", help="BibTeX file; uses doi, falling back to eprint")
    p.add_argument("--email", required=True)
    p.add_argument("--proxy",
                   help="institutional EZproxy host, e.g. proxy.your-university.edu")
    p.add_argument("--json", help="write results here")
    p.add_argument("--missing-only", action="store_true",
                   help="print only the ones no API could answer")
    p.add_argument("--limit", type=int)
    args = p.parse_args()

    if args.doi:
        items = [{"key": "cli", "doi": args.doi}]
    elif args.dois:
        with open(args.dois, encoding="utf-8") as f:
            items = [{"key": f"line{i+1}", "doi": l.strip()}
                     for i, l in enumerate(f) if l.strip()]
    else:
        with open(args.bib, encoding="utf-8") as f:
            items = parse_bib_dois(f.read())
    if args.limit:
        items = items[:args.limit]

    print(f"resolving {len(items)} abstracts\n", file=sys.stderr)
    results = []
    for i, it in enumerate(items, 1):
        r = resolve(it["doi"], args.email, args.proxy)
        r["key"] = it["key"]
        results.append(r)
        print(f"[{i}/{len(items)}] {r['source'] or '-':<18} "
              f"{(r.get('oa_status') or '?'):<8} {it['doi']}", file=sys.stderr)

    counts = {}
    for r in results:
        counts[r["source"]] = counts.get(r["source"], 0) + 1
    print("\n--- by source ---", file=sys.stderr)
    for k, v in sorted(counts.items(), key=lambda x: -x[1]):
        print(f"  {k:<18} {v}", file=sys.stderr)

    for r in results:
        if args.missing_only and r["source"] != "MISSING":
            continue
        print(f"\n## {r['key']} — {r.get('title') or r['doi']}")
        print(f"*{r['doi']} · oa:{r.get('oa_status')} · via {r['source']}*\n")
        if r["abstract"]:
            print(r["abstract"])
        else:
            print(f"NO ABSTRACT via API. Landing: {r.get('landing')}")
            if r.get("hint"):
                print(r["hint"])
            if r.get("entitled_url"):
                print(f"Entitled access: {r['entitled_url']}  (browser, interactive login)")

    if args.json:
        with open(args.json, "w", encoding="utf-8") as f:
            json.dump(results, f, indent=2, ensure_ascii=False)
        print(f"\nwrote {args.json}", file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main())
