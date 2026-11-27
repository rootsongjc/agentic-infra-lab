# components/kata

[Kata Containers](https://github.com/kata-containers/kata-containers) is one of the three
selectable runtimes for sandbox pods, and the current default (`SANDBOX_RUNTIME=kata`).
Each sandbox is a QEMU guest with its own kernel. All other pods use the cluster's
default runtime. Kata needs KVM on the node: a bare-metal server in Cloud, a Lima VM with
nested virtualization in Local.

Kata is not mandatory (owner, 2026-11-27). The alternatives are gVisor
([`../gvisor/`](../gvisor/)) and plain runc; the comparison and the open decision about
the default are in [`../../docs/sandbox-options.md`](../../docs/sandbox-options.md).

Status: configuration on paper. `values.yaml` (chart `kata-deploy` 4.4.0, RuntimeClass `kata-qemu-runtime-rs`). It is rendered and schema-checked by `make virtual-test` and is **unvalidated on real hardware**; it was installed once in a throwaway Lima VM on a Mac (with the overrides in `profiles/local/kata-values.yaml`). See [`../../docs/design.md`](../../docs/design.md).
