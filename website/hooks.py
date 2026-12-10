"""MkDocs hooks of the documentation site.

There are two editions. The PUBLIC one (mkdocs.yml) is built from the short pages under
site/ and from nothing else. The INTERNAL one (mkdocs.internal.yml, DOCS_AUDIENCE=internal)
is built from website/content, links that mirror the repository, and shows every
document, the pages of site/ among them. It is never published.

Five jobs:

0. Files. Under docs_dir only Markdown pages are published; the internal build adds the
   exported diagrams (docs/assets/diagrams/*.svg), the public build the diagrams its
   pages show, as diagrams/*.svg, and site/_redirects. The stylesheet (website/extra.css)
   is added to both. The pinned Mermaid bundle (website/fetch-mermaid.sh) is added and
   loaded on the pages that have a Mermaid diagram.

1. Links. The pages are built from where they live in the repository, and many of them
   link to things that are not pages: scripts, manifests, directories. Such a link is
   pointed at the file on GitHub; a link to a directory that has a README page is pointed
   at that page. A link whose target does not exist in the repository is left alone, so
   that `mkdocs build --strict` reports it.

3. Languages. English at the root, Chinese under /zh/ (the i18n plugin; page.zh.md is the
   translation of page.md). A translation takes its H1 from the title in its front
   matter. Each language has its own search index. A page without a translation is shown
   in English under /zh/, with a note, and is left out of the Chinese index.

2. Audience. The build is "public" unless DOCS_AUDIENCE=internal, and the audience must
   fit the docs_dir: a public build of anything but site/ is refused. A public build
   applies website/public.yml: repository links in page content become plain text, and
   at the end every text file of the built site, and the text inside every diagram, is
   searched for strings that must not be published; one hit fails the build and removes
   the built site. The older mechanisms are still there for a page that needs them
   (passages between `<!-- internal:start -->` and `<!-- internal:end -->`, `drop_rows`,
   `replace`); a rule that matches nothing fails the build, so no list goes stale.

4. Facts. A short page that states a figure names where it comes from:
   `<!-- source: docs/local.md "Apple M4, 16 GB" -->`. The build fails when that file no
   longer contains that text, so a figure cannot drift from the long document unnoticed.
   The comments are removed from the pages.
"""

from __future__ import annotations

import html
import json
import logging
import os
import posixpath
import re
import shutil
from pathlib import Path
from urllib.parse import urljoin

import yaml
from mkdocs.exceptions import PluginError
from mkdocs.plugins import event_priority
from mkdocs.structure.files import File
from selectolax.lexbor import LexborHTMLParser, create_tag

log = logging.getLogger("mkdocs.hooks.ail")

ROOT = Path(__file__).resolve().parent.parent
RULES_FILE = ROOT / "website" / "public.yml"
EXTERNAL = ROOT / "site"  # the pages of the public site
STYLESHEET = ROOT / "website" / "extra.css"
STYLESHEET_URI = "stylesheets/extra.css"
VIEWER_URI = "javascripts/diagram-viewer.js"
DIAGRAMS = ROOT / "docs" / "assets" / "diagrams"
BRANCH = "main"
MERMAID_SRC = ROOT / ".out" / "docs-vendor" / "mermaid.min.js"  # website/fetch-mermaid.sh
MERMAID_URI = "assets/javascripts/mermaid.min.js"
TEXT_SUFFIXES = {".html", ".json", ".xml", ".txt", ".js", ".css", ".svg"}
# The exported diagrams: the only images of the site. A diagram is text, and is searched
# like a page, without the logos embedded in it as data: URIs, which are not text.
DIAGRAM = re.compile(r"^docs/assets/diagrams/[^/]+\.svg$")
# A page of site/ shows a diagram as ../docs/assets/diagrams/name.svg, which is right on
# GitHub and in the internal build. The public build has no docs/: the diagrams its pages
# show are published as diagrams/name.svg (not under assets/, which the search skips).
EXTERNAL_DIAGRAM = re.compile(r"\.\./docs/assets/diagrams/([^/)\s\"]+\.svg)")
PUBLIC_DIAGRAMS = "diagrams/"
# Where a figure on a short page comes from: <!-- source: path "text found there" -->
SOURCE_NOTE = re.compile(r"[ \t]*<!--\s*source:\s*(\S+)\s+\"([^\"]+)\"\s*-->[ \t]*\n?")
EMBEDDED = re.compile(r"data:[a-z]+/[a-z0-9.+-]+[;,][^\"')\s]*", re.IGNORECASE)


