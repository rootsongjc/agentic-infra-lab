# components/hami

[HAMi](https://github.com/Project-HAMi/HAMi) is the GPU Management layer. It splits the
single GPU so that both vLLM replicas can share it (planned quota: 20 GiB per replica).

Not used in the `external-api` profile.

Status: configuration on paper. `values.yaml` (chart `hami` 2.11.0). It is rendered and schema-checked by `make virtual-test` and is **unvalidated on real hardware**; nothing has been deployed. See [`../../docs/design.md`](../../docs/design.md).
