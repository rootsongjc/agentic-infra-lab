#!/usr/bin/env python3
"""Which pages have a Chinese translation, and which translations are behind their source.

    i18n_status.py                 the table, and a warning for each stale translation
    i18n_status.py --github        the same, with the warnings as GitHub annotations
    i18n_status.py --stamp FILE... record that FILE (a page.zh.md) matches its source now

page.zh.md is the translation of page.md. The translation_hashes.json manifest records
the first 16 hex digits of the SHA-256 of each English source at the last translation
update. When page.md changes, the translation is reported as stale. Missing titles,
hashes and source pages fail the check.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
MANIFEST = ROOT / "website" / "translation_hashes.json"
SUFFIX = ".zh.md"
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


def read_hashes() -> dict[str, str]:
    try:
        hashes = json.loads(MANIFEST.read_text(encoding="utf-8"))
    except (OSError, ValueError) as error:
        raise SystemExit(f"error: cannot read {MANIFEST.name}: {error}") from error
    if not isinstance(hashes, dict) or any(
        not isinstance(value, str) or not re.fullmatch(r"[0-9a-f]{16}", value)
        for value in hashes.values()
    ):
        raise SystemExit(f"error: {MANIFEST.name} must map translation paths to 16-digit hex hashes")
    return hashes


def stamp(paths: list[Path], hashes: dict[str, str]) -> None:
    updates = {}
    for path in paths:
        resolved = path.resolve()
        if not resolved.is_relative_to(ROOT):
            raise SystemExit(f"error: {path} is outside the repository")
        translated = resolved.relative_to(ROOT).as_posix()
        if not translated.endswith(SUFFIX) or translated.startswith("website/") or not resolved.is_file():
            raise SystemExit(f"error: {path} is not a translation checked by CI")
        if not front(resolved).get("title"):
            raise SystemExit(f"error: {path} needs `title` in its front matter")
        source = ROOT / (translated.removesuffix(SUFFIX) + ".md")
        if not source.is_file():
            raise SystemExit(f"error: {path} has no source {source.relative_to(ROOT)}")
        updates[translated] = digest(source)
    hashes.update(updates)
    MANIFEST.write_text(json.dumps(hashes, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    for path, value in updates.items():
        print(f"{path}: recorded {value} in {MANIFEST.name}")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--github", action="store_true")
    parser.add_argument("--stamp", nargs="+", type=Path, metavar="FILE")
    args = parser.parse_args()
    hashes = read_hashes()
    if args.stamp:
        stamp(args.stamp, hashes)
        return 0

    listed = subprocess.run(["git", "ls-files", "--cached", "--others", "--exclude-standard", "-z", "*.md"],
                            cwd=ROOT, check=True, capture_output=True, text=True).stdout.split("\0")
    tracked = {path for path in listed if (ROOT / path).is_file()}
    suffix = SUFFIX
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
        if not meta.get("title"):
            errors.append(f"{translated}: needs `title` in its front matter")
        if translated not in hashes:
            errors.append(f"{translated}: missing from {MANIFEST.name}; run --stamp {translated}")
        if not meta.get("title") or translated not in hashes:
            state = "ERROR"
        elif hashes[translated] != digest(ROOT / page):
            stale.append((translated, page))
            state = "STALE"
        else:
            state = "up to date"
        done_words += words
        rows.append((page, words, state, f"{chars} Chinese characters"))
    errors += [f"{t}: has no source {t[:-len(suffix)]}.md" for t in sorted(translations)]

    width = max((len(r[0]) for r in rows), default=0)
    for page, words, state, note in rows:
        print(f"{page:<{width}}  {words:>6} words  {state:<12} {note}")
    done = sum(1 for r in rows if r[2] != "English only")
    coverage = 100 * done_words // all_words if all_words else 0
    print(f"\n{done} of {len(rows)} pages translated; {done_words} of {all_words} English words "
          f"({coverage}%); {len(stale)} stale")
    for translated, page in stale:
        text = (f"{translated} is behind {page}: bring the translation up to date, then "
                f"`website/i18n_status.py --stamp {translated}`")
        print(f"::warning file={translated}::{text}" if args.github else f"warning: {text}")
    for error in errors:
        print(f"::error::{error}" if args.github else f"error: {error}", file=sys.stderr)
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
