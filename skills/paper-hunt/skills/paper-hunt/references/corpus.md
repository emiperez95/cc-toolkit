# Knowing what you already have

An assistant that cannot answer *"do we already have this?"* will keep re-finding the same
papers, and will eventually download a second copy under a third name. This is not
hypothetical — building the index over one ~110-paper library found exactly that: two records,
`06-LLMs-in-MDD-2025` and `LLMs-in-MDE-Journal-2025`, are the same paper (DOI
`10.1007/s10270-025-01263-8`), stored twice, with two PDFs and two summaries.

`scripts/index_corpus.py` builds one record per paper into `.paper-hunt/corpus-index.json`.
Everything else queries that file.

## The storage model

Three decisions, and they are the whole design:

**1. The skill does not own storage.** There is no paper-hunt database, no vendored library, no
import step. PDFs stay exactly where your project already keeps them — `papers/`, `pdfs/`,
whatever — and the index points at them. Nothing is moved, copied, or renamed. Delete the index
and the library is untouched.

**2. Identity is an identifier, never a filename.** Every record is keyed on arXiv ID / DOI /
OpenAlex ID. This is what lets several stem conventions — numbered (`01-NOMAD`), topic-slug
(`AutoSpec-Protocol-Spec-Synthesis-2025`), and author-year (`Aghajani2019-DocIssuesUnveiled`) —
coexist without a migration, and it is why renaming a file breaks nothing. Libraries that grew
over time always have more than one convention in them; keying on identifiers means you never
have to reconcile them.

**3. The index is derived and disposable.** It rebuilds offline in about six seconds because the
first three resolution steps need no network. That matters more than it sounds: an index that is
expensive to rebuild becomes an artifact people are afraid to regenerate, and then it silently
goes stale. This one should be rebuilt freely.

A record looks like this:

```json
{
  "stem": "01-NOMAD",
  "title": "NOMAD: Multi-Agent LLM System for UML Class Diagram Generation",
  "arxiv": "2511.22409",
  "doi": null,
  "pdf": "papers/01-NOMAD.pdf",
  "note": "notes/01-NOMAD.md",
  "summary": "paper-summaries/01-NOMAD.md",
  "bibkey": "NOMAD2025",
  "collection": "papers",
  "status": "pending",
  "tier": "core",
  "id_source": "note-frontmatter"
}
```

`status` and `tier` are copied verbatim from your notes' YAML frontmatter — nothing in the skill
defines what they mean, so `tier` can be whatever vocabulary your review uses (`core` /
`background` / `method`, a research-question number, a taxonomy of your own). They exist so the
answer to a lookup can carry your triage state, not to impose one.

`id_source` records *how* the identifier was found, so a low-confidence resolution can be audited
later rather than being indistinguishable from a solid one.

Papers that exist only as a bibliography entry — decided on, not yet downloaded — are indexed too,
with `collection: "bib-only"`. Without them the dedup check answers "not in corpus" for something
already cited, and an ingest would append a second entry for the same paper.

## Configuring the layout

The skill knows nothing about any particular repo. `scripts/config.py` resolves the layout in
three steps: `.paper-hunt/config.json` if present, else auto-detection, else built-in defaults.

```bash
python3 scripts/config.py --show     # what is in effect right now
python3 scripts/config.py --init     # write the detected layout, then edit it
```

Auto-detection looks for the usual directory names (`papers/`, `pdfs/`, `literature/`, …), any
sub-directory containing PDFs, a notes directory and its template, a summaries directory, and
`*.bib` at the root — preferring a bib whose name suggests it is the inbox for new entries. On
one real project it recovered the full layout with no config file at all, including a second
collection under the main library directory that deliberately has no read-notes.

Write a config when detection cannot know something — most often a tracker file, which no
heuristic can identify:

```json
{
  "library": [{ "path": "papers", "expect_notes": true },
              { "path": "papers/background", "expect_notes": false }],
  "notes": { "dir": "notes", "template": "notes/_TEMPLATE.md" },
  "summaries": { "dir": "paper-summaries" },
  "bibliography": { "files": ["refs.bib", "refs-pending.bib"],
                    "default": "refs-pending.bib" },
  "trackers": [{ "file": "reading-list.md",
                 "row": "| new | — | {title} ({year}) | [link]({link}) |" }],
  "stem": "author-year-topic"
}
```

