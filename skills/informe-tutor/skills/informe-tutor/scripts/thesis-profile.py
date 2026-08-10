#!/usr/bin/env python3
"""Structural profiler for thesis PDFs.

Emits deterministic, countable facts about a thesis so that style/structure
patterns can be compared across a corpus of reference theses.

Usage:
    python3 bin/thesis-profile.py <file.pdf> [--json] [--text-out DIR]

Output (JSON with --json, human-readable otherwise):
    page_count            total pages
    outline               PDF bookmark tree (level, title, start_page)
    chapters              top-level outline entries with derived page spans
    resumen_words         word count of the Resumen section (heuristic)
    abstract_words        word count of the Abstract section (heuristic)
    figures / tables      caption counts (Figura/Fig./Tabla/Cuadro N)
    numeric_citations     total [n] markers + distinct
    author_year_citations total (Autor, 1234) markers
    bib_entries           heuristic count of bibliography entries
    body_pages            pages between first numbered chapter and bibliography
    front_matter_pages    pages before the first numbered chapter
    annex_pages           pages after the bibliography starts

Heuristics are Spanish-first (InCo theses) with English fallbacks. Every
derived field is best-effort; `warnings` lists what could not be determined.
"""

import argparse
import json
import os
import re
import sys

try:
    import fitz  # PyMuPDF
except ImportError:
    sys.exit("PyMuPDF not installed: pip install pymupdf")


CHAPTER_WORD = r"(?:cap[íi]tulo|chapter)"
# Headings that mark the start of a bibliography section.
BIB_HEADINGS = r"(?:referencias(?:\s+bibliogr[áa]ficas)?|bibliograf[íi]a|references|bibliography)"
ANNEX_HEADINGS = r"(?:anexos?|ap[ée]ndices?|appendix|appendices)"


def _norm(s):
    return re.sub(r"\s+", " ", (s or "")).strip()


def extract_pages(doc):
    """Return list of per-page plain text."""
    return [doc[i].get_text("text") for i in range(doc.page_count)]


def build_outline(doc):
    """PDF bookmarks -> [{level, title, start_page(1-indexed)}]."""
    out = []
    for entry in doc.get_toc(simple=True) or []:
        level, title, page = entry[0], _norm(entry[1]), entry[2]
        if page and page > 0:
            out.append({"level": level, "title": title, "start_page": page})
    return out


def derive_chapters(outline, page_count):
    """Top-level outline entries with page spans."""
    tops = [e for e in outline if e["level"] == 1]
    chapters = []
    for i, e in enumerate(tops):
        end = tops[i + 1]["start_page"] - 1 if i + 1 < len(tops) else page_count
        chapters.append(
            {
                "title": e["title"],
                "start_page": e["start_page"],
                "end_page": max(end, e["start_page"]),
                "pages": max(end - e["start_page"] + 1, 1),
                "subsections": sum(
                    1
                    for s in outline
                    if s["level"] == 2
                    and e["start_page"] <= s["start_page"] <= max(end, e["start_page"])
                ),
            }
        )
    return chapters


def find_heading_page(pages, pattern, skip_toc_until=0):
    """First page whose text has `pattern` as a standalone-ish heading line."""
    rx = re.compile(r"^\s*(?:\d+\.?\s*)?" + pattern + r"\s*$", re.IGNORECASE | re.MULTILINE)
    for i in range(skip_toc_until, len(pages)):
        if rx.search(pages[i]):
            return i + 1
    return None


