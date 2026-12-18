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

### Existing-checkout owner mode (supersedes the earlier cache design)

Source reads the existing checkout at an explicit full commit and creates no
second object store. Normal reads create no lock file, metadata cache or refs.
Shared-dir fetch safety against concurrent owner maintenance/ref management has
not been established, so this slice deliberately uses the read-only fallback.
No FETCH_HEAD or auto-maintenance command runs. Missing commits fail closed;
remote freshness remains unknown. The owner binds the local checkout and commit;
remote/branch constructor fields are descriptive and do not authenticate local
object provenance. Do not use them as an origin verification guarantee.

An explicit import-only `refresh_owner(enabled=True, expected_commit=...)` now
supports cooperative owner refresh; its default is disabled. It checks the
configured origin string, branch syntax and metadata verifier, then uses a lock
in the common git-dir, an atomic fetch into a reserved candidate ref and a
compare-and-swap update of the snapshot ref. Only the reserved
`refs/knowledge-query/<id>/snapshot` and `snapshot-candidate` refs may change.
FETCH_HEAD, tags, pruning, recursive submodule fetch and automatic maintenance
are disabled. A failed fetch or verifier leaves the old snapshot intact; objects
and the candidate ref may remain. There is no automatic stale-body fallback.
External destructive maintenance and external writers to this reserved namespace
are unsupported. The trusted owner must bind origin to the verified GitHub
repository; matching a local origin string alone does not prove this binding.

Run the test suite from the checkout without installing anything globally.
Import Source in an isolated owner harness, keep refresh disabled by default,
and opt in only for the individual invocation. Do not add a private CLI flag.
Rollback means stop invoking the harness and remove only owner-created reserved
refs using Git after verifying their values; retain all user refs and objects.
No runtime parameter or skill registration is changed. Public/domain writing
must use query.py with public owner-approved sources; personal sources are never
selected for public tasks. Project sources remain explicitly owner-allowlisted.

The GitHub verifier was actually called for an owner-specified existing private
repository and returned matching immutable ID, full_name, Private and pull.
Only metadata was read; no private body, real fetch or ref mutation occurred.
This authenticates the owner's GitHub CLI credentials, not Bot identity.
Current suite: 14 tests passed, including opt-in refresh, concurrent refresh,
failed branch fetch preserving the snapshot, and dirty/FETCH_HEAD preservation.

The import-only github_verify.verify function runs authenticated gh metadata GET
against fixed github.com, requiring exact immutable ID, full_name, Private and
pull permission. Missing fields, malformed responses and subprocess failures deny.
It is not Bot authentication. A metadata-only live check of the registered public
project succeeded and showed public visibility, so private verification must deny
that project. No real private repository was accessed or fetched. Git and gh
versions were inspected; no real refs were changed by verification.

Run python3 -m unittest discover -s tools/knowledge_query -v: 13 tests passed.
Tests cover concurrent synthetic sessions, unchanged refs and dirty files,
malicious branch denial, refresh/public denial and metadata mismatch responses.
Earlier fetch/offline-cache tests are superseded, not claimed for this mode.
SKILL.md is a portable manual entry; no global registration is performed.
Use Python imports only in a trusted isolated owner process. Remove these files
to undo manual evaluation. Same-UID callers remain outside a strong isolation
boundary and production private access remains disabled by default.
Local pending suggestions use file, fact, source, date, status, confidence and
reason in an owner-controlled untracked file; never automatically commit them.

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