def searchable(path: Path) -> str:
    """What the forbidden patterns are searched in: a file's text; of a diagram, its labels."""
    text = path.read_text(encoding="utf-8", errors="replace")
    return html.unescape(EMBEDDED.sub("", text)) if path.suffix == ".svg" else text

_state: dict = {}


def _audience() -> str:
    audience = os.environ.get("DOCS_AUDIENCE", "").strip() or "public"
    if audience not in ("public", "internal"):
        raise PluginError(f"DOCS_AUDIENCE must be 'public' or 'internal', not {audience!r}")
    return audience


def _flexible(text: str) -> re.Pattern:
    """A literal that also matches where the source wraps its lines differently."""
    return re.compile(r"\s+".join(re.escape(part) for part in text.split()))


def check_sources(markdown: str, page: str, root: Path = ROOT) -> tuple[str, list[str]]:
    """(the page without its source notes, the notes whose file no longer holds the text)."""
    problems = []
    for path, text in SOURCE_NOTE.findall(markdown):
        target = root / path
        if not target.is_file():
            problems.append(f"{page}: source note names {path}, which does not exist")
        elif not _flexible(text).search(target.read_text(encoding="utf-8")):
            problems.append(f'{page}: {path} no longer contains "{text}"; check what it says '
                            "now and bring the page and the note in line")
    stripped = SOURCE_NOTE.sub("", markdown)
    if re.search(r"<!--\s*source:", stripped):
        problems.append(f'{page}: a source note is not of the form <!-- source: path "text" -->')
    return stripped, problems


def _prune(nav, excluded):
    kept = []
    for item in nav:
        if isinstance(item, str):
            if item not in excluded:
                kept.append(item)
        elif isinstance(item, dict):
            (title, value), = item.items()
            if isinstance(value, list):
                value = _prune(value, excluded)
                if value:
                    kept.append({title: value})
            elif value not in excluded:
                kept.append(item)
    return kept


def _language(config) -> tuple[str, str]:
    """(language being built, default language). The i18n plugin builds one after the other."""
    plugin = config.plugins.get("i18n")
    if not plugin:
        return "en", "en"
    default = next((l.locale for l in plugin.config.languages if l.default), "en")
    return getattr(plugin, "current_language", None) or default, default


def _source(src_uri: str) -> str:
    """docs/page.zh.md is the translation of docs/page.md."""
    return re.sub(r"\.[a-z]{2}(-[A-Za-z]+)?\.md$", ".md", src_uri)


def on_config(config):
    # The i18n plugin runs one whole build per language, the second inside the first's
    # post-build step, on this same config object. The rules and their counters are set
    # up once; the checks at the end run once, after the last language (on_post_build).
    _state["depth"] = _state.get("depth", 0) + 1
    if _state["depth"] == 1:
        audience = _audience()
        rules = yaml.safe_load(RULES_FILE.read_text(encoding="utf-8")) or {}
        public = audience == "public"
        if public != (Path(config.docs_dir).resolve() == EXTERNAL.resolve()):
            raise PluginError(
                f"DOCS_AUDIENCE={audience} does not fit docs_dir {config.docs_dir}: the public "
                "site is built from site/ with mkdocs.yml, the internal edition from "
                "website/content with mkdocs.internal.yml. Use `make docs`.")
        if public and not config.site_url:
            raise PluginError("the public build needs a site_url; unset DOCS_SITE_URL to use the default")
        _state.update(
            audience=audience,
            public=public,
            excluded=set(rules.get("exclude_pages") or []) if public else set(),
            replacements=[
                {"pattern": _flexible(r["match"]), "with": r["with"], "match": r["match"], "hits": 0}
                for r in (rules.get("replace") or [])
            ] if public else [],
            forbidden=[re.compile(p, re.IGNORECASE) for p in (rules.get("forbidden") or [])] if public else [],
            drop_rows=[{"text": t, "hits": 0} for t in (rules.get("drop_rows") or [])] if public else [],
            internal_blocks=0,
            stale_sources=[],
            fallbacks=set(),
            repo_url=config.repo_url.rstrip("/"),
            repo_links=(not public) or bool(rules.get("repository_links")),
        )
        if not _state["repo_links"]:
            repo_path = _state["repo_url"].split("://", 1)[1]
            _state["forbidden"].append(re.compile(re.escape(repo_path) + r"/[^\s\"'<>]"))
        for page in _state["excluded"]:
            if not (ROOT / page).is_file():
                raise PluginError(f"{RULES_FILE.name}: exclude_pages names {page}, which does not exist")
    if config.nav:
        config.nav = _prune(config.nav, _state["excluded"])
    config.extra["audience"] = _state["audience"]
    log.info("audience: %s, language: %s", _state["audience"], _language(config)[0])
    return config


