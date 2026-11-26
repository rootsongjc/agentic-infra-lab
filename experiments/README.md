# experiments

Status: planned. No experiment has been run and there are no results.

All three experiments run on top of the demo task: an agent builds a Kubernetes GPU
workload config checker in five steps (inference, execution in a sandbox via MCP,
memory, session handoff, concurrency).

The metrics below are proposals for what each experiment will record. They are not
measurements, and the list may change once the stack runs.

## 1. GPU Sharing & Inference Routing

Question: can two vLLM replicas share one GPU through HAMi, and does the llm-d EPP
route requests sensibly between them behind Agentgateway?

Proposed metrics:

- GPU memory used per replica against its HAMi quota
- Time to first token and output tokens per second, at 1 to 4 concurrent agents
- Request distribution across the two replicas
- Queue length and error rate under concurrency

## 2. Secure Agent Execution

Question: does agent-generated code run in an isolated sandbox created on demand?

Proposed metrics:

- Sandbox creation time (request to ready)
- Isolation checks: the sandbox runs under the Kata runtime with its own guest kernel
- Sandbox cleanup after the task (no leftover pods)
- Per-sandbox CPU and memory overhead

## 3. Context Continuity

Question: can an agent resume a task in a new session using PowerContext?

Proposed metrics:

- Task completion after a session handoff, with and without PowerContext
- Whether facts stored in one session are retrieved in the next
- Context retrieval latency
- Prompt tokens per step, with and without PowerContext
