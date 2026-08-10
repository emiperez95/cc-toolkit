# Source matrix

Every endpoint below was called live. Entries marked *needs key* were confirmed to exist and to
reject unauthenticated calls; entries under "Dead" were confirmed dead, not assumed. Prices and
rate limits are point-in-time measurements from a single verification pass — the *shape* of each
finding holds, but re-check a number before budgeting against it.

`$EM` is your real email address throughout. Send it — it buys the polite pool for free.

## Tier 1 — the workhorses

These five answer the large majority of queries. Reach past them only for a reason.

### OpenAlex — the default

~250M works, ingests Crossref, arXiv, DBLP, PubMed. The one source to learn well — and the one
whose pricing you must know, because **it has been USD-metered since February 2026**.

```bash
# existence probe — FREE, unmetered, best recall
curl -s "https://api.openalex.org/autocomplete/works?q=QUERY"
# by identifier — FREE, unmetered
curl -s "https://api.openalex.org/works/doi:10.1145/3597503.3623301"
# forward citations — $0.0001
curl -sL --get "https://api.openalex.org/works" --data-urlencode "filter=cites:W4394745423"
# topic sweep — $0.001
curl -sL --get "https://api.openalex.org/works" --data-urlencode "filter=title_and_abstract.search:QUERY"
# check the budget
curl -s -D - -o /dev/null "https://api.openalex.org/works/W2582743722" | grep -i x-ratelimit
```

| Call shape | Cost | Anonymous calls/day ($0.10) |
|---|---|---|
| single entity `/works/{id}` | $0 | unlimited |
| `/autocomplete/works` | $0 | unlimited |
| `/works?filter=…` | $0.0001 | ~1000 |
| `/works?filter=*.search:` or `?search=` | $0.001 | ~100 |

A free key at `openalex.org/settings/api` raises the budget to $1.00/day; pass it as the query
param `api_key=`. **`mailto=` no longer affects anything on OpenAlex** — headers were measured
identical with and without. Send it to Crossref and Unpaywall instead, where it still works.

Prefer `filter=title_and_abstract.search:` over bare `?search=`: the latter ranks whole records
and returned 636,462 hits led by *"R: A Language and Environment for Statistical Computing"* for a
query about diagrams and LLMs. Note `cited_by_api_url` is **absent** from records rather than
null, so index it defensively; abstracts come as an inverted index needing reconstruction, which
is fine for triage but not for quoting.

### arXiv — recency and preprints

Days ahead of every index. `https://` only — `http://` returns a 301 that drops your query.

```bash
curl -s "https://export.arxiv.org/api/query?search_query=cat:cs.SE+AND+all:diagram&start=0&max_results=20"
curl -s "https://export.arxiv.org/api/query?id_list=2507.21382"          # ID -> metadata
curl -s "https://oaipmh.arxiv.org/oai?verb=ListRecords&metadataPrefix=arXiv&set=cs&from=2026-07-01&until=2026-07-02"
```

Query prefixes: `ti:` `abs:` `au:` `cat:` `all:`, combined with `AND` / `OR` / `ANDNOT`.
Categories worth knowing: `cs.SE` `cs.AI` `cs.CL` `cs.LG` `cs.PL` `cs.HC`.
**Rate limit: 1 request per 3 seconds.** Respect it; arXiv 429s quickly and recovers slowly.

Two failure modes that look like "no such literature exists":

- **A 429 comes back with an EMPTY BODY.** No error element, no message. A parser that reads the
  feed and finds nothing reports zero results. Check the status code before the body.
- **A quoted phrase silently over-constrains.** The same concept searched as one quoted phrase
  returned 0 results where the terms ANDed separately returned 5. arXiv's phrase matching is not
  the fuzzy behaviour you expect from a web search box — AND the terms, then filter.

Full text as HTML rather than PDF: `https://ar5iv.labs.arxiv.org/html/{id}` (version suffix
optional), which is far cheaper to read than parsing a PDF.

### Crossref — DOI metadata and clean BibTeX

Authoritative for anything with a DOI. **Not** an existence oracle — see `verification.md`.

```bash
curl -s "https://api.crossref.org/works/10.1145/3597503.3623301?mailto=$EM"
curl -sL -H "Accept: application/x-bibtex" "https://doi.org/10.1145/3597503.3623301"
```

The content-negotiation form returns the publisher's own BibTeX — correct venue, pages, series.
Always better than hand-writing an entry.

### DBLP — the curated CS record

Human-curated, no junk, definitive for venue and year. **Use the uni-trier mirror**:
`dblp.org` and `dblp.dagstuhl.de` were both failing when this was written, while uni-trier served
normally.

