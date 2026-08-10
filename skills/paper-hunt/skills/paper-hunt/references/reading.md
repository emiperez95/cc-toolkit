# Reading and triage

Finding a paper is the cheap part. This file covers what happens next: deciding fast whether to
read it, reading it well when the answer is yes, finding more of the right thing, and where an
LLM helps versus where it quietly corrupts the work.

Calibrated to a solo researcher with a backlog and a deadline — one reader, no screening partner,
weeks rather than quarters. Every source here was checked against live APIs; where a claim rests on
practitioner folklore rather than evidence, it says so.

The time budgets below (30s, 1 min, 5 min, 1 hour) are the load-bearing part. They are what turns
an unbounded task into a schedulable one. Scale them if your deadline is longer, but keep them
*fixed and stated* — a step with no time budget is the step that eats the week.

## The actual failure mode

A backlog does not stall because reading is slow. It stalls because **nothing gets dropped**, so
the queue never shrinks and deep reading never starts. Triage is therefore not a preliminary to
the real work — it *is* the work that unblocks everything else.

Two consequences: triage in batches, separately from reading (mixing modes turns a 4-minute
decision into a 40-minute read), and allow three outcomes, not two — **KEEP / DROP / DEFER**.
Binary triage forces a solo screener into false confidence on the uncertain middle.

## Write the criteria first

One page, once, before triaging anything. Roughly an hour, and it pays for itself immediately
because every later decision becomes seconds instead of minutes. It is also a deliverable — it
goes verbatim into the methodology section of whatever you end up writing.

Inclusion criteria state what the paper must *be about* and what it must *contribute*. Exclusion
criteria state the disqualifiers: wrong language, wrong domain, not a full paper, duplicate,
unobtainable — and the one that does the most work:

> **The topic appears only in the related-work section.**

That single criterion kills more of a backlog than any other, and it is the one most often left
implicit and therefore never applied.

## The 5-minute triage

Stop at the first check that decides. The ordering is cost-ascending on purpose.

**Step 0 — pre-check (~30s, no PDF).** Language, year, publication type. Already seen? — match on
DOI, then arXiv ID, then normalised title. Then the title: is the object of study actually the
thing you care about? Be **generous** here. Wohlin found restrictive title screening would have
killed 5 of his 11 finally-included papers. Titles in software engineering are marketing; an
uninformative title routes to the next step, never to DROP.

Then the highest-value move in the entire procedure, and the one everyone skips:

> **If you found this paper in someone's reference list, read the sentence that cites it before
> you fetch anything.** The citing author has already told you what the paper contributes.

Venue is a **floor, not a ranking** — peer-reviewed or preprint, full paper or workshop, right
community at all. Author track record can only *raise* priority, never exclude.

**Step 1 — abstract slots (~1 min).** Read the abstract once and fill five slots in one clause
each, without re-reading: Background / Aim / Method / Results / Conclusions.

Method and Results both empty on a candidate you expected to be empirical → DEFER. Method present,
Results empty → it is a position paper; re-file it under whatever bucket you keep for framing
material and cite-only. Topic present only as motivation → DROP.

Important caveat: Brereton et al. found SE abstracts are frequently too poor to screen on, and
amended their own protocol to read conclusions after abstract-only screening dropped papers they
knew mattered. So a failed slot-fill is a **DEFER and re-file signal**, not licence to drop
unopened.

**Step 2 — figures and conclusion (~1.5 min).** Open the PDF, go to figures and tables only:
captions, axes, units, N — and for any claim that a model *does* something, look for a **baseline
row**. Then read the first paragraph of the conclusion and compare it against the abstract's
claim. No baseline, no comparison, no ablation, and you needed evidence → DROP.

*Honesty note:* figures-first is what experienced readers report doing — Hubbard & Dunbar (PLOS
ONE 12(12):e0189753, 2017) found figures and tables ranked most important by postgraduate
researchers, and the abstract's importance rank falls significantly with seniority. But only **8%**
of their advice-givers specifically recommended prioritising figures, and no controlled study
shows figures-first triage produces better decisions. Use it; do not write in your report that the
literature proves it works.

**Step 3 — so-what (~1 min).** Complete the sentence *"This gives my project ___"* — a rubric, a
metric, a counterexample, a framing, a definition, or nothing. Cannot complete it → DEFER, not
KEEP. Then record the outcome **and which criterion fired**.

### A note on tiers

Several steps above say "re-file" or "below your top tier". That assumes you have a small,
named vocabulary for *what a paper is for*, decided up front and used consistently — three to
six buckets, no more. What the buckets are is yours to choose; what matters is that a paper's
tier tells you how much reading time it is allowed to consume.

A concrete example, from a project on diagrams in AI-assisted development, to copy the shape of:

```
plan     — the artefact used as input/spec to the thing being studied
maintain — the artefact extracted from or kept in sync with the thing being studied
verify   — the artefact used to check the thing being studied
vision   — position and editorial papers that frame the area
context  — background and adjacent work (surveys, neighbouring problems)
```

