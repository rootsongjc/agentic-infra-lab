---
description: >-
  See which cloud deployments and alternative components are planned or still untested in Agentic Infra Lab.
---

# Future plans

The first release covers the Apple silicon local deployment and its two demos. The items below are candidates for a later release.

| Area | What needs to be validated |
| --- | --- |
| **Cloud deployment** | Bring up the proposed K3s environment on GPU infrastructure and verify the full request path there. |
| **Inference and GPU sharing** | Test self-hosted serving with vLLM and vLLM-Omni, routing with llm-d, and allocation with HAMi. The current llm-d experiment uses synthetic backends. |
| **Sandbox and agent platforms** | Evaluate Kata Containers, alternative sandbox managers, and a separate platform integration with kagent and Agent Substrate. |
| **Persistent context** | Build and deploy PowerContext with its storage, then verify that an agent can retrieve context across runs. |
| **Observability and load** | Compare tracing across alternative stacks, GPU metrics, and concurrent user load on live infrastructure. |

The cloud deployment remains a design with offline configuration checks.
