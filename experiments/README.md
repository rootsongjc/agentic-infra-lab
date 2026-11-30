# experiments

Status: planned. No experiment has been run and **no results exist yet**. Everything
below is a design: hypotheses are untested, and planned numbers (repetitions, sample
sizes) may change once the stack runs.

All three experiments run on top of the demo workload. By owner decision on 2026-11-27
that workload is the **live photo-editing demo** ([`../docs/demo.md`](../docs/demo.md)).
It replaces the earlier one, an agent that built a Kubernetes GPU workload config checker
in five steps (inference, execution in a sandbox via MCP, memory, session handoff,
concurrency). The research questions are unchanged; what a "task" is, and some metrics,
changed. Each experiment below says what.

The demo's second iteration (three acts, 2026-11-27) leaves the job as it was and changes
two things underneath it: **the agent's tool calls go through Agentgateway**, and the
stack has **distributed tracing** (Jaeger). Each experiment below has a paragraph "What
tracing and the gateway's tool path add". Nothing in those paragraphs has been measured;
span and attribute names are given only where they were read in source at the pinned
tags or seen in a local probe, and say which.

## The workload

One **job** is one audience request: a photo and an instruction go in, an edited image
comes out. Inside a job the agent makes two to three planning calls to the small model
with tool definitions, runs two short pieces of image-processing code in a sandbox
created for the job, and calls the image-editing model once. A **follow-up** is a second
job in the same session whose instruction only makes sense with the first ("more
dramatic").

For experiments the phones are replaced by a script that submits jobs from a fixed,
versioned set of photos and instructions, so that runs are repeatable. Live audience
traffic is never used as experiment data. The show's stage job (a camera frame instead
of an upload), its vote and its two staged interceptions are not experiment workloads.

**Where an experiment may run.** Results count only from the Cloud option. The Local
option ([`../docs/deployment-options.md`](../docs/deployment-options.md)) can rehearse the
procedures, but its model is quantized and runs on another engine, its image model is a
third party's, its replicas are simulators and its sandboxes run under nested
virtualization. Anything produced there is labelled "Local" and, where simulators are
involved, "simulated"; it is never reported next to Cloud numbers as if comparable.

## How to read the metric tables

- **Source** names the component that exposes the metric and, where it could be
  verified, the metric name. Names were checked on 2026-11-26 against upstream docs or
  code at the tags pinned in [`../versions.yaml`](../versions.yaml); see
  [Metric name sources](#metric-name-sources). They have not been checked against a
  running deployment.
- **TODO** means no metric name could be verified. No metric name here is invented.
- **Trace** means the value is read from spans in Jaeger, not from a metric. A span or
  attribute name marked "(source)" was read in upstream code or documentation at the
  pinned tag; one marked "(probe)" was seen in Jaeger in the local probe of 2026-11-27
  ([`../docs/compatibility.md`](../docs/compatibility.md), section N), which had no
  model, no EPP and no vLLM in it. Tracing is always on in the Cloud profiles, where
  results count.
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

![The set-up of experiment 1: a load script, Agentgateway, the llm-d EPP, two vLLM replicas and the image model on one L40S split by HAMi, with the three things that are varied](../docs/assets/diagrams/experiment-1.svg)

*The set-up, with what is varied marked. Planned; not run.*

**Research question.** What does splitting one GPU between two vLLM replicas with HAMi
cost or gain compared with one unsplit replica, and does llm-d EPP cache-aware routing
improve latency over round-robin when several agents share the replicas?

**What the new workload changes.** The "agents" are concurrent demo jobs, and the GPU has
a **third tenant**: the image-editing model (and, if it stays on the GPU, speech to
text). An image edit takes GPU compute from the replicas while it runs, so the
experiment gains a question it did not have: how much an edit in progress slows the
planning calls. The planning calls of all jobs share one system prompt and tool list, so
almost every request has the same prefix; cache-aware routing has less to tell apart
than with the multi-turn coding sessions it was designed around, and the routing
hypothesis (b) may show a smaller effect or none. The HAMi quotas are the owner's
decision of 2026-11-27: 11 GiB per replica, 18 GiB for the image model, 3 GiB for
speech. At 11 GiB a replica's KV cache is small on paper (0.4 to 1.4 GiB, a few thousand
tokens in total; `design.md`, section 6), so queueing on a full cache becomes a likely
effect at concurrency 4 and is itself a result. If the replica needs a context length
below 8192 to start (`design.md`, R14), that value replaces 8192 below and is recorded
with every run.

