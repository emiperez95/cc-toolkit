#!/usr/bin/env python3
"""Download the 12 corpus theses from Colibrí.

The skill ships the *measurements* (references/inco-corpus.md, references/corpus.json)
but not the PDFs — they are third-party works, each under its own licence, and they
weigh ~76 MB against the skill's 430 KB. This script fetches them from the handles
recorded in corpus.json, so any figure in the skill can be re-verified with
`scripts/thesis-profile.py`.

Nothing in the skill needs these files. Run it only to re-measure or to add theses.

    python3 scripts/fetch-corpus.py                 # -> ./corpus-pdfs/
    python3 scripts/fetch-corpus.py --out /tmp/x    # elsewhere
    python3 scripts/fetch-corpus.py --only 56087    # a single one

Colibrí (DSpace 4.1) answers 403 on its REST and OAI-PMH endpoints; only the jspui
HTML works, so the bitstream link is scraped from the item page. If that ever breaks,
open the `url` field of corpus.json in a browser and download by hand.
"""

import argparse
import json
import os
import re
import sys
import urllib.error
import urllib.parse
import urllib.request

UA = "informe-tutor/0.1 (corpus re-fetch; +https://github.com/emiperez95/cc-toolkit)"
TIMEOUT = 60

# DSpace renders the bitstream as a relative href ending in .pdf on the item page.
PDF_HREF = re.compile(r'href="([^"]*\.pdf[^"]*)"', re.IGNORECASE)


def get(url):
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    return urllib.request.urlopen(req, timeout=TIMEOUT)


def bitstream_url(item_url):
    """Scrape the item page for its PDF bitstream, returned absolute."""
    html = get(item_url).read().decode("utf-8", "replace")
    hrefs = PDF_HREF.findall(html)
    if not hrefs:
        return None
    # Prefer a real bitstream path over any other .pdf link on the page.
    href = next((h for h in hrefs if "/bitstream/" in h), hrefs[0])
    return urllib.parse.urljoin(item_url, urllib.parse.quote(href, safe="/:%?=&"))


def download(url, dest):
    tmp = dest + ".part"
    with get(url) as r, open(tmp, "wb") as fh:
        while True:
            chunk = r.read(65536)
            if not chunk:
                break
            fh.write(chunk)
    os.replace(tmp, dest)
    return os.path.getsize(dest)


def main():
    here = os.path.dirname(os.path.abspath(__file__))
    default_json = os.path.join(here, "..", "references", "corpus.json")

    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--corpus", default=os.path.normpath(default_json),
                    help="path to corpus.json (default: the skill's own)")
    ap.add_argument("--out", default="corpus-pdfs", help="output directory")
    ap.add_argument("--only", action="append", metavar="ID",
                    help="fetch just this id; repeatable")
    ap.add_argument("--force", action="store_true", help="re-download existing files")
    args = ap.parse_args()

    with open(args.corpus, encoding="utf-8") as fh:
        theses = json.load(fh)

    if args.only:
        wanted = set(args.only)
        theses = [t for t in theses if str(t["id"]) in wanted]
        missing = wanted - {str(t["id"]) for t in theses}
        if missing:
            sys.exit("unknown id(s): %s" % ", ".join(sorted(missing)))

    os.makedirs(args.out, exist_ok=True)
    ok = skipped = failed = 0

    for t in theses:
        tid, url = str(t["id"]), t["url"]
        dest = os.path.join(args.out, "%s.pdf" % tid)

        if os.path.exists(dest) and not args.force:
            print("skip  %s  (already present)" % tid)
            skipped += 1
            continue

        try:
            link = bitstream_url(url)
            if not link:
                print("FAIL  %s  no PDF link on %s" % (tid, url))
                failed += 1
                continue
            size = download(link, dest)
        except (urllib.error.URLError, urllib.error.HTTPError, OSError) as exc:
            print("FAIL  %s  %s: %s" % (tid, type(exc).__name__, exc))
            failed += 1
            continue

        note = "" if t.get("measurable", True) else "   [scanned — no text layer]"
        print("ok    %s  %5.1f MB  %s%s" % (tid, size / 1e6, t["title"][:48], note))
        ok += 1

    print("\n%d downloaded, %d skipped, %d failed -> %s" % (ok, skipped, failed, args.out))

    unmeasurable = [str(t["id"]) for t in theses if not t.get("measurable", True)]
    if unmeasurable:
        print("\nNote: %s are scanned PDFs with no text layer. Every figure the skill "
              "reports excludes them (that is why aggregates say n=10, not n=12). "
              "Recovering them needs Spanish OCR data for tesseract."
              % " and ".join(unmeasurable))

    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
