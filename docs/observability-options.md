# Observability options: which stack gives one request, one trace

Status: **decided.** The owner chose **V1** on 2026-11-27: components are not replaced,
the tracing gaps are fixed in place. V1 is now the plan in [`demo.md`](demo.md) section
10, [`design.md`](design.md) sections 3.5b and 3.11, and the manifests. **V2a stays the
named runner-up; V2b and V3 are evaluated options.** With the same decision Agent
Substrate went into the `full` profile, only because kagent requires it
(`design.md`, section 3.10a); that is not V2. Sections 1 to 8 are the comparison as it
was put to the owner; section 9 says what was decided and what the probes of V1 then
showed; section 10 lists what is still open.

It answered the owner's direction of 2026-11-27 on pull request 4: for better tracing
and observability, components of the original plan may be replaced, and agent-substrate
may be installed. "One layer, one project" stays.

Every claim carries a row in [`compatibility.md`](compatibility.md) (sections O and P for
this document, section N for the earlier tracing work) and one of the five statuses used
there. Throwaway local probes were run for it and deleted afterwards; section 7 and
section 9 say exactly what ran. Nothing here has run on a GPU, on x86_64 or on the Vultr
target.

**The decided state (V1), in two pictures.** The comparison that led to it starts below.

![Which components send spans to Jaeger and which are scraped by Prometheus, and who reads the two](assets/diagrams/telemetry.svg)

*Where traces and metrics come from. Dashed: designed for Cloud and not deployed.*

