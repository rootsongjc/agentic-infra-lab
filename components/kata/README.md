# components/kata

[Kata Containers](https://github.com/kata-containers/kata-containers) is an opt-in runtime
for sandbox pods (`SANDBOX_RUNTIME=kata`); the default is gVisor (owner decision,
2026-11-27).
Each sandbox is a QEMU guest with its own kernel. All other pods use the cluster's
default runtime. Kata needs KVM on the node: a bare-metal server in Cloud, a Lima VM with
nested virtualization in Local.

It is kept for experiment 2, the comparison of isolation, and for anyone who wants
VM-level sandboxes. The other runtimes are gVisor ([`../gvisor/`](../gvisor/)) and plain
runc; the comparison is in [`../../docs/sandbox-options.md`](../../docs/sandbox-options.md).

Status: configuration on paper. `values.yaml` (chart `kata-deploy` 4.4.0, RuntimeClass `kata-qemu-runtime-rs`). It is rendered and schema-checked by `make virtual-test` and is **unvalidated on real hardware**; it was installed once in a throwaway Lima VM on a Mac (with the overrides in `profiles/local/kata-values.yaml`). See [`../../docs/design.md`](../../docs/design.md).
