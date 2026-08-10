#!/usr/bin/env python3
"""
Walk the citation graph out of papers you already have, and subtract what you have.

Two directions, both useful for different questions:

    backward (references)  what does this paper build on?
                           -> finds the foundations you are missing
    forward  (citations)   who has cited this since?
                           -> finds what happened after, which is where a
                              fast-moving field's current state actually lives

Everything is cross-checked against .paper-hunt/corpus-index.json, so the output is
"papers you do NOT have", ranked, rather than a list you must dedup by hand. This
is the mechanical half of snowballing; the judgement half stays in references/reading.md.

Usage
-----
    # what does one paper I own cite that I don't have?
    python3 explore_citations.py --stem 01-NOMAD --direction backward --email you@x.tld

    # who cites it, newest first
    python3 explore_citations.py --stem 01-NOMAD --direction forward --email you@x.tld

    # across the whole corpus, or one tier: what keeps coming up that I don't own?
    python3 explore_citations.py --all --tier core --min-shared 3 --email you@x.tld

`--min-shared N` is the useful one for corpus building: report only works cited by at
least N papers you already have. A paper your corpus collectively cites five times and
does not contain is a gap worth closing.

Sources: OpenAlex first (single-entity and filter calls are cheap — see the cost table in
references/sources.md), falling back to Semantic Scholar when OpenAlex has no reference
list. That fallback is load-bearing, not defensive: OpenAlex does not extract references
for recent arXiv preprints, which is most of a fast-moving corpus.

Serial by design.
"""

import argparse
import hashlib
import json
import os
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from collections import Counter, defaultdict

import config as cfgmod  # noqa: E402

ROOT = cfgmod.ROOT
INDEX_PATH = cfgmod.INDEX_PATH
OA = "https://api.openalex.org"
UA = "paper-hunt/0.1 (+https://github.com/emiperez95; mailto:{email})"
KEY = os.environ.get("OPENALEX_API_KEY", "")
DELAY = 0.25


def get(url, email):
    if KEY:
        url += ("&" if "?" in url else "?") + "api_key=" + KEY
    req = urllib.request.Request(url, headers={"User-Agent": UA.format(email=email)})
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            return json.loads(r.read().decode("utf-8", "replace"))
    except urllib.error.HTTPError as e:
        if e.code == 429:
            print("  rate limited by OpenAlex; pausing 20s", file=sys.stderr)
            time.sleep(20)
        return None
    except Exception:  # noqa: BLE001
        return None
    finally:
        time.sleep(DELAY)


def load_index():
    try:
        with open(INDEX_PATH, encoding="utf-8") as f:
            return json.load(f)
    except OSError:
        sys.exit("no corpus index — run: index_corpus.py --build --email you@x.tld")


def owned_keys(idx):
    """Every identifier the corpus knows, lowercased, for subtraction."""
    dois, arxivs, oaids = set(), set(), set()
    for p in idx["papers"]:
        if p.get("doi"):
            dois.add(p["doi"].lower())
        if p.get("arxiv"):
            arxivs.add(re.sub(r"v\d+$", "", p["arxiv"].lower()))
        if p.get("openalex"):
            oaids.add(p["openalex"].rsplit("/", 1)[-1].upper())
    return dois, arxivs, oaids


def resolve_work(paper, email):
    """Corpus record -> OpenAlex work object."""
    if paper.get("openalex"):
        return get(f"{OA}/works/{paper['openalex'].rsplit('/',1)[-1]}", email)
    if paper.get("doi"):
        return get(f"{OA}/works/doi:{urllib.parse.quote(paper['doi'])}", email)
    if paper.get("arxiv"):
        return get(f"{OA}/works/doi:10.48550/arXiv.{paper['arxiv']}", email)
    return None


def work_ident(w):
    doi = (w.get("doi") or "").replace("https://doi.org/", "").lower() or None
    ax = None
    m = re.search(r"arxiv\.(\d{4}\.\d{4,5})", doi or "", re.I)
    if m:
        ax = m.group(1)
    return doi, ax, (w.get("id") or "").rsplit("/", 1)[-1].upper()