`expect_notes: false` keeps a collection out of the "missing a note" gap report — use it for
papers you keep as reference material and never intend to read cover-to-cover. `trackers` is a
list, so a project with no tracker file simply gets that step skipped rather than an error.

## Building it

```bash
python3 scripts/index_corpus.py --build --email you@x.tld     # ~6s over ~90 papers
python3 scripts/index_corpus.py --build --offline             # skip the network fallback
```

Each paper gets an identifier by a cascade, first hit wins. Counts below are one measurement, on
a 112-record library:

| # | Source | Yielded there |
|---|---|---|
| 1 | `arxiv:` in the note frontmatter | 45 |
| 2 | arXiv ID or DOI on the PDF's first page | 32 |
| 3 | the BibTeX entry whose title matches | 28 |
| — | none of the above | 7 |

**105 of 112 records resolved to an identifier**, and every one of those steps is free and
offline. That matters: a rebuild costs nothing, so the index can be regenerated whenever the
library changes rather than being a fragile artifact you are afraid to touch.

## Asking whether you have something

```bash
python3 scripts/index_corpus.py --have 2511.22409
python3 scripts/index_corpus.py --have https://arxiv.org/abs/2503.12293v2
python3 scripts/index_corpus.py --have 10.1145/3510003.3510203
python3 scripts/index_corpus.py --have "Jigsaw: Large Language Models meet Program Synthesis"
```

Accepts a bare arXiv ID, an arXiv URL, a versioned ID, a DOI, a DOI URL, or a title. Matches on
arXiv → DOI → title → stem, reports which, and prints the reading status and tier so the answer
is "yes, and it's `pending` at tier core" rather than a bare yes.

Exit code is 0 when found, 1 when not, so it composes into a shell pipeline before a download.

**Run this before adding any paper.** It is the cheapest step in the whole workflow and it is the
one that prevents the duplicate above.

## Auditing the corpus

```bash
python3 scripts/index_corpus.py --gaps
python3 scripts/index_corpus.py --stats
```

`--gaps` also reports **possible duplicates** — the same paper under two records, either by
shared identifier or by near-identical title. That list is advisory: two genuinely different works
can share a title (Goodfellow's *Deep Learning* book and the LeCun/Bengio/Hinton Nature paper both
appear as "Deep Learning"), so it is reported rather than merged automatically.

It also reports PDFs with no note (split by collection, since a reference-material collection can
deliberately carry summaries and no read-note), notes with no PDF, records with no identifier —
which can neither be deduped nor citation-walked — and papers absent from every `.bib`, which
therefore cannot be cited.

## Walking citations out of what you own

```bash
# what does this paper build on that I don't have?
python3 scripts/explore_citations.py --stem 01-NOMAD --direction backward --email $EM

# who has cited it since?
python3 scripts/explore_citations.py --stem 01-NOMAD --direction forward --email $EM

# across the library: what do my papers collectively cite that I don't own?
python3 scripts/explore_citations.py --all --min-shared 3 --top 30 --email $EM
```

Every result is subtracted against the index, so the output is *papers you do not have*, already
deduped. `--min-shared N` is the one to reach for when building a corpus: a work cited by five
papers you own and absent from your shelf is a gap with evidence behind it, not a hunch.

Run over one ~110-paper library at `--min-shared 4`, it returned 44 works, led by *Evaluating
Large Language Models Trained on Code* (cited by 14 of that corpus), the LLM4SE systematic review
(12), and *Automated Domain Modeling with Large Language Models* (10) — the last being squarely
on-topic for that project and absent from it. The `via:` column names which of your papers cite
each one, so a gap can be traced back to why it matters rather than taken on faith.

This is the mechanical half of snowballing. The judgement half — start-set rules, ordering,
the stopping criterion — is in `reading.md`, and it matters more than the mechanics.

### OpenAlex goes blind on recent preprints

A 2025 arXiv preprint returned `referenced_works: 0` from OpenAlex while Semantic Scholar had its
full reference list. OpenAlex does not extract references for recent arXiv records, so an
OpenAlex-only backward walk fails on exactly the papers a fast-moving field cares about most.

`explore_citations.py` therefore falls back to Semantic Scholar's `/references` and `/citations`
whenever OpenAlex returns nothing. Treat an empty result from either as *unknown*, never as
"this paper cites nothing".

## Knowing what a paper is *about*