def section_word_count(pages, start_pat, stop_pats, max_pages=2, plausible_max=900):
    """Words between a start heading and the first following stop heading.

    `plausible_max` guards against a missing stop heading swallowing the rest
    of the document: an abstract of 1400 words is a parse failure, not a fact.
    """
    start_rx = re.compile(r"^\s*" + start_pat + r"\s*$", re.IGNORECASE | re.MULTILINE)
    stop_rx = re.compile(r"^\s*(?:" + "|".join(stop_pats) + r")\s*$", re.IGNORECASE | re.MULTILINE)
    for i, text in enumerate(pages):
        m = start_rx.search(text)
        if not m:
            continue
        chunk = text[m.end():]
        for j in range(1, max_pages):
            if i + j >= len(pages):
                break
            if stop_rx.search(chunk):
                break
            chunk += "\n" + pages[i + j]
        stop = stop_rx.search(chunk)
        if stop:
            chunk = chunk[: stop.start()]
        words = len(re.findall(r"\b[\wáéíóúñüÁÉÍÓÚÑÜ]+\b", chunk))
        if words < 40:
            continue  # a TOC line that merely lists "Resumen"
        if words > plausible_max:
            return None, i + 1  # parse failure, not a real count
        return words, i + 1
    return None, None


# A table-of-contents / list-of-figures line: "Figura 3.1 Something ..... 42"
TOC_LINE = re.compile(r"(?:\.\s?){4,}\s*\d+\s*$|\s{3,}\d+\s*$")


def count_captions(pages, first_body_page):
    """Count real captions, skipping front matter and list-of-figures entries.

    The `Indice de figuras` / `Indice de tablas` front matter repeats every
    caption, which silently doubled these counts before.
    """
    start = (first_body_page - 1) if first_body_page else 0
    body = "\n".join(pages[start:])
    fig, tab = 0, 0
    fig_rx = re.compile(r"^\s*(?:Figura|Figure|Fig\.)\s*\d+", re.IGNORECASE)
    tab_rx = re.compile(r"^\s*(?:Tabla|Table|Cuadro)\s*\d+", re.IGNORECASE)
    for line in body.splitlines():
        if TOC_LINE.search(line):
            continue  # a list-of-figures/tables entry, not a caption
        if fig_rx.match(line):
            fig += 1
        elif tab_rx.match(line):
            tab += 1
    return fig, tab


def count_citations(full_text):
    numeric = re.findall(r"\[(\d{1,3}(?:\s*,\s*\d{1,3})*)\]", full_text)
    distinct = set()
    for grp in numeric:
        for n in re.split(r"\s*,\s*", grp):
            distinct.add(n)
    author_year = re.findall(
        r"\([A-ZÁÉÍÓÚÑ][\wáéíóúñü'’\-]+(?:\s+(?:et\s+al\.?|y|and|&)\s+[\wáéíóúñü'’\-]+)?,\s*\d{4}[a-z]?\)",
        full_text,
    )
    return len(numeric), len(distinct), len(author_year)


def _bib_page_range(pages, bib_start_page, chapters):
    """(start_idx, end_idx) of the bibliography.

    Prefers the PDF outline, which gives exact bounds: the bibliography's own
    top-level entry runs until the next one. Falls back to scanning for an
    annex heading only when the outline has no bibliography entry — regex
    scanning tends to run past the end and inflate the count.
    """
    for ch in chapters:
        if re.search(BIB_HEADINGS, ch["title"], re.IGNORECASE):
            return ch["start_page"] - 1, ch["end_page"]

    start = bib_start_page - 1
    end = len(pages)
    annex_rx = re.compile(r"^\s*(?:\d+\.?\s*)?" + ANNEX_HEADINGS + r"\s*$", re.IGNORECASE | re.MULTILINE)
    for i in range(start + 1, len(pages)):
        if annex_rx.search(pages[i]):
            end = i
            break
    # An unbounded tail is almost always a detection failure.
    if end - start > 25:
        end = min(len(pages), start + 25)
    return start, end


