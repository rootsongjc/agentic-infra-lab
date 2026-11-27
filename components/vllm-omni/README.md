# components/vllm-omni

[vLLM-Omni](https://github.com/vllm-project/vllm-omni) serves models whose output is not
text. Here it serves the image-editing model of the photo demo in the Cloud option:
FLUX.2 [klein] 4B (Apache-2.0), answering `/v1/images/edits` behind Agentgateway, in an
18 GiB HAMi slice of the L40S (owner decision 2026-11-27, a paper budget).

It is treated as part of the Inference Engine layer, next to vLLM. Whether that reading
of "one layer, one project" is acceptable is still an owner decision
([`../../docs/deployment-options.md`](../../docs/deployment-options.md), section 10).

Used in `minimal` and `full`. Not in `external-api`; in `local`, image editing is an
external API.

Status: configuration on paper. `manifests/flux2-klein.yaml` (image
`vllm/vllm-omni:v0.30.0`, the tag the llm-d v1.0.0 omni-serving recipe ships) is rendered
and schema-checked by `make virtual-test` and is **unvalidated on real hardware**. Not
covered by any source: this model on this server under a HAMi quota
([`../../docs/compatibility.md`](../../docs/compatibility.md), rows L9, L14).
