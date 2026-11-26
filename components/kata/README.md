# components/kata

[Kata Containers](https://github.com/kata-containers/kata-containers) is the Container
Runtime for sandbox pods only; all other pods use the default runtime. Installation and
the RuntimeClass belong here. Kata needs KVM on the node.

Status: configuration on paper. `values.yaml` (chart `kata-deploy` 4.4.0, RuntimeClass `kata-qemu-runtime-rs`). It is rendered and schema-checked by `make virtual-test` and is **unvalidated on real hardware**; nothing has been deployed. See [`../../docs/design.md`](../../docs/design.md).