def count_bib_entries(doc, pages, bib_start_page, chapters):
    """Count bibliography entries, preferring layout over regex.

    Numeric styles are counted from their `[n]` labels. Author-year styles are
    counted from the HANGING INDENT: an entry's first line sits at the left
    margin while its continuation lines are indented. A pure regex on
    "Apellido, N." badly undercounts these, because PDF line breaks fall
    mid-name and many entries start with an institution or an editor list.
    """
    if not bib_start_page:
        return None, None
    start, end = _bib_page_range(pages, bib_start_page, chapters)
    tail = "\n".join(pages[start:end])

    numbered = re.findall(r"^\s*\[\d{1,3}\]", tail, re.MULTILINE)
    if len(numbered) >= 5:
        return len(numbered), "numeric-labels"

    # Layout pass: collect left edges of every text line in the bib pages.
    xs = []
    for i in range(start, min(end, doc.page_count)):
        page = doc[i]
        height = page.rect.height
        for block in page.get_text("dict").get("blocks", []):
            for line in block.get("lines", []):
                text = "".join(s.get("text", "") for s in line.get("spans", []))
                if len(text.strip()) < 4:
                    continue
                y0 = line["bbox"][1]
                # Drop running headers/footers.
                if y0 < height * 0.07 or y0 > height * 0.93:
                    continue
                xs.append((round(line["bbox"][0], 1), text.strip()))

    if len(xs) >= 10:
        min_x = min(x for x, _ in xs)
        starts = [t for x, t in xs if x <= min_x + 2.0]
        ratio = len(starts) / float(len(xs))
        # Hanging indent present => only a minority of lines sit at the margin.
        if ratio < 0.75:
            return len(starts), "hanging-indent"

    # Last resort: one year per entry.
    years = re.findall(r"\((?:19|20)\d{2}[a-z]?\)|\b(?:19|20)\d{2}[a-z]?\.", tail)
    return (len(years), "year-proxy") if years else (None, None)


