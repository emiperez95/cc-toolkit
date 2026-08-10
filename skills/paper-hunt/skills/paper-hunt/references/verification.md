# Verification

Everything here was run against live APIs and checked against a hand-verified ground-truth set
of 46 papers. Commands are copy-pasteable; `$EM` is a real email address.

## Why this file is longer than it "should" be

One corpus of 46 LLM-surfaced citations, checked by hand one at a time, produced these numbers:

| Verdict | N | Share |
|---|---|---|
| Confirmed | 22 | 48% |
| Real paper, **wrong identifier** in the citation | 6 | 13% |
| **Did not exist** | 13 | 28% |
| Ambiguous | 4 | 9% |
| Not a paper | 1 | 2% |

That is a single measurement on a single corpus, not a published rate — but the shape of it is the
point. Two failure modes, not one. The invented paper is the obvious one. The quieter and more
dangerous one is the **real identifier attached to the wrong title** — 13% of that sample. Those
citations look perfect: the arXiv ID resolves, the link works, the PDF downloads. It is simply a
different paper. Observed cases from that corpus include a software-architecture citation pointing
at a disentangled-VAE paper, an "architecture compliance" citation pointing at *symmetries on slit
tangent bundles*, and a documentation-SLR citation pointing at epidemiology.

A checker that only asks "does this ID resolve?" passes all six.

## The three-oracle existence check

```bash
EM="you@example.org"
TITLE="MAAD: Automate Software Architecture Design through Knowledge-Driven Multi-Agent Collaboration"
T=$(python3 -c "import urllib.parse,sys;print(urllib.parse.quote(sys.argv[1]))" "$TITLE")

# Oracle 1 — OpenAlex autocomplete. Free and unmetered.
curl -s "https://api.openalex.org/autocomplete/works?q=$T" \
  | python3 -c "import json,sys; d=json.load(sys.stdin); print(len(d['results']), [w['display_name'] for w in d['results']])"

# Oracle 2 — arXiv, when oracle 1 is empty. Sleep first.
sleep 3
curl -s "https://export.arxiv.org/api/query?search_query=ti:%22$T%22&max_results=5"

# Oracle 3 — tie-breaker. 404 means "no such title", which beats an empty list.
curl -sL --get "https://api.semanticscholar.org/graph/v1/paper/search/match" \
  --data-urlencode "query=$TITLE" --data-urlencode "fields=title,externalIds"
```

**Use `/autocomplete/works`, not `/works?filter=title.search:`.** Since OpenAlex moved to USD
metering in February 2026 the two differ sharply in price — autocomplete is $0, the filter form is
$0.001 against a $0.10/day anonymous budget — and autocomplete measured *better* recall. Never use
bare `?search=`: it is a whole-record relevance ranker, and `?search=diagrams large language
models` returned 636,462 hits led by *"R: A Language and Environment for Statistical Computing"*.

### Measured behaviour

| Title | Truth | OA autocomplete | OA filter | arXiv |
|---|---|---|---|---|
| Requirements are All You Need | real | 2 | 2 | — |
| Assessing GPT-4-Vision's Capabilities in UML-Based Code Generation | real | — | 4 | — |
| ClarifyGPT | real | 1 | 1 | — |
| Toward architecting self-coding information systems | real | — | 2 | — |
| MAAD | real | **2** | **0** | 1 → `2507.21382` |
| Can ChatGPT Get Better at UML Modeling? | fake | 0 | 0 | 0 |
| UML Sequence Diagrams from Method Codes | fake | 0 | 0 | 0 |
| Code2Diagram RAG + few-shot | fake | 0 | 0 | — |
| Generating Living Documentation with AI | fake | 0 | 0 | 0 |

`MAAD` is the case that justifies the whole design: real, confirmed, and the metered filter form
returns zero for it while the free endpoint finds it. Recent preprints are ingested unevenly, so a
single-oracle check converts genuine new work into a false hallucination verdict — and in a
fast-moving field that error lands on exactly the papers most worth citing.

