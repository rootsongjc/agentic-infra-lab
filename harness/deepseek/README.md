# DeepSeek Harness

Both demos run the pinned DeepSeek Harness Python SDK inside the cluster. The SDK starts its bundled runtime as a child process. [agent.py](../../apps/demo/ail_demo/agent.py) generates the runtime profile for the current job. It points model and MCP calls to Agentgateway with a per-job trace context and disables built-in tools.

The photo worker normally starts the next runtime ahead of use. The release console starts a runtime with its own instructions and read-only MCP endpoint when a diagnosis begins. See [implementation design](../../docs/design.md) for details.