def on_files(files, config):
    # Under docs_dir only Markdown pages are published, and in the internal build the
    # exported diagrams: its symbolic links lead into the source tree, and nothing else of
    # it is to be copied into the site. The public build keeps site/_redirects.
    docs_dir = Path(config.docs_dir)
    public = _state["public"]
    for file in list(files):
        if not Path(file.abs_src_path or "").is_relative_to(docs_dir):
            continue  # the theme's and the plugins' own files
        keep = (file.is_documentation_page() or (public and file.src_uri == "_redirects")
                or (not public and bool(DIAGRAM.match(file.src_uri))))
        if not keep or _source(file.src_uri) in _state["excluded"]:
            files.remove(file)
    _state["pages"] = {f.src_uri for f in files.documentation_pages()}
    if not files.get_file_from_path(STYLESHEET_URI):
        files.append(File.generated(config, STYLESHEET_URI, abs_src_path=str(STYLESHEET)))
    if not files.get_file_from_path(VIEWER_URI):
        files.append(File.generated(config, VIEWER_URI, abs_src_path=str(ROOT / "website" / "diagram-viewer.js")))
    if public:
        # The diagrams the pages show, and no other: what lies in docs/assets/diagrams
        # for the long documents is not published.
        shown = sorted({name for page in sorted(EXTERNAL.glob("*.md"))
                        for name in EXTERNAL_DIAGRAM.findall(page.read_text(encoding="utf-8"))})
        for name in shown:
            if not (DIAGRAMS / name).is_file():
                raise PluginError(f"site/: a page shows docs/assets/diagrams/{name}, which does not exist")
            if not files.get_file_from_path(PUBLIC_DIAGRAMS + name):
                files.append(File.generated(config, PUBLIC_DIAGRAMS + name, abs_src_path=str(DIAGRAMS / name)))
    _state["mermaid"] = MERMAID_SRC.is_file()
    if _state["mermaid"]:
        files.append(File.generated(config, MERMAID_URI, abs_src_path=str(MERMAID_SRC)))
    else:
        log.warning("%s is missing, so diagrams would load Mermaid from a CDN in the "
                    "reader's browser. Run `make docs`, or website/fetch-mermaid.sh.",
                    MERMAID_SRC.relative_to(ROOT))
    return files


_FENCE = re.compile(r"^\s*(```|~~~)")
_CODE_SPAN = re.compile(r"(`+[^`]*`+)")
_INLINE_TARGET = re.compile(r"(\]\()([^)\s]+)")
_REFERENCE_TARGET = re.compile(r"^(\s{0,3}\[[^\]]+\]:\s+)(\S+)")


def _retarget(target: str, base: str, config) -> str:
    if re.match(r"^([a-z][a-z0-9+.-]*:|#|/)", target, re.IGNORECASE):
        return target
    path, _, fragment = target.partition("#")
    if not path:
        return target
    resolved = posixpath.normpath(posixpath.join(base, path))
    if resolved.startswith(".."):
        return target
    if resolved == ".":
        resolved = ""
    if resolved in _state["pages"] or DIAGRAM.match(resolved):
        return target
    on_disk = ROOT / resolved
    readme = posixpath.join(resolved, "README.md")
    if on_disk.is_dir() and readme in _state["pages"]:
        new = posixpath.relpath(readme, base or ".")
        return new + ("#" + fragment if fragment else "")
    if on_disk.exists():
        kind = "tree" if on_disk.is_dir() else "blob"
        url = f"{_state['repo_url']}/{kind}/{BRANCH}/{resolved}".rstrip("/")
        return url + ("#" + fragment if fragment else "")
    return target


