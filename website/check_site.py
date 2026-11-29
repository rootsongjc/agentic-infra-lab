#!/usr/bin/env python3
"""Search a built public site, or the live one, for what must not be published.

    check_site.py SITE_DIR --rules website/public.yml
    check_site.py SITE_DIR --rules website/public.yml --live https://example.pages.dev/

Without --live: every text file under SITE_DIR is searched with the `forbidden` patterns
of the rules file and for the repository's address, and the pages under `exclude_pages`
must be absent. With --live: the same pages are fetched from the address and searched as
served, each must be byte for byte what was built (Cloudflare's analytics script apart),
and the excluded pages must answer
404. Exit status 1 on any finding. Matches are printed; they are not secrets, a pattern
for a key's shape excepted, whose match is not printed.
"""
from __future__ import annotations

import argparse
import re
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

import yaml

TEXT = {".html", ".json", ".xml", ".txt", ".js", ".css"}
AGENT = "agentic-infra-lab-docs-check/1.0"
SECRET_SHAPES = ("sk-", "JQQJ99")
# Cloudflare Web Analytics, when it is on for the zone of a custom domain, adds this one
# script to every HTML page it serves. It is taken out before a page is compared with
# what was built, and counted.
BEACON = re.compile(rb'<script\b[^>]*\bsrc="https://static\.cloudflareinsights\.com/beacon\.min\.js[^"]*"[^>]*></script>\n?')


def patterns(rules: dict, root: Path) -> list[re.Pattern]:
    found = [re.compile(p, re.IGNORECASE) for p in rules.get("forbidden") or []]
    if not rules.get("repository_links"):
        config = (root / "mkdocs.yml").read_text(encoding="utf-8")
        repo = re.search(r"^repo_url:\s*https?://(\S+)", config, re.MULTILINE)
        if repo:
            found.append(re.compile(re.escape(repo.group(1).rstrip("/"))))
    return found


def search(name: str, text: str, pats: list[re.Pattern]) -> list[str]:
    hits = []
    for pat in pats:
        m = pat.search(text)
        if m:
            shown = "(not shown)" if any(s in pat.pattern for s in SECRET_SHAPES) else repr(m.group(0))
            hits.append(f"{name}: /{pat.pattern}/ matched {shown}")
    return hits


def fetch(url: str) -> tuple[int, bytes]:
    request = urllib.request.Request(url, headers={"User-Agent": AGENT})
    last: Exception | None = None
    for _attempt in range(4):
        try:
            try:
                with urllib.request.urlopen(request, timeout=40) as answer:
                    return answer.status, answer.read()
            except urllib.error.HTTPError as error:
                return error.code, error.read()
        except OSError as error:  # a dropped or stalled connection: once more
            last = error
            time.sleep(2)
    raise SystemExit(f"error: {url}: {last}")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("site", type=Path)
    parser.add_argument("--rules", type=Path, required=True)
    parser.add_argument("--live", action="append", default=[], metavar="URL")
    args = parser.parse_args()

    rules = yaml.safe_load(args.rules.read_text(encoding="utf-8")) or {}
    pats = patterns(rules, args.rules.resolve().parent.parent)
    if not pats:
        raise SystemExit("error: no pattern to search for; refusing to call that a pass")
    excluded = [re.sub(r"\.md$", "/", page) for page in rules.get("exclude_pages") or []]
    files = sorted(
        p for p in args.site.rglob("*")
        if p.is_file() and p.suffix in TEXT and p.relative_to(args.site).parts[0] != "assets")
    if not (args.site / "index.html").is_file() or len(files) < 10:
        raise SystemExit(f"error: {args.site} does not look like the built site")

    problems = []
    for path in files:
        rel = path.relative_to(args.site).as_posix()
        problems += search(rel, path.read_text(encoding="utf-8", errors="replace"), pats)
    languages = [""] + sorted(
        d.name + "/" for d in args.site.iterdir()
        if d.is_dir() and re.fullmatch(r"[a-z]{2}(-[A-Za-z]+)?", d.name) and (d / "index.html").is_file())
    excluded = [language + page for language in languages for page in excluded]
    for page in excluded:
        if (args.site / page).exists():
            problems.append(f"{page}: is excluded from a public build but was built")
    print(f"{args.site}: {len(files)} text files in {len(languages)} language(s), {len(pats)} patterns, "
          f"{len(excluded)} excluded page(s) absent" if not problems else f"{args.site}: PROBLEMS")

    for base in args.live:
        base = base.rstrip("/") + "/"
        before, beacons = len(problems), 0
        for path in files:
            rel = path.relative_to(args.site).as_posix()
            # The error page is what a path that does not exist answers with.
            missing = rel == "404.html"
            url = base + ("no-such-page/" if missing else re.sub(r"(^|/)index\.html$", r"\1", rel))
            status, body = fetch(url)
            if status != (404 if missing else 200):
                problems.append(f"{url}: HTTP {status}")
                continue
            problems += search(url, body.decode("utf-8", errors="replace"), pats)
            body, added = BEACON.subn(b"", body)
            beacons += added
            built = path.read_bytes()
            if body != built and body != BEACON.sub(b"", built):
                problems.append(f"{url}: is not what was built")
        for page in excluded:
            for url in (base + page, base + page.rstrip("/") + ".md"):
                status, body = fetch(url)
                if status != 404:
                    problems.append(f"{url}: HTTP {status}, expected 404")
                problems += search(url, body.decode("utf-8", errors="replace"), pats)
        if len(problems) == before:
            print(f"{base}: {len(files)} pages fetched, each as built, no forbidden string; "
                  f"{len(excluded)} excluded page(s) answer 404"
                  + (f"; Cloudflare's analytics script added to {beacons} page(s)" if beacons else ""))

    for line in problems:
        print("  " + line, file=sys.stderr)
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