The first three are empirical tiers and are expected to have a Method and Results; the last two
are cite-only and are not penalised for lacking them. Substitute your own axis — by research
question, by pipeline stage, by claim type — and the rest of this file works unchanged.

### Extra gate for surveys (+3 min)

There are currently more "LLMs for SE" surveys than primary studies, so this runs often. Four
questions, stop at the first No: are inclusion/exclusion criteria stated? is the search plausibly
complete (named databases, a string, a date range — "we surveyed the recent literature" is a No)?
did they assess the quality of included studies? are the primary studies described individually?

Then two cheap additions: sample 20 references and count how many are themselves secondary studies
(a majority means it restates other surveys), and check the primary-study date range against the
topic's clock — a 2025 LLM survey whose primaries stop in 2023 describes a field that no longer
exists.

Do not escalate to a 16-item quality instrument. That is a second project.

## False signals

Run this only on papers about to be promoted to a deep read; over-applied it becomes cynicism.

| Looks like quality | Why it isn't | Counter-check |
|---|---|---|
| High citation count | Weak, inconsistent predictor of quality even within a field; not comparable across fields or time | Citations ÷ years. Under 24 months, raw counts are noise. Check whether the top citers are even in your area |
| Prestigious venue | Acceptance signals *not-weak*, not *relevant-to-you* | Does your topic appear in the **results**, or only intro and related work? |
| Buzzword-dense abstract | Hype inflation is real and rising, but there is no evidence density predicts quality per-paper | Tiebreaker only. **Never a drop reason** — it will cost you good position papers |
| "Covers the whole field" survey | Many restate other surveys | The survey gate above |
| An impressive taxonomy | The most seductive and least reproducible artifact in SE | Use it for **vocabulary**, never as the structure of your own chapter. Wohlin et al. (2013): two independent teams classified the same 33 papers into the same research type for only 11 — 33% agreement, same scheme |
| "LLM achieves X% on task Y" | The most common false positive in 2024–2026 SE literature | Ctrl-F the results tables for a baseline row. None → it is a demo. *(Heuristic, no study.)* |

On venue specifically: Cortes & Lawrence's re-analysis of the 2014 NeurIPS experiment
(arXiv:2109.09774 — arXiv-only, say so if you cite it) found ~50% of variation in quality scores
was subjective, with no correlation between reviewer score and citation impact among *accepted*
papers, though a correlation among rejected ones. Reviewers identify weak papers, not strong ones.

## Reading passes

Keshav's three-pass structure ("How to Read a Paper", ACM SIGCOMM CCR, 2007) is the backbone,
because it is the only method whose economics survive a large backlog: it turns an unbounded task
into a schedulable one.

**Pass 1 — 5–10 min.** Title, abstract, introduction carefully; then section headings only; then
conclusions; then glance at the references, ticking off what you have read. Write the five C's:
Category, Context, Correctness, Contributions, Clarity.

Two cheap bolt-ons. **The summarisation test** (Michael Mitzenmacher, *How to read a research
paper*, Harvard course handout — his alone, no co-author, undated, no DOI): state the paper's
question and its answer in one or two sentences. **The contribution-claim hunt**: assume there is
exactly one idea and that the authors tried to state it on page one; find that sentence and copy
it verbatim. A gap between what they claimed and what you understood is itself diagnostic.

Stop here if the paper does not interest you, if you lack the background, or if the assumptions
are invalid. One pass is *adequate* for papers outside your area that may someday matter.

**Pass 2 — up to 1 hour.** Read with care, ignore proofs. Look hard at figures and graphs: are
axes labelled, are error bars present. Mark relevant unread references.

Use a fixed note schema so notes are comparable across papers — motivation (separating the
*people problem* from the *technical problem*), proposed solution, evaluation, and a one-line
take-away from *your* perspective. Read out of order to find each. Resist open-ended prompts like
"critical analysis" and "remaining questions" on anything below your top tier: they have no time
budget, and that is precisely the unbounded-task failure that stalls backlogs.

**Pass 3 — several hours, 2–4 papers only.** Reconstruct the work: re-derive the argument,
challenge every assumption, note what you would have done differently.

## Finding more of the right thing

**Declare one strategy and stick to it.** For a one-month window: second-generation snowballing off
existing surveys, plus one database query per genuinely new sub-question. Do not attempt a
from-scratch systematic search. (Longer window, same order — add breadth by widening the start set,
not by switching strategy mid-review.)

