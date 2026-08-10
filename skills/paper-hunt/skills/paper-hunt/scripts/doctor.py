#!/usr/bin/env python3
"""
Check what paper-hunt can do here, and print the exact command to fix what it cannot.

Nothing in this skill is required except Python. Every dependency buys a specific
capability and its absence disables exactly that capability rather than breaking the
tool — so this reports a degradation matrix, not a pass/fail.

    python3 doctor.py              # local checks only
    python3 doctor.py --network    # also probe the scholarly APIs
    python3 doctor.py --quiet      # exit code only, for scripts

Exit code is 0 when everything REQUIRED is present, 1 otherwise. Missing optional
components never fail the run.
"""

import argparse
import importlib
import json
import os
import shutil
import subprocess
import sys
import urllib.error
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

OLLAMA = os.environ.get("OLLAMA_HOST", "http://localhost:11434")
EMBED_MODELS = ["bge-m3", "nomic-embed-text", "mxbai-embed-large"]

OK, MISS, WARN = "OK", "MISSING", "WARN"
rows = []


def add(name, state, detail, enables, fix=None):
    rows.append({"name": name, "state": state, "detail": detail,
                 "enables": enables, "fix": fix})


def check_python():
    v = sys.version_info
    ok = (v.major, v.minor) >= (3, 9)
    add("python >= 3.9", OK if ok else MISS, f"{v.major}.{v.minor}.{v.micro}",
        "everything", "install a newer Python" if not ok else None)


def check_module(mod, label, enables, fix):
    try:
        m = importlib.import_module(mod)
        add(label, OK, getattr(m, "__version__", "present"), enables)
        return True
    except ImportError:
        add(label, MISS, "not importable", enables, fix)
        return False


def check_ollama(want_model=None):
    if not shutil.which("ollama"):
        add("ollama", MISS, "binary not on PATH", "dense semantic search",
            "brew install ollama   # or https://ollama.com/download")
        return
    try:
        with urllib.request.urlopen(f"{OLLAMA}/api/version", timeout=5) as r:
            ver = json.loads(r.read().decode()).get("version", "?")
    except Exception:  # noqa: BLE001
        add("ollama daemon", MISS, f"not answering at {OLLAMA}",
            "dense semantic search", "ollama serve")
        return
    add("ollama daemon", OK, f"v{ver} at {OLLAMA}", "dense semantic search")

    try:
        out = subprocess.run(["ollama", "list"], capture_output=True, text=True,
                             timeout=15).stdout
    except Exception:  # noqa: BLE001
        out = ""
    have = [m for m in EMBED_MODELS if m in out]
    if have:
        add("embedding model", OK, ", ".join(have), "dense semantic search")
    else:
        add("embedding model", MISS, "none of " + "/".join(EMBED_MODELS),
            "dense semantic search",
            "ollama pull bge-m3     # 1.2 GB, multilingual, 1024 dims\n"
            "                              # or: ollama pull nomic-embed-text  (274 MB)")


def check_layout():
    try:
        import config as cfgmod
        cfg = cfgmod.load()
    except Exception as e:  # noqa: BLE001
        add("layout", MISS, f"config.py failed: {e}", "everything")
        return None
    libs = cfgmod.library_dirs(cfg)
    present = [d for d in libs if os.path.isdir(os.path.join(cfgmod.ROOT, d))]
    src = "config.json" if os.path.exists(cfgmod.CONFIG_PATH) else "auto-detected"
    if present:
        add("paper library", OK, f"{', '.join(present)}  ({src})", "indexing, ingest")
    else:
        add("paper library", WARN, f"none of {libs or ['papers']} exists ({src})",
            "indexing, ingest",
            "mkdir papers   # then: python3 config.py --init")
    if cfgmod.bib_files(cfg):
        add("bibliography", OK, ", ".join(cfgmod.bib_files(cfg)), "citation audit, dedup")
    else:
        add("bibliography", WARN, "no *.bib found at the repo root",
            "citation audit, dedup", "create one, or set bibliography.files in config.json")
    return cfgmod


