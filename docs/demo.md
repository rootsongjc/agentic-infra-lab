# Demo: live photo editing with an agent

Status: **design only. Nothing here is built or run.** The demo application does not
exist yet. Latencies are estimates unless a row in
[`compatibility.md`](compatibility.md) says otherwise; bracketed IDs such as [L1] or [K9]
point to those rows. Where it runs is described in
[`deployment-options.md`](deployment-options.md).

This demo **replaces** the earlier representative workload, an agent that built a
Kubernetes GPU workload config checker from a terminal in five steps. That workload is
superseded by owner decision on 2026-11-27 ([`design.md`](design.md), section 10). The
five capabilities it exercised (inference, sandboxed execution, memory, session handoff,
concurrency) are all still exercised; section 5 maps them.

## 1. What the audience sees

1. A QR code on the big screen. A person scans it and a web page opens on their phone.
2. They take a photo of the venue and say or type an instruction: "make everyone fly".
3. Their phone shows a queue position, then progress.
4. The edited image appears on the big screen's gallery wall, next to a live view of the
   infrastructure that produced it: which model replica answered, how the GPU's memory is
   split, sandboxes appearing and disappearing.
5. They can follow up: "more dramatic". The agent continues from their last image.

The owner's reference is a live photo demo from a CNCF keynote. No public description of
that demo's implementation was found, so this design follows the owner's description, not
that implementation [L20].

## 2. Parts

```mermaid
flowchart LR
  subgraph audience
    PH[Phone page]
    BS[Big-screen page]
  end
  subgraph cluster
    GW[Agentgateway]
    APP[Demo app<br/>the one new piece of code]
    DSH[DeepSeek Harness<br/>agent loop, SDK runtime<br/>in the demo app's pod]
    PC[PowerContext + seekdb]
    OSB[OpenSandbox]
    SB[Sandbox pod<br/>selected runtime: Kata, or gVisor]
    EPP[llm-d EPP]
    PROM[Prometheus]
  end
  subgraph models
    LLM[Small model<br/>Cloud: 2x vLLM on HAMi slices<br/>Local: llama.cpp on the Mac]
    IMG[Image editing<br/>Cloud: FLUX.2 klein on vLLM-Omni<br/>Local: external API]
    STT[Speech to text<br/>Cloud: Whisper on vLLM<br/>Local: none by default]
  end
  PH -- HTTPS --> GW
  BS -- HTTPS, WebSocket --> GW
  GW --> APP
  APP --> DSH
  DSH -- model calls --> GW
  DSH -- MCP --> OSB --> SB
  DSH -- MCP tool edit_image --> APP
  APP -- images, audio --> GW
  GW --> EPP --> LLM
  GW --> IMG
  GW --> STT
  DSH --> PC
  APP -- fixed queries --> PROM
```

### Phone page

A single static page served by the demo app. No install, no account.

- **Camera:** `<input type="file" accept="image/*" capture="environment">`, which opens
  the phone's camera app. It needs no camera permission prompt in the browser.
- **Before upload, in the browser:** scale the photo down to at most 1536 px on the long
  side and re-encode it through a canvas. This cuts the upload to a few hundred kilobytes
  and drops EXIF data, including GPS position.
- **Instruction:** a text box. Voice is either the phone keyboard's dictation (always
  available, nothing reaches the lab as audio) or, in Cloud, a recorded clip sent for
  transcription. Recording in the page needs `getUserMedia`, which browsers allow only on
  HTTPS pages [L21].
- **Notice and consent** before the first upload (section 7).
- **Afterwards:** queue position, progress steps, the result, a follow-up box, and a
  "delete my images" button.

### Big-screen page

One page, opened by the presenter with a token in the URL.

- **Gallery wall:** newest results first, each with the instruction that produced it and a
  visible "AI-edited" label.
- **Live infrastructure view.** Every panel names its data source; a panel with no source
  in the current option says so instead of showing a mock.

