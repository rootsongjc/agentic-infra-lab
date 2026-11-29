# website

The documentation site: [MkDocs](https://www.mkdocs.org) with the
[Material](https://squidfunk.github.io/mkdocs-material/) theme, built from the Markdown
files where they already are. Not published anywhere yet: see "Publishing".

```sh
make docs                          # strict build of the public site into .out/site
make docs DOCS_AUDIENCE=internal   # every document as it is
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
| [`public.yml`](public.yml) | What a public build leaves out, rewords and refuses |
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

**Links.** A link to a file that is not a page (a script, a manifest) becomes a link to
that file on GitHub, and a link to a directory with a README becomes a link to that page.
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

## Public and internal builds

The repository is private and holds things that do not belong on a public site. A build
is therefore **public unless `DOCS_AUDIENCE=internal`**, and a public build applies
[`public.yml`](public.yml):

- `exclude_pages`: pages that are not built. Now: `docs/runbook.md` (how the Mac at home
  is reached from the venue, what the owner sets up, the log of billed runs).
- `replace`: wording replaced before rendering. Now: the name of the Azure deployment,
  whose account pays for the image model, and "price does not matter". A rule that no
  longer matches anything fails the build, so the list cannot go stale unnoticed.
- `forbidden`: regular expressions searched for in the finished site. One hit fails the
  build. This catches a new sentence of a kind already ruled out, a home-directory path,
  a personal e-mail address, or the shape of a provider key.

The source files are never changed. To keep something else off the public site, add it
to `public.yml`; to publish something after all, remove its rule there.

## Publishing

**Nothing is published, and nothing was created at Cloudflare or in the repository's
settings.** Whether the site is public or behind a login is the owner's decision.

### The two ways

| | Cloudflare Pages' Git integration | GitHub Actions and `wrangler pages deploy` (prepared here) |
| --- | --- | --- |
| Who builds | Cloudflare, from the repository | The `docs` workflow; Cloudflare receives the finished files |
| Needs | The Cloudflare GitHub app allowed to read this private repository | An API token (Account, Cloudflare Pages, Edit) and the account ID as repository secrets |
| What is uploaded | Whatever the build command produces on any branch; every branch and pull request also gets a preview address | The site that CI built strictly and searched for forbidden strings, from `main` only |
| Changing later | A project created this way cannot be switched to direct upload; it has to be deleted and made again | Can be replaced by anything |

**Recommended: GitHub Actions.** The build that was checked is the build that is
published; the public/internal switch and the Access check sit in one reviewed file; no
unreviewed branch gets an address on the internet; and Cloudflare needs no access to the
private repository. Its cost is one token in the repository's secrets, which can deploy
to any Pages project of the account (Cloudflare cannot limit a token to one project).

The owner's other sites, for comparison (read with `wrangler pages project list`,
2026-11-29): eleven Pages projects use the Git integration; `contacts` is uploaded with
`wrangler pages deploy` from the Mac. That third way works here too, with no token and no
workflow: `make docs && npx wrangler pages deploy .out/site --project-name agentic-infra-lab --branch main`.

### What the workflow does

[`.github/workflows/docs.yml`](../.github/workflows/docs.yml). The `build` job runs on
every pull request and on `main`: a strict build of both audiences, no credentials. The
`deploy` job is **skipped until the repository variable `CLOUDFLARE_PAGES_PROJECT`
exists**, and runs for `main` only. It uploads the public build. With the variable
`DOCS_AUDIENCE=internal` it uploads the internal build, and only after every address in
`DOCS_ACCESS_URLS` has answered with a Cloudflare Access login.

| Setting | Kind | Value |
| --- | --- | --- |
| `CLOUDFLARE_PAGES_PROJECT` | variable | The Pages project's name. Setting it switches deploys on |
| `CLOUDFLARE_API_TOKEN` | secret | A token with Account, Cloudflare Pages, Edit |
| `CLOUDFLARE_ACCOUNT_ID` | secret | The account ID (`npx wrangler whoami` prints it) |
| `DOCS_SITE_URL` | variable, optional | The site's address, for canonical links and the sitemap |
| `DOCS_AUDIENCE` | variable, optional | `internal` to publish every document as it is. Only behind Access |
| `DOCS_ACCESS_URLS` | variable, with `internal` | Every address of the site, separated by spaces |

### Steps for the owner: a public site

1. Read the review list in the pull request that added this directory, and adjust
   [`public.yml`](public.yml) if something else should stay out.
2. Create the project (the name `docs` is taken by another of the owner's sites):
   `npx wrangler pages project create agentic-infra-lab --production-branch main`.
   It prints the project's `pages.dev` address.
3. Create the token: Cloudflare dashboard, My Profile, API Tokens, Create Token, Custom
   token, permission Account / Cloudflare Pages / Edit, limited to the one account.
4. In the repository:
   ```sh
   gh secret set CLOUDFLARE_API_TOKEN        # paste the token
   gh secret set CLOUDFLARE_ACCOUNT_ID       # paste the account ID
   gh variable set CLOUDFLARE_PAGES_PROJECT --body agentic-infra-lab
   gh workflow run docs.yml --ref main       # or wait for the next push to main
   ```

To switch publishing off again: `gh variable delete CLOUDFLARE_PAGES_PROJECT`.

Links from the site to files of the repository (scripts, manifests) lead to GitHub and
ask for a login while the repository is private.

### Steps for the owner: a private site, behind Cloudflare Access

Access puts a login (a one-time code by e-mail, or GitHub or Google) in front of the
site; the free Zero Trust plan covers up to 50 users. Do this **before the first
deploy**, so that nothing is public in between:

1. Step 2 above (create the project).
2. Dashboard, Workers & Pages, the project, Settings, General: **Enable access policy**.
   This protects the preview addresses (`*.<project>.pages.dev`) only.
3. Select **Manage** on that policy; under Access, Applications, open the project's
   application, **Configure**, and in **Public hostname** delete the `*` from the
   subdomain field. Save. Now the `pages.dev` address itself is protected. In the
   application's policy, allow exactly the e-mail addresses that may read the site.
4. Back in the project's settings, **Enable access policy** once more, so that the
   preview addresses are protected again. There are now two Access applications.
5. Check: `curl -sI https://<project>.pages.dev/` answers `302` with a `location` on
   `cloudflareaccess.com`.
6. Steps 3 and 4 of the public site, and, to publish every document as it is:
   ```sh
   gh variable set DOCS_AUDIENCE --body internal
   gh variable set DOCS_ACCESS_URLS --body "https://<project>.pages.dev/"
   ```
   Without these two the site is the public build, behind the login.

Source: [Cloudflare Pages, known issues, "Enable Access on your `*.pages.dev` domain"](https://developers.cloudflare.com/pages/platform/known-issues/)
(read 2026-11-29). Not tried here: nothing was created.

### A custom domain

1. Dashboard, Workers & Pages, the project, **Custom domains**, **Set up a domain**, for
   example `agentic-infra-lab.jimmysong.io`. The zone is in the same Cloudflare account,
   so Cloudflare creates the CNAME record itself. `wrangler` has no command for this.
2. `gh variable set DOCS_SITE_URL --body https://agentic-infra-lab.jimmysong.io/`
3. For a private site: add the domain **first**, then the login (a custom domain cannot
   be added to a hostname that already has an Access policy). Zero Trust, Access
   controls, Applications, **Create new application**, **Self-hosted**, add the custom
   domain as public hostname, with the same policy. Then add the address to
   `DOCS_ACCESS_URLS`. Without this application the custom domain shows a login that
   does not work, and the `pages.dev` address must stay protected too, or it is a way
   around the login.