def check_artifacts(cfgmod):
    if cfgmod is None:
        return
    idx = cfgmod.INDEX_PATH
    if os.path.exists(idx):
        try:
            n = len(json.load(open(idx, encoding="utf-8"))["papers"])
            add("corpus index", OK, f"{n} papers", "dedup, facets, search")
        except Exception:  # noqa: BLE001
            add("corpus index", WARN, "present but unreadable", "dedup, facets, search",
                "python3 index_corpus.py --build --email you@x.tld")
    else:
        add("corpus index", MISS, "not built", "dedup, facets, search",
            "python3 index_corpus.py --build --email you@x.tld")

    vec = os.path.join(os.path.dirname(idx), "embeddings.npy")
    meta = os.path.join(os.path.dirname(idx), "embeddings.json")
    if os.path.exists(vec) and os.path.exists(meta):
        m = json.load(open(meta, encoding="utf-8"))
        add("embeddings", OK, f"{len(m['stems'])} vectors, {m['dims']}d, {m['model']}",
            "dense semantic search")
    else:
        add("embeddings", MISS, "not built", "dense semantic search",
            "python3 search_corpus.py --embed")


def check_network():
    probes = [
        ("OpenAlex", "https://api.openalex.org/works/W2582743722", "everything"),
        ("arXiv", "https://export.arxiv.org/api/query?id_list=1706.03762", "preprints"),
        ("Crossref", "https://api.crossref.org/works/10.1145/3597503.3623301", "BibTeX"),
        ("DBLP mirror", "https://dblp.uni-trier.de/search/publ/api?q=uml&format=json&h=1",
         "venue metadata"),
    ]
    for name, url, enables in probes:
        req = urllib.request.Request(url, headers={"User-Agent": "paper-hunt/doctor"})
        try:
            with urllib.request.urlopen(req, timeout=20) as r:
                add(f"net: {name}", OK, f"HTTP {r.status}", enables)
        except urllib.error.HTTPError as e:
            add(f"net: {name}", WARN, f"HTTP {e.code}", enables,
                "429 = throttled, not broken. Wait and retry.")
        except Exception as e:  # noqa: BLE001
            add(f"net: {name}", WARN, str(e)[:48], enables)


def main():
    p = argparse.ArgumentParser(description=__doc__,
                                formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--network", action="store_true")
    p.add_argument("--quiet", action="store_true")
    args = p.parse_args()

    try:
        import config as _c
        _home = os.path.abspath(os.path.expanduser("~"))
        _bad = (".claude" in _c.ROOT.split(os.sep)) or _c.ROOT in (_home, os.sep)
        add("project root", MISS if _bad else OK, _c.ROOT, "everything",
            "resolved to your home directory or inside the skill — cd to the project, "
            "or set PAPER_HUNT_ROOT=/path/to/project")
    except Exception as e:  # noqa: BLE001
        add("project root", MISS, f"unresolved: {e}", "everything")
    check_python()
    check_module("fitz", "PyMuPDF", "PDF id-extraction, download verification",
                 "pip install pymupdf")
    check_module("numpy", "numpy", "dense semantic search", "pip install numpy")
    check_ollama()
    cfgmod = check_layout()
    check_artifacts(cfgmod)
    if args.network:
        check_network()

    required_bad = [r for r in rows if r["state"] == MISS and r["enables"] == "everything"]

    if not args.quiet:
        w = max(len(r["name"]) for r in rows) + 2
        print(f"{'component':<{w}} {'state':<8} detail")
        print("-" * (w + 58))
        for r in rows:
            mark = {"OK": "ok", "MISSING": "--", "WARN": " !"}[r["state"]]
            print(f"{r['name']:<{w}} {mark:<8} {r['detail'][:56]}")

        broken = [r for r in rows if r["state"] != OK]
        if broken:
            print("\nwhat is unavailable, and how to fix it:\n")
            for r in broken:
                print(f"  {r['name']}  →  disables: {r['enables']}")
                if r["fix"]:
                    for line in r["fix"].split("\n"):
                        print(f"      $ {line}")
            print()
        else:
            print("\neverything available.\n")

        print("degradation: without PyMuPDF, ids are not read from PDF text and downloads")
        print("are not content-verified. Without numpy or ollama, lexical search and facets")
        print("still work — only dense search is lost. Without network, the corpus index,")
        print("search and facets all still work; only new lookups need it.")

    return 1 if required_bad else 0


if __name__ == "__main__":
    sys.exit(main())
