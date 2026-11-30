#!/usr/bin/env python3
"""Search a built public site, or the live one, for what must not be published.

    check_site.py SITE_DIR --rules website/public.yml
    check_site.py SITE_DIR --rules website/public.yml --live https://example.pages.dev/

Without --live: every text file under SITE_DIR, and the text inside every diagram (an SVG
without the logos embedded in it), is searched with the `forbidden` patterns of the rules
file and for the repository's address, and the pages under `exclude_pages`
must be absent. With --live: the same pages are fetched from the address and searched as
served, each must be byte for byte what was built (apart from what Cloudflare's proxy is known
to do on a custom domain: it adds the analytics script and removes the e-mail opt-out
comment markers), and the excluded pages must answer 404. The fetches go through the proxy of the standard environment variables, if set;
each has a timeout and a few tries, progress is printed, and one address is given up
after --time-limit seconds, as a failure. A page that differs is shown with its sizes
and the first differing bytes. Exit status 1 on any finding. Matches are printed; they are not secrets, a pattern
for a key's shape excepted, whose match is not printed.
"""
from __future__ import annotations

import argparse
import concurrent.futures
import html
import re
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

import yaml

TEXT = {".html", ".json", ".xml", ".txt", ".js", ".css", ".svg"}
# A diagram is searched as its labels: the logos embedded in it as data: URIs are images,
# not text, and character references are resolved so that nothing hides behind them.
EMBEDDED = re.compile(r"data:[a-z]+/[a-z0-9.+-]+[;,][^\"')\s]*", re.IGNORECASE)
AGENT = "agentic-infra-lab-docs-check/1.0"
TIMEOUT, ATTEMPTS, WORKERS = 15, 3, 8
SECRET_SHAPES = ("sk-", "JQQJ99")
# Cloudflare Web Analytics, when it is on for the zone of a custom domain, adds this one
# script to every HTML page it serves. It is taken out before a page is compared with
# what was built, and counted.
BEACON = re.compile(rb'<script\b[^>]*\bsrc="https://static\.cloudflareinsights\.com/beacon\.min\.js[^"]*"[^>]*></script>\n?')
# The pages opt out of Cloudflare's e-mail address obfuscation with these comment markers
# (hooks.py). The proxy of a custom domain obeys them and removes them from the page it
# serves; the pages.dev address serves them as built.
EMAIL_OFF = re.compile(rb"<!--/?email_off-->")


def patterns(rules: dict, root: Path) -> list[re.Pattern]:
    found = [re.compile(p, re.IGNORECASE) for p in rules.get("forbidden") or []]
    if not rules.get("repository_links"):
        config = (root / "mkdocs.yml").read_text(encoding="utf-8")
        repo = re.search(r"^repo_url:\s*https?://(\S+)", config, re.MULTILINE)
        if repo:
            found.append(re.compile(re.escape(repo.group(1).rstrip("/"))))
    return found


def searchable(name: str, text: str) -> str:
    return html.unescape(EMBEDDED.sub("", text)) if name.endswith(".svg") else text


def search(name: str, text: str, pats: list[re.Pattern]) -> list[str]:
    hits, text = [], searchable(name, text)
    for pat in pats:
        m = pat.search(text)
        if m:
            shown = "(not shown)" if any(s in pat.pattern for s in SECRET_SHAPES) else repr(m.group(0))
            hits.append(f"{name}: /{pat.pattern}/ matched {shown}")
    return hits


class FetchError(Exception):
    pass


def fetch(url: str, deadline: float) -> tuple[int, bytes]:
    """One page, at most TIMEOUT seconds a try, ATTEMPTS tries, and never past the deadline.

    urllib takes the proxy from the standard environment variables (HTTPS_PROXY and so
    on), which is how a machine that reaches the site only through a proxy is served.
    """
    request = urllib.request.Request(url, headers={"User-Agent": AGENT})
    last = "no attempt"
    for attempt in range(ATTEMPTS):
        left = deadline - time.monotonic()
        if left <= 1:
            raise FetchError(f"not fetched within the time limit (last: {last})")
        try:
            try:
                with urllib.request.urlopen(request, timeout=min(TIMEOUT, left)) as answer:
                    return answer.status, answer.read()
            except urllib.error.HTTPError as error:
                return error.code, error.read()
        except OSError as error:  # refused, dropped or stalled
            last = f"{type(error).__name__}: {error}"
            time.sleep(min(1 + attempt, max(0, deadline - time.monotonic())))
    raise FetchError(f"{ATTEMPTS} attempts failed (last: {last})")


