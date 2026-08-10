# Access ladder

Getting from "this paper exists" to "the PDF is on disk", legitimately, cheapest rung first.

**Out of scope, permanently:** Sci-Hub, LibGen, and any credential sharing. Not a hedge — the
ladder below reaches most CS papers anyway, because this field posts preprints.

## Rung 0 — get the abstract first

Most triage decisions are made on the abstract, and **a paywalled paper is not an opaque paper**.
Publishers restrict full text; the abstract is nearly always sitting in a metadata API. Fetching a
PDF you will not read costs a request against someone's rate limit, so resolve the abstract, run
triage, and only then decide whether the paper deserves an entitled fetch.

```bash
python3 scripts/get_abstract.py --doi 10.1145/3510003.3510203 --email $EM
python3 scripts/get_abstract.py --bib refs.bib --email $EM --missing-only \
    --proxy $PROXY_HOST
```

`--proxy` is optional and takes your own institution's EZproxy host (see Rung 4). Without it the
script just reports the landing page for whatever it could not resolve.

No single source is enough — measured across seven real DOIs, coverage was **complementary, not
overlapping**:

| Source | Carried |
|---|---|
| OpenAlex `abstract_inverted_index` | the ACM and IEEE records (4/7) |
| Semantic Scholar `?fields=abstract` | a recent Springer SoSyM paper OpenAlex had nothing for |
| Crossref `message.abstract` | the Wiley record (JATS XML, strip the tags) |
| arXiv | anything with a preprint — abstract *and* full text |

Five of seven resolved, including `oa_status: closed` ACM and IEEE papers with complete abstracts.
So the script cascades and reports which source answered.

Two things to know. OpenAlex stores the abstract as an inverted index (`{word: [positions]}`) that
must be reconstructed; word order comes back exact but original punctuation spacing does not, so
it is fine for triage and **must never be pasted into the document you are writing as a
quotation**. And when the cascade comes up empty, check `oa_status` before routing: anything
`green`/`gold`/`hybrid`/`bronze` has a free copy somewhere and belongs on the ladder below, not at
an entitlement proxy.

Landing-page scraping is the obvious next fallback and largely does not work — Springer answers
`curl` with a JavaScript "Client Challenge" wall. That rung needs a real browser.

## Rung 1 — arXiv

Most CS and nearly all AI/ML work of the last decade is on arXiv. Check the identifier first:

```bash
curl -s "https://api.openalex.org/works/doi:$DOI?mailto=$EM" \
  | python3 -c "import json,sys; d=json.load(sys.stdin); print(d.get('ids',{}).get('doi'), d['open_access'])"
# or straight from Semantic Scholar, which exposes externalIds.ArXiv even when it has no PDF
curl -s "https://api.semanticscholar.org/graph/v1/paper/DOI:$DOI?fields=externalIds,openAccessPdf"
```

Then:

```bash
curl -sL -o paper.pdf -A "paper-hunt/0.1" "https://arxiv.org/pdf/2507.21382"
```

For reading rather than archiving, prefer the HTML: `https://ar5iv.labs.arxiv.org/html/{id}`.
No PDF parsing, and it renders LaTeX properly.

## Rung 2 — OA resolvers

Both take a DOI and return a legal PDF URL. They usually agree; run OpenAlex first since it is
already in the pipeline.

```bash
curl -s -A "paper-hunt (mailto:$EM)" "https://api.openalex.org/works/doi:$DOI?mailto=$EM" \
  | python3 -c "import json,sys; d=json.load(sys.stdin); b=d.get('best_oa_location') or {}; print(d['open_access']['oa_status'], b.get('pdf_url'))"

curl -s "https://api.unpaywall.org/v2/$DOI?email=$EM" \
  | python3 -c "import json,sys; d=json.load(sys.stdin); b=d.get('best_oa_location') or {}; print(d['is_oa'], b.get('url_for_pdf'))"
```