![What one job's trace contains: the job, the sandbox, the agent run with its model turns and tool calls, the image edit, and a refused egress request](assets/diagrams/one-trace.svg)

*One job is one trace. Bars are not to scale.*

## 1. The problem, in four findings

The stack as pull request 4 has it leaves four gaps:

| # | Gap | Evidence |
| --- | --- | --- |
| 1 | The DeepSeek Harness emits no spans and sends no `traceparent`, so each model call and each tool call it makes starts a trace of its own at the gateway. One audience request is not one trace | [N44, N45] |
| 2 | vLLM-Omni v0.30.0 emits no traces. The image edit is one gateway span with nothing inside | [N40] |
| 3 | OpenSandbox 1.2.1 emits no traces from its server, controller or `execd`. A tool call is one gateway span with nothing inside | [N41] |
| 4 | A blocked egress is enforced by a `NetworkPolicy`, and K3s's controller produces no Event and no drop counter. The screen can only show the failed tool result. Agentgateway's egress-gateway role in the reference keynote came "as part of agent-substrate" | [N21, N22, N48] |

Gap 1 is the one that breaks "one request, one trace". Gaps 2 and 3 only hide what
happens inside a hop whose duration the gateway already shows [N34]. Gap 4 is about
Act 3(b), not about traces.

## 2. What agent-substrate is

The name resolves to a real upstream project: [`agent-substrate/substrate`](https://github.com/agent-substrate/substrate),
read at tag `v1.0.1`, and run once locally (section 7).

| Question | Answer | Status |
| --- | --- | --- |
| What it is | A runtime for sandboxed workloads: it maps many "actors" onto fewer warm "worker" pods, with snapshot, suspend and resume. In its own words "a low-opinion runtime, not an agent SDK", and "framework and agent harness agnostic": it runs OCI images | Verified by source [O1] |
| Which of our layers it covers | **Sandbox Management** (actors, templates, worker pools), the **sandbox runtime choice** (sandbox classes gVisor and microVM), and **egress control** (an egress gateway with a per-actor `EgressPolicy`, default deny, optional credential injection). Also an ingress router and a per-actor identity. **It is not an agent loop** and not an MCP gateway | Verified by source [O1, O4, O9] |
| Release and maturity | v1.0.0 on 2026-11-05, v1.0.1 on 2026-11-20, Apache-2.0. Its README says "the project is VERY young" | Verified by source [O2] |
| Kubernetes 1.37 | Upstream aims to support the latest stable release and the previous minor. It needs three feature gates (`ClusterTrustBundle`, `ClusterTrustBundleProjection`, `PodCertificateRequest`) and `certificates.k8s.io/v1beta1` switched on in the API server. Upstream documents kind and GKE, not K3s | Verified by source [O5]. On K3s v1.37.2+k3s1 with those gates it installed and ran: Verified by local probe [O15] |
| arm64 | Images are published for amd64 and arm64; the arm64 ones ran | Verified by source [O6], Verified by local probe [O15] |
| Install method | **No Helm chart.** An installer, `ate-setup`, is built with Go from a checkout of the repository and applies Kustomize manifests; releases ship only the `kubectl-ate` plugin. This does not fit the repository's "official chart, pinned version" pattern | Verified by source [O7], Verified by local probe [O15] |
| Dependencies | PostgreSQL (bundled manifest, requests 1 Gi), an object store for snapshots (S3 or GCS; the kind overlay bundles one), its own pod-certificate controller. **It does not require kagent, a separately installed Agentgateway or an external identity provider** | Verified by source [O8] |
| Footprint | 12 pods without its bundled telemetry stack; about 290 Mi in use idle, 2.3 Gi of memory requests with one worker pod | Verified by local probe, idle, one actor [O16] |
| Sandboxes | An `ActorTemplate` (image pinned by digest) is snapshotted once; an actor is created from the snapshot and resumed on first use. Resume took 0.7 to 1.1 s; the actor ran under gVisor | Verified by local probe [O17] |
| Egress policy | All actor TCP leaves through the egress gateway. With no `EgressPolicy` everything is denied: HTTP gets `403`, a name gets NXDOMAIN, other UDP is dropped. Rules are allow-only (`http`, `https` with interception, `tls_passthrough`). Policy is per actor; nothing applies one by default | Verified by source [O9]; the default deny: Verified by local probe [O18] |
| Telemetry | OpenTelemetry traces, metrics and logs with `ate.*` attributes. Head-sampled by default (10% control plane, 1% router), parent-based. Upstream says actor-level correlation is on its roadmap, not done | Verified by source [O10] |
| With Agentgateway | The ingress router and the egress gateway can each be Envoy (default) or Agentgateway; the Agentgateway overlay pins `v1.7.0`, our pin. It runs Agentgateway standalone from a config file, not through the Gateway API controller this repository installs. The egress overlay sets no tracing policy | Verified by source [O11]; ran with the Agentgateway dataplane: Verified by local probe [O15] |
| As MCP gateway | Substrate does not do it. In the keynote that was Agentgateway's third role, separate from Substrate | Verified by source [N48, O1] |
| kagent | kagent is a separate project that uses Substrate. **kagent v1.0.1, already pinned as an optional step of the `full` profile, states that it requires Substrate v1.0.0.** This was not known when that step was designed | Verified by source [O12] |

## 3. The variants

- **V0** is the stack of pull request 4, unchanged.
- **V1** keeps every layer's project and fixes the gaps in place.
- **V2a** adds Substrate for sandbox management and egress, and keeps the DeepSeek
  Harness as the agent loop.
- **V2b** adds Substrate and makes kagent the agent loop, as in the keynote.
- **V3** is a single swap that can be combined with any of the above: a newer vLLM-Omni.

### V0: as pull request 4 has it

Traces are stitched by time. The demo app's own calls stay in the request's trace; every
model call and tool call the harness makes is a separate trace at the gateway; the
big screen lines them up by timestamp, which is exact only while one job runs [N45].
Described in [`demo.md`](demo.md), section 10.

### V1: fix the gaps in place

| Gap | Fix | What it recovers | Status |
| --- | --- | --- | --- |
| 1, the harness | The demo app opens one span per job and starts that job's harness session with a `traceparent` header in the two places the harness accepts static headers: the model provider and each MCP server. Every gateway span of that job then has the job's span as parent | One request is one trace. The tree is flat under the job span: the harness's own turns are not spans | Inferred when this was written; **since run: Verified by local probe** [P1, P2]. It needs one harness runtime per job, not only one session: the header is fixed when a runtime starts [P3] |
| 1, the demo app | The demo app, new code anyway, creates spans around what it calls itself: transcription, the image edit, PowerContext | Those hops are in the same trace | Inferred [O27]; design, nothing written |
| 2, vLLM-Omni | Nothing at v0.30.0. The gateway's span around the call gives the duration. See V3 | - | Verified by source [N40] |
| 3, OpenSandbox | Nothing to switch on: upstream puts distributed tracing out of scope. The gateway's `tools/call` server span gives the tool's duration and name | - | Verified by source [N41], Verified by local probe [N34] |
| 2 and 3, auto-instrumentation or a sidecar | Wrapping the vLLM-Omni or OpenSandbox processes with an OpenTelemetry agent means building custom images of both. Not researched further; it would add two image builds to gain spans inside hops that are already timed | - | **Unknown** [O30] |
| 4, blocked egress | Add a second listener to the existing Agentgateway as the sandbox's HTTP proxy (`http_proxy` in the sandbox), with a route only for what is allowed. A request to anything else is answered by the gateway: `404`, log line and `agentgateway_requests_total` with `reason="NotFound"`, carrying the request's trace id. The `NetworkPolicy` stays as the enforcement and additionally allows the sandbox to reach that listener | The block is a gateway decision with a metric, a log and a span. **Plain HTTP only as probed**: an HTTPS request through that listener (`CONNECT`) gets `405`, so it is refused and counted but cannot be allowed. The gateway's API also has a CONNECT frontend mode and a `dynamicForwardProxy` backend, which were not tried [N13] | **Verified by local probe** for the gateway's behaviour [O26]. Inside an OpenSandbox sandbox under gVisor with the changed policy: inferred when this was written, **since run: Verified by local probe** [P10 to P15] |

What V1 does not recover: spans inside the sandbox and inside the image model, the
harness's turns as spans, and an egress decision attributed to a sandbox identity (the
gateway sees a source address, not a name).

### V2a: Substrate for sandboxes and egress, the harness stays

Substrate replaces **OpenSandbox** (server, controller, MCP server), the
**`NetworkPolicy` egress design**, and the separately installed gVisor `RuntimeClass`
path for sandboxes (Substrate's worker image carries its own gVisor). The harness, the
demo app, PowerContext and Agentgateway as LLM and MCP gateway stay.

What is missing for it: Substrate has no command-execution or file tool. The sandbox
tool the agent calls would be either a small MCP server of our own inside the actor
image (a third piece of new code; the probe used a 20-line stand-in), or the separate
[`agent-substrate/env`](https://github.com/agent-substrate/env) service, which is alpha
(`v0.0.10`) and was not tried [O14, O24].

### V2b: Substrate and kagent, as in the keynote

As V2a, and **kagent replaces the DeepSeek Harness** as the agent loop. kagent runs each
agent session in a Substrate actor and has a published telemetry contract: spans
`invoke_agent`, `chat <model>`, `execute_tool <tool>`, with W3C propagation on by
default [O13].

What is lost, said plainly:

- **The DeepSeek Harness as the loop**, and with it the reason it was picked: its
  familiarity to a Chinese audience. kagent can host other runtimes (its own, Codex,
  Claude, or a bring-your-own image); whether the DeepSeek Harness runs as one is
  **Unknown** [O23].
- **The PowerContext plugin for the harness.** PowerContext would have to be reached as
  an MCP tool or not at all; not looked into, **Unknown** [O23].
- **The local probes of OpenSandbox** (sections K, M, N: creation, gVisor, the MCP
  server behind the gateway, the blocked egress). They would be replaced by one probe of
  Substrate.
- **Simplicity.** kagent needs PostgreSQL [H3] and Substrate needs PostgreSQL and an
  object store; whether they can share one PostgreSQL was not checked, **Unknown**.

### V3: vLLM-Omni v0.34.0 instead of v0.30.0

The only cheap single-component swap found. vLLM-Omni at `v0.34.0` (the latest release)
has a tracer: spans `omni.pipeline` and `omni.stage`, OTLP, parent taken from trace
headers [O29]. At the pinned `v0.30.0` tracing is hard-coded off [N40]. Whether the
image-edit endpoint at v0.34.0 hands the incoming `traceparent` to that tracer was not
established: the image endpoint files do not mention tracing, **Unknown** [O31]. The
price is the pin's reason: v0.30.0 is what the llm-d v1.0.0 guide ships, so v0.34.0
leaves that pairing, as with vLLM itself [C2]. No other image-serving stack was
evaluated.

## 4. One request's trace, hop by hop

"Same trace" means the hop's span carries the trace id of the audience request.

| Hop | V0 | V1 | V2a | V2b |
| --- | --- | --- | --- | --- |
| Phone to gateway to demo app | Same trace [N33] | Same | Same | Same |
| Demo app's own steps (queue, transcription, context) | Gateway spans only | Demo app spans plus gateway spans [O27] | As V1 | As V1 for the app; the agent's steps are kagent spans [O13] |
| Agent loop turns | None [N44] | None; calls hang flat under the job span | As V1 | `invoke_agent`, `chat`, `execute_tool` spans [O13]. Verified by source, not run |
| Model call: gateway, EPP, vLLM | Separate trace per call [N45] | **Same trace** [O27, N36, N38] | As V1 | Same trace, if kagent's model client propagates through our gateway: Inferred |
| Tool call at the MCP gateway | Separate trace per call | **Same trace**; `tools/call` span with the tool's duration [N34] | Same trace | Same trace: Inferred |
| Inside the sandbox | Nothing [N41] | Nothing | Substrate's router span, and on a cold start the whole resume: API server, node agent, snapshot fetch, worker restore (107 spans in the probe). A warm request is two router spans. The actor receives the `traceparent`. Verified by local probe [O19] | As V2a |
| Image edit | One gateway span [N40] | One gateway span plus the demo app's | As V1 | As V1 |
| With V3 | | adds `omni.pipeline` and `omni.stage` if the endpoint propagates [O29, O31] | same | same |

Two caveats on the Substrate columns. Its default sampling (1% at the router) would
have to be raised for the demo, which is a documented environment variable [O10]. And
its spans describe the platform (resume, restore, routing), not what the code in the
sandbox did: upstream lists actor-level correlation as roadmap [O10].

## 5. How each Act 3 interception becomes visible

| | V0 | V1 | V2a and V2b |
| --- | --- | --- | --- |
| (a) Rate limit | Agentgateway's local rate limit: `429` to the client, `agentgateway_requests_total` with `reason="RateLimit"`, a span when sampled [N20] | Unchanged | Unchanged. Substrate plays no part |
| (b) Blocked egress, enforcement | `NetworkPolicy` by K3s's controller [N21] | `NetworkPolicy`, unchanged | Substrate's egress gateway (Agentgateway in our case), default deny [O18] |
| (b) What the sandbox sees | Connection refused or a name-resolution timeout [N22] | For HTTP through the proxy, `404 route not found` in milliseconds; otherwise as V0 [O26] | `403 Forbidden` for an address, NXDOMAIN for a name [O18] |
| (b) What the screen reads | The failed tool result [N22] | The gateway's counter with `reason="NotFound"` on the egress listener, and the request's log line and span with the host name [O26] | The gateway's log line, which names the actor and the reason: `http.status=403`, `reason=Authorization`, `ate.actor.name`, `error="actor egress policy denied: ..."` [O18]. Whether that gateway's counter and span are available in the install as it ships was not established [O20, O21] |
| (b) Honest description on stage | "The network policy dropped it" | "The gateway refused it, and the network policy is behind it" | "The egress gateway refused this sandbox's request" |
| (b) Safe staging | Unchanged in all variants: the target is a reserved name or address, nothing is uploaded ([`demo.md`](demo.md), section 10) | | A denied name is not logged by Substrate ("Nothing logs the denied name" [O9]), so the staged target should be a literal address |

## 6. Cost of each variant

| | V0 | V1 | V2a | V2b | V3 (add-on) |
| --- | --- | --- | --- | --- | --- |
| Components added | - | None. One more listener and route on the existing gateway | Substrate (12 pods), PostgreSQL, an object store | As V2a, plus kagent in every profile and its PostgreSQL | None |
| Components removed | - | None | OpenSandbox, the sandbox `NetworkPolicy`, the gVisor/Kata install steps for sandboxes | As V2a, plus the DeepSeek Harness SDK from the request path | - |
| New code | Demo app, camera tool | The same two. The demo app gains span creation and header injection (small) | The same two, plus a sandbox tool server in the actor image, unless `env` is adopted [O24] | The camera tool; the demo app shrinks to pages, queue and vote, but agent definitions for kagent are new work | - |
| Install pattern | Charts | Charts | An installer built with Go from a checkout; cluster feature gates at K3s start [O5, O7] | As V2a | Image tag |
| Local memory (16 GB) | 15.5 GiB, 15.75 with tracing | Unchanged | About +0.75 GiB of requests at upstream's values (PostgreSQL 1 Gi, node agent 128 Mi, against 384 Mi for OpenSandbox's server and MCP server): **about 16.25 GiB with tracing off and 16.5 with it on, over the 16 GiB**. Fits only if PostgreSQL's request is cut; it used 51 Mi idle. Inferred [O32] | V2a plus kagent, which Local drops today. Not estimated: **Unknown** | Local has no vLLM-Omni |
| Cloud GPU budget | 43 of 48 GiB | Unchanged | Unchanged (no GPU use) | Unchanged | Memory use of v0.34.0 with FLUX.2 klein: Unknown, as it already is for v0.30.0 [L9] |
| Compatibility risk with the pins | Known gaps G1 and others | None new | Kubernetes feature gates on K3s (ran once [O15]); two Agentgateway installs of the same version side by side, one by our controller and one standalone: Unknown [O22]; a project three weeks past 1.0 | As V2a, plus kagent 1.0.1 against our gateway, model routes and Qwen3-4B [H4] | Leaves the llm-d guide's pairing [C2] |
| To re-probe | - | The harness with a `traceparent` header (with L17, the first agent-loop run); the proxy listener from a gVisor sandbox | Everything in sections K, M and N that touched OpenSandbox: the sandbox tool through the MCP gateway, concurrency, create and destroy times, the staged block; Substrate on x86_64 and next to our stack | As V2a, plus the whole agent loop on kagent | The image-edit path with tracing; L9 again |

## 7. What ran in the probes

Both on the owner's Mac Mini (arm64), in throwaway OrbStack machines that were deleted
afterwards together with every file and cache the probes created. No cloud resource, no
spend, nothing installed system-wide.

**Substrate (machine `ail-probe-v3`).** K3s v1.37.2+k3s1 with the three feature gates;
Substrate v1.0.1 installed with `ate-setup` built from the tag, with the Agentgateway
dataplane and the gVisor sandbox class.

| Step | Result | Row |
| --- | --- | --- |
| Install | Succeeded only with the installer's `--kind` mode, which also installs an object store and a telemetry stack (Collector, Jaeger, Prometheus). Without it the installer asked for a Google Cloud service account. 15 pods Running | O15 |
| Memory | About 290 Mi in use for Substrate's own pods idle, about 500 Mi with its telemetry stack; 2304 Mi of requests | O16 |
| An actor | A template with a small HTTP command runner; snapshot ready in about 30 s; first request resumed the actor in 1.07 s and answered from kernel `4.19.0-gvisor`; a second actor: create 0.30 s, resume 0.68 s | O17 |
| Egress with no policy | `wget http://1.1.1.1/` got `403 Forbidden`; a name got `bad address`. The egress gateway logged the decision with the actor's name and the reason | O18 |
| Traces | A request sent with a `traceparent` was one trace across the router, API server, node agent, snapshot plugin and worker; the actor received the `traceparent` | O19 |

**Not run:** an allow rule or credential injection, suspend, the microVM class, kagent,
the `env` service, our own stack next to Substrate, MCP through our gateway to an actor,
any concurrency, x86_64.

**Agentgateway as a forward proxy (machine `ail-probe-v4`).** K3s v1.37.2+k3s1 and
Agentgateway v1.7.0 from this repository's chart cache and values; one extra `Gateway`
listener, one `HTTPRoute` for an allowed host name, a client pod with `http_proxy` set.
The allowed host returned `200`; another host `404 route not found`; an HTTPS URL
`405` on `CONNECT`. Log lines and `agentgateway_requests_total` showed each, the first
two with the trace id that was sent [O26]. **Not run:** from inside an OpenSandbox
sandbox, under gVisor, with a `NetworkPolicy`, or with an explicit deny policy.

## 8. Recommendation

**Recommended: V1.** It closes the gap that matters, one request as one trace, with no
new component and a few lines in code that has to be written anyway, and it turns the
blocked egress into a gateway decision with a counter for the plain-HTTP case the demo
stages. Its two unverified steps (the harness carrying a static `traceparent`, the proxy
listener from a gVisor sandbox) can be settled in the first agent-loop run that P0 needs
regardless. It keeps every probe done so far and the Local budget.

**Runner-up: V2a**, Substrate for sandboxes and egress with the harness kept. It gives
the stronger Act 3(b): a default-deny egress gateway that names the sandbox it refused,
which is what the keynote showed. It does **not** by itself fix gap 1 (the harness
still needs V1's header), and its traces describe the platform rather than the agent.
Against it today: no chart, cluster feature gates, PostgreSQL and an object store, a
Local budget that only fits with a trimmed request, a sandbox tool that is new code or
an alpha service, and a project three weeks past its 1.0.

**Not recommended now: V2b.** It is the only variant with spans for the agent's own
turns, but it replaces the harness the lab was built to show and leaves PowerContext's
integration open, on evidence that is source-only.

**V3** is worth taking only together with a decision to move the vLLM-Omni pin for other
reasons; its benefit for the image-edit path is unverified.

If the owner wants the keynote's stack more than the lab's original one, the order is
reversed: V2b is that stack, and the three Unknowns in O23 and O24 are what to probe
first.

## 9. What was decided, and what the probes of V1 showed

| # | Question put to the owner | Decided 2026-11-27 |
| --- | --- | --- |
| 1 | Which variant | **V1.** V2a remains the runner-up, V2b and V3 evaluated options |
| 2 | With V1, route sandbox egress through an Agentgateway listener | **Yes.** In every profile |
| 3 | Probe Substrate further | Not asked for. It was installed again as kagent's dependency (below), which settled O22 |
| 4 | kagent in the `full` profile, which requires Substrate | **Install Agent Substrate in `full`**, only as kagent's dependency; OpenSandbox stays the sandbox manager on the demo path |
| 5 | vLLM-Omni v0.34.0 (V3) | **Not decided.** Section 10 |
| 6 | Agent-substrate under `evaluated:` in `versions.yaml` | Kept for upstream v1.0.1 (the V2a candidate); what `full` installs is pinned as a component |

V1's two mechanisms were inferred when it was recommended. Both were probed before V1
was written into the plan (`compatibility.md`, section P; one throwaway OrbStack
machine, K3s v1.37.2, gVisor, arm64, deleted afterwards).

**The harness carrying a per-job trace context: works, at a cost.**

| | Result | Row |
| --- | --- | --- |
| A `traceparent` in the harness's provider and MCP headers | Sent on every model and tool call; the gateway's spans join that trace; one job was one trace of 19 spans, and the model server received the trace id | P1 |
| Concurrent jobs | The header is fixed when a runtime starts; a value meant to change per request did not. So per-job values need **one harness runtime per job**. Three jobs in three runtimes gave three clean traces | P2, P3 |
| What that costs | About 1 s to start a runtime and about 0.55 GiB while it runs, per job in flight (a stand-in model, short conversations). The first design kept one warm runtime; four sessions in one runtime took 0.58 GiB together | P5 |
| Follow-ups | A new runtime resumes the earlier session from the shared harness home | P6 |
| Found on the way | The provider that takes a base URL and headers is in the profile `sdk`, not `sdk-minimal`; `sdk` offers the model 34 tools. And on the node, not in a pod, the first turn of each runtime waited 21 s, unexplained | P7, P8 |
| Not in the probe | The real model, the EPP and vLLM, the PowerContext plugin, the demo application | P9 |

**Sandbox HTTP egress through the gateway: works for refusing; the `NetworkPolicy` stays.**

| | Result | Row |
| --- | --- | --- |
| From a gVisor sandbox created by OpenSandbox | An allowed host succeeds; any other gets `403` from the gateway in milliseconds | P10 |
| What shows the refusal | Status `403`; `agentgateway_requests_total{listener="egress",route="inference/sandbox-egress-deny",status="403",reason="DirectResponse"}`; a log line with `http.host` and `http.path`; a span that joins the tool call's trace when the request carries the context | P11, P16 |
| HTTPS | `CONNECT` gets `405` by default. With CONNECT routed it gets the same `403`. It cannot be allowed this way: the gateway forwards the `CONNECT` instead of tunnelling | P12, P13 |
| Not HTTP, or past the proxy | Never reaches the gateway; the `NetworkPolicy` rejects it, with no trace of it anywhere | P14 |
| Is the `NetworkPolicy` still needed | **Yes.** Without it the sandbox reached the internet directly. It now opens one port, the listener's | P15 |

**Does this change the recommendation? No.** Both mechanisms do what V1 needs. Two
things are weaker than the recommendation said, and are now stated in the plan: one
trace per job costs one harness runtime per job, which in Local means one job at a time
(`deployment-options.md`, section 3); and the gateway can refuse HTTPS but not allow it,
which the demo does not need. If the per-job runtime proves too heavy with the real
model, what V1 still delivers is the egress half and the traces of first design, lined
up by time.

## 10. What is still open

| # | Decision | Recommendation | What each choice changes |
| --- | --- | --- | --- |
| 1 | **Move vLLM-Omni to v0.34.0 for its tracer (V3)?** | **No, not for tracing alone.** Take it only if the pin moves for another reason | Yes: possible `omni.pipeline` and `omni.stage` spans inside the image edit [O29]. To re-check first: whether the image-edit endpoint hands the incoming `traceparent` to the tracer at all [O31]; `/v1/images/edits` with FLUX.2 [klein] under the 18 GiB HAMi quota, unknown at either version [L9]; that it still fits the llm-d v1.0.0 guide's serving recipe, which ships v0.30.0 [C2]; the image tag and its CUDA base against the pinned driver [C9, C10]; the manifest's flags, including which flag or variable switches its tracing on, to be read at the tag and not guessed |
| 2 | Concurrency in Local with one runtime per job | **Decided 2026-11-28: one job at a time**; concurrency is shown in Cloud | `deployment-options.md`, section 10, item 11 |
| 3 | Which Agent Substrate `full` installs for kagent | **Decided 2026-11-28: kagent's fork at v1.0.0**, node agent on the control node only | `design.md`, section 3.10a |

## 11. Every Unknown in this document


| Row | Unknown | Settled by |
| --- | --- | --- |
| N13 | Agentgateway's CONNECT mode and `dynamicForwardProxy` backend, which could extend V1's egress listener to HTTPS | Only if decision 2 is taken further than plain HTTP |
| O20 | Whether a denied egress appears as a span in Substrate's install (its Agentgateway egress config sets no tracing policy) | Read the trace after a denial with tracing added to that config |
| O21 | Whether the egress gateway's `agentgateway_requests_total` is scraped in Substrate's install | Query it directly on the egress pod |
| O23 | The DeepSeek Harness as a kagent bring-your-own runtime or inside a Substrate actor; the PowerContext plugin there | Only if V2 is chosen |
| O24 | A sandbox tool on Substrate: `agent-substrate/env` (alpha), or our own server behind the MCP gateway | Only if V2 is chosen |
| O25 | Substrate on x86_64, under load, with more than two actors | Only if V2 is chosen |
| O30 | OpenTelemetry auto-instrumentation or a sidecar for vLLM-Omni and OpenSandbox | Not recommended; only if spans inside those hops are wanted |
| O31 | Whether vLLM-Omni v0.34.0's image-edit endpoint continues an incoming `traceparent` | Read `serving` code paths at the tag, or run it |
| - | Whether kagent and Substrate can share one PostgreSQL; Local memory under V2b | Only if V2b is chosen |

| P9 | V1's trace mechanism with the real model, the EPP and vLLM, the PowerContext plugin and the demo application | First run of the agent loop |

O22, O27 and O28 were settled by the later probes (section 9).
