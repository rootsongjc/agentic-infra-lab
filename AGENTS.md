# **AGENTS.md**

## What this repository is

Agentic Infra Lab is a reference design for an agentic AI stack ("Kubernetes The Hard Way", for agentic infra): one Apple silicon Mac, one K3s node in OrbStack, one small open model on macOS, and two demos. It is mostly **pinned configuration and documents**, plus one first-party application (`apps/demo/`). Cloud designs and alternative components are tracked in [Future plans](docs/roadmap.md). There is no Terraform code, and most `make` targets are deliberate stubs.

The repository is strict about what is real: every claim is one of *runs*, *simulated*, *stub*, *untried* or *planned*, and the README's Status table and `docs/` record which. Keep that distinction when writing code or docs; do not describe something as validated that was only rendered or probed.

## Commands

### Offline checks (no cluster, no credentials)

```sh
make virtual-test                 # render and check every profile: charts, schemas, CRD versions,
                                  # gateway references, image tags. Needs helm, python3 + PyYAML, network.
make virtual-test VIRTUAL_TEST_ARGS='--profile minimal --skip-images'   # narrow it
hack/local/selfcheck.sh           # syntax of hack/local scripts, every versions.yaml path they read, key-leak scan

cd apps/demo && python -m pytest -q tests          # demo app tests (run from apps/demo, as CI does)
cd apps/demo && python -m pytest -q tests/test_i18n.py -k tables   # one file / one test
```

The demo tests need only `pip install -r apps/demo/requirements-test.txt`; they import neither the DeepSeek Harness SDK nor the OpenSandbox packages, and use no network.

To look at the presenter's page without a cluster: `cd apps/demo && python -m ail_demo.simulate` (needs `uvicorn websockets`; prints a URL on 127.0.0.1:8090).

### Documentation site

```sh
make docs                                  # strict public build into .out/site (also creates .out/docs-venv)
make docs DOCS_AUDIENCE=internal           # every document of the repository; never published
make docs-serve                            # port 8000 on localhost and LAN IPv4
make docs-serve DOCS_AUDIENCE=internal     # http://127.0.0.1:8000 by default
cd website && ../.out/docs-venv/bin/python -m unittest     # website unit tests (needs make docs first)
make docs-i18n                             # which pages are translated, which are stale (warning only)
make diagrams                              # re-export changed draw.io diagrams; needs draw.io desktop
make diagrams-check                        # exports are current; no draw.io needed
```

`make docs-publish` **publishes to the live public site** (from `origin/main`, not the working tree). Run it only when asked.

### Local stack (Mac with OrbStack; creates and changes a cluster)

```sh
make provision PROFILE=local
make bootstrap PROFILE=local
make deploy PROFILE=local [TRACING=on] [SANDBOX_RUNTIME=gvisor|kata|runc]
make verify PROFILE=local      # one line per layer; also runs one stage job
make demo PROFILE=local        # port-forward and the presenter's URL
make destroy PROFILE=local
```

- `TRACING=on` must be given to `deploy` and `verify` alike; `SANDBOX_RUNTIME=kata` is refused in the local profile.
- With provider keys in `.env.local`, `make verify` and `hack/preshow.sh --job` run a **billed** image edit (Azure sends one edit request per job by default).
- `make deploy-kagent PROFILE=full` installs into whatever cluster the current kubeconfig context points at.
- Everything else (`provision` for Cloud profiles, `benchmark`, ...) prints "not implemented yet".

### CI

`.github/workflows/virtual-test.yml` runs `selfcheck.sh`, the demo tests and `make virtual-test`. `.github/workflows/docs.yml` runs `python3 website/i18n_status.py --github`, `make diagrams-check`, strict builds of both editions, `website/check_site.py` and the website unit tests.

## Architecture

### Configuration: versions, profiles, components

- `versions.yaml` is the single source of pinned versions, chart versions, image tags and SHA-256 checksums. The `hack/local/*.sh` scripts read it through `ver <dotted/path>`; `selfcheck.sh` fails when a path a script reads is missing.
- `profiles/<name>/profile.yaml` is an **ordered list of install steps**, each a Helm chart (with layered values files) or a manifest directory. Steps can be conditioned with `runtime: [kata]` and `tracing: ["on"]`.
- `components/<name>/` holds only values files and manifests, one directory per layer.
- The same step list has two consumers: `hack/virtual_test.py` renders and checks it offline, and `hack/local/deploy.py` applies it (`kubectl apply --server-side`, `helm upgrade --install`), importing `Fetcher` and `steps_for` from the test module. A change to a profile, a values file or a manifest is finished when `make virtual-test` passes.

The virtual test also checks configuration against code and against itself. The ones most likely to fail after an edit:

- `mcp-tools`: the tools the gateway's `/mcp` endpoint offers the role `agent` must be exactly the tools the demo's agent calls (`apps/demo/ail_demo/agent.py`). Add or rename a tool in `components/agentgateway/manifests/mcp.yaml` and in `agent.py` together.
- `gateway-refs`: every route's parent Gateway, listener and backend must exist; a Service nothing creates yet must be declared `unbuilt` on its step.
- `namespace`: every namespace must be created by an earlier step (no `helm --create-namespace`).
- `demo-limits`: the rendered `demo-limits` ConfigMap must match `demo_concurrency` in the profile.
- `tracing`, `sandbox-egress`, `sandbox-runtime`: see the docstring at the top of `hack/virtual_test.py`, which lists every check.

### The demo application (`apps/demo/`)

The shared Docker image runs the photo application, the OpenSandbox MCP server and the sandbox job scripts (`sandbox/normalize.py`, `finish.py`, `upload.py`). The rollout demo uses the image for its console, checkout fixture, reader and writer.