def is_owned(w, dois, arxivs, oaids):
    doi, ax, oid = work_ident(w)
    return bool((doi and doi in dois) or (ax and ax in arxivs) or (oid and oid in oaids))


def fetch_many(ids, email, chunk=50):
    """Hydrate OpenAlex work IDs via the pipe-separated filter (one call per chunk)."""
    out = []
    for i in range(0, len(ids), chunk):
        part = "|".join(ids[i:i + chunk])
        d = get(f"{OA}/works?filter=openalex_id:{part}&per-page={chunk}"
                f"&select=id,doi,display_name,publication_year,cited_by_count,type", email)
        if d:
            out += d.get("results", [])
    return out


S2 = "https://api.semanticscholar.org/graph/v1"


def ic_norm(t):
    return re.sub(r"[^a-z0-9]+", " ", (t or "").lower()).strip()


def s2_edges(paper, email, kind):
    """Semantic Scholar references/citations, as an OpenAlex-shaped fallback.

    Needed, not optional: OpenAlex does not extract reference lists for recent arXiv
    preprints. A measured case: a 2025 preprint returned referenced_works: 0 from
    OpenAlex while Semantic Scholar had its references. Since a fast-moving field's
    corpus is mostly recent preprints, an OpenAlex-only backward walk would go blind
    on exactly the papers that matter most.
    """
    ident = (f"arXiv:{re.sub(r'v\\d+$', '', paper['arxiv'])}" if paper.get("arxiv")
             else f"DOI:{paper['doi']}" if paper.get("doi") else None)
    if not ident:
        return []
    field = "citedPaper" if kind == "references" else "citingPaper"
    url = (f"{S2}/paper/{urllib.parse.quote(ident, safe=':')}/{kind}"
           f"?fields=title,year,externalIds,citationCount&limit=100")
    req = urllib.request.Request(url, headers={"User-Agent": UA.format(email=email)})
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            data = json.loads(r.read().decode("utf-8", "replace")).get("data", [])
    except Exception:  # noqa: BLE001 — 429 or absent record; caller treats as empty
        return []
    finally:
        time.sleep(1.0)

    out = []
    for row in data:
        pr = row.get(field) or {}
        ext = pr.get("externalIds") or {}
        doi = ext.get("DOI")
        if not doi and ext.get("ArXiv"):
            doi = f"10.48550/arXiv.{ext['ArXiv']}"
        # Every record needs a distinct key. Without this guard, rows lacking both
        # CorpusId and paperId all become "S2-None" and merge into a single phantom
        # entry that accumulates every seed's count -- one run produced a bogus
        # "cited by 423 of your papers" row that outranked every real finding.
        key = ext.get("CorpusId") or pr.get("paperId")
        if not key:
            if not pr.get("title"):
                continue
            # hashlib, not hash(): str hashing is salted per process, so hash()
            # would give this record a different key on every run.
            key = "t" + hashlib.md5(ic_norm(pr["title"]).encode()).hexdigest()[:12]
        out.append({
            "id": f"https://openalex.org/S2-{key}",
            "doi": f"https://doi.org/{doi}" if doi else None,
            "display_name": pr.get("title"),
            "publication_year": pr.get("year"),
            "cited_by_count": pr.get("citationCount") or 0,
            "source": "semantic-scholar",
        })
    return out


def backward(work, email, paper=None):
    refs = work.get("referenced_works") or []
    if refs:
        return fetch_many([r.rsplit("/", 1)[-1] for r in refs], email)
    return s2_edges(paper or {}, email, "references")


def forward(work, email, limit=50):
    wid = (work.get("id") or "").rsplit("/", 1)[-1]
    if not wid:
        return []
    d = get(f"{OA}/works?filter=cites:{wid}&per-page={min(limit,200)}"
            f"&sort=publication_year:desc"
            f"&select=id,doi,display_name,publication_year,cited_by_count,type", email)
    return (d or {}).get("results", [])


