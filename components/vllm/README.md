# components/vllm

[vLLM](https://github.com/vllm-project/vllm) is the Inference Engine: two small
replicas of one open model on a single GPU.

Model plan (planned, not measured): Qwen3-4B, BF16, 2 replicas, context length 8192,
tensor parallelism 1, Hermes tool-call parser, 11 GiB HAMi quota per replica on
1x L40S 48 GB (owner decision 2026-11-27; on paper tight for an 8192-token context, see
`docs/design.md`, risk R14).

The same image also serves speech to text for the photo demo: `manifests/whisper.yaml`,
Whisper large-v3-turbo in a 3 GiB slice.

Not used in the `external-api` profile.

Status: configuration on paper. `manifests/vllm.yaml` (image `vllm/vllm-openai:v0.31.0`, two replicas) and `manifests/whisper.yaml`. It is rendered and schema-checked by `make virtual-test` and is **unvalidated on real hardware**; nothing has been deployed. See [`../../docs/design.md`](../../docs/design.md).