def _rewrite_links(markdown: str, base: str, config) -> str:
    out, fence = [], None
    for line in markdown.split("\n"):
        mark = _FENCE.match(line)
        if mark:
            if fence is None:
                fence = mark.group(1)
            elif mark.group(1) == fence:
                fence = None
            out.append(line)
            continue
        if fence is None:
            parts = _CODE_SPAN.split(line)
            for i in range(0, len(parts), 2):
                parts[i] = _INLINE_TARGET.sub(
                    lambda m: m.group(1) + _retarget(m.group(2), base, config), parts[i])
            line = "".join(parts)
            line = _REFERENCE_TARGET.sub(
                lambda m: m.group(1) + _retarget(m.group(2), base, config), line)
        out.append(line)
    return "\n".join(out)


_INTERNAL = re.compile(r"<!--\s*internal:start\s*-->.*?<!--\s*internal:end\s*-->", re.DOTALL)
_INTERNAL_MARK = re.compile(r"<!--\s*internal:(start|end)\s*-->")
LEFT_OUT = "*(A passage is left out of the public edition of this page.)*"


def _public_markdown(markdown: str, page) -> str:
    markdown, n = _INTERNAL.subn(LEFT_OUT, markdown)
    _state["internal_blocks"] += n
    if _INTERNAL_MARK.search(markdown):
        raise PluginError(f"{page.file.src_uri}: an internal:start or internal:end marker has no partner")
    lines = []
    for line in markdown.split("\n"):
        rule = next((r for r in _state["drop_rows"] if r["text"] in line), None)
        if rule:
            rule["hits"] += 1
        else:
            lines.append(line)
    return "\n".join(lines)


FALLBACK_NOTE = {
    "zh": '!!! note "此页尚未翻译"\n    下面是英文原文。\n',
}


def _fallback_note(markdown: str, page, config) -> str:
    """A page shown in English in another language's edition says so, under its title."""
    language, default = _language(config)
    if language == default or _source(page.file.src_uri) != page.file.src_uri:
        return markdown
    _state["fallbacks"].add(page.file.dest_uri.removesuffix("index.html"))
    note = "\n" + FALLBACK_NOTE.get(language, '!!! note "Not translated yet"\n') + "\n"
    head, title, rest = markdown.partition("\n") if markdown.startswith("# ") else ("", "", markdown)
    return head + title + note + rest


def _title_heading(markdown: str, page) -> str:
    """A translation has its title in the front matter and starts at H2; the page gets its H1 from there."""
    title = page.meta.get("title")
    if _source(page.file.src_uri) == page.file.src_uri or not title or re.search(r"^# ", markdown, re.MULTILINE):
        return markdown
    return f"# {title}\n\n{markdown}"


def on_page_markdown(markdown, page, config, files):
    markdown, stale = check_sources(markdown, page.file.src_uri)
    _state["stale_sources"] += stale
    if _state["public"]:
        markdown = EXTERNAL_DIAGRAM.sub(lambda m: PUBLIC_DIAGRAMS + m.group(1), markdown)
    markdown = _title_heading(markdown, page)
    markdown = _fallback_note(markdown, page, config)
    if _state["public"]:
        markdown = _public_markdown(markdown, page)
    for rule in _state["replacements"]:
        markdown, n = rule["pattern"].subn(lambda _m, r=rule: r["with"], markdown)
        rule["hits"] += n
    return _rewrite_links(markdown, posixpath.dirname(page.file.src_uri), config)