Identity is not subject matter. The base index answers "do we have it, where is it, has it been
read" — it cannot answer "which of my papers cover conformance checking". Three layers fix that,
and they are complementary rather than alternatives.

### Layer 1 — subject metadata (free, deterministic)

```bash
python3 scripts/index_corpus.py --enrich --email $EM   # OpenAlex topics/keywords/abstract
python3 scripts/index_corpus.py --topics               # corpus coverage map
```

OpenAlex carries a curated topic hierarchy, scored keywords and an abstract on the same
single-entity GET that costs **$0**. No model, no embeddings, no new dependency.

The coverage map is the payoff, and it is an input to the review you are writing rather than a
search feature — it tells you where your reading is thin. Run over one corpus whose tiers were
Plan / Maintain / Verify / Vision / Context, it showed Plan at 69 topic-hits against Verify 24 and
Vision 18. An asymmetry like that is a fact about your corpus that you can either act on or
declare in the write-up.

### Layer 2 — lexical (BM25, stdlib)

Exact tokens: `ArchUnit`, `ISO 42010`, `SATD`, an author's name. Embeddings are weak here and
BM25 is decisive — a query for `SATD self-admitted technical debt` returns the three SATD papers
with the matched terms shown.

### Layer 3 — dense vectors, computed locally

```bash
python3 scripts/search_corpus.py --embed          # ~50s for 111 papers
python3 scripts/search_corpus.py "your question"  # hybrid by default
```

Embeddings come from **ollama on localhost** — no API key, no account, nothing leaving the
machine. Default model `bge-m3` (1024 dims, multilingual). 111 papers embed in about 50 seconds
into a 0.5 MB `.npy`.

This layer exists for one reason: **vocabulary mismatch**. A corpus spanning several communities
names the same thing many ways — *model / diagram / architecture description / specification* —
and lexical search cannot cross that gap. Measured, on a Spanish-language query against an
English corpus:

| `deuda técnica y documentación desactualizada` | Result |
|---|---|
| BM25 | 2 junk hits, matched on the fragment `cnica` |
| dense | Technical Debt Types · SATD Systematic Review · TD Types |

If you write in one language over a corpus in another — a common situation outside anglophone
institutions — that is not a nicety. A multilingual embedding model is the only layer that
retrieves at all.

### Why this will not rot like the last attempt

One earlier corpus-search attempt died as a Chroma directory that was gitignored, never rebuilt,
and pointed at `papers/storage/` — the wrong corpus. The failure was operational, not a fault of
embeddings. This design engineers against exactly that:

- **No database.** A single `.npy` beside the index. Nothing to serve, nothing to go missing.
- **Rebuild is cheap and offline** — 50 seconds — so it is safe to regenerate rather than
  precious and stale. `--build` preserves what `--enrich` fetched (topics, keywords, abstracts):
  those came from the network and cannot be recovered from the filesystem, so discarding them on
  every rebuild would make one ingest silently wipe the whole corpus's subject metadata.
- **The model name is recorded** in `embeddings.json`, so a rebuild is reproducible and your
  methods section can state what produced the results.
- **The corpus comes from `config.py`**, so it cannot silently drift to a stale directory.

### Fusion and facets

Hybrid is the default: BM25 and dense ranked separately, then combined by Reciprocal Rank Fusion,
which needs no score normalisation and no tuning. Facets stack on top of any mode:

```bash
python3 scripts/search_corpus.py "keeping diagrams in sync" --tier core
python3 scripts/search_corpus.py --topic "Model-Driven" --top 20      # browse, no query
```

`--tier` and `--status` filter on whatever values your own frontmatter uses; they are structured
filters, not ranking. Every hit reports *why* it matched — `cos=` for dense, `matched:` terms for
lexical — so a wrong answer is diagnosable instead of mysterious.

## What this does not do

The index is strictly read-only: it never downloads, renames, registers in a `.bib`, or scaffolds
a note. That handoff from *verified* to *in the corpus* is `scripts/ingest.py`'s job, and the
evidence that the handoff leaks when done by hand is `--gaps` itself: PDFs sitting on disk that no
note or dashboard knows about.

Automating that step forces one decision the index does not need — which stem convention is
canonical — because an ingest has to name files, and that name propagates to the PDF directory,
the notes directory, the summaries directory and every wiki-style backlink at once. `ingest.py`
defaults to Author+Year+Topic for new papers and never renames existing ones, precisely because
the index keys on identifiers and a migration would buy nothing.
