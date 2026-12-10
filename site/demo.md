---
description: >-
  Explore two agent demos: photo editing with sandboxed tools and Kubernetes rollout troubleshooting with operator approval.
---

# The demos

Open the catalog URL printed by `make demo PROFILE=local`. Use **Call topology** in either demo to inspect the roles of the components and the calls between them.

Both demos show **Agent model usage** as each model call completes. The panel shows token totals for the run and per-call input, cached input and output tokens, time to first token (TTFT), prefill time and generation rate. It works with tracing off.

## Photo editing

![Photo editing sequence. The image tool starts the edit and the sandbox waits for the result before labeling it.](../docs/assets/diagrams/photo-workflow.svg)

1. Select **Image generation** to open `/demos/image/`. Pick a photo with **P** or capture one in the browser. Choose a theme and press **Enter**.
2. Follow **Run progress** and open **Timeline**. Compare the result with the original once the job finishes.
3. Open **Guardrail drills**. The burst counts the requests that receive HTTP 429. The sandbox egress check displays the proxy refusal and whether the test receiver got anything.

The default image backend uses a labeled local placeholder. With credentials for a supported image provider, the photo goes to that service for editing. The agent's language model still runs locally.

## Kubernetes rollout troubleshooting

![Rollout repair workflow. The console validates the evidence, waits for approval, then verifies the repair through the checkout Service.](../docs/assets/diagrams/rollout-workflow.svg)
<!-- source: docs/demo.md "the checkout fixture listens on port **8080** and its readiness probe points to **8081**" -->

1. Install the release demo as shown in [Try it yourself](try-it.md). Open **Kubernetes rollout troubleshooting** at `/demos/release/`.
2. Select **Inject readiness fault**, then **Diagnose rollout**. Open the evidence and expand tool calls in **Execution trace** to see what the agent read. The first install already starts with the fault.
3. Review the proposed readiness probe change and select **Approve fix**. Look for ready replicas, a ready EndpointSlice, and HTTP 200 from the Service. Run the diagnosis again against the healthy release to see the no-change result.

The rollout demo uses a dedicated checkout workload and runs without image credentials. The console gathers its own evidence, checks it in a sandbox, and routes the approved change to a restricted writer. With tracing enabled, individual model calls appear in the execution trace as their spans become available.
