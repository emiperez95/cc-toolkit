#!/usr/bin/env python3
"""
Take a verified paper all the way into the corpus: download, name, register, scaffold.

Closes the gap between "this paper exists and here is its PDF URL" and "it is on disk,
in the bibliography, and visible to the dashboard". That handoff was manual, and the
evidence it leaks is `index_corpus.py --gaps`: PDFs sitting on disk that no note knows
about.

Every step is idempotent and refuses to clobber. Re-running is a no-op.

    1. dedup      is it already in the corpus index? -> stop
    2. verify     three-oracle existence check; metadata comes from the API, never
                  from the caller
    3. name       Author + Year + Topic, derived from the verified record
    4. download   access ladder; asserts %PDF- magic and that page 1 mentions the title
    5. register   append BibTeX, add a row to any configured tracker
    6. scaffold   notes/{stem}.md from the template, frontmatter pre-filled
    7. reindex    rebuild the corpus index so the next dedup sees it

Usage
-----
    python3 ingest.py --arxiv 2604.08293 --tier core --email you@x.tld
    python3 ingest.py --doi 10.5220/0013286800003928 --tier core --email you@x.tld
    python3 ingest.py --arxiv 2604.08293 --tier background --email you@x.tld --dry-run

`--tier` is a free-form label written straight into the note frontmatter; the vocabulary
is your project's, not this tool's.

Naming: NEW papers get Author+Year+Topic (DeLuca2026-CIAO). Existing papers are never
renamed -- a library that grew over time usually holds several stem conventions and the
index keys on identifiers, so a migration is unnecessary. Override any time with --stem.
"""

import argparse
import json
import os
import re
import sys
import urllib.parse
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import config as cfgmod            # noqa: E402
import index_corpus as ic          # noqa: E402
import verify_citations as vc      # noqa: E402

ROOT = ic.ROOT
PARTICLES = {"de", "del", "della", "di", "da", "van", "von", "der", "den", "ter",
             "la", "le", "los", "las", "bin", "al", "st", "mc", "mac", "o"}
STOPWORDS = {
    "a", "an", "the", "of", "for", "and", "or", "in", "on", "to", "with", "from",
    "using", "via", "towards", "toward", "into", "by", "at", "as", "is", "are",
    "how", "what", "why", "can", "do", "does", "we", "our", "study", "approach",
    "based", "case", "new", "novel",
}


def slug_words(text, n=3):
    words = re.findall(r"[A-Za-z][A-Za-z0-9\-]+", text or "")
    keep = [w for w in words if w.lower() not in STOPWORDS]
    return keep[:n] or words[:n]


def make_stem(title, authors, year):
    """Author + Year + Topic, e.g. DeLuca2026-CIAO.

    Derived entirely from the verified record, so no human has to invent a slug --
    which is what makes an automated ingest possible at all.
    """
    surname = "Unknown"
    if authors:
        parts = [p for p in re.split(r"[\s,]+", authors[0].strip()) if p]
        if parts:
            # Keep nobiliary particles attached: "Marco De Luca" -> DeLuca, not Luca.
            i = len(parts) - 1
            while i > 0 and parts[i - 1].lower() in PARTICLES:
                i -= 1
            surname = re.sub(r"[^A-Za-z]", "", "".join(parts[i:])) or "Unknown"

    topic = ""
    # A leading acronym is the paper's real short name: "CIAO - Code In
    # Architecture Out - ..." should be CIAO, not CIAOCodeArchitecture.
    m = re.match(r"\s*([A-Z][A-Za-z0-9]*[A-Z0-9][A-Za-z0-9]*)\s*[-—:]", title or "")
    if m and 2 <= len(m.group(1)) <= 12:
        topic = m.group(1)
    if not topic and title and ":" in title:
        head = title.split(":", 1)[0].strip()
        if 0 < len(head.split()) <= 4:
            topic = "".join(w if w.isupper() else w.capitalize()
                            for w in slug_words(head, 4))
    if not topic:
        topic = "".join(w if w.isupper() else w.capitalize()
                        for w in slug_words(title, 3))
    return f"{surname}{year or ''}-{topic}" if topic else f"{surname}{year or ''}"


