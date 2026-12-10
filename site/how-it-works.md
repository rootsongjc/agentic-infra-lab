---
description: >-
  Trace model and tool calls through Agentgateway, DeepSeek Harness, llama.cpp, and OpenSandbox in both demos.
---

# How it works

Both demos use the same loopback entry on the Mac. The browser reaches Agentgateway in K3s through that entry. DeepSeek Harness routes language model requests through the gateway to llama.cpp on macOS.

## Photo editing

![Photo demo call topology. Agentgateway routes model requests to llama.cpp and sandbox tool calls to OpenSandbox.](../docs/assets/diagrams/photo-call-topology.svg)

1. The photo app receives the upload and places it in an OpenSandbox sandbox. It takes a prepared sandbox and agent runtime when available.
2. The agent uses MCP through Agentgateway to ask OpenSandbox to normalize the photo. The `edit_image` tool starts the image backend in the app. The agent then calls the sandbox tool to wait for and label the result.
3. The app verifies the edit and collects the result. If it has to complete a missing step, the UI identifies that step as application work. The sandbox and runtime are released after the job.

When enabled, an external image provider is called by the app itself. Its duration appears as an application span. In the sandbox egress drill, Agentgateway denies the test destination through its HTTP proxy, and the NetworkPolicy should stop the direct request. The console reports what each check observed.

## Kubernetes rollout troubleshooting

![Rollout demo call topology. The reader gathers Kubernetes evidence and the writer applies the approved change to checkout.](../docs/assets/diagrams/rollout-call-topology.svg)

1. The agent calls a read-only MCP server through Agentgateway. Its evidence includes the Deployment, Pods, recent readiness events and EndpointSlices.
2. The console independently captures the live state and validates the evidence inside an OpenSandbox sandbox. It proposes the fixed probe-port correction only when the evidence matches the demo fault.
3. The operator confirms the proposed change. A separate writer can patch only the checkout Deployment. The patch checks that the observed version and old probe value still match.
4. The console checks the new rollout, the ready endpoint and the HTTP response from checkout. A healthy diagnosis leaves the Deployment untouched.

Open **Call topology** in either demo and select a node to inspect its incoming and outgoing calls. Line styles and colors distinguish configured routes, attempted calls, observed calls, and failures. The timeline and execution trace show what the applications recorded. Jaeger adds gateway spans when distributed tracing is enabled.
