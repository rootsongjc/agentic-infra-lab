# website

The documentation site: [MkDocs](https://www.mkdocs.org) with the
[Material](https://squidfunk.github.io/mkdocs-material/) theme, built from the Markdown
files where they already are. Not published anywhere yet: see "Publishing".

```sh
make docs                          # strict build of the public site into .out/site
make docs DOCS_AUDIENCE=internal   # every document as it is, for reading on this machine
make docs-serve                    # http://127.0.0.1:8000, rebuilt on change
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

**One source of truth.** No document was moved or copied. MkDocs wants all pages under
one directory, and refuses the repository root (its output directory may not lie inside
it). `content/` therefore holds symbolic links that mirror the repository's layout: the
page built from `docs/design.md` has the path `docs/design.md`, so a relative link such
as `../apps/demo/README.md` means the same on GitHub and on the site, and MkDocs checks
it. The alternatives were worse: a plugin that pulls files in from outside `docs_dir`
gives them new paths and breaks their relative links; copies drift.

**What is published.** Only Markdown pages and `content/stylesheets/`. The links lead into
the source tree, and the hook removes everything else, so no script, manifest or
application file reaches the site. Every Markdown file must be in the navigation
(`mkdocs.yml`); one that is not fails the build.

**Links.** A link to a directory with a README becomes a link to that page. A link to a
file that is not a page (a script, a manifest) becomes a link to that file on GitHub in
an internal build, and plain text in a public one, because the repository is private.
A link to something that does not exist, or to a missing anchor, fails the build. Heading
anchors follow GitHub's rules, so `page.md#anchor` works in both places.

**Diagrams.** Mermaid is served by the site itself, pinned, and only on pages that have a
diagram; the theme's default is to load an unpinned copy from a CDN in the reader's
browser. Large diagrams keep a readable size and scroll sideways.

**Dependencies.** `requirements.txt` is compiled from `requirements.in`; after editing
the latter:

```sh
uv pip compile website/requirements.in --universal --python-version 3.12 \
  --generate-hashes --default-index https://pypi.org/simple -o website/requirements.txt
```

The file must not name a package index: pip on a developer's machine may be set to a
mirror, and the hashes make that safe.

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
| `forbidden` | The finished site is searched; one hit fails the build and removes the site | Patterns for every kind above, plus home-directory paths, e-mail addresses and the shapes of provider keys |

A `replace` or `drop_rows` rule that no longer matches anything fails the build, so the
lists cannot go stale unnoticed; a new sentence of a kind already ruled out is caught by
`forbidden`. The build prints what it did:

```text
public build: 1 page(s) left out, 1 passage(s) and 3 row(s) dropped, 17 rewording(s); no forbidden string in .out/site
```

To keep something else off the site, add it to `public.yml` or put the markers around
it. To see what a public reader sees: `make docs-serve`.

## Publishing

**Nothing is published, and nothing was created at Cloudflare or in the repository's
settings.** Going live is a separate step that the owner approves, after he has seen the
list of what is left out and a local preview.

### The two ways

| | Cloudflare Pages' Git integration | GitHub Actions and `wrangler pages deploy` (prepared here) |
| --- | --- | --- |
| Who builds | Cloudflare, from the repository | The `docs` workflow; Cloudflare receives the finished files |
| Needs | The Cloudflare GitHub app allowed to read this private repository | An API token (Account, Cloudflare Pages, Edit) and the account ID as repository secrets |
| What is uploaded | Whatever the build command produces on any branch; every branch and pull request also gets a preview address | The public build that CI built strictly and searched for forbidden strings, from `main` only |
| Changing later | A project created this way cannot be switched to direct upload; it has to be deleted and made again | Can be replaced by anything |

**Recommended: GitHub Actions.** The build that was checked is the build that is
published; nothing but the public build can be uploaded; no unreviewed branch gets an
address on the internet; and Cloudflare needs no access to the private repository. Its
cost is one token in the repository's secrets, which can deploy to any Pages project of
the account (Cloudflare cannot limit a token to one project).

The owner's other sites, for comparison (read with `wrangler pages project list`,
2026-11-29): eleven Pages projects use the Git integration; `contacts` is uploaded with
`wrangler pages deploy` from the Mac. That third way works here too, with no token and no
workflow: `make docs && npx wrangler pages deploy .out/site --project-name agentic-infra-lab --branch main`.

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

### The domain

jimmysong.io is on Cloudflare: its name servers are Cloudflare's, and every site of the
owner's under it (`contacts`, `docs`, `draft`, `awesome`, `landscape`, `md`, ...) is a
custom domain of a Pages project in the same account, served through Cloudflare's proxy
(read with `dig` and `wrangler pages project list`, 2026-11-29; the zone's settings
themselves could not be read with the login on this Mac). A new subdomain is set up the
same way. Three names that are free today; the choice is the owner's:

| Name | For | Against |
| --- | --- | --- |
| `agentic-infra-lab.jimmysong.io` | The repository's name; says what it is | Long |
| `agentic-infra.jimmysong.io` | Shorter | Close to the existing `ai-infra.jimmysong.io`, which is another site |
| `lab.jimmysong.io` | Short | Generic: it takes the name for every later lab |

### Steps for the owner

1. Look at the public site (`make docs-serve`) and at the list of what is left out, and
   adjust [`public.yml`](public.yml) if something else should stay out.
2. Create the project (the name `docs` is taken by another of the owner's sites):
   `npx wrangler pages project create agentic-infra-lab --production-branch main`.
   It prints the project's `pages.dev` address, called `<project>.pages.dev` below.
3. Create the token: Cloudflare dashboard, My Profile, API Tokens, Create Token, Custom
   token, permission Account / Cloudflare Pages / Edit, limited to the one account.
4. In the repository:
   ```sh
   gh secret set CLOUDFLARE_API_TOKEN        # paste the token
   gh secret set CLOUDFLARE_ACCOUNT_ID       # paste the account ID
   gh variable set DOCS_SITE_URL --body https://<name>.jimmysong.io/
   gh variable set CLOUDFLARE_PAGES_PROJECT --body agentic-infra-lab
   gh workflow run docs.yml --ref main       # or wait for the next push to main
   ```
5. The domain: dashboard, Workers & Pages, the project, **Custom domains**, **Set up a
   custom domain**, enter `<name>.jimmysong.io`, **Continue**, **Activate domain**.
   Because the zone is in the same account, Cloudflare adds the DNS record itself:

   | Type | Name | Target | Proxy |
   | --- | --- | --- | --- |
   | CNAME | `<name>` | `<project>.pages.dev` | Proxied |

   The certificate is issued within minutes. `wrangler` has no command for this step.
   The `pages.dev` address keeps working beside the custom domain.

To switch publishing off again: `gh variable delete CLOUDFLARE_PAGES_PROJECT`. To take
the site down: delete the custom domain and the project in the dashboard.

Not tried: nothing was created, so the deploy job and the domain steps follow
Cloudflare's documentation ([direct upload with CI](https://developers.cloudflare.com/pages/how-to/use-direct-upload-with-continuous-integration/),
[custom domains](https://developers.cloudflare.com/pages/configuration/custom-domains/))
as read on 2026-11-29.

### If the site should be private after all

Cloudflare Access can put a login in front of a Pages site (free for up to 50 users);
the steps are in Cloudflare's [known issues, "Enable Access on your `*.pages.dev`
domain"](https://developers.cloudflare.com/pages/platform/known-issues/). Both the
`pages.dev` address and the custom domain need it, and the custom domain has to be added
before its Access application. The workflow would still upload the public build.
