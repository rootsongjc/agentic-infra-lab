# harness

Configuration for the agent harness.

- [deepseek/](deepseek/): DeepSeek Harness.

By owner decision of 2026-11-27 the harness is the agent loop of the photo-editing demo,
embedded through its SDK and running in the cluster, inside the demo application's pod.
It was first designed in as a terminal program on the developer's MacBook; that placement
is superseded. See [`../docs/demo.md`](../docs/demo.md), section 2. Its tools are
reached through Agentgateway's MCP endpoint (section 3 there).

Status: planned. No configuration yet, and the demo application that embeds it does not
exist.
