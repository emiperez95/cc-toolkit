# paper-hunt

A research assistant for academic literature in computer science and AI/ML.

It does four things: **finds** papers across the open scholarly APIs, **proves they exist** before
they reach your bibliography, **gets you the text** through a legitimate access ladder, and
**knows what you already have** — so it stops re-finding the same papers and can answer questions
about your own library.

Every endpoint, rate limit, cost and failure mode in the documentation was measured against the
live APIs, not taken from a blog post. Where something is folklore rather than evidence, it says so.

## Why it exists

A literature sweep done with an LLM produced **28% fabricated citations** — 13 of 46 papers did
not exist. Worse, a further **13% were real identifiers attached to the wrong paper**: the arXiv ID
resolved, the link worked, the PDF downloaded, and it was a different paper. A checker that only
asks "does this ID resolve?" passes all of those.

So the first rule here is **existence before citation**, and the verification protocol is a
three-oracle decision rule rather than a search.

## Install

```bash
/plugin marketplace add emiperez95/cc-toolkit
/plugin install paper-hunt
```

Then, in your project:

```bash
python3 "$CLAUDE_PLUGIN_ROOT/scripts/doctor.py" --network
```

`doctor.py` reports what works, what does not, and the exact command to fix each gap.

## Requirements

**Only Python 3.9+ is required.** Everything else buys one capability, and its absence disables
exactly that capability rather than breaking the tool:

| Component | Buys | Without it |
|---|---|---|
| PyMuPDF | identifiers read from PDF text; download content-verification | ids come from notes/bib; downloads checked by magic bytes only |
| numpy | dense semantic search | lexical search and facets still work |
| ollama + an embedding model | dense semantic search | lexical search and facets still work |
| network | new lookups, verification, downloads | your index, search and facets all still work offline |

```bash
pip install pymupdf numpy
```

**No API keys anywhere.** `OPENALEX_API_KEY` is optional and only raises a daily budget.

## Local embeddings, no service

Semantic search runs entirely on your machine through [ollama](https://ollama.com):

```bash
ollama pull bge-m3     # 1.2 GB · 1024 dims · multilingual
```

`bge-m3` is the default because it is multilingual — it answers a query in your language against
an English corpus, which a monolingual model cannot. Roughly 50 seconds to embed ~110 papers.

Vectors are stored as a plain `.npy` beside the index, deliberately **not** a vector database: an
index that is expensive to rebuild becomes one nobody dares regenerate, and then it silently goes
stale.

## What you get

| Script | Does |
|---|---|
| `doctor.py` | what works here, and how to fix what does not |
| `config.py` | where your papers live — auto-detected, overridable |
| `find_papers.py` | topic sweep across OpenAlex + arXiv + DBLP, merged, with what you own marked |
| `verify_citations.py` | audit a `.bib`: CONFIRMED / ID_MISMATCH / TITLE_STALE / NOT_FOUND |
| `get_abstract.py` | abstracts for papers you cannot download |
| `index_corpus.py` | index what you already have; dedup; subject topics; coverage map |
| `search_corpus.py` | search your own library: BM25 + local embeddings, fused |
| `explore_citations.py` | walk citations out of papers you own, minus what you have |
| `ingest.py` | download → name → register in BibTeX → scaffold a note |

## It adapts to your layout

The skill does not own storage. Your PDFs stay where they already are; it indexes them in place
and renames nothing. `config.py` auto-detects the usual layouts (`papers/`, `pdfs/`,
`literature/`, a notes directory, `*.bib` at the root) and you only write a config for what
detection cannot guess.

Identity is keyed on **identifiers, not filenames**, so inconsistent file naming costs you nothing
and renaming a file breaks nothing.

## Etiquette, which is not optional

These APIs are run by universities and nonprofits. The skill is serial by design and sleeps
between calls. The fastest way to lose access to arXiv or DBLP is to fan parallel agents at them —
measured: 10 parallel arXiv queries returned 429 ten times.

Sci-Hub, LibGen and credential sharing are out of scope. The access ladder is entirely legitimate
and reaches most CS papers anyway, because the field posts preprints.

## License

MIT.
