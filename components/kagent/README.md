# components/kagent

[kagent](https://github.com/kagent-dev/kagent) is the Agent Control Plane. It is an
optional module, deployed only in the `full` profile, and is not on the harness's
required path.

**kagent 1.0.1 requires Agent Substrate** and shares a PostgreSQL with it; the `full`
profile installs both ([`../agent-substrate/`](../agent-substrate/); owner decision,
2026-11-27).

Status: configuration on paper. `values.yaml` (charts `kagent-crds` and `kagent` 1.0.1; P2, `full` profile only): this lab's model provider, and the Substrate settings `kagent install --dry-run` exports. `kagent install` with its own defaults ran once in a throwaway local VM next to the lab's gateway and OpenSandbox; no agent was run, and this file's provider settings were not part of that run (`docs/compatibility.md`, P23, P29). It is rendered and schema-checked by `make virtual-test` and is **unvalidated on real hardware**. See [`../../docs/design.md`](../../docs/design.md), sections 3.10 and 3.10a.
