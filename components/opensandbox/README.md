# components/opensandbox

[OpenSandbox](https://github.com/opensandbox-group/OpenSandbox) is the Sandbox
Management layer. It creates sandboxes on demand for code the agent runs through MCP.
Which container runtime sandbox pods get is selectable: gVisor (the default),
Kata Containers (opt-in) or runc. `values.yaml` is common to all three; exactly one of
`runtime-kata.yaml`, `runtime-gvisor.yaml` and `runtime-runc.yaml` is layered on top of
it and carries the server's config file. `manifests/sandbox-network-policy.yaml` closes
network egress for sandbox pods whatever the runtime. See
[`../../docs/sandbox-options.md`](../../docs/sandbox-options.md).

Status: configuration on paper. `values.yaml` (in-repo chart `opensandbox` 1.2.1 at tag `release-1.2.1`). It is rendered and schema-checked by `make virtual-test` and is **unvalidated on real hardware**; nothing has been deployed. See [`../../docs/design.md`](../../docs/design.md).