`oa_status` values: `gold` (published OA), `green` (repository copy), `hybrid`, `bronze` (free to
read, no license), `closed`. Anything but `closed` means a legal copy exists somewhere.

Gold OA does happen at closed-seeming venues — an ICSE paper resolved to a `dl.acm.org` PDF that
downloads without a subscription, because the authors paid for OA.

## Rung 3 — repositories and author copies

- **OpenAIRE**: `https://api.openaire.eu/search/publications?doi=$DOI&format=json`
- **DOAJ** for journal articles, **Zenodo** and **HAL** for deposited copies
- **Institutional repositories** — most universities mandate deposit; search the author's
  institution
- **Author pages and lab sites** — in SE and ML, the author's own PDF is very often the fastest
  path, and it is entirely legitimate
- **ResearchGate / Academia.edu** — copies are frequently posted without checking the publisher
  agreement. Treat as a last resort and prefer any other rung.

## Rung 4 — institutional entitlement

Only applies if you actually have an entitlement. Most universities and many national research
consortia front publishers with an EZproxy, and the URL pattern is mechanical: take the publisher
host, replace every dot with a dash, and append your proxy host as a suffix domain.

```
https://{publisher-host-with-dots-replaced-by-dashes}.{your-proxy-host}/{path}
```

**Worked example** — Portal Timbó, the national consortium proxy run by ANII in Uruguay. This is
one institution's entitlement, shown only to make the pattern concrete; substitute your own proxy
host and your own library's coverage list. Timbó covers IEEE all collections, Scopus,
ScienceDirect, Springer-Nature, Wiley, JSTOR, SAGE, Frontiers, Nature, Science, IOPScience.

```
https://{host-with-dots-replaced-by-dashes}.proxy.timbo.org.uy/{path}
https://ieeexplore-ieee-org.proxy.timbo.org.uy/document/9825762
```

Timbó is EZproxy fronting OAuth2/OIDC at `sso.anii.org.uy`; most institutional proxies sit in
front of some SSO the same way. **Never attempt this with curl** — the chain ends at an
interactive login form, and a scripted attempt just produces a login page that looks like a
failure. Hand off to a browser tool driven by the researcher's own credentials, in their own
session.

This is a manual rung. Reach it only after triage says the paper is worth it.

## Rung 5 — ask

Emailing the author works far more often than people expect, especially for recent work, and
costs one message. For a paper that matters to the argument, it beats giving up.

## Verifying what you downloaded

Publishers return paywall pages with HTTP 200 as often as with 403, and they are large enough
that a size check proves nothing. Measured:

| | arXiv PDF | ScienceDirect paywall |
|---|---|---|
| status | 200 | 403 |
| content-type | `application/pdf` | `text/html; charset=UTF-8` |
| first 5 bytes | `255044462d` (`%PDF-`) | `3c21444f43` (`<!DOC`) |
| size | 1.2 MB | 1.2 MB |

Size is useless. Check the magic bytes:

```bash
curl -sL -o out.pdf -w "%{http_code} %{content_type}\n" -A "paper-hunt/0.1" "$URL"
head -c 5 out.pdf | xxd -p     # must be 255044462d
```

Then confirm it is the *right* paper — a correct PDF of the wrong article is the failure mode
that survives every mechanical check:

```bash
python3 -c "
import fitz, sys
doc = fitz.open('out.pdf')
print('pages:', doc.page_count)
print('first page:', repr(doc[0].get_text()[:200]))"
```

Compare that first-page text against the title you were looking for. On the run that produced
this file, `https://arxiv.org/pdf/2507.21382` came back as 23 pages opening with *"MAAD: Automate
Software Architecture Design…"* — matching the expected title, which is what makes the download
trustworthy.

## Etiquette

Identify yourself on every request (`mailto=`, `email=`, a real `User-Agent`). Fetch each PDF
once and cache it. Never parallelize downloads against one host. Bulk needs — a whole venue, a
whole year — go through the bulk endpoints in `sources.md`, not a download loop.
