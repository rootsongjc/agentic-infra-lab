# components/agentgateway

[Agentgateway](https://github.com/agentgateway/agentgateway) is the AI & Agent Gateway:
a single gateway with a single replica. It receives model requests from the harness and
calls the llm-d EPP to choose a vLLM replica.

Status: configuration on paper. `values.yaml` (charts `agentgateway-crds` and `agentgateway` v1.7.0) and `manifests/gateway.yaml`. It is rendered and schema-checked by `make virtual-test` and is **unvalidated on real hardware**; nothing has been deployed. See [`../../docs/design.md`](../../docs/design.md).
