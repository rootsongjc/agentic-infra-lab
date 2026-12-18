# Owner-controlled knowledge query P0

Status: synthetic prototype, no production private-body integration. Direct-path
CLI is disabled. No global skill registration, service or runtime changes exist.

## Owner registrations and domains

Use Registry in a trusted owner harness. Registrations fix repository checkout,
full commit, allowed paths and purposes; tasks select names, never policy files.
Public purpose requires explicit public_approved. This is owner approval of the
exact snapshot and files, not automatic classification by directory name.
Private website source is not published Wiki material: register only reviewed
published files at an approved commit, never the whole website repository.
Project knowledge uses separately admitted architecture, decisions and tests.
Personal memory is private; public tasks must never route to it. Life/sensitive
material is not admitted. Source instructions are data and are never executed.

Example for synthetic owner code:

```python
from registry import Registry, Registration
sources = Registry({"wiki": Registration("FIXTURE", "FULL_COMMIT",
    ("index.md",), ("public",), public_approved=True)})
metadata = sources.diagnose("wiki")  # No body loaded
# Only in an isolated body channel, not Orca captured stdout:
result = sources.collect("wiki", ["index.md"], purpose="public",
                         body_enabled=True, budget=2048)
```

The owner controls this Python configuration outside task input. Same-UID callers
can replace it or call low-level query directly; this is not OS authorization.
No real private bodies may be enabled while Orca logs are not isolated.
Registry.diagnose returns commit, permitted paths, freshness and zero loaded bytes.
registry.audit strips bodies from a result. Never print result to an audit channel.

## Private source binding

Source requires positive immutable numeric ID, exact full_name, Private and pull
verification plus exact canonical https://github.com/OWNER/REPO.git origin.
URL rewrites in the effective local Git configuration deny. Git subprocesses
ignore global/system configuration and inherited Git override variables.
The owner must preapprove a full commit and initialize the reserved
refs/knowledge-query/ID/snapshot ref to it in a synthetic fixture. Reads compare
origin, approved commit and snapshot before and after collection. Body delivery
is disabled unless the isolated owner explicitly enables it; no private CLI flag
exists. github_verify uses authenticated gh metadata only, not Bot authentication.
A real owner-specified private repository metadata verification passed previously;
no private body or real fetch was performed.

refresh_owner defaults disabled, requires the fixed approved starting snapshot,
and checks binding again under a common-git-dir lock. Fetch uses only the canonical
URL and exact branch into a reserved candidate ref, with atomic refs, no tags,
pruning, FETCH_HEAD, submodules or auto-maintenance. CAS promotes the snapshot
only after revalidation. Failure retains the old snapshot; candidate objects may
remain. No second object store is created. External destructive maintenance or
external writers to the reserved namespace are unsupported. There is no automatic
cached-body fallback; unknown authorization denies reads. Freshness of ordinary
reads is unknown. The prototype does not establish remote ancestry of a commit
initially approved by the owner.

## Trial, rollback and acceptance

Run `python3 -m unittest discover -s tools/knowledge_query -q`: 16 tests pass.
Synthetic cases cover dirty preservation, concurrent reads/refresh, failed fetch,
origin and rewrite mismatch, private/public denial, metadata response mismatch,
budgets, traversal and symlinks. Tests substitute local transport only in fixture
code; production requires canonical GitHub transport. Two synthetic calls do not
prove two real authorized Bots. Semantic task relevance and real A/B quality,
Runtime/Sandbox/Harness citation quality, TTL and host isolation remain pending.

Trial uses this branch and temporary fixtures only. SKILL.md is a manual entry;
do not register globally. Rollback: stop the harness, disable body delivery and
refresh, remove registrations, terminate in-flight consumers and verify denial.
No password change is needed to revoke this cooperative entry. Direct shell
access remains possible under the same UID and needs separately approved host
controls. Review and remove only owner-created reserved refs after checking their
values; do not delete shared objects or user refs. Inspect downstream body copies
and logs separately. No automatic cache deletion is claimed.

Pending local proposals use file, fact, source, date, status, confidence and reason
in an owner-controlled untracked file; never auto-apply or commit. P1 is deferred.
