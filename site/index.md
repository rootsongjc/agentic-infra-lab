---
description: >-
  Run two agentic AI workflows on one Apple silicon Mac with K3s, Agentgateway, llama.cpp, and OpenSandbox.
---

# Agentic Infra Lab

Run two agent workflows on an Apple silicon Mac with one K3s node in OrbStack. Qwen3-4B runs on macOS through llama.cpp. Agentgateway routes model and tool calls, and OpenSandbox runs short-lived tasks under gVisor.

![Local deployment on an Apple silicon Mac. The model runs on macOS and the demo services run in K3s inside OrbStack.](../docs/assets/diagrams/local-deployment.svg)

| Demo | What you can see |
| --- | --- |
| [**Photo editing**](demo.md#photo-editing) | Submit a picture, watch the agent call its tools, and compare the result with the original. Run the gateway rate-limit and sandbox egress drills from the same page. |
| [**Kubernetes rollout troubleshooting**](demo.md#kubernetes-rollout-troubleshooting) | Diagnose a readiness fault in a demo Deployment, inspect the agent's evidence, approve a narrowly scoped repair, and see whether traffic reaches the Service. |

The photo demo is available after the standard install. The rollout demo uses the same local stack and is installed separately. Both are accessible from the lab's demo catalog.

[Explore the demos](demo.md) · [Install the lab](try-it.md) · [See the stack](stack.md)