```bash
curl -s "https://dblp.uni-trier.de/search/publ/api?q=ClarifyGPT&format=json&h=10"
curl -s "https://dblp.uni-trier.de/search/author/api?q=NAME&format=json"
curl -s "https://dblp.uni-trier.de/rec/conf/icse/JainVINPR022.bib"          # citation-grade BibTeX
curl -s "https://dblp.uni-trier.de/search/venue/api?q=software+engineering&format=json"
```

Use DBLP to check the *venue claim*, not just existence — it distinguishes an ICSE main-track
paper from a co-located workshop, which the generalist aggregators blur.

**Venue keys are case-sensitive and fail silently.** `venue:MODELS:` returns 3 hits;
`venue:MoDELS:` returns 54. A wrong-cased key looks like a successful narrow search rather than an
error. Resolve the key through `/search/venue/api` before using it. Titles carry a trailing
period — strip it before comparing. `h` (hits) caps at 1000, default 30; `f` is the offset.

Treat any DBLP 5xx as **unknown**, never as "does not exist".

### Semantic Scholar — by route, not by service

Two routes matter and they behave completely differently:

```bash
# WORKS unauthenticated — explicit 404 when a title does not exist
curl -sL --get "https://api.semanticscholar.org/graph/v1/paper/search/match" \
  --data-urlencode "query=TITLE" --data-urlencode "fields=title,externalIds"
# WORKS unauthenticated — direct lookup by any identifier
curl -s "https://api.semanticscholar.org/graph/v1/paper/DOI:10.1145/3510003.3510203?fields=title,externalIds,openAccessPdf"
# BLOCKED — 429 cold, no prior traffic. A key is not optional here.
curl -s "https://api.semanticscholar.org/graph/v1/paper/search?query=uml"
```

This split is what makes Semantic Scholar useful for verification despite `/paper/search` being
unusable: `/paper/search/match` answers unauthenticated and returns an explicit 404 on a
fabricated title, so a negative is informative rather than ambiguous.

The unauthenticated tier is *1000 req/s shared globally across all anonymous callers*, which is
why it 429s unpredictably. A free key gives 1 req/s that is actually yours. No `x-ratelimit`
headers are returned, so defensive budgeting is impossible — handle the 429.

## Venue proceedings — free full text

| Venue family | Access | Endpoint |
|---|---|---|
| ACL / EMNLP / NAACL / COLING | fully open | `https://aclanthology.org/anthology+abstracts.bib.gz` (~42 MB) — download once, grep locally |
| ICLR / NeurIPS / TMLR + reviews | open | `https://api2.openreview.net/notes/search?term=…` — **`/notes/search` only**; `/notes` is 403-gated |
| ICML / AISTATS (PMLR) | open | `https://proceedings.mlr.press/v{VOL}/assets/bib/bibliography.bib` |
| NeurIPS PDFs | open | `https://papers.nips.cc/paper_files/paper/{YEAR}/file/{HASH}-Paper.pdf` — pre-2022 omits the `-Conference` infix |
| JMLR | open | `https://www.jmlr.org/papers/v{VOL}/` (v27 current) |
| USENIX | fully open | conference site; no key |
| AAAI | open (OJS) | `https://ojs.aaai.org/index.php/AAAI/oai?verb=ListRecords&metadataPrefix=oai_dc&from=YYYY-MM-DD` |
| IJCAI | open | proceedings site |
| ICSE/FSE/ASE/MSR/MODELS/SANER/ICSA | programs open, papers not | `https://conf.researchr.org/…` for the program; the papers themselves live behind ACM/IEEE |

OpenReview rate limits are per-route and tight: **v2 `/notes/search` = 20 req/60s**, **v1
`/notes/search` = 5 req/60s**. v1 429s on the sixth call within a minute. Never batch against v1.

The v2 API wraps every field as `{"value": …}` while v1 returns bare strings, and some notes have
no `title` field at all — a naive parser silently yields `None`. Its `count` caps at 10000; that
is a ceiling, not a total.

## Publisher platforms — use as indexes

For CS these are mostly paywalled, but all of them will confirm a paper exists and hand over an
abstract, which is enough for triage. Get the DOI here, then take it to the access ladder.

| Platform | Free without subscription | API |
|---|---|---|
| ACM DL | landing page, abstract, DOI, full reference list | none public; direct PDF fetch is blocked |
| IEEE Xplore | abstract, DOI, metadata | `https://ieeexploreapi.ieee.org/api/v1/search/articles` — real, needs a key |
| SpringerLink | abstract, DOI | Springer Nature API, free key tier |
| ScienceDirect | abstract, DOI | Elsevier Developer API, institutional key for full text |
| Wiley | abstract, DOI | Wiley TDM API |

### Institutional access — the EZproxy pattern