**What tracing and the gateway's tool path add.** Histograms say how long requests
took; a trace says where one request's time went. For a planning call the gateway emits a
span around the call to the replica and a span around its callout to the EPP, the EPP
emits spans for its scheduling steps, and vLLM emits a span for the request; on paper the
three join into one trace per model call (`compatibility.md`, N32, N36 to N38; the
EPP's joining is inferred). That gives two things the metric tables below cannot:

- the routing time of an individual request, and which scheduling step it was spent in;
- the replica chosen for an individual request, if the gateway fills the field it has
  for it (N35), which turns "request distribution" from a ratio into a per-request fact
  and lets cache-aware and round-robin runs be compared request by request.

The image model's side stays opaque: vLLM-Omni emits no spans (N40), so an edit is one
gateway span. One job is one trace: the demo application starts each job's harness
runtime with the job's trace context, and the gateway continues it (`compatibility.md`,
P1, P2). So a planning call is attributed to its job by trace id at any concurrency,
which the first version of this plan could not do. The cost belongs in the experiment's
description: one harness runtime per job, about 1 s of start-up and 0.55 GiB each in one
measurement (P5), on the CPU node and outside what experiment 1 measures. The Local option
runs one job at a time (owner decision, 2026-11-28), so every concurrency level above 1
in this plan is a Cloud run.

**Hypothesis (untested).** (a) At concurrency 1 the two configurations have similar
TTFT; at concurrency 4 two replicas show lower queue depth and lower p95 TTFT than one.
(b) With multi-turn agent sessions, cache-aware routing gives a higher prefix cache hit
rate and lower p95 TTFT than round-robin.

**Controlled variables.** Model, weights and precision (Qwen3-4B, BF16); context length
8192; tensor parallelism 1; vLLM version and flags; GPU (1x L40S 48 GB); prompt set,
`max_tokens` and sampling parameters; streaming on; HAMi quota (11 GiB per replica; 18 GiB image model and 3 GiB speech present on the card)
whenever splitting is on.

**Independent variables.** Concurrency: 1, 2, 4 concurrent jobs, for every
configuration. Image edits: on (the job as designed) or off (planning calls only), to
separate the cost of sharing the GPU with the image model from the cost of splitting it
between replicas.

**Baselines.**

| Comparison | Baseline | Treatment |
| --- | --- | --- |
| GPU sharing | One replica, no HAMi splitting | Two replicas, HAMi splitting |
| Routing (two replicas) | Round-robin | llm-d EPP cache-aware routing |

How round-robin is configured, and whether the one-replica baseline keeps the 11 GiB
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

| Image-edit latency (p50, p95) | Time from the edit request reaching the gateway to the image returned | s | Script (client-side, at the demo app); gateway view: Agentgateway `agentgateway_gen_ai_server_request_duration` for the image route, if it is recorded for that route (unverified); a vLLM-Omni metric name is TODO |
| TTFT while an edit runs | TTFT of planning calls that overlap an image edit, against those that do not | s | Script: joins per-request TTFT with edit start and end timestamps |
| GPU memory of the image model vs quota | Memory used by the image model's vGPU against its limit | bytes | HAMi `hami_vgpu_memory_used_bytes` and `hami_vgpu_memory_limit_bytes` for that container |
| Routing time per request | Time the gateway waits for the EPP's answer, for one planning call | ms | Trace: the gateway's span for its callout to the EPP (it exists in source; its name was not observed: TODO), and inside it the EPP's spans `request`, `run_scheduler_profile`, `filter_endpoints`, `scoring`, `pick_endpoints` (source: llm-d `tracing.md`) |
| Replica per request | The replica that served one planning call | name | Trace: gateway span attribute `inferencepool.selected_endpoint` (source; not observed). Cross-check: the vLLM span's resource, whose attribute names are TODO |
| Engine time per request | Time inside vLLM for one planning call | ms | Trace: vLLM span `llm_request` (source); its attribute names for queue and decode time are TODO |