@event_priority(10)  # Add captions before GLightbox wraps the images.
def on_page_content(html, page, config, files):
    """Show image descriptions as captions, then apply the site's link policy."""
    if "<img " in html:
        tree = LexborHTMLParser(html)
        for img in tree.css("img"):
            caption = (img.attributes.get("alt") or "").strip()
            if not caption:
                raise PluginError(f"{page.file.src_uri}: image needs alt text: {img.attributes.get('src')}")
            linked = img.parent.tag == "a" and img.parent.inner_html.strip() == img.html
            image = img.parent if linked else img
            parent = image.parent
            if parent.tag == "p" and parent.inner_html.strip() == image.html:
                figure = create_tag("figure")
                figure.attrs["class"] = "doc-figure"
                figure.insert_child(image.clone())
                label = create_tag("figcaption")
                label.insert_child(caption)
                figure.insert_child(label)
                parent.replace_with(figure)
            elif parent.tag != "figure" or not parent.css_first("figcaption"):
                label = create_tag("span")
                label.attrs["class"] = "image-caption"
                label.insert_child(caption)
                image.insert_after(label)
        html = tree.body.inner_html
    # Cloudflare's e-mail obfuscation otherwise mistakes package versions for addresses.
    html = f"<!--email_off-->{html}<!--/email_off-->"
    if _state["repo_links"]:
        return html
    link = re.compile(r'<a href="' + re.escape(_state["repo_url"]) + r'(?:[/?#][^"]*)?"[^>]*>(.*?)</a>', re.DOTALL)
    return link.sub(lambda m: m.group(1), html)


_BUNDLE = re.compile(r'<script src="[^"]*assets/javascripts/bundle\.[^"]*"></script>')


# The theme scales a diagram down to the column, which makes the large ones unreadable.
# Give each a minimum width of 60% of its natural size (text of about 10px) and let the
# box scroll sideways: website/extra.css. Small diagrams are unchanged.
_MERMAID_MIN_WIDTH = """
(function () {
  var m = window.mermaid, w = Object.create(m);
  w.render = function () {
    return m.render.apply(m, arguments).then(function (r) {
      r.svg = r.svg.replace(/style="max-width: ([0-9.]+)px;"/, function (_, width) {
        return 'style="max-width: ' + width + 'px; min-width: ' + Math.round(width * 0.6) + 'px;"';
      });
      return r;
    });
  };
  window.mermaid = w;
})();
""".strip()


def on_post_page(output, page, config):
    """Set absolute language links and adjust the theme's search and diagram scripts."""
    # The home page of another language is not "the homepage" to the theme, which then
    # writes the site's name twice into the title.
    name = config.site_name
    output = output.replace(f"<title>{name} - {name}</title>", f"<title>{name}</title>", 1)
    if _state["public"] and page.canonical_url:
        output = re.sub(
            r'(<link rel="alternate" href=")([^"]*)(" hreflang="[^"]*">)',
            lambda m: m[1] + html.escape(urljoin(page.canonical_url, html.unescape(m[2]))) + m[3],
            output,
        )
    language, default = _language(config)
    if language != default:
        # Material resolves both the search index and result URLs against this base.
        tag = re.search(r'(<script id="__config" type="application/json">)(.*?)(</script>)', output, re.S)
        if not tag:
            raise PluginError("Material search configuration is missing from the page")
        settings = json.loads(tag[2])
        settings["base"] = posixpath.join(settings["base"], language, "")
        output = output[:tag.start(2)] + json.dumps(settings).replace("<", "\\u003c") + output[tag.end(2):]
    if not _state["mermaid"] or 'class="mermaid"' not in output:
        return output
    src = posixpath.relpath(MERMAID_URI, posixpath.dirname(page.file.dest_uri) or ".")
    tags = f'<script src="{src}"></script>\n      <script>{_MERMAID_MIN_WIDTH}</script>\n      '
    output, n = _BUNDLE.subn(lambda m: tags + m.group(0), output, count=1)
    if not n:
        raise PluginError("the theme's script tag was not found; website/hooks.py needs updating")
    return output