Many universities, and some national research consortia, put a subscription proxy in front of
exactly these platforms. If you have one, it is the cheapest legitimate route from "this paper
exists" to a PDF. If you do not, skip this section — nothing below is assumed to be available.

The dominant deployment is OCLC EZproxy with host rewriting: **the publisher hostname's dots
become dashes**, and the proxy host is appended.

```
https://{publisher-host-with-dashes}.{your-proxy-host}/{original-path}
```

Find your proxy host on your library's "off-campus access" or "remote access" page; a
`…/login?url=` entry point is the other common giveaway. The rewriting rule is the same wherever
EZproxy is deployed, so once you know the host you can construct a proxied URL for any covered
platform without going through the library portal UI.

**Worked example — Portal Timbó (ANII, Uruguay).** One country's national entitlement, covering
IEEE (all collections), Scopus, Elsevier/ScienceDirect, Springer-Nature, Wiley, JSTOR, SAGE,
OvidSP, Frontiers, Nature, Science, IOPScience. Its proxy host is `proxy.timbo.org.uy`, so:

```
https://www-scopus-com.proxy.timbo.org.uy/
https://ieeexplore-ieee-org.proxy.timbo.org.uy/document/9825762
```

This is an illustration of the pattern, not an entitlement you have. Substitute your own host.

**Any such proxy is *not* curl-able.** EZproxy fronts an SSO handshake — Timbó's terminates at
OAuth2/OIDC on `sso.anii.org.uy` — and the chain ends at an interactive login form. Drive it in a
browser (`claude-in-chrome`, `agent-browser`) with your own credentials, as a manual step at the
*end* of the pipeline, once triage has already decided a paper is worth the effort.

## Discovery and citation graph

| Tool | API | Notes |
|---|---|---|
| Hugging Face Papers | `https://huggingface.co/api/papers/search?q=` | successor to Papers with Code; arXiv ID is nested at `results[i].paper.id`, not top level |
| OpenCitations | COCI / Index v2 | open citation index, no key |
| Inciteful | live | citation-graph exploration |
| Connected Papers | `https://rest.prod.connectedpapers.com/papers-api/graph/0/{s2_id}` | needs `X-Api-Key` |
| Google Scholar | **none** | broadest coverage, but scraping violates ToS. Browser + Scholar alerts only |
| ResearchRabbit / Litmaps / Consensus / SciSpace / Undermind | none public | browser-only |

Semantic Scholar's recommendations endpoint works without a key but drifts badly off-topic — a
program-synthesis seed returned three papers about low-resource *natural* languages. Not usable
for corpus building.

## Other repositories

| Source | Endpoint |
|---|---|
| Zenodo | `https://zenodo.org/api/records?q=&size=` — 30 req limit, honours `retry-after` |
| HAL | `https://api.archives-ouvertes.fr/search/?q=&fl=halId_s,title_s,uri_s,doiId_s` |
| TechRxiv | only via `https://api.figshare.com/v2/articles/search` with `:group: TechRxiv` |
| DataCite | `https://api.datacite.org/dois/10.48550/arxiv.1706.03762` — resolves arXiv/Zenodo/OSF DOIs |
| DOAJ | `https://doaj.org/api/search/articles/{query}` |
| OpenAIRE | `https://api.openaire.eu/search/publications?doi=&format=json` |
| OSF Preprints | live API |

## Non-English queries

Which source you reach for changes when the query is not in English. Compared side by side on the
same Spanish-language queries, the lexical/BM25-style indexes (OpenAlex `*.search:`, arXiv,
DBLP) match almost nothing, because CS metadata is overwhelmingly English and BM25 has no way to
bridge the vocabulary gap. Dense/embedding-backed retrieval degrades far more gracefully on the
same queries, since a translated concept still lands near its English neighbours in the vector
space.

Practical consequence: **translate the query to English before hitting the keyword APIs**, and
keep the original-language phrasing for dense/semantic search and for your own local corpus
search. Do not read a zero-hit BM25 result on a non-English query as evidence of a literature gap.

## Dead — confirmed, do not add back

| Source | What actually happens |
|---|---|
| **Papers with Code** | sunset; `/api/v1/…` returns **200 with Hugging Face HTML** |
| **Open Access Button** | dead on both hostnames |
| **arxiv-sanity-lite** | dead |
| **SSRN, Preprints.org** | no automatable interface |
| **CORE** | unreachable; hangs past 25s even with the sandbox off |
| **ACM/IEEE/Springer direct PDF URLs** | bot-blocked; return HTML, not PDF |
| **Ai2 Asta Paper Finder** | not available without auth |

The Papers with Code failure is the one to internalize: **HTTP 200 does not mean the API works.**
`papers.nips.cc/api/v1/papers` fails identically. Assert the body parses as JSON before believing
a 200.
