#!/usr/bin/env python3
"""Search a built public site, or the live one, for what must not be published.

    check_site.py SITE_DIR --rules website/public.yml
    check_site.py SITE_DIR --rules website/public.yml --live https://example.pages.dev/

Without --live: every text file under SITE_DIR, and the text inside every diagram (an SVG
without the logos embedded in it), is searched with the `forbidden` patterns of the rules
file and for the repository's address; the pages under `exclude_pages` must be absent;
every page must come from a Markdown file under `pages_dir` (the short pages of site/:
nothing else of the repository is published); and no rule of _redirects may match an
excluded page or lead to a page that was not built. With --live: the same pages are fetched from the address and searched as
served, each must be byte for byte what was built (apart from what Cloudflare's proxy is known
to do on a custom domain: it adds the analytics script and removes the e-mail opt-out
comment markers), the excluded pages must answer 404, and every address _redirects names must answer with
its redirect. The fetches go through the proxy of the standard environment variables, if set;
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
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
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
            found.append(re.compile(re.escape(repo.group(1).rstrip("/")) + r"/[^\s\"'<>]"))
    return found


def searchable(name: str, text: str) -> str:
    return html.unescape(EMBEDDED.sub("", text)) if name.endswith(".svg") else text


def expected_pages(pages_dir: Path, languages: list[str]) -> set[str]:
    """The pages a site built from pages_dir has: page.md gives page/, index.md the root."""
    stems = {re.sub(r"\.[a-z]{2}(-[A-Za-z]+)?$", "", p.stem) for p in pages_dir.glob("*.md")}
    return {language + ("" if stem == "index" else stem + "/") for stem in stems for language in languages}


def redirects(text: str) -> list[tuple[str, str, int]]:
    """The rules of a Cloudflare Pages _redirects file: (source, destination, status)."""
    rules = []
    for line in text.splitlines():
        parts = line.split("#", 1)[0].split()
        if len(parts) >= 2:
            rules.append((parts[0], parts[1], int(parts[2]) if len(parts) > 2 else 302))
    return rules


def redirected(path: str, rules: list[tuple[str, str, int]]) -> str | None:
    """Where the first matching rule sends /path, if any does. A trailing * matches the rest."""
    for source, destination, _ in rules:
        if source.endswith("*"):
            if path.startswith(source[:-1]):
                return destination.replace(":splat", path[len(source) - 1:])
        elif source == path:
            return destination
    return None


def check_redirects(rules: list[tuple[str, str, int]], site: Path, excluded: list[str]) -> list[str]:
    problems = []
    for page in excluded:
        for path in ("/" + page, "/" + page.rstrip("/")):
            if redirected(path, rules):
                problems.append(f"_redirects: a rule matches {path}, which must stay a 404")
    for source, destination, status in rules:
        if status != 301:
            problems.append(f"_redirects: {source} has status {status}; a moved page is a 301")
        if ":splat" in destination:
            continue
        if not destination.startswith("/") or not (site / destination.lstrip("/") / "index.html").is_file():
            problems.append(f"_redirects: {source} leads to {destination}, which is not a page of the built site")
        if (site / source.rstrip("*").lstrip("/")).exists() and source.strip("/*"):
            problems.append(f"_redirects: {source} would hide something the site has at that address")
    return problems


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


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


def check_live_redirects(base: str, rules: list[tuple[str, str, int]], deadline: float) -> list[str]:
    """Every address _redirects names answers with its status and destination, as served."""
    opener = urllib.request.build_opener(_NoRedirect)
    problems = []
    for source, destination, status in rules:
        if source.endswith("*"):
            source, destination = source[:-1] + "x/", destination.replace(":splat", "x/")
        url = base + source.lstrip("/")
        left = deadline - time.monotonic()
        if left <= 1:
            problems.append(f"{base}: the redirects were not all checked within the time limit (stopped at {source})")
            break
        try:
            request = urllib.request.Request(url, headers={"User-Agent": AGENT})
            with opener.open(request, timeout=min(TIMEOUT, left)) as answer:
                got, location = answer.status, ""
        except urllib.error.HTTPError as error:
            got, location = error.code, error.headers.get("Location", "")
        except OSError as error:
            problems.append(f"{url}: {type(error).__name__}: {error}")
            continue
        if got != status or urllib.parse.urlsplit(location).path != destination:
            problems.append(f"{url}: HTTP {got} to {location!r}, expected {status} to {destination}")
    if not problems and rules:
        print(f"{base}: {len(rules)} redirect(s) of removed pages answer as written")
    return problems


def check_live(base: str, site: Path, files: list[Path], excluded: list[str],
               pats: list[re.Pattern], limit: float) -> list[str]:
    """Fetch every page from one address, several at a time, with progress on the terminal."""
    deadline = time.monotonic() + limit
    jobs = []
    for path in files:
        rel = path.relative_to(site).as_posix()
        if rel == "_redirects":
            continue  # read by Cloudflare Pages, not served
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
        if path == site / "robots.txt":
            # Cloudflare can add crawler directives to the file served by the origin.
            expected_sitemaps = sitemap_directives(path.read_text(encoding="utf-8"))
            actual_sitemaps = sitemap_directives(body.decode("utf-8", errors="replace"))
            return found + [f"{url}: missing Sitemap: {value}"
                            for value in sorted(expected_sitemaps - actual_sitemaps)], 0, 0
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
        print(f"{base}: {len(jobs) - 2 * len(excluded)} files fetched, each as built, no forbidden string; "
              f"{len(excluded)} excluded page(s) answer 404"
              + (f"; Cloudflare's analytics script added to {beacons} page(s)" if beacons else "")
              + (f"; the e-mail opt-out markers removed from {unmarked} page(s)" if unmarked else ""))
    return problems


def sitemap_directives(robots: str) -> set[str]:
    directives = (line.partition(":") for line in robots.splitlines())
    return {value.strip() for key, _, value in directives if key.strip().lower() == "sitemap"}


def check_sitemap(site: Path) -> list[str]:
    sitemap = site / "sitemap.xml"
    try:
        root = ET.parse(sitemap).getroot()
    except (OSError, ET.ParseError) as error:
        return [f"sitemap.xml: {error}"]
    locations = [node.text or "" for node in root.findall(".//{*}loc")]
    urls = [urllib.parse.urlsplit(location) for location in locations]
    if not urls or any(url.scheme not in {"http", "https"} or not url.netloc for url in urls):
        return ["sitemap.xml: expected absolute HTTP(S) URLs"]
    robots = site / "robots.txt"
    directives = sitemap_directives(robots.read_text(encoding="utf-8")) if robots.is_file() else set()
    if not any(url.endswith("/sitemap.xml") and urllib.parse.urljoin(url, "./") in locations for url in directives):
        return ["robots.txt: missing the public sitemap URL"]
    return []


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
        if p.is_file() and (p.suffix in TEXT or p.name == "_redirects")
        and p.relative_to(args.site).parts[0] != "assets")
    if not (args.site / "index.html").is_file() or len(files) < 10:
        raise SystemExit(f"error: {args.site} does not look like the built site")

    problems = check_sitemap(args.site)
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
    root = args.rules.resolve().parent.parent
    if rules.get("pages_dir"):
        expected = expected_pages(root / rules["pages_dir"], languages)
        for path in files:
            rel = path.relative_to(args.site).as_posix()
            page = re.sub(r"(^|/)index\.html$", r"\1", rel)
            if rel.endswith(".html") and rel != "404.html" and page not in expected:
                problems.append(f"{rel}: is not a page of {rules['pages_dir']}/, the only directory "
                                "pages are published from")
    moved = args.site / "_redirects"
    moves = redirects(moved.read_text(encoding="utf-8")) if moved.is_file() else []
    problems += check_redirects(moves, args.site, excluded)
    print(f"{args.site}: {len(files)} text files in {len(languages)} language(s), {len(pats)} patterns, "
          f"{len(excluded)} excluded page(s) absent, {len(moves)} redirect(s)"
          if not problems else f"{args.site}: PROBLEMS")

    for base in args.live:
        base = base.rstrip("/") + "/"
        problems += check_live(base, args.site, files, excluded, pats, args.time_limit)
        problems += check_live_redirects(base, moves, time.monotonic() + args.time_limit)

    for line in problems:
        print("  " + line, file=sys.stderr)
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