`ail_demo/main.py` runs two servers in one process: the web application on 8080 (`web.py`) and the `edit_image` MCP tool on 8081.

A photo job, as `worker.py` runs it:

1. The presenter's page (plain HTML/CSS/JS in `static/`, no build step, no framework) sends a photo and a theme through Agentgateway's public listener.
2. The job takes a sandbox and a harness runtime that were **started ahead** (`Prepared`, `AIL_WARM`). Each serves exactly one job and is then deleted.
3. The agent (`agent.py`) is a DeepSeek Harness runtime process per job, started with a generated profile patch. The patch points the model provider and the one MCP server at Agentgateway with the job's `traceparent`, disables every built-in harness tool, and leaves the agent two tools: the sandbox's `normalize` and `finish` (through the gateway) and `edit_image`.
4. `edit_image` answers at once; the edit runs on while the agent makes its last call, and `finish` waits in the sandbox for the picture.

The application does not trust the agent's account: a job is done only if `edit_image` really produced a picture and the labelled picture is in the sandbox. The agent gets one reminder, then the application runs the step itself and the page says so.

Invariants worth knowing before changing it:

- **With `max_concurrent_jobs == 1`** (the local profile) `edit_image` takes no `job_id` and the task text omits it; with more, both change (`main.py`, `agent.task`). The tool name in prompts is `mcp__tools__image_edit_image`.
- **A sandbox has one way out**: Agentgateway's `egress` listener, used as its HTTP proxy; a `NetworkPolicy` closes the rest. The photo egress drill depends on this.
- **Text sent to the page is a key and its values, never a sentence** (`i18n.py`: `K`, `m`, `raw`). The sentences are in `static/strings.en.json` and `strings.zh.json`, with the same keys. `test_i18n.py` fails on a key one language lacks, a sentence whose placeholders differ, a key used in code but missing from the tables, and a key no code uses.
- **`pipeline.py` derives what the page shows from the job's record.** A step is `done` only when the record says it happened; the page never animates or times anything itself (`test_console.py`).
- **Settings come from the environment only** (`config.py`), and keys are never logged. Themes are `Theme` tuples in `config.py`: a short `instruction` for the agent and a `detail` the application adds to its prompt.

### Kubernetes rollout troubleshooting

`hack/local/release-demo.sh deploy` installs the release demo after Local. The console uses a separate read-only MCP endpoint, independently validates Kubernetes evidence in a sandbox, and calls the scoped writer only on an operator action. It verifies an approved repair against the Deployment, EndpointSlices and the checkout Service. The initial fixture has a deliberate readiness fault, so run the base `make verify` before installing it or after repair.

### The image step (`ail_demo/imaging/`)

One interface, `edit(image, prompt) -> image` (`ImageBackend`). Which implementation runs is chosen by `resolve_kind`: Azure when its three settings are present, else Alibaba Model Studio when `IMAGE_API_KEY` is set, else `stub`; Model Studio is the fallback when Azure refuses or fails. Without credentials nothing calls a paid API, and the tests never do. `simulate.py` stands in for everything behind the page, filling the job record through the real worker's methods.

### Documents and site

- The long documents in `docs/` (and the READMEs of `apps/`, `components/`, `profiles/`, ...) are the internal record: design, evidence, and dated decisions ("owner decision 2026-11-29"). A change of behaviour or of a decision is recorded there with its date.
- The public site is built from `site/` **only** (`mkdocs.yml`): short pages for visitors, each with a `.zh.md`. The internal edition (`mkdocs.internal.yml`) builds every document where it lies, through the symlinks in `website/content/`; every Markdown file must be in its navigation or the build fails.
- A number stated on a public page carries a source note that names the long document and the exact text it was taken from, and the build fails when that text is gone:

  ```markdown
  <!-- source: docs/local.md "The default is `http://127.0.0.1:8088/`." -->
  ```

  So when a measurement changes in a long document, the public page that states it must change too.
- The public build fails on any string matched by `website/public.yml` (`forbidden`, English and Chinese): Azure resource names, paths on the owner's machine, e-mail addresses, key shapes, the event's name and date, internal identifiers in the labels of published diagrams. When in doubt, keep it out.
- Translations are `page.zh.md` beside `page.md`. The English source hashes are tracked by translation path in `website/translation_hashes.json`. After bringing a translation in line: `python3 website/i18n_status.py --stamp docs/page.zh.md`. A stale translation produces a CI warning.
- Diagrams are draw.io sources in `docs/assets/diagrams/` with committed SVG exports and `exports.json`. Commit the `.drawio`, the `.svg` and `exports.json` together. A file with pages `en` and `zh` gives `name.svg` and `name-zh.svg`; a public page uses a `-public` variant where the internal labels would leak, and a change of fact must then be made in both files.

## Gotchas

- `hack/__pycache__/virtual_test.cpython-313.pyc` is tracked although `__pycache__/` is git-ignored. It is rewritten whenever `deploy.py` imports `virtual_test`, which is why it shows as modified; leave it out of commits.
- `.out/` is local output (the docs virtualenv, the kubeconfig, downloads, the built site) and `.env.local` holds the provider keys; both are git-ignored. `selfcheck.sh` fails CI on anything in a tracked file shaped like a provider key.
- Nothing is installed system-wide: `kubectl`, K3s, gVisor, llama.cpp, kubeconform and the kagent CLI are fetched into `.out/` at the versions and checksums in `versions.yaml`.
- Commit subjects are a capitalized area followed by what changed ("Docs site: short pages for visitors ..."); pull requests are squash-merged.
