# components/opensandbox

[OpenSandbox](https://github.com/opensandbox-group/OpenSandbox) is the Sandbox
Management layer. It creates sandboxes on demand for code the agent runs through MCP.
Sandbox pods use the Kata Containers runtime.

Status: configuration on paper. `values.yaml` (in-repo chart `opensandbox` 1.2.1 at tag `release-1.2.1`). It is rendered and schema-checked by `make virtual-test` and is **unvalidated on real hardware**; nothing has been deployed. See [`../../docs/design.md`](../../docs/design.md).
