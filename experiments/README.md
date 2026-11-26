# experiments

Status: planned. No experiment has been run and **no results exist yet**. Everything
below is a design: hypotheses are untested, and planned numbers (repetitions, sample
sizes) may change once the stack runs.

All three experiments run on top of the demo task: an agent builds a Kubernetes GPU
workload config checker in five steps (inference, execution in a sandbox via MCP,
memory, session handoff, concurrency).

## How to read the metric tables

- **Source** names the component that exposes the metric and, where it could be
  verified, the metric name. Names were checked on 2026-11-26 against upstream docs or
  code at the tags pinned in [`../versions.yaml`](../versions.yaml); see
  [Metric name sources](#metric-name-sources). They have not been checked against a
  running deployment.
- **TODO** means no metric name could be verified. No metric name here is invented.
- **Script** means the value is measured by the experiment script itself (client-side
  timestamps or scoring), not read from a component.
- p50 and p95 taken from Prometheus histograms are bucket estimates. Where a script
  records per-request timings, percentiles come from the raw samples.

## Methodology

- **Repetitions (planned defaults):** Experiment 1 runs each configuration 5 times;
  Experiment 2 creates 30 sandboxes per runtime; Experiment 3 runs each condition
  N = 10 times. Report the median and the spread across runs, not a single run.
- **Warm-up:** before measuring, the model is loaded and one untimed pass of the
  workload is sent to every replica; for sandboxes the image is pre-pulled on the node
  and one untimed sandbox is created per runtime. Warm-up samples are discarded.
- **One variable at a time:** each comparison changes only the factor under test and
  keeps the controlled variables fixed.
- **Recording:** every run keeps its raw data under `experiments/` in a per-run
  directory, together with the commit of this repository (and therefore of
  `versions.yaml`), the profile, the configuration under test, and timestamps.
  Summaries are derived from raw data and never edited by hand. The directory layout
  and file formats are TODO.
- **Honest reporting:** failed and aborted runs are kept and counted.
- **Tooling:** the load generator and the scoring scripts are not chosen yet (TODO).

## 1. GPU Sharing & Inference Routing

**Research question.** What does splitting one GPU between two vLLM replicas with HAMi
cost or gain compared with one unsplit replica, and does llm-d EPP cache-aware routing
improve latency over round-robin when several agents share the replicas?

**Hypothesis (untested).** (a) At concurrency 1 the two configurations have similar
TTFT; at concurrency 4 two replicas show lower queue depth and lower p95 TTFT than one.
(b) With multi-turn agent sessions, cache-aware routing gives a higher prefix cache hit
rate and lower p95 TTFT than round-robin.

**Controlled variables.** Model, weights and precision (Qwen3-4B, BF16); context length
8192; tensor parallelism 1; vLLM version and flags; GPU (1x L40S 48 GB); prompt set,
`max_tokens` and sampling parameters; streaming on; HAMi quota (20 GiB per replica)
whenever splitting is on.

**Independent variables.** Concurrency: 1, 2, 4 concurrent agents, for every
configuration.

**Baselines.**

| Comparison | Baseline | Treatment |
| --- | --- | --- |
| GPU sharing | One replica, no HAMi splitting | Two replicas, HAMi splitting |
| Routing (two replicas) | Round-robin | llm-d EPP cache-aware routing |

How round-robin is configured, and whether the one-replica baseline keeps the 20 GiB
memory limit or gets the whole GPU, is TODO.

**Metrics.**

| Metric | Definition | Unit | Source |
| --- | --- | --- | --- |
| TTFT (p50, p95) | Time from request arrival to the first output token | s | vLLM `vllm:time_to_first_token_seconds` (histogram); gateway view: Agentgateway `agentgateway_gen_ai_server_time_to_first_token` |
| Inter-token latency (p50, p95) | Time between consecutive output tokens | s | vLLM `vllm:inter_token_latency_seconds` (histogram); EPP view: `llm_d_epp_request_streaming_itl_seconds` |
| Output tokens/s, per replica | Rate of generated tokens of one replica | tokens/s | vLLM `vllm:generation_tokens` (counter), rate per pod |
| Output tokens/s, aggregate | Sum of the per-replica rates | tokens/s | Same, summed over pods |
| End-to-end request latency (p50, p95) | Time from request arrival to the last token | s | vLLM `vllm:e2e_request_latency_seconds` (histogram); gateway view: Agentgateway `agentgateway_gen_ai_server_request_duration` |
| Prefix cache hit rate | Prefix cache hits divided by prefix cache queries, per replica | ratio | vLLM `vllm:prefix_cache_hits` / `vllm:prefix_cache_queries` (counters) |
| KV cache usage | Share of KV cache blocks in use, per replica | ratio | vLLM `vllm:kv_cache_usage_perc` (gauge) |
| Request distribution | Share of requests served by each replica | ratio | llm-d EPP `llm_d_epp_scheduler_attempts_total` by endpoint; cross-check: vLLM `vllm:request_success` per pod |
| GPU utilisation | Utilisation of the physical GPU | percent (0-100) | HAMi `hami_host_gpu_utilization_ratio` |
| GPU memory per replica vs quota | Memory used by a replica's vGPU against its limit | bytes | HAMi `hami_vgpu_memory_used_bytes` and `hami_vgpu_memory_limit_bytes` |
| Queue depth | Requests waiting, per replica | requests | vLLM `vllm:num_requests_waiting` (gauge); EPP view: `llm_d_epp_per_endpoint_queue_size` |
| Error rate | Failed requests divided by all requests | ratio | Script (client-side); cross-check: `llm_d_epp_request_error_total` / `llm_d_epp_request_total` |

Notes:

- The HAMi vGPU metrics describe HAMi-managed containers. Whether they are present in
  the no-splitting baseline is unverified; the host-level
  `hami_host_gpu_memory_used_bytes` is the fallback.
- Upstream states seconds for `agentgateway_gen_ai_server_request_duration` but gives
  no unit for `agentgateway_gen_ai_server_time_to_first_token`; confirm it before use.
- The gateway and EPP views include routing time, so they are expected to differ from
  the vLLM view. The size of that difference is itself of interest.

## 2. Secure Agent Execution

**Research question.** What does running agent-generated code in an on-demand Kata
Containers sandbox cost in start-up time and resources compared with runc, and does it
provide the isolation properties the design relies on?

**Hypothesis (untested).** Kata sandboxes start slower and use more memory per sandbox
than runc sandboxes, pass every isolation check, and the runc baseline fails at least
the guest-kernel check.

**Controlled variables.** Sandbox image (pre-pulled); sandbox CPU and memory requests
and limits; node; OpenSandbox version and configuration; the command executed; no other
sandboxes running during a timed creation.

**Independent variable.** Container runtime of the sandbox pod.

**Baseline.** runc (the cluster's default runtime) versus Kata Containers (treatment).
Upstream documents runtime selection in OpenSandbox's secure container guide; the exact
configuration for this lab is TODO.

**Metrics.**

| Metric | Definition | Unit | Source |
| --- | --- | --- | --- |
| Cold start to ready (p50, p95) | Time from the create API call until the sandbox is ready | ms | OpenSandbox lifecycle server `opensandbox.sandbox.create.duration` (OTLP histogram, SDK-reported); cross-check: Script |
| Cold start to first command (p50, p95) | Time from the create API call until the first command has finished executing | ms | Script (client-side timestamps); the execution part alone: OpenSandbox execd `execd.execution.duration` |
| Memory overhead per sandbox | Memory used by the runtime on top of the workload | bytes | Kata: `kata_shim_pod_overhead_memory_in_bytes` (via kata-monitor). runc: pod total from kubelet cAdvisor `container_memory_working_set_bytes`, compared against the same workload |
| CPU overhead per sandbox | CPU used by the runtime on top of the workload | percent | Kata: `kata_shim_pod_overhead_cpu` (via kata-monitor). runc: kubelet cAdvisor `container_cpu_usage_seconds_total`, compared against the same workload |
| Teardown time (p50, p95) | Time from the delete API call until the sandbox pod no longer exists | ms | Script (delete call timestamp and Kubernetes API watch); component metric name TODO |
| Leftover resources | Sandbox pods remaining after the task ends | count | Kubernetes API (Script) |

Notes:

- OpenSandbox exports metrics over OTLP, not as a Prometheus scrape endpoint. Getting
  them into Prometheus needs an OTLP receiver or collector; that wiring is TODO, and so
  are the resulting Prometheus metric names.
- The Kata overhead gauges were checked in the Go shim's source. The design now uses the
  Rust runtime (`kata-qemu-runtime-rs`), where `kata_shim_pod_overhead_*` was not found;
  whether `kata-monitor` exports them in that setup is unknown
  ([`../docs/compatibility.md`](../docs/compatibility.md), row E11).
- The Kata overhead gauges and the cAdvisor figures are not the same measurement.
  Whether cAdvisor accounts for the Kata VM is unverified, so the comparison method
  must be validated before any overhead number is reported.

**Isolation checklist.** Isolation is reported as pass or fail per check, for each
runtime, not as a single number. Each check is a command run inside the sandbox or
against the cluster by the script.

| Check | Pass condition |
| --- | --- |
| Guest kernel | The kernel release seen inside the sandbox differs from the host node's |
| Host filesystem | No host path is mounted or readable from inside the sandbox |
| Host devices | No host device, including the GPU, is accessible from inside the sandbox |
| Network egress policy | Destinations outside the allowed set are refused; allowed destinations work |
| Runtime class | The sandbox pod's `runtimeClassName` is the Kata RuntimeClass |

The exact commands, the allowed egress set and the mechanism enforcing it are TODO.

## 3. Context Continuity

**Research question.** Does PowerContext let an agent continue a task in a new session,
and what does it change in token usage and turns to completion?

**Hypothesis (untested).** With memory, the handoff task succeeds more often and needs
fewer turns and fewer prompt tokens than a fresh session, at the price of added memory
write and retrieval latency.

**Controlled variables.** Model and inference configuration; harness version and
configuration; the task and its acceptance check; the fixed fact set; the session 1
transcript procedure; sampling parameters; no other load on the inference path.

**Independent variable.** Memory: PowerContext enabled or not.

**Baseline.** A fresh session with no memory (PowerContext plugin disabled) versus a
session 2 that follows a session 1 with PowerContext enabled.

**Procedure.** Session 1 performs the first part of the task and is given a fixed,
versioned set of facts (planned: 20). Session 2 starts with an empty conversation and
must finish the task; the facts are needed to do so.

**Metrics.**

| Metric | Definition | Unit | Source |
| --- | --- | --- | --- |
| Recall hit rate | Facts from the fixed set that session 2 retrieves correctly, divided by the facts in the set | ratio | Script (scores retrieval against the fact set) |
| Handoff task success rate | Runs in which session 2 passes the task's acceptance check, divided by N runs | ratio | Script |
| Prompt tokens per task | Sum of input tokens over all model requests of the task | tokens | Agentgateway `agentgateway_gen_ai_client_token_usage` (histogram, `gen_ai_token_type` label); cross-check: harness usage records (format TODO) |
| Total tokens per task | Input plus output tokens over all model requests of the task | tokens | Same |
| Turns to completion | Model turns in session 2 until the acceptance check passes | turns | Harness session transcript (format TODO) |
| Memory write latency (p50, p95) | Time for PowerContext to accept a write | ms | PowerContext metric name TODO; fallback: Script |
| Memory retrieval latency (p50, p95) | Time for PowerContext to answer a retrieval | ms | PowerContext metric name TODO; fallback: Script |

Notes:

- PowerContext documents a Prometheus `/metrics` endpoint, but no metric names could
  be verified from its documentation, so they are TODO.
- Isolating one task's tokens from the Agentgateway histogram requires that nothing
  else uses the gateway during the run, or a per-run label; which one is TODO.
- Recall is scored against the fixed set only. The scoring rule (exact value match or
  judged equivalence) is TODO and must be fixed before the first run.

## Metric name sources

Checked on 2026-11-26 at the tags pinned in `versions.yaml`. The vLLM pin has since
moved from v0.34.0 to v0.31.0; every vLLM metric name used above was re-checked in
`vllm/v1/metrics/loggers.py` at v0.31.0 and is present.

| Component | Where the names were checked |
| --- | --- |
| vLLM | `vllm/v1/metrics/loggers.py`, `docs/usage/metrics.md` |
| llm-d | `docs/operations/observability/router-metrics.md` |
| HAMi | `cmd/vGPUmonitor/metrics.go`, `cmd/scheduler/metrics.go` |
| Kata Containers | `src/runtime/pkg/containerd-shim-v2/shim_metrics.go`, `docs/design/kata-2-0-metrics.md` |
| Agentgateway | `schema/metrics.md`, `crates/agentgateway/src/telemetry/metrics.rs` |
| OpenSandbox | `docs/guides/telemetry.md` |
| cAdvisor (in the kubelet) | `docs/storage/prometheus.md` in `google/cadvisor`, default branch, not pinned |
| PowerContext | Not verified |
| DeepSeek Harness | Not verified |