def difference(served: bytes, built: bytes) -> str:
    """Enough to tell an old deployment from something added on the way."""
    at = next((i for i, (x, y) in enumerate(zip(served, built)) if x != y), min(len(served), len(built)))
    show = lambda data: data[max(0, at - 30):at + 70].decode("utf-8", errors="replace").replace("\n", " ")
    return (f"is not what was built: {len(served)} bytes served, {len(built)} built, first "
            f"difference at byte {at}; served ...{show(served)!r}, built ...{show(built)!r}")


def compare(served: bytes, built: bytes) -> tuple[str, int, int]:
    """(what differs or "", analytics scripts added, opt-out markers removed).

    Only the two known changes are allowed for. The markers are taken out of what was
    built only when the served page has none at all: a page that kept some of them, or
    whose text was obfuscated, is still reported.
    """
    served, added = BEACON.subn(b"", served)
    built = BEACON.sub(b"", built)
    removed = 0
    if not EMAIL_OFF.search(served):
        built, removed = EMAIL_OFF.subn(b"", built)
    return (difference(served, built) if served != built else ""), added, removed


def check_live(base: str, site: Path, files: list[Path], excluded: list[str],
               pats: list[re.Pattern], limit: float) -> list[str]:
    """Fetch every page from one address, several at a time, with progress on the terminal."""
    deadline = time.monotonic() + limit
    jobs = []
    for path in files:
        rel = path.relative_to(site).as_posix()
        # The error page is what a path that does not exist answers with.
        missing = rel == "404.html"
        url = base + ("no-such-page/" if missing else re.sub(r"(^|/)index\.html$", r"\1", rel))
        jobs.append((url, 404 if missing else 200, path))
    for page in excluded:
        jobs += [(base + page, 404, None), (base + page.rstrip("/") + ".md", 404, None)]

    def one(job):
        url, expected, path = job
        try:
            status, body = fetch(url, deadline)
        except FetchError as error:
            return [f"{url}: {error}"], 0, 0
        found = search(url, body.decode("utf-8", errors="replace"), pats)
        if status != expected:
            return found + [f"{url}: HTTP {status}, expected {expected}"], 0, 0
        if path is None:
            return found, 0, 0
        differs, added, removed = compare(body, path.read_bytes())
        return found + ([f"{url}: {differs}"] if differs else []), added, bool(removed)

    problems, beacons, unmarked, done = [], 0, 0, 0
    print(f"{base}: fetching {len(jobs)} addresses (at most {TIMEOUT} s a try, {ATTEMPTS} tries, "
          f"{int(limit)} s in all)", flush=True)
    with concurrent.futures.ThreadPoolExecutor(max_workers=WORKERS) as pool:
        for found, added, removed in pool.map(one, jobs):
            problems += found
            beacons += added
            unmarked += removed
            done += 1
            if done % 20 == 0 or done == len(jobs):
                print(f"{base}: {done}/{len(jobs)} checked, {len(problems)} problem(s)", flush=True)
    if not problems:
        print(f"{base}: {len(files)} pages fetched, each as built, no forbidden string; "
              f"{len(excluded)} excluded page(s) answer 404"
              + (f"; Cloudflare's analytics script added to {beacons} page(s)" if beacons else "")
              + (f"; the e-mail opt-out markers removed from {unmarked} page(s)" if unmarked else ""))
    return problems


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("site", type=Path)
    parser.add_argument("--rules", type=Path, required=True)
    parser.add_argument("--live", action="append", default=[], metavar="URL")
    parser.add_argument("--time-limit", type=float, default=180, metavar="SECONDS",
                        help="for all the fetches from one address (default 180)")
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
        problems += check_live(base.rstrip("/") + "/", args.site, files, excluded, pats, args.time_limit)

    for line in problems:
        print("  " + line, file=sys.stderr)
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