## A failed call is not a negative answer

The most dangerous bug in a verifier of this kind:

- **arXiv answers a throttled request with HTTP 429 and an empty body.** A parser that inspects
  only the body sees no `<entry>` elements and concludes the paper does not exist.
- **arXiv reports errors in band.** A bad `sortBy` returns HTTP **200** with
  `<summary>sortBy must be in: …</summary>`. A mistyped field prefix is silently rewritten
  (`bogus:foo` → `all:bogus:foo`) and yields zero hits indistinguishable from a real zero.
- **A 200 can be the wrong service entirely.** `paperswithcode.com/api/v1/…` returns HTTP 200
  serving Hugging Face HTML; `papers.nips.cc/api/v1/papers` does the same.

Rules: check the status code before interpreting an empty result; assert the body parses as the
type you expected; and treat "oracle unusable" as its own outcome that blocks a NOT_FOUND verdict
rather than supporting one. `verify_citations.py` returns `AMBIGUOUS` in that case.

## Crossref is not an existence oracle

`query.bibliographic` is a fuzzy ranker with no floor. It returns its best guess regardless of
whether anything relevant exists:

| Query | Truth | Crossref top hit | Score |
|---|---|---|---|
| Planning In Natural Language Improves LLM Search… | real | *Rediscovering Architectural Decision Records* | 36.2 |
| Can ChatGPT Get Better at UML Modeling | fake | *General Election 2024: Can Things Only Get Better?* | 27.9 |
| SADA Multi-Agent Architecture Documentation | fake | *Overview of Architecture-Based Design of Multi-Agent Systems* | 25.8 |

Note the real query returned a *wrong* paper at the highest score of the three. Score ordering
carries no information about existence, so no threshold rescues this. Crossref is excellent for
DOI metadata and BibTeX — see below — and unfit for deciding whether a paper is real.

## Identifier cross-resolution

All verified working:

```bash
# Is this DOI registered AT ALL? Registry-agnostic — run this before anything else.
curl -sL "https://doi.org/ra/10.1145/3510003.3510203"    # [{"DOI":"…","RA":"Crossref"}]
curl -sL "https://doi.org/ra/10.48550/arXiv.2112.02969"  # [{"DOI":"…","RA":"DataCite"}]
curl -sL "https://doi.org/ra/10.1145/9999999.9999999"    # [{"DOI":"…","status":"DOI does not exist"}]

# arXiv ID -> real title  (the identifier-vs-title check)
curl -s "https://export.arxiv.org/api/query?id_list=2507.21382" | grep -o "<title>[^<]*</title>" | tail -1

# arXiv ID -> OpenAlex record, via arXiv's DOI shim
curl -s -A "paper-hunt (mailto:$EM)" \
  "https://api.openalex.org/works/doi:10.48550/arXiv.2409.03733?mailto=$EM"

# DOI -> OpenAlex (adds citation counts and OA status)
curl -s -A "paper-hunt (mailto:$EM)" \
  "https://api.openalex.org/works/doi:10.1145/3597503.3623301?mailto=$EM"

# DOI -> BibTeX, straight from the DOI resolver via content negotiation
curl -sL -H "Accept: application/x-bibtex" "https://doi.org/10.1145/3597503.3623301"

# DBLP — the curated CS record. Use the uni-trier mirror.
curl -s "https://dblp.uni-trier.de/search/publ/api?q=ClarifyGPT&format=json&h=5"
```

`doi.org/ra/` is the right first question for any DOI because it is **registry-agnostic**. arXiv
DOIs (`10.48550/*`) are registered with DataCite, and `api.crossref.org` returns a flat **404** for
them — a Crossref-only check marks perfectly valid arXiv DOIs as dead. Note `/ra/` answers HTTP
**200** even for a nonexistent DOI and reports it in the body as
`{"status":"DOI does not exist"}`, so read the body rather than the status code. It proves
*registration*, not that the claimed title matches; always follow with a title comparison.

