---
description: >-
  Find answers about the local lab, its hardware and provider requirements, and what each agent demo can do.
---

# FAQ

## Do I need a dedicated GPU?

The local stack runs on Apple silicon. llama.cpp runs the language model on macOS, using Metal.

## Do I need any credentials?

Both workflows can run without image provider credentials. Only real photo editing through an external service needs a provider key. See [Try it yourself](try-it.md#choose-an-image-backend).

## Which parts are live?

On the deployed stack, the agent, model, gateway and sandbox are live in both demos. The default photo backend is a labeled stub. The rollout workflow reads and updates the demo fixture in the live cluster. In the standalone simulator, photo events are scripted and the release page has a read-only topology.

## Can the rollout demo change my workloads?

The installed demo targets its own checkout Deployment. The agent reads evidence using MCP. The console applies the fixed change through a scoped writer after a user approves it. Anyone who can reach the lab entry can operate the demos, so use it on a trusted network.

## Why are there no gateway spans in my timeline?

By default, the applications show their own recorded timings. Deploy and verify with `TRACING=on` to use Jaeger. [Tracing setup](try-it.md#start-the-local-stack)
