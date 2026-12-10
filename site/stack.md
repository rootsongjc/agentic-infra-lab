---
description: >-
  See how K3s, Agentgateway, llama.cpp, DeepSeek Harness, and OpenSandbox fit together in the local lab.
---

# The stack

![Local deployment on an Apple silicon Mac. The model runs on macOS and the demo services run in K3s inside OrbStack.](../docs/assets/diagrams/local-deployment.svg)

| Layer | Where it runs | Role in the demos |
| --- | --- | --- |
| **llama.cpp and Qwen3-4B** | macOS | Run the language model that decides which tools to call. |
| **K3s** | OrbStack on the Mac | Hosts the apps, gateway, sandbox services and the checkout workload. |
| **Agentgateway** | K3s | Serves the browser entry, routes model and MCP calls, and enforces rate limits and sandbox proxy rules. |
| **DeepSeek Harness** | Demo apps in K3s | Runs the agent and exposes the tools for the current workflow. |
| **OpenSandbox and gVisor** | K3s | Run photo preparation and finishing steps and check rollout evidence in disposable sandboxes. |
| **Prometheus and Grafana** | K3s | Collect and display metrics. The rollout drill has its own dashboard. |
| **Jaeger** | K3s with `TRACING=on` | Receives spans from the gateway and applications. |

The image backend is part of the photo app. It produces a labeled local placeholder by default, or calls an image editing service if you configure credentials.

Read [How it works](how-it-works.md) for each request path.
