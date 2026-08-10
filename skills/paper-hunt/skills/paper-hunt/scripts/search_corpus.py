#!/usr/bin/env python3
"""
Search the papers you already have — by keyword, by meaning, or both.

Three retrieval modes over the same corpus, because they fail in different places:

    lexical (BM25)   exact tokens: "ArchUnit", "ISO 42010", "PlantUML", an author name.
                     Embeddings are bad at these.
    dense  (vectors) meaning: finds the paper that says "model" when you asked about
                     "diagram". A corpus that spans several sub-fields carries several
                     names for the same thing, so vocabulary mismatch is the central
                     retrieval risk, and this is the only mode that bridges it.
    facets           tier, status, topic, keyword. Structured filters, not ranking.

Default fuses lexical and dense with Reciprocal Rank Fusion, which needs no tuning and
no score normalisation.

Embeddings are computed LOCALLY by ollama on this machine. No API key, no account, no
external service, nothing leaves the host. Vectors live in a single .npy beside the
index -- deliberately not a vector database, because the previous attempt at corpus
search died as an unreproducible Chroma directory that pointed at the wrong corpus.
Rebuilding is cheap and offline, so it can be regenerated freely.

Usage
-----
    python3 search_corpus.py --embed                       # build/refresh vectors
    python3 search_corpus.py "conformance checking between diagrams and code"
    python3 search_corpus.py "technical debt" --mode lexical
    python3 search_corpus.py "diagram drift" --tier core --top 10
    python3 search_corpus.py --topic "Model-Driven Software Engineering Techniques"

Needs numpy and a running ollama for dense mode; lexical and facets are stdlib-only.
"""

import argparse
import json
import math
import os
import re
import sys
import urllib.error
import urllib.request
from collections import Counter, defaultdict

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import config as cfgmod      # noqa: E402
import index_corpus as ic    # noqa: E402

ROOT = cfgmod.ROOT
VEC_PATH = os.path.join(ROOT, ".paper-hunt", "embeddings.npy")
VEC_META = os.path.join(ROOT, ".paper-hunt", "embeddings.json")
OLLAMA = os.environ.get("OLLAMA_HOST", "http://localhost:11434")
MODEL = os.environ.get("PAPER_HUNT_EMBED_MODEL", "bge-m3")
MAX_CHARS = 6000     # bge-m3 handles 8k tokens; this stays comfortably inside

STOP = set("""a an the of for and or in on to with from using via at as is are be by
this that these those we our it its their there here how what why can do does not
paper papers study approach method results show shows used use""".split())


# --------------------------------------------------------------------------- #
# corpus text
# --------------------------------------------------------------------------- #

def paper_text(p):
    """Title + abstract + AI summary. The richest description already on disk."""
    parts = [p.get("title") or "", p.get("abstract") or ""]
    if p.get("summary"):
        try:
            with open(os.path.join(ROOT, p["summary"]), encoding="utf-8") as f:
                parts.append(f.read())
        except OSError:
            pass
    for k in ("topics", "keywords"):
        if p.get(k):
            parts.append(" ".join(p[k]))
    return re.sub(r"\s+", " ", " ".join(parts))[:MAX_CHARS].strip()


def tokens(text):
    return [w for w in re.findall(r"[a-z0-9][a-z0-9\-]+", (text or "").lower())
            if w not in STOP and len(w) > 2]


# --------------------------------------------------------------------------- #
# lexical: BM25, ~40 lines of stdlib
# --------------------------------------------------------------------------- #