def unique_stem(stem):
    """First stem not already taken by a PDF, note or summary anywhere in the layout."""
    cfg = cfgmod.load()
    slots = [(d, ".pdf") for d in cfgmod.library_dirs(cfg)]
    if cfgmod.notes_dir(cfg):
        slots.append((cfgmod.notes_dir(cfg), ".md"))
    if cfgmod.summaries_dir(cfg):
        slots.append((cfgmod.summaries_dir(cfg), ".md"))
    n, cand = 2, stem
    while any(os.path.exists(os.path.join(ROOT, d, cand + ext)) for d, ext in slots):
        cand = f"{stem}-{n}"
        n += 1
    return cand


# --------------------------------------------------------------------------- #

def fetch_metadata(doi, arxiv, email):
    """Canonical record from the API. Never trust caller-supplied titles."""
    meta = {"doi": doi, "arxiv": arxiv, "title": None, "authors": [], "year": None,
            "venue": None, "abstract": None, "pdf_url": None, "oa_status": None}

    if arxiv:
        url = f"https://export.arxiv.org/api/query?id_list={urllib.parse.quote(arxiv)}"
        status, body = vc.get(url, email, accept="application/atom+xml")
        if status == 200 and "<entry>" in body:
            t = re.search(r"<entry>.*?<title>(.*?)</title>", body, re.S)
            meta["title"] = re.sub(r"\s+", " ", t.group(1)).strip() if t else None
            meta["authors"] = re.findall(r"<name>(.*?)</name>", body)
            p = re.search(r"<published>(\d{4})", body)
            meta["year"] = p.group(1) if p else None
            s = re.search(r"<summary>(.*?)</summary>", body, re.S)
            meta["abstract"] = re.sub(r"\s+", " ", s.group(1)).strip() if s else None
            meta["pdf_url"] = f"https://arxiv.org/pdf/{arxiv}"
            meta["doi"] = meta["doi"] or f"10.48550/arXiv.{arxiv}"
            meta["venue"] = "arXiv preprint"
            return meta

    if doi:
        url = f"https://api.openalex.org/works/doi:{urllib.parse.quote(doi)}"
        status, body = vc.get(url, email)
        if status == 200:
            try:
                d = json.loads(body)
            except json.JSONDecodeError:
                d = {}
            meta["title"] = d.get("display_name")
            meta["authors"] = [a["author"]["display_name"]
                               for a in (d.get("authorships") or [])
                               if a.get("author", {}).get("display_name")]
            meta["year"] = str(d.get("publication_year") or "") or None
            loc = d.get("primary_location") or {}
            meta["venue"] = (loc.get("source") or {}).get("display_name")
            meta["oa_status"] = (d.get("open_access") or {}).get("oa_status")
            best = d.get("best_oa_location") or {}
            meta["pdf_url"] = best.get("pdf_url")
            ids = json.dumps(d.get("ids") or {})
            m = re.search(r"arxiv\.org/abs/([\w.\-/]+)", ids, re.I)
            if m:
                meta["arxiv"] = meta["arxiv"] or m.group(1)
    return meta


def download_pdf(url, dest, title, email):
    """Fetch and prove it is the right paper, not a paywall page."""
    req = urllib.request.Request(url, headers={
        "User-Agent": vc.UA.format(email=email), "Accept": "application/pdf"})
    try:
        with urllib.request.urlopen(req, timeout=90) as r:
            ctype = r.headers.get("Content-Type", "")
            data = r.read()
    except Exception as e:  # noqa: BLE001
        return False, f"fetch failed: {e}"

    if data[:5] != b"%PDF-":
        return False, f"not a PDF (magic={data[:5]!r}, content-type={ctype})"

    tmp = dest + ".part"
    with open(tmp, "wb") as f:
        f.write(data)

    ok, why = True, f"{len(data)} bytes"
    try:
        import fitz
        doc = fitz.open(tmp)
        page1 = doc[0].get_text()
        if title and ic.similar(title[:60], page1[:600]) < 0.15 \
                and not any(w.lower() in page1.lower()
                            for w in slug_words(title, 3)):
            ok, why = False, "page 1 does not mention the title — wrong paper?"
        else:
            why = f"{len(data)} bytes, {doc.page_count} pages"
    except ImportError:
        why += " (PyMuPDF absent — content not verified)"

    if ok:
        os.replace(tmp, dest)
    else:
        os.remove(tmp)
    return ok, why


