#!/usr/bin/env python3
"""
Where this project keeps its papers.

paper-hunt does not invent storage. Papers live wherever the project already puts
them; this module is the single place that knows where that is, so no other script
hard-codes a path.

Resolution order:
    1. .paper-hunt/config.json          explicit, wins
    2. auto-detection                   common layouts, good enough to start
    3. built-in defaults                papers/ notes/ *.bib

Run `python3 config.py --init` to write the detected layout to config.json, then
edit it. Run `python3 config.py --show` to see what is currently in effect.

Config shape (every key optional):

    {
      "library":   [{"path": "papers", "expect_notes": true},
                    {"path": "papers/background", "expect_notes": false}],
      "notes":     {"dir": "notes", "template": "notes/_TEMPLATE.md"},
      "summaries": {"dir": "paper-summaries"},
      "bibliography": {"files": ["refs.bib"], "default": "refs.bib"},
      "trackers":  [{"file": "reading-list.md",
                     "row": "| new | {title} ({year}) | {link} |"}],
      "stem":      "author-year-topic"
    }

`expect_notes: false` marks a collection whose papers deliberately have no
read-note, so the gap report does not list them as problems.
"""

import argparse
import glob
import json
import os
import sys

def _project_root():
    """The project being worked on — never the skill's own directory.

    Plain os.getcwd() is wrong: the docs say to run `python3 scripts/doctor.py`, which
    implies cwd is the skill directory, and then every layout check runs against
    .claude/skills/paper-hunt/ instead of the project. That reported a fully configured
    112-paper corpus as empty and still exited 0.

    Order: explicit env var, then climb out of .claude/ if we are inside the installed
    skill, then walk up for a project marker, then give up and use cwd.
    """
    env = os.environ.get("PAPER_HUNT_ROOT")
    if env:
        return os.path.abspath(os.path.expanduser(env))

    home = os.path.abspath(os.path.expanduser("~"))

    def unusable(path):
        """$HOME and / are never a project. Installed plugins live under ~/.claude/,
        so climbing out of .claude/ from there lands on $HOME — and the layout scan
        would then treat the whole home directory as a paper library."""
        return (not path) or path in (home, os.sep)

    cwd = os.path.abspath(os.getcwd())
    parts = cwd.split(os.sep)
    if ".claude" in parts:                      # inside an installed skill
        above = os.sep.join(parts[:parts.index(".claude")])
        if not unusable(above) and os.path.isdir(above):
            return above

    p = cwd
    while True:
        if not unusable(p):
            for marker in (".paper-hunt", ".git"):
                if os.path.isdir(os.path.join(p, marker)):
                    return p
        parent = os.path.dirname(p)
        if parent == p:
            return cwd
        p = parent


ROOT = _project_root()
CONFIG_PATH = os.path.join(ROOT, ".paper-hunt", "config.json")
INDEX_PATH = os.path.join(ROOT, ".paper-hunt", "corpus-index.json")

# Directory names commonly used for a paper library, most specific first.
LIBRARY_CANDIDATES = ["papers", "pdfs", "literature", "library", "articles", "refs"]
NOTE_CANDIDATES = ["notes", "reading-notes", "paper-notes"]
SUMMARY_CANDIDATES = ["paper-summaries", "summaries", "abstracts"]

DEFAULTS = {
    "library": [{"path": "papers", "expect_notes": True}],
    "notes": {"dir": "notes", "template": None},
    "summaries": {"dir": None},
    "bibliography": {"files": [], "default": None},
    "trackers": [],
    "stem": "author-year-topic",
}


def _isdir(p):
    return os.path.isdir(os.path.join(ROOT, p))