Content negotiation on `doi.org` is the cheapest way to get a correct BibTeX entry, and it beats
hand-writing one from a paper's title page — it returns the publisher's own record, so venue,
pages, and series come out right. It also recovers full titles where `api.crossref.org` returns a
truncated one, and Crossref's `title` field is a **list**, not a string.

Every arXiv paper since 2022 has a DOI of the form `10.48550/arXiv.NNNN.NNNNN`, which is what
makes the arXiv → OpenAlex hop work without a separate lookup table.

## Auditing a whole bibliography

`scripts/verify_citations.py` runs the full protocol over a `.bib` file or a list of titles:

```bash
python3 scripts/verify_citations.py --bib refs.bib --email $EM --json audit.json

# later, re-check only what did not pass
python3 scripts/verify_citations.py --bib refs.bib --email $EM --only-suspect audit.json
```

Verdicts: `CONFIRMED`, `CONFIRMED_PREPRINT`, `ID_MISMATCH`, `ID_DEAD`, `AMBIGUOUS`, `NOT_FOUND`.
Exit code is non-zero when anything needs attention, so it drops into a pre-commit hook or CI.

The script is serial on purpose and sleeps 3s before each arXiv call. A 75-entry bibliography
takes a few minutes. Do not "optimize" this by parallelizing — see the etiquette section below.

### Reading the output

`ID_MISMATCH` is the verdict to act on first. It means the citation is internally inconsistent:
somebody's title, somebody else's identifier. Resolve it by trusting neither — search the title
fresh, get the real identifier, and rewrite the entry. Do not simply keep the identifier because
"the link works".

`NOT_FOUND` on a paper you are confident exists is worth one manual check before dropping it:
very new preprints, non-English venues, workshop papers, and tech reports are the usual honest
misses. Search the title in a browser once. If nothing surfaces, drop it.

`AMBIGUOUS` means hits exist but nothing matched the claimed title well enough. Usually a
paraphrased title — the model reworded the real paper. Find the real title and correct the entry.

## Etiquette, and a lesson learned the hard way

While a 12-agent workflow was researching these same APIs, direct calls from the same machine to
arXiv and DBLP started failing:

- arXiv returned `429`, then `200` again once the agents drained — self-inflicted.
- `dblp.org` returned `503 No server is available to handle this request` across *every*
  endpoint including the homepage, and stayed down. The `dblp.uni-trier.de` mirror kept serving
  `200` throughout; `dblp.dagstuhl.de` returned `500`.

Rules that follow:

- **One process, serially.** Never fan out subagents onto the same scholarly host. These services
  are run by universities and nonprofits and they will rate-limit or ban by IP. Ten parallel arXiv
  queries returned 429 ten times.
- **arXiv: 1 request per 3 seconds**, their published policy, applied across all your machines
  collectively. A lockout lasts 5–7 minutes and sends no `Retry-After`. The ban is scoped to
  `export.arxiv.org/api`: `arxiv.org/abs`, `arxiv.org/pdf` and `oaipmh.arxiv.org` keep serving,
  so `curl -o /dev/null -w '%{http_code}' https://arxiv.org/abs/{id}` remains available as a
  200-vs-404 existence check.
- **Send `email=` to Unpaywall and a `mailto` User-Agent to Crossref** — Crossref moves you from
  `x-api-pool: public-array` (1 req/s) to `polite-array` (3 req/s) for free. **Do not bother on
  OpenAlex**: rate-limit headers are byte-identical with and without `mailto=`. Only `api_key=`
  changes anything there.
- **Watch the OpenAlex dollar budget**, not a call count: `x-ratelimit-remaining-usd` against
  `x-ratelimit-limit-usd`. Auditing a 75-entry bibliography with the metered filter form consumed
  about 70% of an anonymous day. The free endpoints make this a non-issue.
- **Know the mirrors.** For DBLP, prefer `dblp.uni-trier.de`.
- **Cache.** Existence verdicts do not change. Write them to JSON and re-check only the failures.