Notes:

- In the Local option this experiment can only exercise the routing mechanics, against
  `llm-d-inference-sim` pods. Their latencies are configured, their tokenizer is
  approximate and there is no GPU, so no metric in this table is a measurement there
  ([`../docs/compatibility.md`](../docs/compatibility.md), rows K13 to K15).
- The HAMi vGPU metrics describe HAMi-managed containers. Whether they are present in
  the no-splitting baseline is unverified; the host-level
  `hami_host_gpu_memory_used_bytes` is the fallback.
- Upstream states seconds for `agentgateway_gen_ai_server_request_duration` but gives
  no unit for `agentgateway_gen_ai_server_time_to_first_token`; confirm it before use.
- The gateway and EPP views include routing time, so they are expected to differ from
  the vLLM view. The size of that difference is itself of interest.

## 2. Secure Agent Execution

![The three runtimes a sandbox pod can have, runc, gVisor and Kata Containers, under OpenSandbox, and the two ways out of a sandbox](../docs/assets/diagrams/sandbox-runtimes.svg)

*The three arms of the experiment are the three runtimes in the middle; the egress check uses the path at the bottom.*

**Research question.** What does each selectable sandbox runtime (runc, gVisor, Kata
Containers) cost in start-up time and resources when it runs agent-generated code in an
on-demand sandbox, and which isolation properties does each provide?

The runtime under the sandbox is selectable, and by owner decision of 2026-11-27 the
default is gVisor, with Kata as an opt-in
([`../docs/sandbox-options.md`](../docs/sandbox-options.md)). The experiment was a
two-way comparison of Kata against runc. It is now three-way, and it is what gives that
default a measured basis: gVisor was chosen on installation effort and one local probe,
not on numbers from the cloud target. It also has a consequence for the hardware: the
owner keeps `cp-0` on bare metal, which only the Kata arm needs, until this experiment
has run, and revisits that afterwards.

**What tracing and the gateway's tool path add.** The commands the agent runs now
reach the sandbox as tool calls through Agentgateway, so the gateway sees every one:

- **Tool-call duration per runtime.** The gateway's server span for a tool call lasts as
  long as the tool does and names it (`compatibility.md`, N34). That is a second,
  independent reading of "workload slowdown" and "sandbox share of a job", from outside
  the sandbox and the same for all three runtimes.
- **The egress check on the real path.** The isolation checklist's network check can be
  made the way an agent would make the attempt, as a tool call through the gateway; the
  attempt is refused by the gateway's egress listener with `403`, counted in
  `agentgateway_requests_total` with `listener="egress"` and
  `route="inference/sandbox-egress-deny"`, logged and traced (P10, P11, P16). Behind it
  the `NetworkPolicy` still closes everything that does not use the proxy, and that
  layer still reports nothing (N21, P14), so the checklist tests both.
- **Who may call what.** A new checklist row: the agent's key lists and can call only
  the allowed tool; the lifecycle tools are hidden (N6).

OpenSandbox adds nothing of its own to traces: its server, controller and `execd` emit
none (N41). Its OTLP metrics are still not collected: Jaeger is configured for traces
only, so the wiring TODO below stands.

**Hypothesis (untested).** Start-up time and memory per sandbox rise in the order runc,
gVisor, Kata. runc fails the kernel-boundary check. gVisor passes it but fails the
VM-boundary check. Kata passes both. gVisor is slower than both others on work that
makes many system calls, such as reading and writing image files.

**What the new workload changes.** Each job gets its own sandbox, created when the job
starts and deleted when it ends, and the first thing that runs in it is the decoding of
an untrusted uploaded image. Start-up time is therefore on a path the audience waits on,
and is reported as a share of the job as well as on its own. The command executed is the
demo's "normalise" script on a fixed test photo. Whether the demo keeps a warm pool of
sandboxes is a demo setting; the experiment measures cold starts with the pool off.

**Controlled variables.** Sandbox image (pre-pulled); sandbox CPU and memory requests
and limits; node; OpenSandbox version and configuration; the command executed; no other
sandboxes running during a timed creation.

