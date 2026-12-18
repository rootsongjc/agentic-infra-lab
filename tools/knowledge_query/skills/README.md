# Portable skill sources

Five folders use the locally documented discovery layout: a SKILL.md with YAML
name and description. manifest.json inventories source entries; it is a local
test manifest, not an Orca runtime registration API. Format checks passed for all
five entries; actual runtime discovery after installation has not been tested.

Maintainer trial: read the selected SKILL.md directly in a session, choose an
authorized repository, and verify its existing CLI and schema before executing
any example. P1 commands were checked against the existing implementation guide;
this package does not ship or copy that engine. Full IDs, directories, receipt
files and external output locations are owner configuration, never task-derived
permission grants. Missing adapters stop that operation without private fallback.

No installation was performed. For a later authorized installation, use the
target agent's documented skill discovery root and copy only the selected folder;
do not assume `orca skills install` accepts arbitrary third-party directories.
Verify its name in the target runtime's installed-skill listing before use.
Global installation and changes to other Bots require separate authorization.
Stop trial by ending invocation; remove only folders installed for this trial
if installation is later approved, and verify they are absent from discovery.
This does not revoke shell access or erase downstream copies.

Local validation: `python3 -m unittest discover -s tools/knowledge_query -q`
passed 16 synthetic tests. Five manifest entries were checked for unique names,
matching directory names and required frontmatter. No real private contents,
external model calls, skill registration, deployment or runtime changes occurred.
Feedback is manual structured export only. P2 routing is not implemented.
