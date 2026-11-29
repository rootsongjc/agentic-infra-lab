# components

One directory per in-cluster component. Each will hold the Helm values or manifests
for that component and nothing else, using official charts and integrations.

| Directory | Layer | Project |
| --- | --- | --- |
| [agentgateway/](agentgateway/) | AI & Agent Gateway | Agentgateway |
| [powercontext/](powercontext/) | Context Runtime, Database | PowerContext, seekdb |
| [opensandbox/](opensandbox/) | Sandbox Management | OpenSandbox |
| [gvisor/](gvisor/) | Sandbox runtime (default) | gVisor |
| [kata/](kata/) | Sandbox runtime (opt-in) | Kata Containers |
| [llm-d/](llm-d/) | Inference Orchestration | llm-d |
| [vllm/](vllm/) | Inference Engine | vLLM (the small model, and Whisper for speech) |
| [vllm-omni/](vllm-omni/) | Inference Engine (image output) | vLLM-Omni |
| [hami/](hami/) | GPU Management | HAMi |
| [kagent/](kagent/) | Agent Control Plane (optional) | kagent |
| [agent-substrate/](agent-substrate/) | None of the demo path: kagent's dependency (`full` only) | Agent Substrate (kagent's fork) |
| [monitoring/](monitoring/) | Metrics | Prometheus, Grafana |
| [jaeger/](jaeger/) | Tracing | Jaeger |
| [demo/](demo/) | - | Not a component: the Gateway routes, rate limits and NetworkPolicy of the demo application, and the manifest that deploys it (a first version, in the `local` profile only) |
| [namespaces/](namespaces/) | - | Not a component: the namespaces every profile creates first |

Status: configuration on paper. Each component has a values file or manifest that `make virtual-test` renders and schema-checks. All of it is **unvalidated on real hardware**; nothing has been deployed.
