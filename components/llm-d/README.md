# components/llm-d

[llm-d](https://github.com/llm-d/llm-d) is the Inference Orchestration layer. Only the
endpoint picker (EPP) and basic routing are used; Agentgateway calls the EPP to choose
a vLLM replica.

Status: configuration on paper. `values.yaml` (chart `llm-d-router-gateway` v1.0.0). It is rendered and schema-checked by `make virtual-test` and is **unvalidated on real hardware**; nothing has been deployed. See [`../../docs/design.md`](../../docs/design.md).
