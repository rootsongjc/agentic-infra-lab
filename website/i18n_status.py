#!/usr/bin/env python3
"""Which pages have a Chinese translation, and which translations are behind their source.

    i18n_status.py                 the table, and a warning for each stale translation
    i18n_status.py --github        the same, with the warnings as GitHub annotations
    i18n_status.py --stamp FILE... record that FILE (a page.zh.md) matches its source now

page.zh.md is the translation of page.md. Its front matter holds `source_hash`, the first
16 hex digits of the sha256 of page.md as it was when the translation was last brought up
to date. When page.md changes, the hashes differ and the translation is reported as
stale. A stale translation is a warning, not a failure: the exit status is 1 only for a
translation without a title or a hash, or without a source.
"""
from __future__ import annotations

import argparse
import hashlib
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
LANGUAGE = "zh"
FRONT = re.compile(r"\A---\n(.*?)\n---\n", re.DOTALL)
CJK = re.compile(r"[\u4e00-\u9fff]")


def digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()[:16]


def front(path: Path) -> dict[str, str]:
    match = FRONT.match(path.read_text(encoding="utf-8"))
    if not match:
        return {}
    pairs = (line.split(":", 1) for line in match.group(1).splitlines() if ":" in line)
    return {key.strip(): value.strip().strip("\"'") for key, value in pairs}


def stamp(path: Path) -> None:
    source = path.with_name(path.name.replace(f".{LANGUAGE}.md", ".md"))
    text = path.read_text(encoding="utf-8")
    new, count = re.subn(r"(?m)^source_hash:.*$", f"source_hash: {digest(source)}", text, count=1)
    if not count or not FRONT.match(text):
        raise SystemExit(f"error: {path} has no source_hash line in its front matter")
    path.write_text(new, encoding="utf-8")
    print(f"{path}: source_hash {digest(source)}")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--github", action="store_true")
    parser.add_argument("--stamp", nargs="+", type=Path, metavar="FILE")
    args = parser.parse_args()
    if args.stamp:
        for path in args.stamp:
            stamp(path)
        return 0

    listed = subprocess.run(["git", "ls-files", "--cached", "--others", "--exclude-standard", "-z", "*.md"],
                            cwd=ROOT, check=True, capture_output=True, text=True).stdout.split("\0")
    tracked = {path for path in listed if (ROOT / path).is_file()}
    suffix = f".{LANGUAGE}.md"
    pages = sorted(p for p in tracked if not p.endswith(suffix) and not p.startswith("website/"))
    translations = {p for p in tracked if p.endswith(suffix) and not p.startswith("website/")}
    errors, stale, rows, done_words, all_words = [], [], [], 0, 0
    for page in pages:
        words = len((ROOT / page).read_text(encoding="utf-8").split())
        all_words += words
        translated = page[:-3] + suffix
        if translated not in translations:
            rows.append((page, words, "English only", ""))
            continue
        translations.discard(translated)
        meta = front(ROOT / translated)
        chars = len(CJK.findall((ROOT / translated).read_text(encoding="utf-8")))
        if not meta.get("title") or not meta.get("source_hash"):
            errors.append(f"{translated}: needs `title` and `source_hash` in its front matter")
            state = "ERROR"
        elif meta["source_hash"] != digest(ROOT / page):
            stale.append((translated, page))
            state = "STALE"
        else:
            state = "up to date"
        done_words += words
        rows.append((page, words, state, f"{chars} Chinese characters"))
    errors += [f"{t}: has no source {t[:-len(suffix)]}.md" for t in sorted(translations)]

    width = max(len(r[0]) for r in rows)
    for page, words, state, note in rows:
        print(f"{page:<{width}}  {words:>6} words  {state:<12} {note}")
    done = sum(1 for r in rows if r[2] != "English only")
    print(f"\n{done} of {len(rows)} pages translated; {done_words} of {all_words} English words "
          f"({100 * done_words // all_words}%); {len(stale)} stale")
    for translated, page in stale:
        text = (f"{translated} is behind {page}: bring the translation up to date, then "
                f"`website/i18n_status.py --stamp {translated}`")
        print(f"::warning file={translated}::{text}" if args.github else f"warning: {text}")
    for error in errors:
        print(f"::error::{error}" if args.github else f"error: {error}", file=sys.stderr)
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
