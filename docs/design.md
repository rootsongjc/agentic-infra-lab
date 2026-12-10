# Implementation design

The profile declares bootstrap and deploy steps in [install order](../profiles/local/profile.yaml). The local deployment script uses pinned tools and applies those steps to the lab kubeconfig. The release install is a separate script and [manifest](../components/release-demo/manifests.yaml). See [Local deployment](local.md) for commands.

## Photo job lifecycle

- The local app runs one photo job at a time. Its worker prepares one sandbox and runtime ahead of use by default. The job gets those resources when available and disposes of them at the end.
- The harness profile disables built-in tools. The photo runtime can call the application image tool and the OpenSandbox MCP service through the gateway. `normalize` and `finish` are sandbox commands invoked via that service.
- The image tool acknowledges the request while the edit runs in the app. Finishing waits in the sandbox. Before reporting success, the worker verifies that an edit returned and that a labeled picture exists. It records a reminder and any application-completed steps separately from the agent's work.
- The UI derives step status from the job record. Browser messages use keys and values that the English and Chinese tables render locally. The worker and gateway share trace context when tracing is on.

## Release diagnosis and writes

- The release reader uses a namespaced read role for checkout and associated Pods, events and EndpointSlices. The release agent only receives that MCP target. The console independently reads the same evidence and checks a structured snapshot with a fixed script in OpenSandbox.
- A diagnosis may report healthy, propose a repair for the expected fault, or fail for missing or inconsistent evidence. The repair request must match the current diagnosis trace. The writer's Role can patch only the checkout Deployment, and the writer accepts only the built-in repair and fault injection operations. The JSON Patch tests resource version, container name and old probe port before replacing the port.
- The console waits for the applied generation and checks replica readiness, a ready endpoint and HTTP 200 from the Service. **Inject readiness fault** uses the same constrained writer to reset the fixture. It is an operator action.
- The browser entry is a shared trust boundary. Local uses loopback and any separately configured private access rules. People who can reach it can submit photo jobs and approve release repairs.

## Model call telemetry

Added on 2026-12-10. Each demo process runs a loopback-only HTTP relay for its Harness runtime's chat requests. The relay forwards calls and their trace context to the same Agentgateway model route, and MCP calls continue directly to Agentgateway. An active Harness turn requests usage in its streaming response. The relay measures TTFT on the first output delta and reads token counts and llama.cpp timings from the response. It forwards the stream as it arrives and stores only the numeric measurements, model name and request outcome in the run record.

The photo worker publishes those records through the job snapshot and WebSocket. The release console returns them with its polled state. Collection begins with the actual Harness turn, after any runtime warm-up or keep-warm calls. This path works without a trace store. Prometheus and Jaeger still serve aggregate and distributed-trace queries. [Collector source](../apps/demo/ail_demo/model_usage.py) · [Metric definitions](demo.md#agent-model-usage)

[Application sources](../apps/demo/README.md) · [Architecture](architecture.md)