**Reusing a survey** (Wohlin, "Second-generation systematic literature studies using snowballing",
EASE '16, doi:10.1145/2915970.2916006): start set = the review plus all its included primaries;
then **forward-snowball only**, restricted to after the review's cutoff. Backward is pointless —
its authors already assessed everything in that window. State the base review, its cutoff, and
your sweep date.

**For a new sub-question**, order matters more than intuition suggests. Wohlin et al.'s
replication compared strategies: backward-then-forward found 38 papers, forward-then-backward 23,
running both in parallel 23. **The intuitively efficient parallel option lost nearly half the
corpus.** Do backward to exhaustion first, then forward seeded with the start set *plus* everything
backward found.

**Start-set rules decide whether snowballing works at all.** Cover every community involved —
independent clusters do not cite each other, which is the hard case for any topic that straddles
sub-fields (a topic spanning SE, model-driven engineering and ML is the worst case: three
literatures, near-zero cross-citation). Ensure diversity of publisher, year, and author group.
Generate terminology from the titles and keywords of papers you already know are relevant, not
from your own head. And decide include/exclude on the full paper *before* snowballing from it —
snowball from a paper you later exclude and you must roll back everything it introduced.

**The backward sweep** is cheap if gated: mechanical checks, then already-seen, then the reference
line alone, then — before fetching anything — the sentence in the citing paper. Only then fetch.
In Wohlin's second iteration, 97 references were examined and only 3 needed a real look.

**Stopping rule:** work one iteration at a time; all papers included in iteration N form iteration
N+1's input. **Stop when a full backward-and-forward iteration yields zero new inclusions.** New
inclusions per iteration should fall steeply. Record the sweep date — citation lists are not
reproducible over time.

## Notes that survive into prose

The failure mode is not taking too few notes. It is taking notes that are never reopened, and
notes that must be rewritten from scratch to become prose.

Two disciplines fix most of it. Keep a **concept matrix** — concepts as rows, papers as columns —
rather than a pile of per-paper summaries; a literature chapter is organised by concept, and a
per-paper structure has to be transposed by hand later (Webster & Watson, "Analyzing the Past to
Prepare for the Future: Writing a Literature Review", *MIS Quarterly* 26(2), 2002,
doi:10.2307/4132319). And write the one-paragraph summary **in the voice you will use in the
final text**, not in shorthand.

Fashionable note systems are mostly a trap at this scale: their payoff is measured in years and
the cost lands this month.

## Delegating to an LLM

The boundary is empirical and it is a cliff, not a slope. Across studies of model-assisted
appraisal, agreement with human raters is fair on checklist-like tasks and collapses to
near-zero on judgement-heavy ones. The operational test:

> **If you cannot write the criterion down in one unambiguous sentence, the model cannot apply it
> and neither can it be audited.**

**Delegate** — rule application over present text: retrieving bibliographic records, screening
title/abstract against *written* criteria, extracting stated metrics and dataset names, detecting
whether a named artefact exists, normalising BibTeX from an authoritative record, first-pass
summaries as a reversible reading aid.

**Never** let a model emit a citation. A model-produced title+author is an **unverified query
string**, not a citation — resolve it through `verify_citations.py` before it touches a `.bib`. If
the resolver finds nothing, the paper does not exist; do not go hunting for a search that
vindicates it, because that is exactly how a hallucination gets talked into the corpus.

**Delegate-then-verify** — anything mechanically checkable. Make every extracted fact a triple
rather than a value: `{claim, evidence_quote, locator}`, with the instruction to quote word-for-word
and emit `NOT_STATED` rather than paraphrase. Then string-match every quote against the PDF text;
verification becomes a grep instead of a re-read.

What quote-grounding does **not** buy: a real quote can sit adjacent to, without entailing, the
claim it is attached to. And always check *whose* result you are quoting — a quote lifted from a
Related Work section describes someone else's finding.

**Keep human**: your relevance and applicability scores, whether a stated threat to validity
actually undermines the claim, whether two papers genuinely disagree or merely use different
vocabulary, what the gap in the literature is, and which papers anchor your framing.

That vocabulary question is the central risk in any cross-field corpus. Worked example: across SE,
model-driven engineering and ML, the words *model*, *diagram*, *architecture description*,
*specification* and *design artifact* name overlapping things in literatures that do not cite each
other. Find your own equivalent set early and write down which sense you mean.

Beware the mirror-image error too: refusing to delegate mechanical work "to be safe" is how a
one-month window gets spent formatting BibTeX instead of reading.

## A worked demonstration, from building this file

The research behind this document was itself produced by LLM agents, with a verification layer
checking every attributed source against live APIs. Of **72 sources, 21 needed correction**:

- a **book that does not exist**, attributed to a real author who wrote a real blog post
- an **invented co-author** on a real handout
- a **fabricated verbatim quote** — the quoted word appears nowhere in the cited article
- a **non-existent ISBN** on a real, findable book
- a **fabricated secondary citation**: a DOI that resolves to a paper about rapid evolution in an
  unrelated field
- a real paper with a real DOI and real numbers attached to **the wrong author's name**
- several statistics off by enough to matter — one reported as 20% where the source says 8%

Every one of these would have passed a casual read. Most would have passed a check that only asked
"does this DOI resolve?". They were caught because a separate pass re-derived each source
independently and was told to assume the first pass was wrong.

The lesson is not that models are unusable for literature work — the same run produced genuinely
good, correctly-sourced material. It is that **the verification pass is not optional overhead; it
is the part that makes the rest usable**, and it has to be adversarial and separate.