| Panel | Cloud source | Local |
| --- | --- | --- |
| Which replica served | llm-d EPP `llm_d_epp_scheduler_attempts_total` per endpoint; vLLM `vllm:request_success` per pod | Shown for the simulated pool only, labelled "simulated backends". The real model is one process on the Mac |
| GPU memory split | HAMi `hami_vgpu_memory_used_bytes` and `hami_vgpu_memory_limit_bytes` per container | **"Not available in Local: no NVIDIA GPU."** |
| Sandboxes created and destroyed | Pods in namespace `opensandbox` (kube-state-metrics, or a watch by the demo app) | Same |
| Queue and stage timings | Demo app | Same |

  A per-request "this image was served by replica B" needs the gateway or the EPP to
  expose the chosen endpoint for one request. Whether either does is not established; the
  counters above give the split over time, not the attribution of one image.
- **Presenter controls:** pause intake, approve or reject a held image, purge everything.
- **The QR code**, with a short event code that the presenter can rotate.

### Where the harness sits now

**Decided by the owner on 2026-11-27: the DeepSeek Harness is the agent loop, embedded
through its SDK and running in the cluster** ([`design.md`](design.md), section 10).

The harness was designed in as a terminal program on the developer's MacBook. That
placement no longer fits: the entry point is a web application, and no person sits at a
terminal in the request path. The harness itself still fits. It ships an SDK mode ("serve
SDK clients over stdio JSON-RPC") and a Python SDK that bundles the runtime for Linux x64
and arm64 [L16, L30].

How it is used:

- The demo app imports the SDK (`deepseek-harness-sdk`). The SDK starts the bundled `dsh`
  runtime as a child process of the demo app, in the demo app's pod, and keeps it for
  reuse. There is no separate harness Deployment.
- One harness session per audience session; the session id is what makes a follow-up
  continue.
- The harness calls the model through Agentgateway, calls its two tools through MCP, and
  uses PowerContext for memory, as in the earlier design. Only its location and its
  driver changed.
- It is to be configured for an unattended, multi-tenant setting: no shell or file tools
  of its own (only the two tools in section 3; see the caveat below), its own harness home on the pod's volume, and
  the default upload of session-log events to DeepSeek switched off [L25].

**Known caveats, to be checked on real hardware** (also risks R18 to R21 in `design.md`):

| Caveat | What is known | Checked by |
| --- | --- | --- |
| SDK version against the pinned CLI | The pin is the CLI `0.2.2-rc.1`. No SDK was published for that release; the nearest is `deepseek-harness-sdk==0.2.2rc2`, which bundles runtime `0.2.2rc2` [L30]. The runtime in the request path is therefore one release candidate past the pin | First run of the agent loop [L17] |
| PowerContext plugin | PowerContext 1.6.0 documents acceptance of its plugin against the CLI `0.2.2-rc.1` only and says not to infer support for other releases (`compatibility.md`, G8). Nothing covers the SDK runtime or the SDK's minimal profile, which leaves out parts of the base profile [L17] | Install the plugin into the SDK's harness home; `/pc doctor` or its equivalent; write and read one memory |
| Startup time and memory | Unknown. The runtime wheel is about 95 MiB; nothing is known about its resident memory, its start time, or how either grows with concurrent sessions in one runtime [L32] | Measure in the Local option first: start, first response, memory at 1 and at 4 concurrent sessions |
| Its own shell tool | The SDK's minimal profile contains local execution and pins full access; upstream says to run it in a disposable checkout or container [L33]. The design wants the agent to have only the two tools of section 3. Whether the profile can be patched to drop local execution was not checked. Until it is, the harness's shell runs in the demo application's pod, next to the application's credentials | Read the bundle reference at the runtime's tag; try a profile patch. If it cannot be removed, run the runtime in its own locked-down container |
| Fit for the task | A coding harness is heavier than "plan an image edit with two tools". Whether its loop with Qwen3-4B picks the right tools in order is unknown [L18] | A fixed set of instructions through the loop |

**Fallbacks if those checks fail**, kept from the options the decision was made among:

| Fallback | Agent loop | Cost |
| --- | --- | --- |
| B | kagent, promoted from optional to the required path | Changes the layer table: the harness layer goes away or becomes dev-only. kagent needs PostgreSQL (`compatibility.md`, H3). Not evaluated here |
| C | A tool-calling loop written in the demo app | Removes the Agent Harness layer from the demo: the project would write that layer instead of composing it. About a hundred lines |

Either would need a new owner decision.

## 3. Request sequence

The agent has exactly two tools:

- **`sandbox`**: run code in the job's sandbox (the OpenSandbox MCP server). Used for
  everything that touches image bytes with ordinary code: decoding the upload, checking
  and normalising it, and finishing the result (label, thumbnail).
- **`edit_image(prompt)`**: ask the image model to edit the session's current image. A
  small MCP tool provided by the demo app, which forwards to Agentgateway's
  `/v1/images/edits`.

The small model is text-only. It never sees the photo. It turns the instruction, plus
what PowerContext remembers of the session, into a precise editing prompt and decides
which tools to call. This is stated on the big screen too: the agent plans, the image
model looks.

```mermaid
sequenceDiagram
  autonumber
  participant P as Phone page
  participant G as Agentgateway
  participant A as Demo app
  participant S as Speech model
  participant H as DeepSeek Harness (SDK)
  participant C as PowerContext
  participant E as llm-d EPP
  participant L as Small model
  participant O as OpenSandbox
  participant K as Sandbox pod (Kata or gVisor)
  participant I as Image-editing model
  participant B as Big-screen page

  P->>G: POST /api/jobs (HTTPS, multipart: photo, text or audio)
  G->>A: HTTP (rate limit applied at the gateway)
  A-->>P: 202 job id, queue position
  A--)B: WebSocket: job queued
  opt audio clip (Cloud)
    A->>G: POST /v1/audio/transcriptions
    G->>S: HTTP
    S-->>A: text
  end
  par while the agent plans
    A->>O: create sandbox (HTTP, API key)
    O->>K: BatchSandbox, pod with the RuntimeClass of the selected runtime
    A->>O: upload the photo into the sandbox
  and
    A->>H: run(instruction, session id) (stdio JSON-RPC)
    H->>C: prepare context for this session (HTTP, bearer token)
    C-->>H: earlier instructions, prompts, current image id
    H->>G: POST /v1/chat/completions with tools
    G->>E: which replica? (gRPC ext-proc, Cloud)
    G->>L: HTTP
    L-->>H: tool call: sandbox(normalise)
  end
  H->>O: MCP: run code
  O->>K: execd: decode, validate, resize
  K-->>H: ok, image facts
  H->>G: chat completion (tool result)
  G->>L: HTTP
  L-->>H: tool call: edit_image("...")
  H->>A: MCP: edit_image
  A->>G: POST /v1/images/edits (multipart)
  G->>I: Cloud: vLLM-Omni pod. Local: external API over HTTPS
  I-->>A: edited image
  A->>O: put the result into the sandbox
  H->>O: MCP: run code (label, thumbnail)
  K-->>A: final image and thumbnail
  H->>C: store the turn: instruction, prompt, image id
  H-->>A: done
  A->>O: delete sandbox
  A--)B: WebSocket: result, stage timings
  A-->>P: result (polling or WebSocket)
```

Notes on individual hops:

- **Steps 1 to 2.** The demo app is published through the same Agentgateway as an
  ordinary `HTTPRoute`, so one component terminates all traffic and applies rate limits
  [L2].
- **Speech.** Agentgateway treats `/v1/audio/transcriptions` as model traffic [L1]; in
  Cloud it goes to Whisper on vLLM [L3].
- **The EPP hop exists in Cloud only.** In Local the small model is a single external
  backend [K12]; the EPP is exercised on the separate simulated gateway.
- **Sandbox per job.** Created when the job starts, deleted when it ends, so the audience
  sees sandboxes come and go. The uploaded file is decoded for the first time **inside**
  the sandbox: parsing an untrusted image is exactly the kind of work the sandbox is for.
  The sandbox has no network egress (a `NetworkPolicy` on its namespace [M7]); the image model is called by the demo app, not from
  inside it.
- **Image editing** goes through Agentgateway in both options [L1]. In Local the gateway
  holds the provider's key; neither the demo app nor the sandbox sees it.
- **Memory.** A follow-up such as "more dramatic" carries no subject. The harness asks
  PowerContext for the session's context and gets back the previous instruction, the
  prompt that was used and the id of the current image, and the model writes a new prompt
  from those. Plainly: the "current image" pointer alone could live in a cookie.
  PowerContext is on the path because carrying intent across turns and devices is its
  job, and experiment 3 measures it. Which generation and embedding models PowerContext
  itself needs is still open (`compatibility.md`, G13); if it needs an embedding model
  the stack does not have, the fallback is to store and read the turn records
  deterministically through its HTTP API [L19].
- **MCP.** Whether MCP traffic goes through Agentgateway is still open decision 4 in
  `design.md`. This design does not depend on the answer.

## 4. Reaching it, limits and latency

### How the audience reaches it

Phones are on mobile data or venue Wi-Fi, so the page needs a URL they can reach, and
HTTPS if the page records audio [L21].

| | Cloud | Local |
| --- | --- | --- |
| Public URL | Needed. `design.md` publishes nothing today, so this is a change: either an outbound tunnel from the cluster, or a public listener on `cp-0` with a domain and a certificate | A tunnel from the Mac or from a pod. The Mac is behind NAT |
| Venue LAN only | Not applicable | The Mac's LAN address works only if the venue Wi-Fi lets clients reach each other, which guest networks often block; plain HTTP, so no in-page recording |
| Tunnel candidate | Cloudflare Tunnel. A Quick Tunnel needs no account, gives an HTTPS URL, is capped at 200 in-flight requests and does not support Server-Sent Events [L22]; a named tunnel needs an account and a domain | Same |

Server-Sent Events are therefore avoided: the pages use WebSocket with polling as the
fallback. Whether WebSocket holds up through a Quick Tunnel was not tested.

The QR code encodes the URL plus a short event code. The presenter can rotate the code,
which invalidates the old QR without changing the URL.

### Rate limiting and queueing

- **At the gateway:** a local rate limit per client address on the upload route [L2], and
  a request body limit.
- **In the demo app:** one active job per browser session; a cap on jobs per session per
  event (proposed: 5); a bounded queue (proposed: 30) that answers "full, try again in a
  minute" beyond that; a fixed number of concurrent jobs (Local: 2, Cloud: 4).
- **Visible:** the phone shows its position; the big screen shows queue length.

### Expected latency per stage

**Estimates**, except where a probe row is named. No stage has been measured in its real
setting.

| Stage | Cloud (estimate) | Local (estimate) | Basis |
| --- | --- | --- | --- |
| Upload after in-browser downscale | 1 to 3 s | 1 to 3 s | A few hundred kB over mobile data |
| Speech to text | 1 to 2 s | 0 (dictation on the phone) | Unmeasured |
| Planning, two to three model turns | 2 to 5 s | 5 to 8 s | Local: one turn with a tool call took 2.4 s in the probe [K17]. Cloud unmeasured |
| Sandbox ready, Kata (current default) | 1 to 3 s | **about 20 s cold** | Local: measured [K9]. Cloud unmeasured. Runs in parallel with planning |
| Sandbox ready, gVisor (if chosen) | about 2 s | about 2 s | Local: OpenSandbox create call measured at 2.0 to 2.2 s [M5]. Cloud inferred [M11] |
| Sandbox steps (normalise, finish) | 1 to 2 s | 1 to 2 s | Unmeasured |
| Image edit | 2 to 6 s | 5 to 20 s | Unknown in both [L14, L15] |
| **One job, no queue** | **about 8 to 15 s** | **With Kata: about 25 to 35 s cold; 12 to 30 s with a warm sandbox. With gVisor: about 12 to 30 s without any pool** | Sum of the above |

With Kata, Local's 20-second sandbox start dominates. With gVisor it is about 2 s and the
pool below is unnecessary, which is one reason gVisor is recommended as the default
([`sandbox-options.md`](sandbox-options.md)). With Kata, the demo app keeps a small pool of
pre-created sandboxes (Local: 2) and replaces each one after use; the audience still sees
one sandbox destroyed and one created per job. At these rates the system serves roughly 4
to 8 images per minute in Local and 15 to 30 in Cloud; a room of a few hundred people
will queue, which the caps above turn into a visible, bounded wait.

## 5. The three experiments on this workload

The experiments in [`../experiments/README.md`](../experiments/README.md) keep their
questions and now run on demo jobs. That file is updated with the details; in short:

| Experiment | What a "task" is now | What changes |
| --- | --- | --- |
| 1. GPU sharing and inference routing | The planning calls of concurrent demo jobs, with image edits running on the same GPU | A third tenant on the card. New metrics: image-edit latency, and LLM time-to-first-token while an edit is running. The concurrency variable becomes concurrent jobs. All jobs share one system prompt, so prefix-cache routing has less to distinguish. The quotas are decided: 11 GiB per replica, 18 GiB image model, 3 GiB speech (unmeasured) |
| 2. Secure agent execution | One sandbox per job, running the normalise and finish steps on an untrusted upload | Start-up time is now on a path the audience waits on, so "time the sandbox adds to a job" is reported. Local numbers are nested virtualization only |
| 3. Context continuity | A follow-up instruction ("more dramatic") after a first edit, from the same phone or from a second one that joins the session | Success is whether the follow-up edits the session's current image with a prompt that carries the earlier intent. The fixed fact set becomes a fixed script of sessions |

The five steps of the old workload map as follows: inference (planning), execution in a
sandbox (image code), memory (follow-ups), session handoff (a second device continues a
session), concurrency (many phones at once).

## 6. The demo app

**The one piece of new code in a project that otherwise only composes existing
projects.** It exists because no upstream project provides "a phone page, a wall and a
queue"; it must stay thin enough to read in one sitting.

**In scope**

- The phone page and the big-screen page (static files, no framework required).
- `POST /api/jobs`, job status, the gallery, one WebSocket channel.
- A bounded in-memory job queue and the per-session limits.
- Calling speech to text and image editing through Agentgateway.
- Starting and driving the harness through its SDK, as a child process in the app's own
  pod; the `edit_image` MCP tool.
- Creating, filling, emptying and deleting sandboxes through the OpenSandbox SDK,
  including the small warm pool.
- The infrastructure panels: a fixed list of Prometheus queries, passed through to the
  screen. No free-form query endpoint.
- Presenter controls: pause, hold for approval, purge.
- Deleting images on schedule (section 7).

**Deliberately left out**

- Accounts, login, user profiles, analytics.
- A database. State is in memory and in files on one volume; a restart loses the queue.
- More than one replica, high availability, retries across restarts.
- Any model code, any moderation model, any image processing in the app's own process.
- A generic agent framework or tool registry: two tools, hard-wired.
- An admin UI beyond the presenter controls; internationalisation; a mobile app.
- Long-term storage, export, sharing links.

Proposed location: `apps/demo/` (the repository layout has no place for first-party code
yet). Proposed size limit: about 1,500 lines including the two pages. Language: Python,
because the harness SDK, the OpenSandbox SDK and the PowerContext client are Python
packages. How its container image is built and where it is published is an owner
decision; the PowerContext image already sets the precedent of building on the node.

## 7. Risks and mitigations

| Risk | Mitigation |
| --- | --- |
| **Venue network** fails or blocks the page | Test on site on mobile data and on the venue Wi-Fi. Keep the presenter's phone on a hotspot as a known-good client. The recorded fallback below |
| **Latency** makes the room wait | Bounded queue with visible position; warm sandboxes; in-browser downscale; a 60 s per-job timeout that returns a clear message. Show stage timings on the screen so that the wait is part of the demo |
| **Output quality**: the edit ignores the instruction or distorts faces | The small model rewrites the instruction into a precise prompt. One automatic retry at most. The presenter can reject an image before it reaches the wall. Do not promise fidelity: FLUX.2 klein's own card says it may fail to follow prompts [L6] |
| **Content safety of prompts** | Agentgateway prompt guards on the model route [L2]: a blocklist at minimum. The agent's system prompt refuses out-of-scope requests. The image provider's own filter in Local |
| **Content safety of outputs** | **Hold-for-approval is on by default**: no image reaches the wall until the presenter taps approve. Automatic output filtering is not relied on: whether vLLM-Omni applies the filters shipped with FLUX.2 klein is unknown, and no moderation model is in the stack |
| **Privacy of audience faces** | See below |
| **Abuse**: floods, oversized or malformed uploads, prompt injection | Rate limits and caps (section 4); body size limit; uploads are parsed only inside a sandbox with no egress; the agent has two tools and no credentials; the presenter can pause intake and rotate the event code |
| **The harness runtime** is slow to start, heavy, or its PowerContext plugin does not load under the SDK | Start the runtime when the demo app starts, not on the first job. Measure memory before choosing the concurrency limit. If the plugin does not load, read and write the turn records through PowerContext's HTTP API from the demo app [L19]. Fallbacks B and C in section 2 |
| **The sandbox runtime** is weaker or less compatible than assumed | Whichever runtime is chosen is named on the big screen as what it is: a VM (Kata) or a user-space kernel (gVisor), never more. Egress is closed for all of them. Under gVisor, run the demo's sandbox scripts in rehearsal first [M12]; a command sent right after creation is retried [M8] |
| **A component fails on stage** | Rehearse a ladder: image model down in Cloud, switch the `image-edit` route to the external API; harness fails, show the recorded run |
| **Recorded fallback** | Record one complete run in rehearsal: the phone, the wall and the infrastructure view. The big-screen page has a replay mode that shows stored results and their recorded events, **labelled "recorded"**. Never present the replay as live |

### Privacy of audience face photos

The photos show people in the room, most of whom did not take the photo. This needs a
decision by the owner and, depending on the country and the venue, a legal check; nothing
here is legal advice.

- **Notice before the first upload**, on the phone page, in plain words: what is
  uploaded, that it is edited by an AI model, that the result is shown publicly on the
  screen, and **where it is processed**. In Local that names the external provider. In
  Cloud it says the photo stays on the lab's servers.
- **A checkbox** to continue. No pre-ticked box.
- **A spoken notice** by the presenter and a slide: photos of the room will be on screen;
  how to object.
- **Retention:** the original is deleted when its job ends. Results are kept for the
  session so follow-ups work, and everything is deleted when the presenter purges or the
  environment is destroyed. Proposed hard limit: 2 hours.
- **Deletion on request:** a "delete my images" button tied to the browser session
  removes that session's images from the wall and from storage at once.
- **Data minimisation:** EXIF and GPS are dropped in the browser. No accounts, no
  analytics, no IP addresses in application logs. PowerContext stores text and image ids,
  not images. Prometheus stores no image data.
- **Third parties:** in Local the photo goes to the chosen provider; its retention and
  training terms are part of the provider decision. In Cloud nothing leaves the cluster.
- **No recording by default:** the wall is not saved or published by the lab. A recording
  of the talk is the event's matter and should be raised with the organiser.

## 8. Open decisions for the owner

1. **Decided 2026-11-27: the agent loop is the DeepSeek Harness through its SDK, in the
   cluster** (section 2). Opened by it: **which harness release to standardise on.** The
   SDK that exists (`0.2.2rc2`) is not the CLI release the PowerContext plugin was
   accepted against (`0.2.2-rc.1`); accept the mismatch and test it, or wait for a
   matching pair.
2. **Public entry:** tunnel or public listener, and for Cloud the change to "nothing is
   published" in `design.md`. Section 4.
3. **Hold-for-approval by default**, and who approves on stage.
4. **Privacy terms:** the notice text, the retention limit, and whether a legal check is
   needed for the venue.
5. **Speech:** recorded clips with server-side transcription, or phone dictation only.
6. **Follow-ups edit the last result or the original photo.** This design assumes the
   last result.
7. **Limits:** jobs per person, queue length, concurrent jobs.
8. **The demo app:** location (`apps/demo/`), language, size limit, and how its image is
   built and published.
9. **The recorded fallback:** who records it and when.
10. **Experiment changes** in `experiments/README.md`, in particular that experiment 1
    gains a third GPU tenant.

The default sandbox runtime and the sandbox manager are open decisions with a
recommendation in [`sandbox-options.md`](sandbox-options.md), section 4.

Decisions about where it runs (VM route, image provider, context length under the decided
GPU budget) are listed in
[`deployment-options.md`](deployment-options.md), section 10.
