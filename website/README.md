# website

The documentation site: [MkDocs](https://www.mkdocs.org) with the
[Material](https://squidfunk.github.io/mkdocs-material/) theme, built from the Markdown
files where they already are. Its public edition is published on Cloudflare Pages, by
hand: see "Publishing".

```sh
make docs                          # strict build of the public site into .out/site
make docs DOCS_AUDIENCE=internal   # every document as it is, for reading on this machine
make docs-serve                    # http://127.0.0.1:8000, rebuilt on change
make docs-i18n                     # which pages have a Chinese translation, which are stale
make docs-publish                  # PUBLISHES the public build of main; see "Publishing"
make diagrams                      # re-export the draw.io diagrams that changed; see "Diagrams"
make diagrams-check                # every diagram has an up-to-date export (CI runs it)
```

Both install into a virtualenv under the git-ignored `.out/`; nothing is installed
system-wide.

## How it is put together

| File | What it is |
| --- | --- |
| [`../mkdocs.yml`](../mkdocs.yml) | Configuration and the navigation |
| `content/` | `docs_dir`: symbolic links to `README.md`, `docs/`, `experiments/`, `components/`, `profiles/`, `harness/`, `apps/`, `infra/`, `dashboards/`, and the site's stylesheet |
| [`hooks.py`](hooks.py) | Which files are published, links to files that are not pages, the public build, Mermaid |
| [`public.yml`](public.yml) | What a public build leaves out, drops, rewords and refuses |
| [`requirements.in`](requirements.in), [`requirements.txt`](requirements.txt) | The two packages asked for, and every package pinned with hashes |
| [`fetch-mermaid.sh`](fetch-mermaid.sh) | Fetches the pinned Mermaid bundle, checked against its sha512 |
| [`i18n_status.py`](i18n_status.py) | `make docs-i18n`: which pages are translated, and which translations are behind their source |
| [`publish.sh`](publish.sh), [`check_site.py`](check_site.py) | `make docs-publish`, and the search of the built and of the live site that it runs |
| [`../hack/diagrams.py`](../hack/diagrams.py) | `make diagrams` and `make diagrams-check`: the draw.io diagrams and their exports |
| [`test_check_site.py`](test_check_site.py) | Unit tests of what that search allows for: `cd website && ../.out/docs-venv/bin/python -m unittest` |

**One source of truth.** No document was moved or copied. MkDocs wants all pages under
one directory, and refuses the repository root (its output directory may not lie inside
it). `content/` therefore holds symbolic links that mirror the repository's layout: the
page built from `docs/design.md` has the path `docs/design.md`, so a relative link such
as `../apps/demo/README.md` means the same on GitHub and on the site, and MkDocs checks
it. The alternatives were worse: a plugin that pulls files in from outside `docs_dir`
gives them new paths and breaks their relative links; copies drift.

**What is published.** Only Markdown pages, `content/stylesheets/` and the exported
diagrams (`docs/assets/diagrams/*.svg`; not their draw.io sources, not the logo files). The links lead into
the source tree, and the hook removes everything else, so no script, manifest or
application file reaches the site. Every Markdown file must be in the navigation
(`mkdocs.yml`); one that is not fails the build.

**Links.** A link to a directory with a README becomes a link to that page. A link to a
file that is not a page (a script, a manifest) becomes a link to that file on GitHub in
an internal build, and plain text in a public one, because the repository is private.
A link to something that does not exist, or to a missing anchor, fails the build. Heading
anchors follow GitHub's rules, so `page.md#anchor` works in both places.

**Mermaid.** Mermaid is served by the site itself, pinned, and only on pages that have a
diagram; the theme's default is to load an unpinned copy from a CDN in the reader's
browser. Large diagrams keep a readable size and scroll sideways. The sequence diagrams
and the dependency graph of the install order are Mermaid; the architecture and flow
diagrams are drawn with draw.io ("Diagrams" below).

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

| Diagram | Shown in | Chinese labels |
| --- | --- | --- |
| `overview` | `README.md` | `overview-zh.svg` |
| `architecture` | `docs/architecture.md` | `architecture-zh.svg` |
| `demo-act1`, `demo-act3` | `docs/demo.md`, `apps/demo/README.md` | `demo-act1-zh.svg`, `demo-act3-zh.svg` |
| `topology` | `docs/deployment-options.md`, `docs/local.md` | `topology-zh.svg` |
| `sandbox-runtimes` | `docs/sandbox-options.md`, `experiments/README.md` | The English image |
| `telemetry`, `one-trace` | `docs/observability-options.md` | The English image |
| `install-order`, `gpu-budget` | `docs/design.md` | The English image |
| `experiment-1`, `experiment-3` | `experiments/README.md` | The English image |
| `roadmap` | `docs/roadmap.md` | The English image |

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
left out of that search, being images. A diagram that is useful only in a page that is
not published must not lie in `docs/assets/diagrams/`: everything there is published.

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
- **Navigation titles** in Chinese are in `mkdocs.yml`, under `nav_translations`.
- The header of a Chinese page:
  ```yaml
  ---
  title: 路线图
  source_hash: c879a86b12ce43ad
  ---
  ```
  The body starts at `##`; the page's H1 is made from `title`. Paragraphs are not
  wrapped: a line break inside a Chinese paragraph would show as a space.

**The Chinese pages are translations of the public text.** Where the public build leaves
a passage out or rewords it, the Chinese page has the public wording and nothing else,
and the runbook is not translated. So a `page.zh.md` holds nothing that `public.yml`
would have to remove, and the `forbidden` list has the Chinese equivalents as the net
under that: the build fails if such a term appears.

**Keeping them in step.** `source_hash` records which version of the English page the
translation matches. `make docs-i18n` lists every page, whether it is translated, and
which translations are behind; CI shows a stale translation as a warning on the run, not
a failure. To update one: bring `page.zh.md` in line with `page.md`, then

```sh
python3 website/i18n_status.py --stamp docs/page.zh.md
```

A new translation: copy the header above with any `source_hash`, write the page, stamp
it, and (for a file outside `docs/` and the other linked directories, such as
`README.zh.md`) add its symbolic link in `website/content/`.

**What is translated.** Every published page has a `page.zh.md`. In
`docs/compatibility.zh.md` only the headings and the text between the tables are
Chinese: its 452 rows are the English ones, unchanged, because the other pages cite
their IDs and status names; a note at the top of the page says so. The overview, the
architecture, the two demo diagrams and the topology have Chinese-labelled versions;
the other diagrams are shown with their English labels, and their captions say so. A heading that rows
or other pages link to by its English anchor keeps it, as in
`## Unknown 列表 { #unknowns }`. Diagrams, code blocks and quoted screen texts stay as
they are in the source.

Wording used throughout: 负责人 (the owner), 沙箱 (sandbox), 网关 (gateway), 链路追踪
(tracing), 副本 (replica), 桩 (stub), 验证 (probe), 待定事项 (open decision); product,
project, command and API names stay in English, as do code, file names, metric names
and table data.

## The public build

**Decided by the owner on 2026-11-29: the site is public, with sensitive content left out
or reworded, on a subdomain of jimmysong.io.** The repository stays private and holds
things that do not belong on a public site, so a build is **public unless
`DOCS_AUDIENCE=internal`**, and only the public build can be published. When it is
unclear whether something is sensitive, it is kept out.

What counts as sensitive: the names of the Azure resource, resource group, deployment
and endpoint; the Mac at home, Tailscale and the ports of the remote set-up; paths on the
owner's machine; account e-mail addresses; where key files are and what his accounts
were charged; anything derived from his group photo.

Two things were done in the documents themselves, because no reader needs the value: the
Azure deployment's name is `<deployment>`, and the resource's region is "the eastern
United States". Everything else is left as written and handled by the public build, in
[`public.yml`](public.yml):

| Mechanism | What it does | Now |
| --- | --- | --- |
| `exclude_pages` | The page is not built | `docs/runbook.md`: operational notes for the owner alone |
| `<!-- internal:start -->` ... `<!-- internal:end -->` in a document | The passage becomes a one-line note that something is left out | `apps/demo/README.md`: the comparison of image models on the owner's group photo |
| `drop_rows` | A table row is removed | Three rows of "Recorded decisions" in `docs/design.md`: the demo runs from the Mac at home; access is Tailscale only; where the key is kept on the owner's machine |
| `replace` | Wording is replaced | Whose account pays; what the owner's accounts were charged; "price does not matter"; where the keys are on his Mac; the Tailscale plan; the group photo |
| `repository_links: false` | Links into the private repository, and the one in the header, become plain text | All pages |
| `forbidden` | The finished site is searched, the text inside its diagrams included; one hit fails the build and removes the site | Patterns for every kind above, plus home-directory paths, e-mail addresses and the shapes of provider keys |

A `replace` or `drop_rows` rule that no longer matches anything fails the build, so the
lists cannot go stale unnoticed; a new sentence of a kind already ruled out is caught by
`forbidden`. The build prints what it did:

```text
public build: 1 page(s) left out, 1 passage(s) and 3 row(s) dropped, 17 rewording(s); no forbidden string in .out/site
```

To keep something else off the site, add it to `public.yml` or put the markers around
it. To see what a public reader sees: `make docs-serve`.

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
   `public.yml`, the repository's address, and that the excluded pages are absent.
4. Uploads it with `wrangler pages deploy` to the project's production branch.
5. Fetches every page from the live addresses and searches them as served: each must be
   byte for byte what was built, apart from the two things the proxy is known to do on
   the custom domain ("The domain"), and the excluded pages must answer 404.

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
every pull request and on `main`: a strict build of both audiences, no credentials; only
the public build is kept. The `deploy` job is **skipped until the repository variable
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
