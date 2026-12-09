# Local architecture

![Local deployment on an Apple silicon Mac. The model runs on macOS and the demo services run in K3s inside OrbStack.](assets/diagrams/local-deployment.svg)

| Boundary | Components |
| --- | --- |
| macOS | llama.cpp serves Qwen3-4B. The demo command forwards a loopback port to the in-cluster gateway. |
| One K3s node in OrbStack | Agentgateway, the photo app, OpenSandbox server and MCP service, and the sandbox pods. After the release install, K3s also runs the release console, reader, writer and checkout fixture. |
| Sandbox pod | gVisor provides the default runtime. NetworkPolicy and the Agentgateway HTTP proxy restrict sandbox egress. |
| Telemetry | Prometheus and Grafana collect and display metrics. Jaeger is enabled by `TRACING=on`. |
| External image service | When configured, the photo app sends the image directly to the provider. Image credentials stay in the app's Secret. |

## Shared request path

Browser → loopback port forward → Agentgateway → photo app or release console via the catalog entry. Both apps start DeepSeek Harness runtimes. The runtime sends model calls to the gateway's internal listener, which routes them to llama.cpp on macOS. The model and tool routes stay on the internal listener. The [Local guide](local.md) shows how to open the browser entry and inspect the workloads.

## Photo editing

The photo worker uploads the source to an OpenSandbox sandbox. Via Agentgateway's MCP endpoint, the agent normalizes the source, requests an edit from the app's image tool and waits for the sandbox to label the finished result. The worker verifies that the image backend and the sandbox actually produced the expected artifacts.

The browser receives application state over WebSocket and can fetch the result. Gateway metrics and application timings support the guardrail panels. With Jaeger enabled, the job's trace ID also ties together gateway and application spans. Calls from the app directly to a configured image provider are represented by application spans.

## Kubernetes rollout troubleshooting

The release runtime uses a separate MCP endpoint for the read-only reader. It can obtain the checkout Deployment, Pods, readiness events and EndpointSlices. The release console takes its own snapshot and validates it in an OpenSandbox sandbox. It calls the restricted writer over HTTP after approval of a proposed repair. The writer applies a fixed probe-port patch on checkout, and the console checks the new rollout, the endpoint and the Service response.

See [implementation design](design.md) for trust boundaries and [the two demos](demo.md) for how to observe these paths in the UI.
