# components/hami

[HAMi](https://github.com/Project-HAMi/HAMi) is the GPU Management layer. It splits the
single GPU four ways (owner decision 2026-11-27, a paper budget): two vLLM replicas at
11 GiB each, the image-editing model at 18 GiB and speech to text at 3 GiB, 43 GiB in total.

Not used in the `external-api` profile.

Status: configuration on paper. `values.yaml` (chart `hami` 2.11.0). It is rendered and schema-checked by `make virtual-test` and is **unvalidated on real hardware**; nothing has been deployed. See [`../../docs/design.md`](../../docs/design.md).
