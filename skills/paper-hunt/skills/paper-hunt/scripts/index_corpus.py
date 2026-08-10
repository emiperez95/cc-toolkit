#!/usr/bin/env python3
"""
Build and query an index of the papers already in this corpus.

A research assistant that cannot answer "do we already have this?" will keep
re-finding the same papers, and will quietly download a second copy under a third
name. This script builds one record per paper from whatever the repo already
holds — PDFs, notes, AI summaries, BibTeX — resolves an identifier for each, and
writes a single JSON index everything else can query.

It renames nothing. The corpus currently uses three stem conventions and the index
simply records the stem it finds, so the index works today rather than after a
migration.

Identifier resolution, per paper, first hit wins:
    1. `arxiv:` in the note frontmatter
    2. arXiv ID or DOI on the PDF's first page
    3. the BibTeX entry whose title matches
    4. title -> OpenAlex (network; only for what the first three miss)

Usage
-----
    python3 index_corpus.py --build --email you@x.tld
    python3 index_corpus.py --have 10.1145/3510003.3510203
    python3 index_corpus.py --have "Jigsaw: Large Language Models meet Program Synthesis"
    python3 index_corpus.py --gaps
    python3 index_corpus.py --stats

Needs PyMuPDF for PDF text (degrades gracefully without it). Otherwise stdlib.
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

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import config as cfgmod  # noqa: E402

ROOT = cfgmod.ROOT
INDEX_PATH = cfgmod.INDEX_PATH

UA = "paper-hunt/0.1 (+https://github.com/emiperez95; mailto:{email})"
TITLE_MATCH = 0.80

# Stems starting with "_" are scaffolding (templates, READMEs), not papers. Left in,
# _TEMPLATE fuzzy-matches a real bib entry and appears as a duplicate of a real paper.
def is_scaffold(stem):
    return stem.startswith("_") or stem.upper() in {"README", "INDEX"}

ARXIV_RE = re.compile(r"arXiv:\s*(\d{4}\.\d{4,5})", re.I)
DOI_RE = re.compile(r"(?:doi\.org/|doi:\s*|DOI:\s*)(10\.\d{4,9}/[^\s\"<>,;]+)", re.I)


def norm(s):
    s = re.sub(r"[{}\\$]", "", s or "")
    s = re.sub(r"[^a-z0-9 ]+", " ", s.lower())
    return re.sub(r"\s+", " ", s).strip()


def similar(a, b):
    na, nb = norm(a), norm(b)
    if not na or not nb:
        return 0.0
    if na in nb or nb in na:
        return 1.0
    return difflib.SequenceMatcher(None, na, nb).ratio()


def rel(path):
    return os.path.relpath(path, ROOT)


# --------------------------------------------------------------------------- #
# readers
# --------------------------------------------------------------------------- #

def read_frontmatter(path):
    """Parse the simple `key: value` YAML frontmatter the notes use."""
    out = {}
    try:
        with open(path, encoding="utf-8") as f:
            if f.readline().strip() != "---":
                return out
            for line in f:
                if line.strip() == "---":
                    break
                m = re.match(r"^([a-z_]+):\s*(.*?)\s*(?:#.*)?$", line.rstrip("\n"))
                if m:
                    v = m.group(2).strip().strip('"').strip("'")
                    out[m.group(1)] = v
    except OSError:
        pass
    return out


def pdf_first_page(path):
    try:
        import fitz
    except ImportError:
        return ""
    try:
        doc = fitz.open(path)
        text = doc[0].get_text()
        meta_title = (doc.metadata or {}).get("title") or ""
        return text + "\n<<META>>" + meta_title
    except Exception:  # noqa: BLE001 — a corrupt PDF is data, not a crash
        return ""


def summary_title(path):
    try:
        with open(path, encoding="utf-8") as f:
            for line in f:
                if line.startswith("# "):
                    return line[2:].strip()
    except OSError:
        pass
    return None


def parse_bib(path):
    entries = []
    try:
        text = open(path, encoding="utf-8").read()
    except OSError:
        return entries
    for m in re.finditer(r"@(\w+)\s*\{\s*([^,]+),(.*?)\n\}", text, re.S):
        body = m.group(3)

        def field(name):
            f = re.search(rf"\b{name}\s*=\s*[{{\"](.*?)[}}\"]\s*,?\s*(?:\n|$)", body, re.S | re.I)
            return re.sub(r"\s+", " ", f.group(1)).strip() if f else None

        entries.append({
            "bibkey": m.group(2).strip(),
            "bibfile": os.path.basename(path),
            "title": field("title"),
            "doi": field("doi"),
            "eprint": field("eprint"),
            "year": field("year"),
        })
    return entries


def openalex_by_title(title, email):
    url = "https://api.openalex.org/autocomplete/works?q=" + urllib.parse.quote(title)
    req = urllib.request.Request(url, headers={"User-Agent": UA.format(email=email)})
    try:
        with urllib.request.urlopen(req, timeout=25) as r:
            d = json.loads(r.read().decode("utf-8", "replace"))
    except Exception:  # noqa: BLE001
        return None
    finally:
        time.sleep(0.2)
    for hit in d.get("results", [])[:3]:
        if similar(title, hit.get("display_name", "")) >= TITLE_MATCH:
            return {"openalex": hit.get("id"), "title": hit.get("display_name"),
                    "doi": (hit.get("external_id") or "").replace("https://doi.org/", "") or None}
    return None


# --------------------------------------------------------------------------- #
# build
# --------------------------------------------------------------------------- #

def build(email, resolve_online=True):
    cfg = cfgmod.load()

    bib = []
    for b in cfgmod.bib_files(cfg):
        bib += parse_bib(os.path.join(ROOT, b))

    records = {}

    for pdir in cfgmod.library_dirs(cfg):
        d = os.path.join(ROOT, pdir)
        if not os.path.isdir(d):
            continue
        for fn in sorted(os.listdir(d)):
            if not fn.endswith(".pdf"):
                continue
            stem = fn[:-4]
            if is_scaffold(stem):
                continue
            records.setdefault(stem, {"stem": stem})["pdf"] = rel(os.path.join(d, fn))
            records[stem]["collection"] = pdir

    ndir = cfgmod.notes_dir(cfg)
    if ndir and os.path.isdir(os.path.join(ROOT, ndir)):
        for fn in sorted(os.listdir(os.path.join(ROOT, ndir))):
            if fn.endswith(".md"):
                stem = fn[:-3]
                if is_scaffold(stem):
                    continue
                records.setdefault(stem, {"stem": stem})["note"] = rel(
                    os.path.join(ROOT, ndir, fn))

    sumdir = cfgmod.summaries_dir(cfg)
    if sumdir and os.path.isdir(os.path.join(ROOT, sumdir)):
        for fn in sorted(os.listdir(os.path.join(ROOT, sumdir))):
            if fn.endswith(".md"):
                stem = fn[:-3]
                if is_scaffold(stem):
                    continue
                records.setdefault(stem, {"stem": stem})["summary"] = rel(
                    os.path.join(ROOT, sumdir, fn))

    print(f"scanning {len(records)} stems", file=sys.stderr)

    for i, (stem, r) in enumerate(sorted(records.items()), 1):
        r.setdefault("doi", None)
        r.setdefault("arxiv", None)
        r.setdefault("title", None)
        r["id_source"] = None

        if r.get("note"):
            fm = read_frontmatter(os.path.join(ROOT, r["note"]))
            for k in ("status", "tier", "rel", "applicability", "priority", "read_date"):
                if fm.get(k):
                    r[k] = fm[k]
            if fm.get("arxiv"):
                r["arxiv"] = fm["arxiv"]
                r["id_source"] = "note-frontmatter"

        if r.get("summary"):
            r["title"] = r["title"] or summary_title(os.path.join(ROOT, r["summary"]))

        if not r["arxiv"] and not r["doi"] and r.get("pdf"):
            text = pdf_first_page(os.path.join(ROOT, r["pdf"]))
            if text:
                m = ARXIV_RE.search(text)
                if m:
                    r["arxiv"] = m.group(1)
                    r["id_source"] = "pdf-firstpage"
                else:
                    m = DOI_RE.search(text)
                    if m:
                        r["doi"] = m.group(1).rstrip(".")
                        r["id_source"] = "pdf-firstpage"
                if not r["title"]:
                    mt = text.split("<<META>>")[-1].strip()
                    if len(mt) > 12:
                        r["title"] = mt

        best, score = None, 0.0
        for e in bib:
            if not e["title"]:
                continue
            s = similar(r.get("title") or stem.replace("-", " "), e["title"])
            if s > score:
                best, score = e, s
        if best and score >= TITLE_MATCH:
            r["bibkey"] = best["bibkey"]
            r["bibfile"] = best["bibfile"]
            r["title"] = r["title"] or best["title"]
            if not r["arxiv"] and best["eprint"]:
                r["arxiv"] = best["eprint"]
                r["id_source"] = r["id_source"] or "bib"
            if not r["doi"] and best["doi"]:
                r["doi"] = best["doi"]
                r["id_source"] = r["id_source"] or "bib"

        if resolve_online and not r["arxiv"] and not r["doi"] and r.get("title"):
            hit = openalex_by_title(r["title"], email)
            if hit:
                r["openalex"] = hit["openalex"]
                r["doi"] = hit.get("doi")
                r["id_source"] = "openalex-title"

        if i % 20 == 0:
            print(f"  {i}/{len(records)}", file=sys.stderr)

    # Bibliography entries with no file on disk are still part of the corpus: they are
    # papers already decided on, usually awaiting download. Omitting them makes the
    # dedup check answer "not in corpus" for something already in the .bib, and an
    # ingest step would then append a second entry for the same paper.
    claimed = {(r.get("bibkey")) for r in records.values() if r.get("bibkey")}
    # Identifiers, not titles, decide identity. A file-backed record whose title was
    # too different from its bib entry never got a bibkey, and matching on bibkey
    # alone then re-added the same paper as a second "bib-only" record — the corpus
    # showed TD-Types-2024 and TDTypes2024 as two papers sharing arXiv 2408.09128.
    by_ident = {}
    for r in records.values():
        for key in (("ax", re.sub(r"v\d+$", "", (r.get("arxiv") or "").lower())),
                    ("doi", (r.get("doi") or "").lower())):
            if key[1]:
                by_ident[key] = r

    for e in bib:
        if e["bibkey"] in claimed or not e["title"]:
            continue
        owner = (by_ident.get(("ax", re.sub(r"v\d+$", "", (e["eprint"] or "").lower())))
                 or by_ident.get(("doi", (e["doi"] or "").lower())))
        if owner is not None:
            # Same paper, already on disk: attach the citation key rather than
            # creating a rival record that would double every search result.
            owner.setdefault("bibkey", e["bibkey"])
            owner.setdefault("bibfile", e["bibfile"])
            continue
        records[f"bib:{e['bibkey']}"] = {
            "stem": e["bibkey"],
            "title": e["title"],
            "doi": e["doi"],
            "arxiv": e["eprint"],
            "bibkey": e["bibkey"],
            "bibfile": e["bibfile"],
            "collection": "bib-only",
            "id_source": "bib",
        }

    # Carry forward anything --enrich fetched. build() recomputes identity from disk, but
    # topics/keywords/abstracts came from the network and are NOT recoverable from the
    # filesystem: without this, a rebuild silently discards them, and since ingest.py
    # rebuilds as its last step, one ingest would wipe enrichment for the whole corpus.
    ENRICHED = ("topics", "keywords", "abstract", "cited_by_count", "openalex")
    prior = {}
    try:
        with open(INDEX_PATH, encoding="utf-8") as f:
            for p in json.load(f)["papers"]:
                for key in (p.get("stem"),
                            ("ax:" + re.sub(r"v\d+$", "", p["arxiv"].lower())) if p.get("arxiv") else None,
                            ("doi:" + p["doi"].lower()) if p.get("doi") else None):
                    if key:
                        prior.setdefault(key, p)
    except (OSError, json.JSONDecodeError, KeyError):
        prior = {}

    carried = 0
    for r in records.values():
        old = (prior.get(r.get("stem"))
               or (prior.get("ax:" + re.sub(r"v\d+$", "", (r.get("arxiv") or "").lower()))
                   if r.get("arxiv") else None)
               or (prior.get("doi:" + (r.get("doi") or "").lower()) if r.get("doi") else None))
        if not old:
            continue
        hit = False
        for k in ENRICHED:
            if old.get(k) is not None and r.get(k) is None:
                r[k] = old[k]
                hit = True
        if hit:
            carried += 1

    idx = {"root": ROOT, "count": len(records),
           "papers": [records[k] for k in sorted(records)]}
    os.makedirs(os.path.dirname(INDEX_PATH), exist_ok=True)
    with open(INDEX_PATH, "w", encoding="utf-8") as f:
        json.dump(idx, f, indent=1, ensure_ascii=False)
    print(f"\nwrote {rel(INDEX_PATH)} ({len(records)} papers"
          f"{f'; kept enrichment on {carried}' if carried else ''})", file=sys.stderr)
    return idx


def load():
    try:
        with open(INDEX_PATH, encoding="utf-8") as f:
            return json.load(f)
    except OSError:
        sys.exit(f"no index at {rel(INDEX_PATH)} — run with --build first")


def save(idx):
    os.makedirs(os.path.dirname(INDEX_PATH), exist_ok=True)
    with open(INDEX_PATH, "w", encoding="utf-8") as f:
        json.dump(idx, f, indent=1, ensure_ascii=False)


def reconstruct_abstract(inv):
    """OpenAlex stores abstracts as {word: [positions]}. Order is exact; original
    punctuation spacing is not, so this is triage-grade text and must never be
    quoted verbatim in prose."""
    if not inv:
        return None
    pos = {}
    for word, places in inv.items():
        for p in places:
            pos[p] = word
    return " ".join(pos[k] for k in sorted(pos)) or None


def enrich(email, force=False):
    """Second pass: attach subject metadata so the index can answer what a paper is ABOUT.

    Identity alone cannot answer "which papers cover model-driven engineering". OpenAlex
    carries a curated topic hierarchy, scored keywords and an abstract on the same
    single-entity GET that costs $0 — so this is free, deterministic, and needs no model.
    """
    idx = load()
    todo = [p for p in idx["papers"]
            if (p.get("doi") or p.get("arxiv")) and (force or not p.get("topics"))]
    print(f"enriching {len(todo)} of {len(idx['papers'])} records", file=sys.stderr)

    done = 0
    for i, p in enumerate(todo, 1):
        ident = (f"doi:{p['doi']}" if p.get("doi")
                 else f"doi:10.48550/arXiv.{p['arxiv']}")
        url = f"https://api.openalex.org/works/{urllib.parse.quote(ident, safe=':')}"
        req = urllib.request.Request(url, headers={"User-Agent": UA.format(email=email)})
        try:
            with urllib.request.urlopen(req, timeout=25) as r:
                d = json.loads(r.read().decode("utf-8", "replace"))
        except Exception:  # noqa: BLE001 — absent record is normal, not fatal
            d = None
        finally:
            time.sleep(0.2)
        if d:
            p["topics"] = [t["display_name"] for t in (d.get("topics") or [])][:4]
            p["keywords"] = [k["display_name"] for k in (d.get("keywords") or [])][:8]
            p["abstract"] = reconstruct_abstract(d.get("abstract_inverted_index"))
            p["cited_by_count"] = d.get("cited_by_count")
            p["openalex"] = p.get("openalex") or d.get("id")
            if not p.get("title"):
                p["title"] = d.get("display_name")
            done += 1
        if i % 20 == 0:
            print(f"  {i}/{len(todo)}", file=sys.stderr)

    save(idx)
    withtop = sum(1 for p in idx["papers"] if p.get("topics"))
    withabs = sum(1 for p in idx["papers"] if p.get("abstract"))
    print(f"\nenriched {done}; now {withtop} with topics, {withabs} with abstracts",
          file=sys.stderr)
    return idx


def cmd_topics(idx, top=25):
    """What is this corpus actually about? A coverage map, not a search."""
    import collections
    tc, kc = collections.Counter(), collections.Counter()
    by_tier = collections.defaultdict(collections.Counter)
    for p in idx["papers"]:
        for t in p.get("topics") or []:
            tc[t] += 1
            if p.get("tier"):
                by_tier[p["tier"]][t] += 1
        for k in p.get("keywords") or []:
            kc[k] += 1
    if not tc:
        print("no topics stored — run --enrich first")
        return 1
    print(f"top topics across {sum(1 for p in idx['papers'] if p.get('topics'))} enriched papers\n")
    for t, n in tc.most_common(top):
        print(f"  {n:>3}  {t}")
    print("\ntop keywords\n")
    for k, n in kc.most_common(top):
        print(f"  {n:>3}  {k}")
    if by_tier:
        print("\nby tier — where the corpus is thin\n")
        for tier in sorted(by_tier):
            head = ", ".join(t for t, _ in by_tier[tier].most_common(3))
            print(f"  {tier:<10} {sum(by_tier[tier].values()):>4} topic-hits   {head}")
    return 0


# --------------------------------------------------------------------------- #
# queries
# --------------------------------------------------------------------------- #

def normalise_query(q):
    q = q.strip()
    q = re.sub(r"^https?://(dx\.)?doi\.org/", "", q, flags=re.I)
    q = re.sub(r"^https?://arxiv\.org/(abs|pdf)/", "", q, flags=re.I)
    q = re.sub(r"^arxiv:", "", q, flags=re.I)
    return q


def strip_version(axid):
    """Drop a trailing arXiv version suffix: 2511.22409v3 -> 2511.22409.

    Must be a regex, not str.rstrip: rstrip takes a CHARACTER SET, so
    "2511.22409".rstrip("v0123456789") returns "2511." and every 2511.* paper
    then compares equal.
    """
    return re.sub(r"v\d+$", "", (axid or "").strip().lower())


def title_equivalent(a, b):
    """Strict title comparison for the "do we have this?" question.

    Deliberately NOT `similar()`. That function treats containment as a perfect match so
    that a truncated index record ("Software documentation") still matches its full title
    — right for checking a DOI you already hold, catastrophic here: querying
    "Deep Learning for Symbolic Mathematics" matched a corpus entry titled "Deep Learning"
    and answered ALREADY HAVE for a paper that is not in the corpus. A false ALREADY HAVE
    blocks a legitimate download, which is the expensive direction to be wrong in.
    """
    na, nb = norm(a), norm(b)
    if not na or not nb:
        return False
    ta, tb = na.split(), nb.split()
    if min(len(ta), len(tb)) < 3:          # too short to identify anything
        return False
    if abs(len(na) - len(nb)) / max(len(na), len(nb)) > 0.30:
        return False                        # one is a prefix/fragment of the other
    return difflib.SequenceMatcher(None, na, nb).ratio() >= TITLE_MATCH


def have(idx, query):
    """Answer: is this paper already in the corpus? Returns [(record, how)]."""
    q = normalise_query(query)
    if not q.strip():
        return []
    qn = strip_version(q)
    hits = []
    for p in idx["papers"]:
        ax = strip_version(p.get("arxiv"))
        if ax and ax == qn:
            hits.append((p, "arxiv")); continue
        if p.get("doi") and p["doi"].lower() == q.lower():
            hits.append((p, "doi")); continue
        if p.get("title") and title_equivalent(q, p["title"]):
            hits.append((p, "title")); continue
        if title_equivalent(q, p["stem"].replace("-", " ")):
            hits.append((p, "stem"))
    return hits


def cmd_have(idx, query):
    hits = have(idx, query)
    if not hits:
        print(f"NOT IN CORPUS: {query}")
        return 1
    for p, how in hits:
        print(f"ALREADY HAVE (matched on {how}): {p['stem']}")
        print(f"  title   : {p.get('title')}")
        print(f"  ids     : arxiv={p.get('arxiv')} doi={p.get('doi')}")
        print(f"  files   : pdf={bool(p.get('pdf'))} note={bool(p.get('note'))} "
              f"summary={bool(p.get('summary'))}")
        print(f"  status  : {p.get('status')} tier={p.get('tier')} rel={p.get('rel')}")
    return 0


def cmd_gaps(idx):
    ps = idx["papers"]
    def show(label, rows):
        print(f"\n{label} ({len(rows)})")
        for p in rows[:40]:
            print(f"  {p['stem']}")
        if len(rows) > 40:
            print(f"  ... {len(rows)-40} more")

    # A collection marked expect_notes:false in config holds papers that deliberately
    # carry no read-note (theory anchors, reference material). Listing those as gaps
    # is noise that trains the reader to skim the report.
    cfg = cfgmod.load()
    missing_note = [p for p in ps if p.get("pdf") and not p.get("note")]
    show("PDF but no note — invisible to the dashboard",
         [p for p in missing_note if cfgmod.expects_notes(p.get("collection"), cfg)])
    show("PDF but no note, in a no-notes collection — expected",
         [p for p in missing_note if not cfgmod.expects_notes(p.get("collection"), cfg)])
    show("note but no PDF — nothing to read",
         [p for p in ps if p.get("note") and not p.get("pdf")])
    show("no identifier — cannot dedup or follow citations",
         [p for p in ps if not p.get("arxiv") and not p.get("doi")])
    show("not in any .bib — cannot be cited",
         [p for p in ps if not p.get("bibkey")])

    # Duplicate detection. Identical identifiers are collapsed at build time, but a
    # bib entry whose title differs enough from the file on disk (0.767 measured on a
    # clean 3-paper project) stays a separate "bib-only" record. Silent duplication is
    # worse than a noisy report: --have then answers with the twin that has no PDF, and
    # an ingest driven by that answer re-downloads a paper already on disk.
    dupes, seen = [], set()
    for i, a in enumerate(ps):
        for b in ps[i + 1:]:
            if (a["stem"], b["stem"]) in seen or not (a.get("title") and b.get("title")):
                continue
            same_id = ((a.get("doi") and a["doi"].lower() == (b.get("doi") or "").lower())
                       or (a.get("arxiv") and strip_version(a["arxiv"]) == strip_version(b.get("arxiv"))))
            # Strip the generated "Paper Summary:" / "Paper Analysis:" prefix first.
            # Left in, it is shared by every summary in the corpus and inflates every
            # pairwise ratio — it reported Aghajani 2019 and Aghajani 2020, two
            # genuinely different papers, as the same one.
            ta, tb = (re.sub(r"^paper (summary|analysis)\s*", "", norm(x["title"]))
                      for x in (a, b))
            if same_id or difflib.SequenceMatcher(None, ta, tb).ratio() >= 0.85:
                seen.add((a["stem"], b["stem"]))
                dupes.append((a, b, "identifier" if same_id else "title"))
    print(f"\npossible duplicates — same paper under two records ({len(dupes)})")
    for a, b, how in dupes[:20]:
        print(f"  [{how}] {a['stem']} ({a.get('collection')})"
              f"  <->  {b['stem']} ({b.get('collection')})")
        print(f"          {(a.get('title') or '')[:74]}")
    if not dupes:
        print("  none")
    return 0


def cmd_stats(idx):
    ps = idx["papers"]
    print(f"papers indexed      : {len(ps)}")
    print(f"  with PDF          : {sum(1 for p in ps if p.get('pdf'))}")
    print(f"  with note         : {sum(1 for p in ps if p.get('note'))}")
    print(f"  with summary      : {sum(1 for p in ps if p.get('summary'))}")
    print(f"  with identifier   : {sum(1 for p in ps if p.get('arxiv') or p.get('doi'))}")
    print(f"  with bibkey       : {sum(1 for p in ps if p.get('bibkey'))}")
    by = {}
    for p in ps:
        by[p.get("id_source") or "none"] = by.get(p.get("id_source") or "none", 0) + 1
    print("\nidentifier came from:")
    for k, v in sorted(by.items(), key=lambda x: -x[1]):
        print(f"  {k:<20} {v}")
    st = {}
    for p in ps:
        st[p.get("status") or "-"] = st.get(p.get("status") or "-", 0) + 1
    print("\nreading status:")
    for k, v in sorted(st.items(), key=lambda x: -x[1]):
        print(f"  {k:<20} {v}")
    return 0


def main():
    p = argparse.ArgumentParser(description=__doc__,
                                formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--build", action="store_true")
    p.add_argument("--offline", action="store_true",
                   help="with --build: skip the OpenAlex title fallback")
    p.add_argument("--have", metavar="DOI|ARXIV|TITLE")
    p.add_argument("--enrich", action="store_true",
                   help="attach OpenAlex topics/keywords/abstract to each record")
    p.add_argument("--force", action="store_true", help="with --enrich: redo all")
    p.add_argument("--topics", action="store_true", help="corpus coverage map")
    p.add_argument("--gaps", action="store_true")
    p.add_argument("--stats", action="store_true")
    p.add_argument("--email", default="paper-hunt@example.org")
    args = p.parse_args()

    if args.build:
        idx = build(args.email, resolve_online=not args.offline)
        return cmd_stats(idx)
    if args.enrich:
        enrich(args.email, force=args.force)
        return cmd_topics(load())
    if args.topics:
        return cmd_topics(load())
    if args.have is not None:
        if not args.have.strip():
            print("--have needs a DOI, arXiv id or title", file=sys.stderr)
            return 2
        return cmd_have(load(), args.have)
    if args.gaps:
        return cmd_gaps(load())
    if args.stats:
        return cmd_stats(load())
    p.print_help()
    return 0


if __name__ == "__main__":
    sys.exit(main())