def bibtex_entry(stem, meta, tier):
    kind = "article" if meta.get("arxiv") else "inproceedings"
    lines = [f"@{kind}{{{stem.replace('-', '')},"]
    if meta["authors"]:
        lines.append(f"  author       = {{{' and '.join(meta['authors'])}}},")
    lines.append(f"  title        = {{{meta['title']}}},")
    if meta.get("year"):
        lines.append(f"  year         = {{{meta['year']}}},")
    if meta.get("venue"):
        lines.append(f"  journal      = {{{meta['venue']}}},")
    if meta.get("arxiv"):
        lines.append(f"  eprint       = {{{meta['arxiv']}}},")
        lines.append("  eprinttype   = {arxiv},")
        lines.append(f"  url          = {{https://arxiv.org/abs/{meta['arxiv']}}},")
    if meta.get("doi") and not meta["doi"].startswith("10.48550"):
        lines.append(f"  doi          = {{{meta['doi']}}},")
    lines.append("  note         = {Added via paper-hunt ingest; existence verified.},")
    lines.append(f"  keywords     = {{tier:{tier}, status:P0-pending}}")
    lines.append("}")
    return "\n".join(lines)


def scaffold_note(stem, meta, tier):
    tpl_path = cfgmod.notes_template()
    link = (f"https://arxiv.org/abs/{meta['arxiv']}" if meta.get("arxiv")
            else f"https://doi.org/{meta['doi']}" if meta.get("doi") else "")
    try:
        tpl = open(tpl_path, encoding="utf-8").read()
    except (OSError, TypeError):
        tpl = ("---\nstatus: pending\ntier: \"\"\nrel:\napplicability:\n"
               "paper_stem: \"\"\narxiv: \"\"\n---\n\n# {{stem}} — notes\n")
    out = (tpl.replace("{{stem}}", stem)
              .replace("{{arxiv_or_doi_url}}", link))
    out = re.sub(r'^paper_stem: ""', f'paper_stem: "{stem}"', out, flags=re.M)
    out = re.sub(r'^arxiv: ""', f'arxiv: "{meta.get("arxiv") or ""}"', out, flags=re.M)
    out = re.sub(r'^tier: ""', f'tier: "{tier}"', out, flags=re.M)
    return out


