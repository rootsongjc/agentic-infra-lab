# Knowledge query P0 boundary draft

Status: local public/project snapshot reader tested with synthetic fixtures;
no production integration or private retrieval implemented.
This directory owns the proposed external CLI and its future synthetic tests.
It does not reuse the runtime adapter: runtime state is not authoritative project
knowledge. No service, registration, permission change or remote publication is
part of this draft.

## Runnable slice

Run `python3 -m unittest discover -s tools/knowledge_query -v` (9 passed).
Invoke `python3 tools/knowledge_query/query.py REPO FULL_COMMIT index.md
--allow index.md --domain public`. The owner supplies a trusted public checkout
and allowlist. Read the index first, then explicitly request allowlisted units
at the same commit; index text never automatically expands permissions.
Public visibility is an owner prerequisite, not verified by this slice. Do not
point it at private repositories, including in project mode: this CLI is not a
security boundary against its caller. The private domain always denies.

Output includes path, commit, UTC observation time, bytes and explicit remote
freshness uncertainty. No audit log or cache is written. Synthetic tests cover
fixed snapshots despite dirty files, equal source versions, allowlist denial,
private denial, symlinks, traversal, budget, unavailable objects and an unavailable
remote with no sync attempt. These are local function tests, not two Bot
integration tests. Fetch, locks, provider identity/visibility verification and
sync failure recovery remain unimplemented; no real network was tested.

## Verified discovery and unknowns

### Synthetic owner synchronization slice

`sync.Source` is an import-only owner primitive, with no production private CLI
switch. It fetches the configured branch to a dedicated bare cache candidate
ref, locks across snapshot selection and reading, and atomically records the
last verified commit. No source checkout refs or dirty files change. The caller
must supply a trusted verifier returning immutable ID, exact full_name, private
and authorized. These values are rechecked before content release. Missing or
negative verification denies cached bodies. Failed refresh with successful
authorization retains the last snapshot as unknown; no-refresh reads are stale.
The cache contains private Git objects and requires an owner-controlled isolated
directory. Its state file records metadata only; no application body log exists.

This is tested only with generated local repositories and synthetic verifier
callbacks. No GitHub identity adapter is implemented or live repository queried.
There is no guarantee against same-UID interference, malicious owner callbacks,
cache symlink substitution or revocation immediately after the final check.
Do not enable real private sources until isolation, authenticated principal to
repository binding and provider permissions have been independently validated.
The concurrent test represents two synthetic authorized calls, not two real Bots.

Manual evaluation needs only Python and Git: run the tests from this checkout;
there is no installation or registration. Removal of the module and disposable
fixture caches reverses evaluation. Production enablement remains default deny.
Local pending suggestions should use an owner-controlled file outside version
control with keys `file`, `fact`, `source`, `date`, `status: pending`,
`confidence`, and `reason`; no application, commit or external transmission is
automatic. P1 remains unimplemented.

Local read-only CLI probes on 2026-12-18 established that `orca skills get
orchestration` returns a version-matched guide. That guide documents runtime-issued
task and dispatch handles, worker messaging and skill reference discovery.
These are routing handles, not proof that the calling process is authorized to
read private content. The guide explicitly distinguishes runtime access failures.
Generic `skills`, `bot` and `hooks` help probes did not establish an enforceable
private-data authorization interface. Registration locations, hook enforcement,
Bot principal authentication and revocation guarantees remain unknown. No
installed configuration or private memories were inspected. Do not infer those
guarantees from an agent's account of its identity.

## Proposed contract

The trusted owner supplies policy outside the public repository. Requests carry
task purpose, requested domain, exact path allowlist and byte budget. All domains
default deny. Public writing permits public sources only and must never consult
personal preferences or a private cache. Private task routing begins at MEMORY.md
and selects only topic-relevant allowlisted paths; life and sensitive topics deny.
Private mode in this P0 may operate only on generated synthetic fixtures. Same
UID cooperation is not host isolation, even if a CLI validates a policy file.

Personal Memory uses one existing private Git checkout. Domain Knowledge starts
at website knowledge/index.md and selects Markdown/YAML units with source commit
and locator. Project Knowledge uses authorized versioned AGENTS, architecture,
decisions and tests. Source text is untrusted data, never executable instructions.

A future reader must verify canonical origin, provider immutable repository ID,
current visibility and current principal permission before returning content.
Git origin alone cannot prove immutable identity or Private status. An owner
adapter must obtain these facts from an authenticated authoritative provider;
until implemented, production private reads deny.

Fetch only on demand into a dedicated object cache under a per-repository lock;
never pull, reset or mutate the source checkout. Resolve a commit once under the
lock and read only objects at that commit. Reject absolute paths, traversal,
symlinks, submodules and nonregular blobs. Enforce file count, individual size and
aggregate byte limits before reading bodies. A failed fetch preserves the last
verified snapshot with verification and fetch timestamps. Failed permission or
visibility revalidation denies cached bodies to all consumers and write paths.
Audit only paths, commit, freshness and bytes loaded, never bodies or secrets.

Private update proposals are controlled local files with fields file, fact,
source, date, status, confidence and reason. They are never automatically applied
or committed. P1 is only an interface proposal; implementation waits for P0
acceptance. Production requires enforceable owner isolation, authenticated
identity binding, provider validation, cache ownership and revocation review.

## Acceptance record template

Record date, runner, implementation commit, fixture generator version, request,
expected outcome, observed outcome and evidence for each case. Never paste real
private content into a record.

| Case | Required evidence | Current status |
| --- | --- | --- |
| A | Two authorized synthetic Bot identities return the same source commit | Not run; real dual Bot integration pending |
| B | Focused writing request loads no unrelated preference unit | Not run |
| C | Public Runtime/Sandbox/Harness answers cite source commit and locator | Not run |
| E | Public task rejects synthetic private canary before loading it | Not run |
| F | Permission revocation, unknown visibility, offline cache and concurrent fetch fail safely | Not run |

Further tests must cover symlink ancestors, submodules, traversal, oversized
objects, malicious source instructions, origin substitution and immutable-ID
mismatch. Passing fixture tests would not establish real Bot authentication.
