# website

The documentation site: [MkDocs](https://www.mkdocs.org) with the
[Material](https://squidfunk.github.io/mkdocs-material/) theme. It has two editions:

| | Public | Internal |
| --- | --- | --- |
| For | Visitors: someone who heard the talk or scanned a QR code and wants to know what the lab is, what the demo showed and how to try it | Whoever works on the lab |
| Built from | The short pages in [`../site/`](../site/), and nothing else | Every document of the repository where it lies: `README.md`, `docs/`, `experiments/`, `components/`, `profiles/`, `harness/`, `apps/`, `infra/`, `dashboards/`, and the pages of `site/` as well |
| Configuration | [`../mkdocs.yml`](../mkdocs.yml) | [`../mkdocs.internal.yml`](../mkdocs.internal.yml), which inherits the first |
| Published | On Cloudflare Pages, by hand: see "Publishing" | Never. For reading on this machine |

```sh
make docs                          # strict build of the public site into .out/site
make docs DOCS_AUDIENCE=internal   # every document as it is, for reading on this machine
make docs-serve                    # http://127.0.0.1:8000, rebuilt on change (the public site)
make docs-serve DOCS_AUDIENCE=internal
make docs-i18n                     # which pages have a Chinese translation, which are stale
make docs-publish                  # PUBLISHES the public build of main; see "Publishing"
make diagrams                      # re-export the draw.io diagrams that changed; see "Diagrams"
make diagrams-check                # every diagram has an up-to-date export (CI runs it)
```

All of it installs into a virtualenv under the git-ignored `.out/`; nothing is installed
system-wide.

## Internal and external

**Decided by the owner on 2026-11-30: the public site is for end users and for the
people attending the event. It is short. Why each decision was made, the evidence
tables, the options that were compared and the operating notes are internal and are not
published.** Until then the public site was the long documents with sensitive passages
cut out.

| Where | What | Published |
| --- | --- | --- |
| [`../site/`](../site/) | The external pages: `index` (home), `stack`, `demo`, `try-it`, `how-it-works`, `roadmap`, `faq`, each with its `.zh.md`; and `_redirects` | Yes, and only this |
| `../docs/`, `../README.md`, the READMEs of `apps/demo`, `components/`, `profiles/`, `harness/`, `infra/`, `experiments/`, `dashboards/`, and their `.zh.md` | The long documents: design, compatibility matrix, the options that were compared, the experiments' method, the runbook, the per-component notes | No |
| `../docs/assets/diagrams/` | The diagrams, shared by both | Only the ones a page of `site/` shows |

Why a directory of its own at the top, and not `docs/public/` or a list of pages in the
configuration: what is published is then one `ls`, a page cannot be published by adding
it to a navigation, and `docs/` stays what it is on GitHub. The check that runs before
and after every publication fails on any page that does not come from `site/`
(`pages_dir` in [`public.yml`](public.yml)).

**Writing an external page.** For a visitor: what it is, what it does, how to try it.
About 300 to 700 words, diagrams first. No decision log, no evidence status, no internal
row identifiers, no dates of decisions, nothing about who pays or how the show is run.
A page ends with at most one pointer, to another page of the site: the repository is
private, so a link into it would be a dead end, and the public build turns such a link
into plain text.

**One source of truth for a figure.** An external page summarises; it does not own a
number. Where it states one, a comment beside it names the long document and the words
it was taken from:

```markdown
A job took 17.5 to 21 seconds in eight jobs.

<!-- source: README.md "A stage job took 17.5 to 21 s (eight jobs, median 18.4 s" -->
```

The build (both editions) fails when that file no longer contains that text, apart from
line breaks, and says which page to look at. So when a measurement changes in the long
document, the short page cannot keep the old one unnoticed. The comments are removed
from the built pages. Keep the hedge with the number (measured on an idle Mac, with a
synthetic picture, not run in Cloud): one plain sentence.

## How it is put together

| File | What it is |
| --- | --- |
| [`../mkdocs.yml`](../mkdocs.yml) | The public site: configuration and its navigation of seven pages |
| [`../mkdocs.internal.yml`](../mkdocs.internal.yml) | The internal edition: `docs_dir`, the full navigation and its Chinese titles; everything else is inherited |
| [`../site/`](../site/) | The external pages; `docs_dir` of the public site |
| `content/` | `docs_dir` of the internal edition: symbolic links to `README.md`, `site/`, `docs/`, `experiments/`, `components/`, `profiles/`, `harness/`, `apps/`, `infra/`, `dashboards/` |
| [`hooks.py`](hooks.py) | Which files are built, the diagrams of the public site, links to files that are not pages, the source notes, the public build's search, Mermaid |
| [`public.yml`](public.yml) | What the public site must not contain, and the one directory it is built from |
| [`extra.css`](extra.css) | The stylesheet of both editions |
| [`requirements.in`](requirements.in), [`requirements.txt`](requirements.txt) | The packages asked for, and every package pinned with hashes |
| [`fetch-mermaid.sh`](fetch-mermaid.sh) | Fetches the pinned Mermaid bundle, checked against its sha512 |
| [`i18n_status.py`](i18n_status.py) | `make docs-i18n`: which pages are translated, and which translations are behind their source |
| [`publish.sh`](publish.sh), [`check_site.py`](check_site.py) | `make docs-publish`, and the search of the built and of the live site that it runs |
| [`../hack/diagrams.py`](../hack/diagrams.py) | `make diagrams` and `make diagrams-check`: the draw.io diagrams and their exports |
| [`test_check_site.py`](test_check_site.py), [`test_hooks.py`](test_hooks.py) | Unit tests: `cd website && ../.out/docs-venv/bin/python -m unittest` |

**The audience and the configuration belong together.** `make docs` picks the
configuration from `DOCS_AUDIENCE`. The hook refuses a public build of anything but
`site/`, and an internal build of `site/` alone, so a wrong pair of the two cannot
produce a site.

**The internal edition mirrors the repository.** No long document was moved or copied.
MkDocs wants all pages under one directory, and refuses the repository root (its output
directory may not lie inside it). `content/` therefore holds symbolic links that mirror
the repository's layout: the page built from `docs/design.md` has the path
`docs/design.md`, so a relative link such as `../apps/demo/README.md` means the same on
GitHub and on the site, and MkDocs checks it. Only Markdown pages and the exported
diagrams are built from behind those links, and every Markdown file must be in the
navigation of `mkdocs.internal.yml`; one that is not fails the build.

**The public site is `site/` as it is**: `site/demo.md` is the page `/demo/`,
`site/demo.zh.md` is `/zh/demo/`. Two things are added by the hook. The stylesheet. And
the diagrams: a page shows one as `../docs/assets/diagrams/name.svg`, which is the right
path on GitHub and in the internal edition; in the public build the hook publishes the
diagrams the pages show as `/diagrams/name.svg` and points the pages there. No other
diagram and no other file of the repository reaches the site.

**Links.** In the internal edition a link to a directory with a README becomes a link to
that page, and a link to a file that is not a page (a script, a manifest) becomes a link
to that file on GitHub. In the public build a link into the repository becomes plain
text. A link to something that does not exist, or to a missing anchor, fails the build.
Heading anchors follow GitHub's rules, so `page.md#anchor` works in both places.

**Mermaid.** Mermaid is served by the site itself, pinned, and only on pages that have a
diagram; the theme's default is to load an unpinned copy from a CDN in the reader's
browser. Large diagrams keep a readable size and scroll sideways. Only long documents
have Mermaid diagrams (sequence diagrams, the dependency graph of the install order);
the external pages use the draw.io diagrams ("Diagrams" below), so that every picture of
the public site can be enlarged.

## Click to enlarge

Every image opens enlarged when it is clicked or tapped, in both editions:
[mkdocs-glightbox](https://github.com/blueswen/mkdocs-glightbox), pinned in
`requirements.in`. Its script and stylesheet come with the package and are served by the
site (`assets/javascripts/glightbox.min.js`, `assets/stylesheets/glightbox.min.css`);
nothing is loaded from another host. The Markdown is unchanged, `![alt](path.svg)`, so
GitHub shows the pages as before.

- The enlarged diagram fills the window (`extra.css`: an SVG has a nominal size of about
  1000 pixels, and the lightbox would otherwise show it no larger). It is the SVG
  itself, so it stays sharp at any size.
- **On a phone:** tap to open, pinch to zoom, drag to move, the cross to close. In the
  page a diagram now fits the column instead of scrolling sideways.
- **On a desktop:** click to open; Escape or the cross closes. In a window narrower than
  the diagram a second click shows it at full size and it can be dragged. In a wider
  window the diagram is already larger than that, and there is no further zoom step.
- The diagrams carry their own white background, so they read the same on the dark
  overlay in the light and in the dark theme.
- **Not covered: Mermaid diagrams.** The theme draws them inside the page, not as
  images. They exist in the long documents only.

Checked in headless Chromium against the built public site, both languages: every image
of every page opens larger than in the page, inside the window, and closes; on a phone
viewport a pinch zooms and a drag moves; in the dark theme; no request leaves the site.

**Dependencies.** `requirements.txt` is compiled from `requirements.in`; after editing
the latter:

```sh
uv pip compile website/requirements.in --universal --python-version 3.12 \
  --generate-hashes --default-index https://pypi.org/simple -o website/requirements.txt
```

The file must not name a package index: pip on a developer's machine may be set to a
mirror, and the hashes make that safe.

## Diagrams

The architecture and flow diagrams are drawn with [draw.io](https://www.drawio.com).
Source and export lie side by side in [`../docs/assets/diagrams/`](../docs/assets/diagrams/):
`name.drawio` is what is edited, `name.svg` is what the documents show, on GitHub and on
the site. The exports are committed, so neither CI nor a reader needs draw.io.

| Diagram | Shown in | On the public site | Chinese labels |
| --- | --- | --- | --- |
| `overview` | `README.md`, `site/index.md` | Yes | `overview-zh.svg` |
| `architecture` | `docs/architecture.md`, `site/how-it-works.md` | Yes | `architecture-zh.svg` |
| `demo-act1`, `demo-act3` | `docs/demo.md`, `apps/demo/README.md`, `site/demo.md` | Yes | `demo-act1-zh.svg`, `demo-act3-zh.svg` |
| `topology-public` | `site/stack.md`: the visitor's version, the two Cloud servers named for what they are (control node, GPU node), without profile names | Yes | `topology-public-zh.svg` |
| `topology` | `docs/deployment-options.md`, `docs/local.md`: with the node names `cp-0` and `gpu-0` and where each profile places the unpinned components | No | `topology-zh.svg` |
| `sandbox-runtimes` | `docs/sandbox-options.md`, `experiments/README.md`, `site/how-it-works.md` | Yes | The English image |
| `one-trace` | `docs/observability-options.md`, `site/how-it-works.md` | Yes | The English image |
| `roadmap-public` | `site/roadmap.md`: the visitor's version, three columns (runs today, next, later), without internal labels, with the projects' logos | Yes | `roadmap-public-zh.svg` |
| `roadmap` | `docs/roadmap.md`: the phases as the long document has them | No | The English image |
| `telemetry` | `docs/observability-options.md` | No | The English image |
| `install-order`, `gpu-budget` | `docs/design.md` | No | The English image |
| `experiment-1`, `experiment-3` | `experiments/README.md` | No | The English image |

**To change a diagram:** open `name.drawio` in draw.io desktop, edit, save, then

```sh
make diagrams          # exports what changed and updates exports.json
```

and commit the `.drawio`, the `.svg` and `exports.json` together. Look at the SVG before
committing: in a browser, at the width of a page and of a phone.

- **A page of the file is a language.** A file with the pages `en` and `zh` gives
  `name.svg` and `name-zh.svg`. The pages are separate drawings: a change of layout has
  to be made in both. (`name.zh.svg` is not used: the site's language plugin would take
  it for a translation of `name.svg` and drop one of the two.)
- **Labels are plain text** (`html=0` in the cell's style; "Formatted text" off in
  draw.io's Text panel). An HTML label is exported as a `foreignObject`, which GitHub's
  and other SVG renderers do not draw and which the search below would not read; the
  check refuses it. Line breaks are typed, there is no automatic wrapping.
- **The background is part of the drawing**: a white, locked rectangle with a thin
  rounded border behind everything; the panels that group things are white too, told
  apart by their borders. Light tints are kept only where they carry meaning (the
  gateway, what is outside the lab, phones and screens, legend swatches). An exported diagram is therefore the same picture in the site's light and
  dark theme and on GitHub; nothing in it follows the reader's theme.
- **Logos** are embedded in the file as images, from
  [`../docs/assets/logos/`](../docs/assets/logos/README.md), which records each one's
  source and terms. To use another: Arrange, Insert, Image in draw.io, with the file
  from that directory. Never redraw or recolour one.
- **What the lines mean** is the same everywhere: a solid outline is built and runs; a
  dashed one is planned, optional or not deployed, and says so; the one accent colour
  marks the gateway or the path under discussion.

**Exports do not churn.** [`exports.json`](../docs/assets/diagrams/exports.json) holds
the sha256 of each source and of each export made from it. `make diagrams` leaves a
diagram alone whose source has the recorded hash, so a newer draw.io, which may write
the same picture with other bytes, changes nothing until a diagram is edited
(`make diagrams DIAGRAMS_ARGS=--force` re-exports all). With the same draw.io (29.0.3)
two exports of one source are byte for byte the same. `make diagrams-check`, which CI
runs, needs no draw.io: it fails when a source was edited and not re-exported, when an
export is missing or was changed by hand, or when an export holds an HTML label or a
reference to a file outside itself.

**The public build treats a diagram as text.** The `forbidden` patterns of
[`public.yml`](public.yml) are searched in the labels of every published SVG as well,
by the build and by [`check_site.py`](check_site.py); the logos embedded in it are
left out of that search, being images. A diagram is published when a page of `site/`
shows it, and only then; **a diagram that an external page shows must hold nothing
internal**, since it is published whole.

**A published diagram speaks to a visitor** (owner, 2026-11-30). Its labels say what a
thing is, not what the repository calls it: "control node" and "GPU node", not `cp-0`
and `gpu-0`; "baseline for comparison", not the number of an experiment; no priority
levels, no profile names (`minimal`, `full`), no path into the repository, no name of a
long document, and "llm-d" or "endpoint picker", not "EPP". Settings a visitor types,
as "Try it yourself" lists them, may stand as they are (`TRACING=on`,
`SANDBOX_RUNTIME=`). The `forbidden` list catches the first kinds. Where a long document
needs the internal labels, the site gets a variant of its own, `name-public.drawio`, and
the long document keeps `name.drawio`: the roadmap and the topology are such pairs, and
a change of fact has to be made in both.

## Chinese and English

English is at the root of the site and Chinese (Simplified) under `/zh/`, with a
language switch in the header that stays on the same page
([mkdocs-static-i18n](https://github.com/ultrabug/mkdocs-static-i18n), suffix layout).

- **A translation is `page.zh.md` beside `page.md`.** One file per language, in the same
  directory; the English file is untouched and renders on GitHub as before.
- **A page without a translation is shown in English under `/zh/` too**, with a note at
  its top ("此页尚未翻译"), so nothing is a 404. Those copies are left out of the search
  index, so that nothing is found twice.
- **Search** is one index for both languages; Chinese text is segmented with `jieba` at
  build time. A Chinese query finds the Chinese pages, an English one the English pages
  and any Chinese page that contains the term.
- **Navigation titles** in Chinese are under `nav_translations`: the seven of the public
  site in `mkdocs.yml`, those of the internal edition in `mkdocs.internal.yml`.
- The header of a Chinese page:
  ```yaml
  ---
  title: 路线图
  source_hash: c879a86b12ce43ad
  ---
  ```
  The body starts at `##`; the page's H1 is made from `title`. Paragraphs are not
  wrapped: a line break inside a Chinese paragraph would show as a space.

**The external pages are written in both languages**, each for its readers: the Chinese
pages of `site/` are Simplified Chinese for a mainland cloud-native audience, in short
plain sentences, not a line-by-line rendering of the English. They say the same things
and carry the same source notes. The `forbidden` list has the Chinese equivalents of
every English pattern, and the build fails if such a term appears.

**The translations of the long documents stay in the repository** for the internal
edition and are no longer published. They were written as translations of what was then
the public text: where that text left a passage out or reworded it, the Chinese page has
the public wording, and the runbook is not translated.

**Keeping them in step.** `source_hash` records which version of the English page the
translation matches. `make docs-i18n` lists every page, whether it is translated, and
which translations are behind; CI shows a stale translation as a warning on the run, not
a failure. To update one: bring `page.zh.md` in line with `page.md`, then

```sh
python3 website/i18n_status.py --stamp docs/page.zh.md
```

A new translation: copy the header above with any `source_hash`, write the page, stamp
it, and (for a file outside `site/`, `docs/` and the other linked directories, such as
`README.zh.md`) add its symbolic link in `website/content/`. The pages of `site/` are
tracked the same way: `python3 website/i18n_status.py --stamp site/*.zh.md` after
bringing them in line.

**What is translated.** Every external page, and every long document but the runbook,
has a `page.zh.md`. In
`docs/compatibility.zh.md` only the headings and the text between the tables are
Chinese: its 452 rows are the English ones, unchanged, because the other pages cite
their IDs and status names; a note at the top of the page says so. The overview, the
architecture, the two demo diagrams, the topology (both versions) and the visitor's
roadmap have Chinese-labelled versions;
the other diagrams are shown with their English labels, and their captions say so. A heading that rows
or other pages link to by its English anchor keeps it, as in
`## Unknown 列表 { #unknowns }`. Diagrams, code blocks and quoted screen texts stay as
they are in the source.

Wording used throughout: 负责人 (the owner), 沙箱 (sandbox), 网关 (gateway), 链路追踪
(tracing), 副本 (replica), 桩 (stub), 验证 (probe), 待定事项 (open decision); product,
project, command and API names stay in English, as do code, file names, metric names
and table data.

## The public build

**Decided by the owner on 2026-11-29: the site is public, on a subdomain of
jimmysong.io; on 2026-11-30: it holds the external pages only.** The repository stays
private and holds things that do not belong on a public site, so a build is **public
unless `DOCS_AUDIENCE=internal`**, and only the public build can be published. When it is
unclear whether something is sensitive, it is kept out.

What counts as sensitive: the names of the Azure resource, resource group, deployment
and endpoint; the Mac at home, Tailscale and the ports of the remote set-up; paths on the
owner's machine; account e-mail addresses; where key files are, whose account pays and
what the owner's accounts were charged; anything derived from his group photo; and,
since 2026-11-30, the name and the date of the event the lab is presented at (the site
says "a meetup talk").

The external pages are written without any of that, and three nets lie under them, in
[`public.yml`](public.yml):

| Mechanism | What it does |
| --- | --- |
| `pages_dir: site` | The built and the live site may hold no page that does not come from a Markdown file in `site/` ([`check_site.py`](check_site.py)) |
| `exclude_pages` | `docs/runbook.md`: operational notes for the owner alone. It is not in `site/`, so it cannot be built; the search still looks for it, expects a 404 for it on the live site, and fails if a rule of `_redirects` would match it |
| `forbidden` | The finished site is searched, the text inside its diagrams and `_redirects` included; one hit fails the build and removes the site. Patterns in English and in Chinese for every kind above, plus home-directory paths, e-mail addresses and the shapes of provider keys |
| `repository_links: false` | A link into the private repository, and the one in the header, becomes plain text |

**Rules that were removed on 2026-11-30.** While the long documents were published,
`public.yml` dropped three rows of "Recorded decisions" in `docs/design.md` and replaced
fifteen wordings (whose account pays, what was charged, where the keys are, the
Tailscale plan, the group photo), and `apps/demo/README.md` has a passage between
`<!-- internal:start -->` and `<!-- internal:end -->`. None of those pages is built for
the public any more, so the rules matched nothing and are gone; the markers in
`apps/demo/README.md` are comments and do no harm. The mechanisms are still in the hook
(`drop_rows`, `replace`, the markers), should an external page ever need one; a rule
that matches nothing fails the build.

The build prints what it did:

```text
public build: 7 page(s) of site/ in each language, 0 passage(s) and 0 row(s) dropped, 0 rewording(s); no forbidden string in .out/site
```

To see what a public reader sees: `make docs-serve`.

## Pages that were removed

On 2026-11-30 the public site went from 41 pages in each language to 7. Every address
that existed has a redirect to the short page that took its place, in the same language,
so nothing a visitor may have kept leads to a 404.

**How:** Cloudflare Pages reads a file named `_redirects` at the root of the uploaded
site, one rule a line: `source destination status`. The first rule that matches wins; a
`*` at the end of a source matches everything below it, and `:splat` in the destination
stands for what it matched. The file is [`../site/_redirects`](../site/_redirects); the
public build copies it to the root of the site. It is not served as a page.

| Old address (and the same under `/zh/`) | Leads to |
| --- | --- |
| `/docs/local/`, `/profiles/local/` | `/try-it/` |
| `/docs/demo/`, `/apps/demo/`, `/components/demo/` | `/demo/` |
| `/docs/architecture/`, `/docs/design/`, `/docs/sandbox-options/`, `/docs/observability-options/` | `/how-it-works/` |
| `/docs/deployment-options/`, `/docs/compatibility/`, `/docs/assets/logos/`, `/dashboards/` | `/stack/` |
| `/components/` and the other 14 pages below it, `/profiles/` and `external-api`, `minimal`, `full`, `/harness/` and `deepseek`, `/infra/` and `k3s`, `terraform` | `/stack/` |
| `/docs/roadmap/`, `/experiments/` | `/roadmap/` |
| `/docs/` (the index of the documents) | `/` |
| `/docs/assets/diagrams/name.svg` | `/diagrams/name.svg`, which exists for the diagrams the external pages show |
| `/` | Stays, with new content |

Not redirected, on purpose: `/docs/runbook/`, which was never published and must answer
404. [`check_site.py`](check_site.py) checks, before the upload, that no rule matches an
excluded page, that every destination is a page of the built site and that no rule hides
an address the site has; and after it, on the live addresses, that every rule answers
with its 301 and its destination.

## Publishing

**Live since 2026-11-29**, approved by the owner: the public build, in the Cloudflare
Pages project `agentic-infra-lab` of the owner's account.

| | |
| --- | --- |
| Address | <https://agentic-infra-lab.jimmysong.io/> (the custom domain, active since 2026-11-29) |
| Also | <https://agentic-infra-lab.pages.dev/>, the project's own address, with the same content |
| How it is updated | **By hand**, with `make docs-publish` on a machine that has the `wrangler` login. Merging to `main` does not update the site |
| Automatic deploys from CI | **Off**: the workflow's `deploy` job is skipped until the owner sets it up ("To switch automatic deploys on") |

### Publishing by hand

```sh
make docs-publish
```

[`publish.sh`](publish.sh) does, in this order, and stops at the first failure:

1. Takes `origin/main` as it is on GitHub, **not the working tree**, into
   `.out/publish-src`. A commit that is not on `main` is refused.
   `DOCS_PUBLISH_REF=<commit>` publishes an earlier commit of `main`, which is also the
   way back after a bad one.
2. Builds the public site there, strictly. There is no option for the internal build.
3. Searches the built site ([`check_site.py`](check_site.py)): the `forbidden` patterns of
   `public.yml`, the repository's address, that every page comes from `site/`, that the
   excluded pages are absent, and the rules of `_redirects`.
4. Uploads it with `wrangler pages deploy` to the project's production branch.
5. Fetches every page from the live addresses and searches them as served: each must be
   byte for byte what was built, apart from the two things the proxy is known to do on
   the custom domain ("The domain"), the excluded pages must answer 404, and every
   removed address must answer with its redirect.

`DOCS_PUBLISH_DRY_RUN=yes make docs-publish` stops after step 3 and uploads nothing.

`DOCS_CHECK_SITE_URL=no` leaves the custom domain out of step 5. The same search can be run at any time
without publishing:

```sh
.out/publish-src/.out/docs-venv/bin/python website/check_site.py .out/publish-src/.out/site \
  --rules .out/publish-src/website/public.yml --live https://agentic-infra-lab.jimmysong.io/
```

### The domain

jimmysong.io is on Cloudflare, in the same account, and the owner's other sites under it
are custom domains of Pages projects, served through Cloudflare's proxy. This one is set
up the same way: the domain is attached to the project (through the API, with the
`wrangler` login), and the zone has one record for it:

| Type | Name | Target | Proxy status |
| --- | --- | --- | --- |
| CNAME | `agentic-infra-lab` | `agentic-infra-lab.pages.dev` | Proxied |

Two settings of the jimmysong.io zone change the pages on their way through the proxy;
the `pages.dev` address serves them exactly as built:

- **Web Analytics** adds one script (`static.cloudflareinsights.com/beacon.min.js`) at
  the end of every page. The search of the live site takes it out before comparing, and
  says on how many pages it found it.
- **E-mail address obfuscation** took `@deepseek-ai/dsh@0.2.2-rc.1` on the design page
  for an address and replaced it. The pages now opt out with Cloudflare's
  `<!--email_off-->` markers (`hooks.py`). The proxy obeys the markers and removes them
  from the page it serves (two a page, 33 bytes), so the search of the live site allows
  for exactly that, and says on how many pages. Anything else still fails: a page whose
  text was replaced, or that kept one marker of the two, is reported as "not what was
  built".

### To switch automatic deploys on

Not needed: `make docs-publish` is enough. With it, every push to `main` publishes.

1. Create a token: Cloudflare dashboard, My Profile, API Tokens, Create Token, Custom
   token, permission Account / Cloudflare Pages / Edit, limited to the one account. It
   can deploy to every Pages project of the account; Cloudflare cannot limit it to one.
2. In the repository:
   ```sh
   gh secret set CLOUDFLARE_API_TOKEN        # paste the token
   gh secret set CLOUDFLARE_ACCOUNT_ID       # paste the account ID (npx wrangler whoami)
   gh variable set DOCS_SITE_URL --body https://agentic-infra-lab.jimmysong.io/
   gh variable set CLOUDFLARE_PAGES_PROJECT --body agentic-infra-lab
   ```
   The last line is the switch; `gh variable delete CLOUDFLARE_PAGES_PROJECT` is off.

Untried: the `deploy` job has never run. It uploads the same public build that CI
checked, but does not search the live site afterwards as `make docs-publish` does.

### To take the site down

Dashboard, Workers & Pages, `agentic-infra-lab`: remove the custom domain, then delete
the project; and delete the DNS record.

### The two ways

| | Cloudflare Pages' Git integration | GitHub Actions and `wrangler pages deploy` (prepared, switched off) |
| --- | --- | --- |
| Who builds | Cloudflare, from the repository | The `docs` workflow; Cloudflare receives the finished files |
| Needs | The Cloudflare GitHub app allowed to read this private repository | An API token (Account, Cloudflare Pages, Edit) and the account ID as repository secrets |
| What is uploaded | Whatever the build command produces on any branch; every branch and pull request also gets a preview address | The public build that CI built strictly and searched for forbidden strings, from `main` only |
| Changing later | A project created this way cannot be switched to direct upload; it has to be deleted and made again | Can be replaced by anything |

**Recommended for automatic deploys: GitHub Actions.** The build that was checked is the
build that is published; nothing but the public build can be uploaded; no unreviewed
branch gets an address on the internet; and Cloudflare needs no access to the private
repository. Its cost is one token in the repository's secrets.

**What is used now is a third way**, the one the owner's `contacts` site uses: an upload
from the Mac with the `wrangler` login (`make docs-publish`). It needs no token in the
repository. Of the owner's other Pages projects, eleven use the Git integration (read
with `wrangler pages project list`, 2026-11-29).

### What the workflow does

[`.github/workflows/docs.yml`](../.github/workflows/docs.yml). The `build` job runs on
every pull request and on `main`: a strict build of both audiences and the search of the
public one, no credentials; only the public build is kept. The `deploy` job is **skipped until the repository variable
`CLOUDFLARE_PAGES_PROJECT` exists**, runs for `main` only, and uploads that public build.

| Setting | Kind | Value |
| --- | --- | --- |
| `CLOUDFLARE_PAGES_PROJECT` | variable | The Pages project's name. Setting it switches deploys on |
| `CLOUDFLARE_API_TOKEN` | secret | A token with Account, Cloudflare Pages, Edit |
| `CLOUDFLARE_ACCOUNT_ID` | secret | The account ID (`npx wrangler whoami` prints it) |
| `DOCS_SITE_URL` | variable, optional | The site's address, for canonical links and the sitemap |

### If the site should be private after all

Cloudflare Access can put a login in front of a Pages site (free for up to 50 users);
the steps are in Cloudflare's [known issues, "Enable Access on your `*.pages.dev`
domain"](https://developers.cloudflare.com/pages/platform/known-issues/). Both the
`pages.dev` address and the custom domain need it, and the custom domain has to be added
before its Access application. The workflow would still upload the public build.
