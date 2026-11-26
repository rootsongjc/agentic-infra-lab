# components/vllm

[vLLM](https://github.com/vllm-project/vllm) is the Inference Engine: two small
replicas of one open model on a single GPU.

Model plan (planned, not measured): Qwen3-4B, BF16, 2 replicas, context length 8192,
tensor parallelism 1, Hermes tool-call parser, 20 GiB HAMi quota per replica on
1x L40S 48 GB.

Not used in the `external-api` profile.

Status: configuration on paper. `manifests/vllm.yaml` (image `vllm/vllm-openai:v0.31.0`, two replicas). It is rendered and schema-checked by `make virtual-test` and is **unvalidated on real hardware**; nothing has been deployed. See [`../../docs/design.md`](../../docs/design.md).
