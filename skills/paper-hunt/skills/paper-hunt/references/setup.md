# Setup

Run this first, in any project, before anything else — **from the project directory, not from the
skill directory**:

```bash
# installed as a plugin (marketplace)
SKILL="${CLAUDE_PLUGIN_ROOT}/skills/paper-hunt"

# or vendored into a single repo
SKILL=".claude/skills/paper-hunt"

python3 "$SKILL/scripts/doctor.py" --network
```

It reports what works, what does not, and the exact command to fix each gap. Exit code is 0 when
everything *required* is present — and the only hard requirement is Python 3.9+.

## Where the scripts think they are

Every command in these docs writes `scripts/x.py` for brevity. Call it by full path — `$SKILL/scripts/x.py`
— **and leave your shell in the project you are working on.** The scripts resolve the *project* root
from the current working directory, not from where the script file lives, in this order:

1. `PAPER_HUNT_ROOT` if set — use this when driving a project from outside it
2. the directory above `.claude/`, when the *working directory* is inside a vendored skill
3. the nearest ancestor containing `.paper-hunt/` or `.git/`
4. the current directory

The first line of `doctor.py` output is the root it settled on. If a fully-populated project reports
an empty library, that line is why — check it before anything else. This is not hypothetical: a
configured 112-paper library once reported as empty **and still exited 0**, because the working
directory was the skill's own folder rather than the project.

### The plugin case, specifically

A marketplace-installed plugin lives under `~/.claude/plugins/…`. That path contains `.claude`, so
rule 2 is actively dangerous there — `cd`-ing into the installed skill and running a script makes it
climb out of `.claude/` and land on **your home directory**, then scan `~` for `papers/`, `notes/`
and `*.bib`. Worse, `doctor.py` only flags the root as wrong when `.claude` survives *in* the
resolved path, so a home-directory root passes its check silently.

Two habits make this a non-issue:

- Never `cd` into the skill. Stay in the project and invoke by absolute path.
- When the root line still looks wrong, state it outright:

```bash
PAPER_HUNT_ROOT=/path/to/project python3 "$SKILL/scripts/doctor.py"
```

Vendored installs (`.claude/skills/paper-hunt` inside the project itself) are the case rule 2 was
written for and behave correctly.

## Nothing here is mandatory except Python

Every dependency buys one capability, and its absence disables exactly that capability rather than
breaking the tool. Install what the work needs:

| Component | Buys | Without it |
|---|---|---|
| Python 3.9+ | everything | nothing runs |
| PyMuPDF | reading identifiers out of PDF text; verifying a download is the right paper | identifiers come only from notes/bib; downloads checked by magic bytes alone |
| numpy | dense vector search | lexical + facets still work |
| ollama + an embedding model | dense vector search | lexical + facets still work |
| network | new lookups, verification, downloads | the corpus index, search and facets all still work offline |

```bash
pip install pymupdf numpy
```

No API key is needed anywhere. `OPENALEX_API_KEY` is optional and only raises a daily budget; see
the metering table in `sources.md`.

## Local embeddings, no service

Dense search runs entirely on the local machine through [ollama](https://ollama.com). There is no
API key, no account, and nothing leaves the host.

**macOS:**

```bash
brew install ollama          # or https://ollama.com/download
ollama serve                 # daemon on localhost:11434
```

**Linux:**

```bash
curl -fsSL https://ollama.com/install.sh | sh    # installs and enables a systemd service
systemctl status ollama                          # usually already running
```

The install script registers `ollama` as a systemd service and starts it, so on most Linux boxes the
daemon is already up and a manual `ollama serve` fails with *address already in use*. That error
means success, not failure — check `systemctl status ollama` before trying to fix anything. On a
host without systemd (containers, WSL), run `ollama serve` yourself.

`doctor.py` prints `brew install ollama` as its remedy hint for a missing binary regardless of
platform; on Linux substitute the install-script line above.

Then, on either platform:

```bash
ollama pull bge-m3           # 1.2 GB · 1024 dims · multilingual
```

`bge-m3` is the default because it is multilingual — it answers a Spanish query against an English
corpus, which a monolingual model cannot. `nomic-embed-text` (274 MB) is a lighter alternative, and
`mxbai-embed-large` is also recognised; override with `PAPER_HUNT_EMBED_MODEL`.

Roughly 50 seconds for ~110 papers, measured on an Apple Silicon laptop.

**Remote or non-default daemon:** the scripts read `OLLAMA_HOST` and use it as a URL prefix, so it
must include the scheme — `OLLAMA_HOST=http://10.0.0.5:11434`. ollama's own CLI accepts a bare
`host:port`, and that form will not work here.

## First run in a new project

```bash
# 1. tell it where the papers live (or let it guess)
python3 scripts/config.py --show      # what auto-detection found
python3 scripts/config.py --init      # write it to .paper-hunt/config.json, then edit

# 2. build the index of what you already have
python3 scripts/index_corpus.py --build --email you@x.tld

# 3. attach subject metadata — free, and unlocks facets and the coverage map
python3 scripts/index_corpus.py --enrich --email you@x.tld

# 4. optional: local vectors for semantic search
python3 scripts/search_corpus.py --embed

# 5. confirm
python3 scripts/doctor.py
python3 scripts/index_corpus.py --stats
```

Steps 2 and 3 are safe to re-run at any time — `--build` carries enrichment forward rather than
discarding it, and step 2 is offline-capable with `--offline`.

## Layout detection

`config.py` looks for the usual directory names (`papers/`, `pdfs/`, `literature/`, `library/`,
`articles/`, `refs/`), any sub-directory of those containing PDFs, a notes directory and its
template, a summaries directory, and `*.bib` at the repo root — preferring a bib whose name suggests
it is the inbox for new entries.

Write a config only for what detection cannot know. In practice that is `trackers` — a project's own
status file and its row format — and `expect_notes: false` on collections that deliberately carry no
read-notes.

Every key is optional. A filled-in example to copy and edit:

```json
{
  "library":   [{"path": "papers", "expect_notes": true},
                {"path": "papers/background", "expect_notes": false}],
  "notes":     {"dir": "notes", "template": "notes/_TEMPLATE.md"},
  "summaries": {"dir": "paper-summaries"},
  "bibliography": {"files": ["refs.bib", "refs-pending.bib"], "default": "refs-pending.bib"},
  "trackers":  [{"file": "reading-list.md",
                 "row": "| P0 | — | {title} ({year}) | {link} |"}],
  "stem":      "author-year-topic"
}
```

Here `papers/background` is a second collection held for reference only — `expect_notes: false` keeps
its papers out of the gap report instead of listing them as missing read-notes. Any tier or category
vocabulary you use for triage is your own; the config cares only about paths and row formats.

## Generated files

Everything under `.paper-hunt/` is derived and safe to delete:

| File | Rebuild | Commit it? |
|---|---|---|
| `config.json` | hand-written | yes — it is a real decision |
| `corpus-index.json` | ~6s, offline | yes — small, text, and a useful snapshot of corpus state |
| `embeddings.npy` | ~50s, needs ollama | **no** — binary churn; gitignore it |
| `embeddings.json` | with the above | optional; records the model used |

The rebuild cost is the point. An index that is expensive to regenerate becomes one nobody dares
touch, and then it silently goes stale — which is exactly how the corpus search this skill grew out
of died the first time.
