# informe-tutor

A writing tutor for the final report of the **Proyecto de Grado de Ingeniería en Computación** at InCo (Facultad de Ingeniería, Universidad de la República, Uruguay).

It diagnoses, plans, budgets pages, critiques drafts, audits citations and emits per-paragraph scaffolds. **It never writes report prose.** That is not a style preference — it is the authorship condition the student has to be able to defend before a tribunal, and every other rule in the skill exists to keep it.

```bash
/plugin marketplace add emiperez95/cc-toolkit
```

Then just talk about your report. It triggers on *"escribir la tesis"*, *"revisá este capítulo"*, *"cuántas páginas"*, *"marco teórico"*, *"amenazas a la validez"*, *"estoy trabado"*.

## What's inside

| file | what |
|---|---|
| `references/inco-guide.md` | The official InCo guide, clauses G1–G13 verbatim. **The only normative authority.** |
| `references/inco-corpus.md` | 12 verified InCo theses: measured page budget, structural patterns, style rules, rhetorical moves, anti-patterns |
| `references/corpus.json` | Per-thesis machine figures + provenance + Colibrí URLs |
| `references/tutoring-techniques.md` | 29 techniques, each with trigger, procedure, phrasing and authorship-safety note |
| `references/session-protocols.md` | 8 end-to-end session routines |
| `references/process-design.md` | How to pace a report across months: cadence, calibration, pass order, scaffold fading |
| `references/diagnostics.md` | 24 mechanical checks with explicit pass criteria |
| `references/red-lines.md` | 18 absolute prohibitions, each with its reason |
| `references/evidence-base.md` | Verification status and **errata — read before citing any figure** |
| `references/spanish-writing.md` | Rioplatense academic Spanish rules |
| `references/question-bank.md` · `discarded-techniques.md` | Socratic questions; techniques excluded on purpose |
| `references/latex-template/` | The official InCo LaTeX template (`prgrado.cls`) |
| `scripts/thesis-profile.py` | Deterministic thesis-PDF profiler — pages by role, chapters, figures, tables, resumen length |
| `scripts/fetch-corpus.py` | Re-downloads the 12 corpus theses from Colibrí |

## The corpus PDFs are not shipped

The skill ships the *measurements*, not the *works*. The 12 theses are third-party documents, each under its own licence, and they weigh ~76 MB against the skill's 430 KB. Every figure in `inco-corpus.md` was produced by `thesis-profile.py` over them and is labelled with its support level (`[MEDIDO n=10]`, `[LEÍDO n=X]`, `[n=1]`, `[NO VERIFICADO]`).

To re-verify anything:

```bash
python3 scripts/fetch-corpus.py          # -> ./corpus-pdfs/
python3 scripts/thesis-profile.py corpus-pdfs/56087.pdf
```

Two of the twelve are scanned PDFs with no text layer, so every aggregate says **n=10, not n=12**. That is stated wherever a number appears.

## Scope, and what it is not

Written for a **grado**-level report in **Spanish** at InCo: the normative guide, the reference corpus and the orthotypographic rules are all from that context.

It is **agnostic to topic and project**. It assumes no discipline, no domain, no repository layout, no number of authors and no advisor. Anything project-specific is discovered by reading, asked, or recorded as the student's decision.

Two honest limits, both stated inside the skill rather than hidden:

- **The corpus teaches the median, not the ceiling.** These are *approved* theses, not *good* ones; grades are unknown, and 7 of 12 come from a single research line. The skill says so before generalising.
- **The human advisor always wins.** If the skill and the advisor disagree, the advisor is right and the skill updates. It is an instrument of the student, not a second authority.

## Licence

MIT for the skill's own content. The bundled LaTeX template is InCo's. The corpus theses are their authors', hosted by Colibrí, and are not redistributed here.