def profile(path):
    doc = fitz.open(path)
    pages = extract_pages(doc)
    full_text = "\n".join(pages)
    warnings = []

    total_chars = sum(len(p) for p in pages)
    if total_chars < 200 * doc.page_count / 10:
        warnings.append(
            "NO TEXT LAYER (%d chars over %d pages) — this is a scanned image PDF. "
            "Every field below is a false zero. OCR it before using any number."
            % (total_chars, doc.page_count)
        )

    outline = build_outline(doc)
    chapters = derive_chapters(outline, doc.page_count)
    if not outline:
        warnings.append("no PDF bookmarks; chapter spans unavailable")

    resumen_words, resumen_page = section_word_count(
        pages,
        r"Resumen(?:\s+del\s+trabajo)?",
        [r"Palabras\s+clave.*", r"Abstract", r"Keywords.*", r"Índice.*", r"Indice.*",
         r"Tabla\s+de\s+contenido.*", r"Contenido", r"Agradecimientos", r"Lista\s+de\s+.*"],
    )
    abstract_words, _ = section_word_count(
        pages, r"Abstract", [r"Keywords.*", r"Palabras\s+clave.*", r"Índice.*", r"Resumen"]
    )
    if resumen_words is None:
        warnings.append("Resumen not located or parse implausible — verify by hand")

    n_cit, n_cit_distinct, ay_cit = count_citations(full_text)

    # Bibliography start: search the back half so the TOC entry does not win.
    bib_page = find_heading_page(pages, BIB_HEADINGS, skip_toc_until=max(0, doc.page_count // 3))
    if not bib_page and chapters:
        for ch in chapters:
            if re.search(BIB_HEADINGS, ch["title"], re.IGNORECASE):
                bib_page = ch["start_page"]
                break
    if not bib_page:
        warnings.append("bibliography start not located")

    # First numbered chapter = end of front matter.
    first_body = None
    for ch in chapters:
        if re.match(r"^\s*(?:\d+\.?\s+|" + CHAPTER_WORD + r")", ch["title"], re.IGNORECASE) or re.search(
            r"introducci[óo]n|introduction", ch["title"], re.IGNORECASE
        ):
            first_body = ch["start_page"]
            break
    if first_body is None:
        first_body = find_heading_page(pages, r"(?:1\.?\s*)?Introducci[óo]n", skip_toc_until=0)
    if first_body is None:
        warnings.append("first body chapter not located")

    figures, tables = count_captions(pages, first_body)
    bib_estimate, bib_method = count_bib_entries(doc, pages, bib_page, chapters)
    # Only `[n]`-labelled bibliographies can be counted reliably. Hanging-indent
    # and year-proxy counts were validated against hand counts and were wrong by
    # up to 2x in both directions, so they are reported as estimates only and
    # never as `bib_entries`. A number nobody can trust is worse than no number.
    if bib_method == "numeric-labels":
        bib_entries = bib_estimate
    else:
        bib_entries = None
        if bib_estimate is not None:
            warnings.append(
                "author-year bibliography — automatic entry count is unreliable "
                "(layout estimate %d); count by hand before citing this figure" % bib_estimate
            )

    annex_page = find_heading_page(pages, ANNEX_HEADINGS, skip_toc_until=max(0, doc.page_count // 2))

    result = {
        "file": os.path.basename(path),
        "page_count": doc.page_count,
        "outline_entries": len(outline),
        "chapters": chapters,
        "outline": outline,
        "resumen_words": resumen_words,
        "resumen_page": resumen_page,
        "abstract_words": abstract_words,
        "figures": figures,
        "tables": tables,
        "numeric_citation_markers": n_cit,
        "numeric_citations_distinct": n_cit_distinct,
        "author_year_citation_markers": ay_cit,
        "citation_style": "numeric" if n_cit_distinct >= 10 and n_cit >= ay_cit else ("author-year" if ay_cit >= 10 else "unknown"),
        "bib_entries": bib_entries,
        "bib_entries_estimate": bib_estimate,
        "bib_count_method": bib_method,
        "text_chars": total_chars,
        "bib_start_page": bib_page,
        "first_body_page": first_body,
        "annex_start_page": annex_page,
        "front_matter_pages": (first_body - 1) if first_body else None,
        "body_pages": (bib_page - first_body) if (bib_page and first_body) else None,
        "back_matter_pages": (doc.page_count - bib_page + 1) if bib_page else None,
        "warnings": warnings,
    }
    doc.close()
    return result


def dump_text(path, out_dir):
    os.makedirs(out_dir, exist_ok=True)
    doc = fitz.open(path)
    stem = os.path.splitext(os.path.basename(path))[0]
    dest = os.path.join(out_dir, stem + ".txt")
    with open(dest, "w", encoding="utf-8") as fh:
        for i in range(doc.page_count):
            fh.write("\n\n===== PAGE %d =====\n" % (i + 1))
            fh.write(doc[i].get_text("text"))
    doc.close()
    return dest


def human(r):
    lines = [
        "%s — %d pages" % (r["file"], r["page_count"]),
        "  front matter: %s | body: %s | back matter: %s"
        % (r["front_matter_pages"], r["body_pages"], r["back_matter_pages"]),
        "  resumen: %s words | abstract: %s words" % (r["resumen_words"], r["abstract_words"]),
        "  figures: %d | tables: %d" % (r["figures"], r["tables"]),
        "  citations: %s style, %s distinct refs, %s bib entries"
        % (r["citation_style"], r["numeric_citations_distinct"], r["bib_entries"]),
        "  chapters (%d):" % len(r["chapters"]),
    ]
    for ch in r["chapters"]:
        lines.append(
            "    p%-4d %-58s %3d pp  (%d subsec)"
            % (ch["start_page"], ch["title"][:58], ch["pages"], ch["subsections"])
        )
    if r["warnings"]:
        lines.append("  warnings: " + "; ".join(r["warnings"]))
    return "\n".join(lines)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("pdf", nargs="+")
    ap.add_argument("--json", action="store_true", help="emit JSON")
    ap.add_argument("--text-out", metavar="DIR", help="also dump per-page plain text here")
    args = ap.parse_args()

    results = []
    for path in args.pdf:
        try:
            r = profile(path)
        except Exception as exc:  # noqa: BLE001 - report and continue over a batch
            results.append({"file": os.path.basename(path), "error": str(exc)})
            continue
        if args.text_out:
            r["text_dump"] = dump_text(path, args.text_out)
        results.append(r)

    if args.json:
        print(json.dumps(results if len(results) > 1 else results[0], ensure_ascii=False, indent=2))
    else:
        for r in results:
            print(human(r) if "error" not in r else "%s — ERROR: %s" % (r["file"], r["error"]))
            print()


if __name__ == "__main__":
    main()