def detect():
    """Guess the layout from what is on disk. Never writes anything."""
    cfg = json.loads(json.dumps(DEFAULTS))

    libs = []
    for name in LIBRARY_CANDIDATES:
        if not _isdir(name):
            continue
        libs.append({"path": name, "expect_notes": True})
        # Sub-collections one level down that contain PDFs of their own.
        base = os.path.join(ROOT, name)
        for sub in sorted(os.listdir(base)):
            subp = os.path.join(base, sub)
            if sub.startswith(".") or not os.path.isdir(subp):
                continue
            if glob.glob(os.path.join(subp, "*.pdf")):
                libs.append({"path": f"{name}/{sub}", "expect_notes": False})
    if libs:
        cfg["library"] = libs

    for name in NOTE_CANDIDATES:
        if _isdir(name):
            cfg["notes"]["dir"] = name
            for tpl in ("_TEMPLATE.md", "TEMPLATE.md", "_template.md"):
                if os.path.exists(os.path.join(ROOT, name, tpl)):
                    cfg["notes"]["template"] = f"{name}/{tpl}"
                    break
            break

    for name in SUMMARY_CANDIDATES:
        if _isdir(name):
            cfg["summaries"]["dir"] = name
            break

    bibs = sorted(os.path.basename(p) for p in glob.glob(os.path.join(ROOT, "*.bib")))
    if bibs:
        cfg["bibliography"]["files"] = bibs
        # Prefer a file whose name suggests it is the inbox for new entries.
        pending = [b for b in bibs if "pending" in b.lower() or "todo" in b.lower()]
        cfg["bibliography"]["default"] = (pending or bibs)[0]

    return cfg


def load():
    """Config in effect: file if present, else detection, always defaults-filled."""
    cfg = detect()
    try:
        with open(CONFIG_PATH, encoding="utf-8") as f:
            user = json.load(f)
    except (OSError, json.JSONDecodeError):
        return cfg
    for k, v in user.items():
        if isinstance(v, dict) and isinstance(cfg.get(k), dict):
            cfg[k].update(v)
        else:
            cfg[k] = v
    return cfg


# --------------------------------------------------------------------------- #
# accessors — the only API other scripts should use
# --------------------------------------------------------------------------- #

def library_dirs(cfg=None):
    cfg = cfg or load()
    return [e["path"] for e in cfg.get("library", []) if e.get("path")]


def expects_notes(path, cfg=None):
    cfg = cfg or load()
    for e in cfg.get("library", []):
        if e.get("path") == path:
            return bool(e.get("expect_notes", True))
    return True


def notes_dir(cfg=None):
    return (cfg or load()).get("notes", {}).get("dir")


def notes_template(cfg=None):
    t = (cfg or load()).get("notes", {}).get("template")
    return os.path.join(ROOT, t) if t else None


def summaries_dir(cfg=None):
    return (cfg or load()).get("summaries", {}).get("dir")


def bib_files(cfg=None):
    return (cfg or load()).get("bibliography", {}).get("files", [])


def default_bib(cfg=None):
    cfg = cfg or load()
    return cfg.get("bibliography", {}).get("default") or (bib_files(cfg) or [None])[0]


def trackers(cfg=None):
    return (cfg or load()).get("trackers", [])


def main():
    p = argparse.ArgumentParser(description=__doc__,
                                formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--init", action="store_true",
                   help="write the detected layout to .paper-hunt/config.json")
    p.add_argument("--show", action="store_true", help="print the config in effect")
    p.add_argument("--force", action="store_true", help="overwrite an existing config")
    args = p.parse_args()

    if args.init:
        if os.path.exists(CONFIG_PATH) and not args.force:
            print(f"{CONFIG_PATH} exists; pass --force to overwrite")
            return 1
        cfg = detect()
        os.makedirs(os.path.dirname(CONFIG_PATH), exist_ok=True)
        with open(CONFIG_PATH, "w", encoding="utf-8") as f:
            json.dump(cfg, f, indent=2)
        print(f"wrote {os.path.relpath(CONFIG_PATH, ROOT)} — review and edit:\n")
        print(json.dumps(cfg, indent=2))
        return 0

    cfg = load()
    src = "config.json" if os.path.exists(CONFIG_PATH) else "auto-detected"
    print(f"# layout in effect ({src}), root={ROOT}\n")
    print(json.dumps(cfg, indent=2))
    missing = [d for d in library_dirs(cfg) if not _isdir(d)]
    if missing:
        print(f"\nwarning: configured but absent: {', '.join(missing)}", file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main())