def main():
    p = argparse.ArgumentParser(description=__doc__,
                                formatter_class=argparse.RawDescriptionHelpFormatter)
    src = p.add_mutually_exclusive_group(required=True)
    src.add_argument("--arxiv")
    src.add_argument("--doi")
    p.add_argument("--tier", default="",
                   help="free-form tier label from your own vocabulary, e.g. core")
    p.add_argument("--stem", help="override the derived stem")
    p.add_argument("--collection", default=None,
                   help="library dir to store the PDF in; defaults to the first configured")
    p.add_argument("--email", required=True)
    p.add_argument("--dry-run", action="store_true")
    p.add_argument("--bib", default=None,
                   help="target .bib; defaults to bibliography.default from config")
    args = p.parse_args()

    cfg = cfgmod.load()
    if not args.bib:
        args.bib = cfgmod.default_bib(cfg)
    if not args.collection:
        libs = cfgmod.library_dirs(cfg)
        args.collection = libs[0] if libs else "papers"
    query = args.arxiv or args.doi

    # 1 — dedup
    try:
        idx = ic.load()
        hits = ic.have(idx, query)
        if hits:
            print(f"ALREADY IN CORPUS as '{hits[0][0]['stem']}' "
                  f"(matched on {hits[0][1]}). Nothing to do.")
            return 0
    except SystemExit:
        print("note: no corpus index yet — skipping dedup", file=sys.stderr)

    # 2 — verify + canonical metadata
    meta = fetch_metadata(args.doi, args.arxiv, args.email)
    if not meta["title"]:
        return print(f"could not resolve metadata for {query} — refusing to ingest") or 1
    print(f"resolved : {meta['title'][:78]}")
    print(f"authors  : {', '.join(meta['authors'][:4]) or '(none)'}")
    print(f"year     : {meta['year']}   oa: {meta.get('oa_status')}")

    # 3 — name
    stem = args.stem or unique_stem(make_stem(meta["title"], meta["authors"], meta["year"]))
    print(f"stem     : {stem}")

    pdf_path = os.path.join(ROOT, args.collection, stem + ".pdf")
    note_path = os.path.join(ROOT, "notes", stem + ".md")
    bib_path = os.path.join(ROOT, args.bib)

    if args.dry_run:
        print("\n--- dry run, nothing written ---")
        print(f"pdf   -> {ic.rel(pdf_path)}  (from {meta.get('pdf_url')})")
        print(f"note  -> {ic.rel(note_path)}")
        print(f"bib   -> {args.bib}\n")
        print(bibtex_entry(stem, meta, args.tier or "TBD"))
        return 0

    # 4 — download
    if os.path.exists(pdf_path):
        print(f"pdf      : exists, keeping {ic.rel(pdf_path)}")
    elif meta.get("pdf_url"):
        ok, why = download_pdf(meta["pdf_url"], pdf_path, meta["title"], args.email)
        print(f"pdf      : {'OK' if ok else 'FAILED'} — {why}")
        if not ok:
            print("           registering metadata anyway; fetch the PDF by hand")
    else:
        print(f"pdf      : no OA url (oa_status={meta.get('oa_status')}) — "
              f"see references/access.md")

    # 5 — register
    entry = bibtex_entry(stem, meta, args.tier or "TBD")
    bib_text = open(bib_path, encoding="utf-8").read() if os.path.exists(bib_path) else ""
    if meta.get("arxiv") and meta["arxiv"] in bib_text:
        print("bib      : identifier already present, not appending")
    else:
        with open(bib_path, "a", encoding="utf-8") as f:
            f.write("\n" + entry + "\n")
        print(f"bib      : appended to {args.bib}")

    # Trackers are project-specific and declared in .paper-hunt/config.json. With
    # none configured this step is simply skipped, which is what should happen in a
    # repo that has no such file.
    # {link} is a bare URL so the row template owns its own markdown. Handing over a
    # pre-formatted [arxiv](url) makes a template like "[link]({link})" produce
    # "[link]([arxiv](url))".
    link = (f"https://arxiv.org/abs/{meta['arxiv']}" if meta.get("arxiv")
            else f"https://doi.org/{meta['doi']}")
    for tr in cfgmod.trackers():
        tpath = os.path.join(ROOT, tr.get("file", ""))
        if not os.path.exists(tpath):
            continue
        row = tr.get("row", "| P0 | — | {title} ({year}) | {link} |").format(
            title=meta["title"], year=meta.get("year") or "", link=link, url=link,
            doi=meta.get("doi") or "", arxiv=meta.get("arxiv") or "")
        text = open(tpath, encoding="utf-8").read()
        if meta["title"][:40] in text:
            print(f"tracker  : already listed in {tr['file']}")
        else:
            with open(tpath, "a", encoding="utf-8") as f:
                f.write(row.rstrip("\n") + "\n")
            print(f"tracker  : row appended to {tr['file']}")

    # 6 — scaffold
    if os.path.exists(note_path):
        print(f"note     : exists, left alone")
    else:
        with open(note_path, "w", encoding="utf-8") as f:
            f.write(scaffold_note(stem, meta, args.tier))
        print(f"note     : scaffolded {ic.rel(note_path)}")

    # 7 — reindex
    ic.build(args.email, resolve_online=False)
    print(f"\ningested as {stem}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