def main():
    p = argparse.ArgumentParser(description=__doc__,
                                formatter_class=argparse.RawDescriptionHelpFormatter)
    src = p.add_mutually_exclusive_group(required=True)
    src.add_argument("--stem", help="a stem from the corpus index")
    src.add_argument("--all", action="store_true", help="every indexed paper")
    p.add_argument("--direction", choices=["backward", "forward", "both"],
                   default="backward")
    p.add_argument("--tier", help="with --all: restrict to one tier")
    p.add_argument("--status", help="with --all: restrict to one reading status")
    p.add_argument("--min-shared", type=int, default=1,
                   help="report only works cited by at least N papers you own")
    p.add_argument("--top", type=int, default=40)
    p.add_argument("--email", required=True)
    p.add_argument("--json", help="write full results here")
    args = p.parse_args()

    idx = load_index()
    dois, arxivs, oaids = owned_keys(idx)

    if args.stem:
        seeds = [x for x in idx["papers"] if x["stem"] == args.stem]
        if not seeds:
            sys.exit(f"stem not in index: {args.stem}")
    else:
        seeds = [x for x in idx["papers"] if x.get("doi") or x.get("arxiv") or x.get("openalex")]
        if args.tier:
            seeds = [x for x in seeds if (x.get("tier") or "") == args.tier]
        if args.status:
            seeds = [x for x in seeds if (x.get("status") or "") == args.status]

    print(f"walking {args.direction} from {len(seeds)} seed paper(s)", file=sys.stderr)

    counts = Counter()
    meta = {}
    cited_by_seed = defaultdict(list)
    unresolved = []

    for i, s in enumerate(seeds, 1):
        w = resolve_work(s, args.email)
        if not w:
            unresolved.append(s["stem"])
            continue
        found = []
        if args.direction in ("backward", "both"):
            found += backward(w, args.email, s)
        if args.direction in ("forward", "both"):
            fwd = forward(w, args.email)
            if not fwd:
                fwd = s2_edges(s, args.email, "citations")
            found += fwd
        for f in found:
            if is_owned(f, dois, arxivs, oaids):
                continue
            key = (f.get("id") or "").rsplit("/", 1)[-1]
            if not key:
                continue
            meta[key] = f
            if s["stem"] not in cited_by_seed[key]:
                cited_by_seed[key].append(s["stem"])
                counts[key] += 1
        print(f"  [{i}/{len(seeds)}] {s['stem'][:44]:<46} +{len(found)}", file=sys.stderr)

    rows = [(k, c) for k, c in counts.items() if c >= args.min_shared]
    rows.sort(key=lambda kc: (-kc[1], -(meta[kc[0]].get("cited_by_count") or 0)))

    print(f"\n{len(rows)} works NOT in the corpus"
          f"{f' (cited by >= {args.min_shared} of your papers)' if args.min_shared > 1 else ''}\n")
    print(f"{'shared':>6}  {'cites':>6}  {'year':>4}  title")
    print("-" * 96)
    for k, c in rows[:args.top]:
        m = meta[k]
        doi = (m.get("doi") or "").replace("https://doi.org/", "")
        print(f"{c:>6}  {m.get('cited_by_count') or 0:>6}  "
              f"{m.get('publication_year') or '?':>4}  {(m.get('display_name') or '')[:76]}")
        if c >= max(2, args.min_shared):
            print(f"{'':>22}via: {', '.join(cited_by_seed[k][:4])}"
                  f"{' …' if len(cited_by_seed[k]) > 4 else ''}")
        if doi:
            print(f"{'':>22}{doi}")

    if unresolved:
        print(f"\n{len(unresolved)} seed(s) had no OpenAlex record: "
              f"{', '.join(unresolved[:8])}{' …' if len(unresolved) > 8 else ''}",
              file=sys.stderr)

    if args.json:
        with open(args.json, "w", encoding="utf-8") as f:
            json.dump([{"openalex": k, "shared_by": counts[k],
                        "via": cited_by_seed[k], **meta[k]} for k, _ in rows],
                      f, indent=1, ensure_ascii=False)
        print(f"\nwrote {args.json}", file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main())