def _language_sitemaps(site: Path, site_url: str | None) -> None:
    """The theme's language switch asks for /<language>/sitemap.xml; there is one sitemap, at the root."""
    root = site / "sitemap.xml"
    if not root.is_file():
        return
    text = root.read_text(encoding="utf-8")
    head, urls = text[:text.index("<url>")], re.findall(r"<url>.*?</url>", text, re.DOTALL)
    base = site_url.rstrip("/") + "/" if site_url else ""
    for directory in sorted(d for d in site.iterdir() if d.is_dir() and (d / "index.html").is_file()
                            and re.fullmatch(r"[a-z]{2}(-[A-Za-z]+)?", d.name)):
        own = [u for u in urls if f"<loc>{base}{directory.name}/" in u]
        (directory / "sitemap.xml").write_text(
            head + "\n    ".join(own) + "\n</urlset>\n", encoding="utf-8")


def _write_search_indexes(site: Path, languages, fallbacks: set[str]) -> None:
    """Split the i18n plugin's merged index and resolve hits from each language's root."""
    relative = Path("search/search_index.json")
    merged = json.loads((site / relative).read_text(encoding="utf-8"))
    locales = {lang.locale: "" if lang.default else lang.locale + "/" for lang in languages if lang.build}
    prefixes = tuple(prefix for prefix in locales.values() if prefix)
    for locale, prefix in locales.items():
        entries = []
        for doc in merged["docs"]:
            location = doc["location"]
            if location.partition("#")[0] in fallbacks:
                continue
            if (prefix and location.startswith(prefix)) or (not prefix and not location.startswith(prefixes)):
                entries.append({**doc, "location": location.removeprefix(prefix)})
        index = site / prefix / relative
        index.parent.mkdir(exist_ok=True, parents=True)
        data = {**merged, "config": {**merged["config"], "lang": [locale]}, "docs": entries}
        index.write_text(json.dumps(data, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")


@event_priority(-100)  # after the i18n plugin, whose post-build step builds the other languages
def on_post_build(config):
    _state["depth"] -= 1
    if _state["depth"] > 0:
        return  # an inner build, of one more language; the checks follow the last one
    if _state["stale_sources"]:
        shutil.rmtree(config.site_dir)
        raise PluginError("a short page states something its source no longer says:\n  "
                          + "\n  ".join(sorted(set(_state["stale_sources"]))))
    _language_sitemaps(Path(config.site_dir), config.site_url)
    _write_search_indexes(Path(config.site_dir), config.plugins["i18n"].config.languages, _state["fallbacks"])
    if not _state["public"]:
        return
    (Path(config.site_dir) / "robots.txt").write_text(
        f"Sitemap: {config.site_url.rstrip('/')}/sitemap.xml\n", encoding="utf-8"
    )
    stale = [r["match"] for r in _state["replacements"] if not r["hits"]]
    stale += [r["text"] for r in _state["drop_rows"] if not r["hits"]]
    if stale:
        shutil.rmtree(config.site_dir)
        raise PluginError(
            f"{RULES_FILE.name}: these 'replace' or 'drop_rows' rules matched nothing; the "
            "source changed, so check what it says now and update or drop them:\n  "
            + "\n  ".join(stale))
    site = Path(config.site_dir)
    hits = []
    for path in sorted(site.rglob("*")):
        if not path.is_file() or (path.suffix not in TEXT_SUFFIXES and path.name != "_redirects"):
            continue
        # The theme's own bundles are not content.
        if "assets" in path.relative_to(site).parts[:1]:
            continue
        text = searchable(path)
        for pattern in _state["forbidden"]:
            match = pattern.search(text)
            if match:
                hits.append(f"{path.relative_to(site)}: /{pattern.pattern}/ matched {match.group(0)!r}")
    if hits:
        shutil.rmtree(site)  # nothing is left behind that could be uploaded by hand
        raise PluginError(
            "the public build contains text that website/public.yml forbids. Exclude the "
            "page, add a 'replace' rule, or build with DOCS_AUDIENCE=internal:\n  "
            + "\n  ".join(hits[:40]))
    log.info("public build: %d page(s) of site/ in each language, %d passage(s) and %d row(s) dropped, "
             "%d rewording(s); no forbidden string in %s", len({_source(p) for p in _state["pages"]}),
             _state["internal_blocks"], sum(r["hits"] for r in _state["drop_rows"]),
             sum(r["hits"] for r in _state["replacements"]), site)
