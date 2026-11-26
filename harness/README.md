# harness

Configuration for the agent harness.

Placement is under review. The harness was designed in as a terminal program on the
developer's MacBook. The demo is now a web application (owner decision, 2026-11-27), so
the proposal is to keep the harness as the agent loop but run it in the cluster, driven
by the demo app through the harness SDK. That is an open owner decision:
[`../docs/demo.md`](../docs/demo.md), section 2.

- [deepseek/](deepseek/): DeepSeek Harness.

Status: planned.