class BM25:
    def __init__(self, docs, k1=1.5, b=0.75):
        self.k1, self.b = k1, b
        self.docs = [Counter(d) for d in docs]
        self.len = [sum(d.values()) for d in self.docs]
        self.avg = (sum(self.len) / len(self.len)) if self.len else 0.0
        df = Counter()
        for d in self.docs:
            df.update(d.keys())
        n = len(self.docs)
        self.idf = {t: math.log(1 + (n - c + 0.5) / (c + 0.5)) for t, c in df.items()}

    def score(self, query):
        out = []
        for i, d in enumerate(self.docs):
            s, hits = 0.0, []
            for t in query:
                f = d.get(t, 0)
                if not f:
                    continue
                denom = f + self.k1 * (1 - self.b + self.b * self.len[i] / (self.avg or 1))
                s += self.idf.get(t, 0.0) * f * (self.k1 + 1) / denom
                hits.append(t)
            out.append((s, hits))
        return out


# --------------------------------------------------------------------------- #
# dense: local ollama
# --------------------------------------------------------------------------- #

def ollama_embed(inputs, model=MODEL):
    """Embed locally. Returns a list of vectors, or None if ollama is unreachable."""
    body = json.dumps({"model": model, "input": inputs}).encode()
    req = urllib.request.Request(f"{OLLAMA}/api/embed", data=body,
                                 headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=300) as r:
            return json.loads(r.read().decode()).get("embeddings")
    except urllib.error.URLError as e:
        print(f"  ollama unreachable at {OLLAMA} ({e}). Start it with `ollama serve`.",
              file=sys.stderr)
        return None
    except Exception as e:  # noqa: BLE001
        print(f"  embed failed: {e}", file=sys.stderr)
        return None


def build_vectors(idx, model=MODEL, batch=8):
    import numpy as np
    papers = [p for p in idx["papers"] if paper_text(p)]
    print(f"embedding {len(papers)} papers with {model} (local)", file=sys.stderr)
    vecs, stems = [], []
    for i in range(0, len(papers), batch):
        chunk = papers[i:i + batch]
        got = ollama_embed([paper_text(p) for p in chunk], model)
        if got is None:
            return None
        vecs += got
        stems += [p["stem"] for p in chunk]
        print(f"  {min(i+batch, len(papers))}/{len(papers)}", file=sys.stderr)
    arr = np.array(vecs, dtype="float32")
    arr /= (np.linalg.norm(arr, axis=1, keepdims=True) + 1e-9)
    os.makedirs(os.path.dirname(VEC_PATH), exist_ok=True)
    np.save(VEC_PATH, arr)
    with open(VEC_META, "w", encoding="utf-8") as f:
        json.dump({"model": model, "dims": int(arr.shape[1]), "stems": stems}, f, indent=1)
    print(f"wrote {os.path.relpath(VEC_PATH, ROOT)} "
          f"({arr.shape[0]}x{arr.shape[1]}, {arr.nbytes/1e6:.1f} MB)", file=sys.stderr)
    return arr, stems


def load_vectors():
    import numpy as np
    try:
        arr = np.load(VEC_PATH)
        meta = json.load(open(VEC_META, encoding="utf-8"))
        return arr, meta["stems"], meta
    except Exception:  # noqa: BLE001
        return None, None, None


# --------------------------------------------------------------------------- #

def rrf(rankings, k=60):
    """Reciprocal Rank Fusion: combine ranked lists without normalising scores."""
    fused = defaultdict(float)
    for ranked in rankings:
        for rank, stem in enumerate(ranked):
            fused[stem] += 1.0 / (k + rank + 1)
    return fused


def facet_filter(papers, args):
    out = papers
    if args.tier:
        out = [p for p in out if (p.get("tier") or "").lower() == args.tier.lower()]
    if args.status:
        out = [p for p in out if (p.get("status") or "").lower() == args.status.lower()]
    if args.topic:
        t = args.topic.lower()
        out = [p for p in out if any(t in x.lower() for x in p.get("topics") or [])]
    if args.keyword:
        t = args.keyword.lower()
        out = [p for p in out if any(t in x.lower() for x in p.get("keywords") or [])]
    if args.has_pdf:
        out = [p for p in out if p.get("pdf")]
    return out


