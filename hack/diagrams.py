#!/usr/bin/env python3
"""Export the draw.io diagrams of the documentation, and check that the exports are current.

    diagrams.py export [--force] [NAME ...]   re-export what changed (needs draw.io desktop)
    diagrams.py check                         no draw.io needed; what CI runs

The sources are docs/assets/diagrams/*.drawio. A file with one page gives NAME.svg; a file
with several gives NAME.svg for the page named "en" and NAME-<page>.svg for every other
page (NAME-zh.svg for the page "zh"). docs/assets/diagrams/exports.json records, for each
source, its sha256 and the sha256 of each export made from it.

`export` skips a source whose hash is the recorded one, so an unchanged diagram is never
rewritten: a newer draw.io may write the same picture with other bytes, and that must not
churn in git. `check` fails when a source differs from its recorded hash (edited and not
re-exported), when an export is missing or differs from its recorded hash (edited by
hand), or when an export holds something a page must not: an HTML label, which is text no
search finds and no SVG library draws, or a reference to a file outside itself.

The draw.io binary is $DRAWIO, or `drawio`, or the macOS application. Its command line
does not always exit after writing the file, so each export is given a time limit and
stopped once the file is complete.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DIAGRAMS = ROOT / "docs" / "assets" / "diagrams"
RECORD = DIAGRAMS / "exports.json"
MAC_APP = "/Applications/draw.io.app/Contents/MacOS/draw.io"
TIME_LIMIT = 120
DEFAULT_PAGE = "en"
PAGE = re.compile(r"<diagram\b[^>]*\bname=\"([^\"]*)\"")
# draw.io writes both a plain colour attribute and a light-dark() style; with the light
# theme the style says nothing new, and without it the file is the same in every viewer.
ADAPTIVE = re.compile(r' style="[^"]*light-dark\([^"]*"')
ROOT_STYLE = re.compile(r'(<svg\b[^>]*?) style="[^"]*"')
FORBIDDEN_IN_EXPORT = (
    (re.compile(r"<foreignObject\b"), "an HTML label (set html=0 on the cell)"),
    (re.compile(r"light-dark\("), "a colour that follows the reader's theme"),
    (re.compile(r'(?:href|src)="(?!data:|#)[^"]*"'), "a reference to something outside the file"),
)


def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def outputs(source: Path) -> list[tuple[int, str]]:
    """(1-based page index, export file name) for every page of a source."""
    pages = PAGE.findall(source.read_text(encoding="utf-8"))
    if not pages:
        raise SystemExit(f"error: {source.name} has no page")
    if len(pages) == 1:
        return [(1, f"{source.stem}.svg")]
    names = [(i + 1, f"{source.stem}.svg" if page == DEFAULT_PAGE else f"{source.stem}-{page}.svg")
             for i, page in enumerate(pages)]
    if len({name for _, name in names}) != len(names) or not all(re.fullmatch(r"[a-z0-9-]+", p) for p in pages):
        raise SystemExit(f"error: {source.name}: page names must be distinct, lower case, and one of them "
                         f"'{DEFAULT_PAGE}'; found {pages}")
    return names


def drawio() -> str:
    for candidate in (os.environ.get("DRAWIO"), shutil.which("drawio"), shutil.which("draw.io"), MAC_APP):
        if candidate and (shutil.which(candidate) or Path(candidate).is_file()):
            return candidate
    raise SystemExit("error: draw.io desktop is not installed (https://www.drawio.com); set DRAWIO to its "
                     "binary. `make diagrams-check` needs none.")


def export_page(binary: str, source: Path, page: int, target: Path) -> None:
    scratch = target.with_suffix(".tmp.svg")
    scratch.unlink(missing_ok=True)
    process = subprocess.Popen(
        [binary, "--export", "--format", "svg", "--svg-theme", "light", "--border", "0",
         "--page-index", str(page), "--output", str(scratch), str(source)],
        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    started, size = time.monotonic(), -1
    try:
        while process.poll() is None and time.monotonic() - started < TIME_LIMIT:
            time.sleep(0.4)
            now = scratch.stat().st_size if scratch.exists() else -1
            if now > 0 and now == size and scratch.read_bytes().rstrip().endswith(b"</svg>"):
                break
            size = now
    finally:
        if process.poll() is None:
            process.terminate()
            try:
                process.wait(10)
            except subprocess.TimeoutExpired:
                process.kill()
    if not scratch.exists() or not scratch.read_bytes().rstrip().endswith(b"</svg>"):
        scratch.unlink(missing_ok=True)
        raise SystemExit(f"error: draw.io did not write {target.name} from {source.name}")
    text = scratch.read_text(encoding="utf-8")
    scratch.unlink()
    text = ADAPTIVE.sub("", text)
    text = ROOT_STYLE.sub(r"\1", text, count=1)
    target.write_text(text if text.endswith("\n") else text + "\n", encoding="utf-8")


def sources() -> list[Path]:
    return sorted(DIAGRAMS.glob("*.drawio"))


def load() -> dict:
    return json.loads(RECORD.read_text(encoding="utf-8")) if RECORD.is_file() else {}


def cmd_export(names: list[str], force: bool) -> int:
    record, binary, done = load(), None, 0
    wanted = {n.removesuffix(".drawio") for n in names}
    unknown = wanted - {s.stem for s in sources()}
    if unknown:
        raise SystemExit(f"error: no such diagram: {', '.join(sorted(unknown))}")
    for source in sources():
        if wanted and source.stem not in wanted:
            continue
        entry, digest, targets = record.get(source.name, {}), sha(source), outputs(source)
        current = (entry.get("sha256") == digest and set(entry.get("exports", {})) == {n for _, n in targets}
                   and all((DIAGRAMS / n).is_file() for _, n in targets))
        if current and not force:
            continue
        binary = binary or drawio()
        for page, name in targets:
            export_page(binary, source, page, DIAGRAMS / name)
            print(f"exported {name}")
        for stale in set(entry.get("exports", {})) - {n for _, n in targets}:
            (DIAGRAMS / stale).unlink(missing_ok=True)
        record[source.name] = {"sha256": digest, "exports": {n: sha(DIAGRAMS / n) for _, n in targets}}
        done += 1
    for gone in set(record) - {s.name for s in sources()}:
        for stale in record.pop(gone).get("exports", {}):
            (DIAGRAMS / stale).unlink(missing_ok=True)
    RECORD.write_text(json.dumps(record, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(f"{done} diagram(s) exported, {len(sources()) - done} unchanged" if not wanted else f"{done} diagram(s) exported")
    return cmd_check()


def cmd_check() -> int:
    record, problems, exports = load(), [], set()
    for source in sources():
        entry = record.get(source.name)
        if not entry:
            problems.append(f"{source.name}: never exported")
            continue
        if entry.get("sha256") != sha(source):
            problems.append(f"{source.name}: changed since its export")
        targets = {name for _, name in outputs(source)}
        if targets != set(entry.get("exports", {})):
            problems.append(f"{source.name}: its pages give {sorted(targets)}, the record has {sorted(entry.get('exports', {}))}")
        for name, digest in entry.get("exports", {}).items():
            exports.add(name)
            path = DIAGRAMS / name
            if not path.is_file():
                problems.append(f"{name}: missing")
                continue
            if sha(path) != digest:
                problems.append(f"{name}: is not the file that was exported from {source.name}")
            text = path.read_text(encoding="utf-8")
            problems += [f"{name}: contains {what}" for pattern, what in FORBIDDEN_IN_EXPORT if pattern.search(text)]
    problems += [f"exports.json: {name} has no source" for name in sorted(set(record) - {s.name for s in sources()})]
    problems += [f"{path.name}: an image without a source in exports.json"
                 for path in sorted(DIAGRAMS.glob("*.svg")) if path.name not in exports]
    for line in problems:
        print(f"  {line}", file=sys.stderr)
    if problems:
        print("diagrams: not up to date. Run `make diagrams` (needs draw.io desktop) and commit the result.",
              file=sys.stderr)
        return 1
    print(f"diagrams: {len(sources())} source(s), {len(exports)} export(s), all up to date")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    commands = parser.add_subparsers(dest="command", required=True)
    export = commands.add_parser("export")
    export.add_argument("names", nargs="*", metavar="NAME")
    export.add_argument("--force", action="store_true", help="also re-export unchanged sources")
    commands.add_parser("check")
    args = parser.parse_args()
    return cmd_export(args.names, args.force) if args.command == "export" else cmd_check()


if __name__ == "__main__":
    sys.exit(main())