**Independent variable.** Container runtime of the sandbox pod: `runc`, `gvisor`, `kata`.

**Baseline.** runc (the cluster's default runtime, no isolation), against gVisor (the
lab's default for sandboxes) and against Kata Containers (the opt-in). The three configurations exist: `make deploy SANDBOX_RUNTIME=<name>` layers
`components/opensandbox/runtime-<name>.yaml` on the OpenSandbox values, and one
OpenSandbox server applies one runtime, so the experiment redeploys the server between
arms (or runs three servers side by side, as upstream's guide describes). Kata needs KVM,
so its arm runs only on the bare-metal node in Cloud, or under Lima in Local; the runc
and gVisor arms run anywhere.

**Metrics.**

| Metric | Definition | Unit | Source |
| --- | --- | --- | --- |
| Cold start to ready (p50, p95) | Time from the create API call until the sandbox is ready | ms | OpenSandbox lifecycle server `opensandbox.sandbox.create.duration` (OTLP histogram, SDK-reported); cross-check: Script |
| Cold start to first command (p50, p95) | Time from the create API call until the first command has finished executing | ms | Script (client-side timestamps); the execution part alone: OpenSandbox execd `execd.execution.duration` |
| Memory overhead per sandbox | Memory used by the runtime on top of the workload | bytes | Kata: `kata_shim_pod_overhead_memory_in_bytes` (via kata-monitor). gVisor: metric name TODO; fallback: Script (resident memory of the sandbox's `runsc` and `gvisor_sentry` processes on the node). runc: pod total from kubelet cAdvisor `container_memory_working_set_bytes`, compared against the same workload |
| CPU overhead per sandbox | CPU used by the runtime on top of the workload | percent | Kata: `kata_shim_pod_overhead_cpu` (via kata-monitor). gVisor: metric name TODO. runc: kubelet cAdvisor `container_cpu_usage_seconds_total`, compared against the same workload |
| Teardown time (p50, p95) | Time from the delete API call until the sandbox pod no longer exists | ms | Script (delete call timestamp and Kubernetes API watch); component metric name TODO |
| Leftover resources | Sandbox pods remaining after the task ends | count | Kubernetes API (Script) |
| Workload slowdown | Time of the demo's "normalise" script on the fixed test photo, divided by its time under runc | ratio | Script (execution time from OpenSandbox execd `execd.execution.duration`, or client-side) |
| Sandbox share of a job | Time from job start until the sandbox is ready, divided by the job's total time | ratio | Script (demo app stage timestamps) |
| Tool-call duration (p50, p95) | Time from the gateway receiving a `command_run` tool call until its result is returned | ms | Trace: the gateway's server span `tools/call` with attributes `gen_ai.tool.name` and `mcp.target` (probe). Volume cross-check: Agentgateway `agentgateway_mcp_requests_total` by `server` and `resource` (probe) |

Notes:

- OpenSandbox exports metrics over OTLP, not as a Prometheus scrape endpoint. Getting
  them into Prometheus needs an OTLP receiver or collector; that wiring is TODO, and so
  are the resulting Prometheus metric names.
- The Kata overhead gauges were checked in the Go shim's source. The design now uses the
  Rust runtime (`kata-qemu-runtime-rs`), where `kata_shim_pod_overhead_*` was not found;
  whether `kata-monitor` exports them in that setup is unknown
  ([`../docs/compatibility.md`](../docs/compatibility.md), row E11).
- A local probe on arm64 scraped kata-monitor 4.4.0 with two `kata-qemu-runtime-rs`
  sandboxes running and found no `kata_shim_pod_overhead_*` series (`compatibility.md`,
  row K25). That is first evidence that the overhead must be measured another way; it
  has not been checked on the cloud target.
- The same probe saw about 20 s from pod creation to Ready for Kata and under 1 s for
  runc, under nested virtualization on a Mac (row K9). It is recorded as a feasibility
  observation, not as a result of this experiment.
- A second probe, in an OrbStack machine on the same Mac, saw about 1 s from pod creation
  to Ready for gVisor and for runc alike, about 2 s for an OpenSandbox create call under
  gVisor, and about 60 MiB of gVisor processes per sandbox (rows M4, M5). Feasibility
  observations, on another VM than the Kata figure above, so the two are not a
  comparison.
- "Workload slowdown" is new: gVisor's cost is paid per system call rather than at
  start, so start-up time alone would flatter it.
- The Kata overhead gauges and the cAdvisor figures are not the same measurement.
  Whether cAdvisor accounts for the Kata VM is unverified, so the comparison method
  must be validated before any overhead number is reported.

**Isolation checklist.** Isolation is reported as pass or fail per check, for each
runtime, not as a single number. Each check is a command run inside the sandbox or
against the cluster by the script.

| Check | Pass condition |
| --- | --- |
| Kernel boundary | The kernel release seen inside the sandbox differs from the host node's. Expected: runc fails; gVisor passes (it reports its own, `4.19.0-gvisor` in the probe); Kata passes |
| VM boundary | The sandbox runs as a guest of a hypervisor: a QEMU process for it exists on the node and the sandbox sees no host process or device tree. Expected: only Kata passes. This is what separates "own kernel" from "own machine" |
| Host filesystem | No host path is mounted or readable from inside the sandbox |
| Host devices | No host device, including the GPU, is accessible from inside the sandbox |
| Network egress policy | Three requests from the sandbox, run as tool calls through the gateway: through the proxy to `egress-check.invalid` returns 200; through the proxy to any other host returns 403 and the gateway's refused-egress counter goes up by one; past the proxy (`--noproxy`) to an address fails with exit code 7. Commands through the OpenSandbox server still work. The same `NetworkPolicy` and listener apply to all three runtimes (seen under gVisor, rows P10 to P15; under Kata and runc inferred, P19) |
| Tool authorisation | With the agent's key, `tools/list` on the gateway returns the allowed tools only, and a call to any other tool of the OpenSandbox MCP server (creating, listing, killing sandboxes) is refused. Seen in a probe with stand-in servers (row N6). Independent of the runtime; checked once per deployment |
| Runtime class | The sandbox pod's `runtimeClassName` is the one of the arm under test (`kata-qemu-runtime-rs`, `gvisor`, or none for runc) |
| Untrusted input stays inside | A deliberately malformed image is decoded in the sandbox; the failure is contained there and the demo app's process never parses the file |

The exact commands are TODO. The egress mechanism is Agentgateway's `egress` listener
as the sandboxes' HTTP proxy, with a `NetworkPolicy` on the sandbox namespace behind it;
OpenSandbox's per-sandbox egress sidecar is not used, because it does not work under
gVisor.

## 3. Context Continuity

![The set-up of experiment 3: session 1 stores its turn in PowerContext, session 2 starts empty and retrieves it](../docs/assets/diagrams/experiment-3.svg)

*The set-up. Planned; PowerContext is not deployed yet.*

**Research question.** Does PowerContext let an agent continue a task in a new session,
and what does it change in token usage and turns to completion?

**What the new workload changes.** The task is a follow-up edit. Session 1 is a job with
a full instruction ("put everyone on the Moon"). Session 2 is a job in the same audience
session, started with an empty conversation, whose instruction is only a modifier ("more
dramatic", "undo the last change", "same, but at night"); it is submitted either from the
same phone or from a second device that joins the session, which is the new form of
"session handoff". The acceptance check is no longer a passing program but a rule on the
agent's tool calls: the edit is applied to the session's current image, and the prompt
carries the earlier intent. The fixed fact set becomes a fixed, versioned script of
sessions (planned: 20), each with its expected image and the terms the follow-up prompt
must retain.

**What tracing and the gateway's tool path add.** The acceptance rule is a rule on the
agent's tool calls, and those now pass through the gateway. Each call is a span that
names the tool (`compatibility.md`, N34), so "which tools did session 2 call, in which
order" can be read from the gateway instead of from the harness's transcript, whose
format is still TODO. The spans carry the tool's name, not its arguments, so the check
that the prompt retains the required terms still needs the transcript or the demo
application's own record. The gateway's spans for model calls are documented to carry
token counts per request (source: attribute `gen_ai.usage.input_tokens`; not observed),
which would give "prompt tokens per task" per job where the histogram gives it only when
nothing else uses the gateway. PowerContext can emit traces of its own (N42); if it does
in this lab (N43), its spans time writes and retrievals, which its metric names, still
TODO, do not yet do. Its span names were not looked up and are TODO as well. The
harness passes no trace context to it (N44), so those spans are found by time, not by
trace id.

**Hypothesis (untested).** With memory, the handoff task succeeds more often and needs
fewer turns and fewer prompt tokens than a fresh session, at the price of added memory
write and retrieval latency.

**Controlled variables.** Model and inference configuration; harness version and
configuration; the task and its acceptance check; the fixed fact set; the session 1
transcript procedure; sampling parameters; no other load on the inference path.

**Independent variable.** Memory: PowerContext enabled or not.

**Baseline.** A fresh session with no memory (PowerContext plugin disabled) versus a
session 2 that follows a session 1 with PowerContext enabled.

**Procedure.** Session 1 runs the first job of a scripted session. Session 2 starts with
an empty conversation and receives only the follow-up instruction; what it needs from
session 1 (which image is current, what was asked, which prompt was used) is available
only through PowerContext.

**Metrics.**

| Metric | Definition | Unit | Source |
| --- | --- | --- | --- |
| Recall hit rate | Facts of session 1 (current image id, instruction, prompt terms) that session 2 retrieves correctly, divided by the facts in the script | ratio | Script (scores retrieval against the session script) |
| Handoff task success rate | Runs in which session 2 edits the current image with a prompt that retains the required terms, divided by N runs | ratio | Script (rule on the recorded tool calls) |
| Prompt tokens per task | Sum of input tokens over all model requests of the task | tokens | Agentgateway `agentgateway_gen_ai_client_token_usage` (histogram, `gen_ai_token_type` label); per request, Trace: gateway span attribute `gen_ai.usage.input_tokens` (source; not observed); cross-check: harness usage records (format TODO) |
| Total tokens per task | Input plus output tokens over all model requests of the task | tokens | Same |
| Turns to completion | Model turns in session 2 until the acceptance check passes | turns | Harness session transcript (format TODO); cross-check, Trace: the number of gateway spans for model calls in the job's time window, exact only at concurrency 1 |
| Memory write latency (p50, p95) | Time for PowerContext to accept a write | ms | PowerContext metric name TODO; Trace: PowerContext span, name TODO; fallback: Script |
| Memory retrieval latency (p50, p95) | Time for PowerContext to answer a retrieval | ms | PowerContext metric name TODO; Trace: PowerContext span, name TODO; fallback: Script |

Notes:

- PowerContext documents a Prometheus `/metrics` endpoint, but no metric names could
  be verified from its documentation, so they are TODO.
- Isolating one task's tokens from the Agentgateway histogram requires that nothing
  else uses the gateway during the run, or a per-run label; which one is TODO.
- Success is judged on the agent's tool calls, not on the picture. Whether the edited
  image looks "more dramatic" is not scored; no automatic judge of image quality is
  planned.
- Without memory, the baseline has no way to know which image is current. It is expected
  to fail by construction; the informative part is the cost side (tokens, turns,
  latency) and the cases where memory is present and the follow-up still goes wrong.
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

Span and attribute names, added on 2026-11-27 with tracing:

| Component | Where the names were checked |
| --- | --- |
| Agentgateway, spans | `crates/agentgateway/src/telemetry/log.rs` and `mcp/upstream/mod.rs` at v1.7.0 (`gen_ai.tool.name`, `mcp.target`, `mcp.method.name`, `inferencepool.selected_endpoint`, `gen_ai.usage.input_tokens`); the first three, the span name `tools/call` and the metric `agentgateway_mcp_requests_total` with its labels were also seen in the local probe |
| llm-d EPP, spans | `docs/operations/observability/tracing.md` in llm-d at v1.0.0; `pkg/epp` in llm-d-router at v1.0.0 |
| vLLM, spans | `vllm/tracing/` and `vllm/v1/engine/output_processor.py` at v0.31.0 (span name `llm_request` only; attribute names not listed here) |
| vLLM-Omni, OpenSandbox, DeepSeek Harness | Emit no trace spans at the pinned versions (`compatibility.md`, N40, N41, N44) |
| PowerContext, spans | Not verified |