def main():
    p = argparse.ArgumentParser(description=__doc__,
                                formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("query", nargs="?")
    p.add_argument("--embed", action="store_true", help="build/refresh the vectors")
    p.add_argument("--model", default=MODEL)
    p.add_argument("--mode", choices=["hybrid", "lexical", "dense"], default="hybrid")
    p.add_argument("--top", type=int, default=12)
    p.add_argument("--tier"); p.add_argument("--status")
    p.add_argument("--topic"); p.add_argument("--keyword")
    p.add_argument("--has-pdf", action="store_true")
    p.add_argument("--json")
    args = p.parse_args()

    idx = ic.load()

    if args.embed:
        if build_vectors(idx, args.model) is None:
            return 1
        return 0

    pool = facet_filter(idx["papers"], args)
    if not args.query:
        print(f"{len(pool)} papers match the facets\n")
        for q in pool[:args.top]:
            print(f"  {q['stem']:<44} {q.get('tier') or '-':<9} {(q.get('title') or '')[:52]}")
        return 0

    texts = {q["stem"]: paper_text(q) for q in pool}
    pool = [q for q in pool if texts[q["stem"]]]
    if not pool:
        print("no searchable text in the filtered set (run --enrich for abstracts)")
        return 1

    qtok = tokens(args.query)
    lex_rank, dense_rank, why = [], [], {}

    if args.mode in ("hybrid", "lexical"):
        bm = BM25([tokens(texts[q["stem"]]) for q in pool])
        scored = sorted(zip(pool, bm.score(qtok)), key=lambda x: -x[1][0])
        lex_rank = [q["stem"] for q, (s, _) in scored if s > 0]
        for q, (s, hits) in scored:
            if s > 0:
                why.setdefault(q["stem"], {})["terms"] = sorted(set(hits))[:6]

    if args.mode in ("hybrid", "dense"):
        arr, stems, meta = load_vectors()
        if arr is None:
            print("no vectors yet — run: search_corpus.py --embed", file=sys.stderr)
            if args.mode == "dense":
                return 1
        else:
            import numpy as np
            qv = ollama_embed([args.query], meta["model"])
            if qv:
                qv = np.array(qv[0], dtype="float32")
                qv /= (np.linalg.norm(qv) + 1e-9)
                sims = arr @ qv
                keep = {q["stem"] for q in pool}
                order = sorted(((float(sims[i]), stems[i]) for i in range(len(stems))
                                if stems[i] in keep), reverse=True)
                dense_rank = [s for _, s in order]
                for sc, s in order:
                    why.setdefault(s, {})["cos"] = round(sc, 3)

    rankings = [r for r in (lex_rank, dense_rank) if r]
    if not rankings:
        print("no matches")
        return 1
    fused = rrf(rankings)
    by_stem = {q["stem"]: q for q in pool}
    ranked = sorted(fused.items(), key=lambda kv: -kv[1])[:args.top]

    mode_note = {"hybrid": "BM25 + dense, RRF-fused", "lexical": "BM25",
                 "dense": "dense only"}[args.mode]
    print(f"{len(ranked)} of {len(pool)} papers — {mode_note}\n")
    for stem, sc in ranked:
        q = by_stem[stem]
        print(f"  {stem}")
        print(f"    {(q.get('title') or '')[:88]}")
        bits = [f"tier={q.get('tier') or '-'}", f"status={q.get('status') or '-'}"]
        w = why.get(stem, {})
        if "cos" in w:
            bits.append(f"cos={w['cos']}")
        if w.get("terms"):
            bits.append("matched: " + ",".join(w["terms"]))
        print(f"    {' · '.join(bits)}")
        if q.get("topics"):
            print(f"    topics: {', '.join(q['topics'][:3])}")

    if args.json:
        with open(args.json, "w", encoding="utf-8") as f:
            json.dump([{"stem": s, "score": v, **why.get(s, {}),
                        "title": by_stem[s].get("title")} for s, v in ranked],
                      f, indent=1, ensure_ascii=False)
    return 0


if __name__ == "__main__":
    sys.exit(main())
