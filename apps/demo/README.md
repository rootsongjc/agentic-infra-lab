# apps/demo

The demo application: the phone page, the big-screen page, a job queue and the agent
loop. One of the two pieces of first-party code the design allows
([`../../docs/demo.md`](../../docs/demo.md), section 6). This is the reduced demo for
the Local option: Act 1 (the group photo) and Act 3 (the rate limit, the blocked egress,
the trace of one request). How to run it as a show: [`../../docs/runbook.md`](../../docs/runbook.md).

## What a job does

1. The presenter's phone uploads the room photo and starts a job with a theme (chosen by
   the vote, or directly). Both go through Agentgateway's public listener.
2. The application creates a sandbox through the OpenSandbox SDK (gVisor), with the
   gateway's egress listener as its HTTP proxy, and puts the photo in it.
3. It starts one DeepSeek Harness runtime for the job, through the SDK, with a generated
   profile patch ([`ail_demo/agent.py`](ail_demo/agent.py)): the model provider and the
   one MCP server are Agentgateway, each with the job's `traceparent`; the harness's
   own tools (shell, files, web, subagents) are switched off, so the agent has exactly
   what the gateway's `/mcp` endpoint offers; session-log upload and telemetry are off.
4. The agent, with Qwen3-4B, makes three tool calls through the gateway: normalise the
   photo in the sandbox (the first place the upload is decoded), `edit_image`, label the
   result in the sandbox.
5. The application reads the result out of the sandbox, deletes the sandbox and pushes
   the state to the pages over a WebSocket.

The application does not trust the agent's own account. A job is done only if
`edit_image` really produced a picture; otherwise the agent gets one more attempt, and
then the job fails. If the agent stops after the edit without the last step, it is
reminded once in the same session, so that the step is still its own tool call; the
screen shows the reminder. If it still does not, the application runs the step and the
screen says so.

## Act 3

- **Rate limit.** `/api/tap` counts and does nothing else; the gateway limits the route.
  The screen shows the gateway's own counters, read through Prometheus (passed, and
  rejected with 429), beside what reached the application and what the phones counted.
- **Blocked egress.** A drill the presenter starts: the application creates a sandbox,
  puts a generated test card in it and, with the `operator` key, runs two upload
  attempts through the gateway's tool endpoint, as a tricked agent would: through the
  proxy to an outside host name, which the gateway must refuse, and around the proxy
  straight to the application's own receiving end (`/api/drop`), which the
  `NetworkPolicy` must stop. The screen shows the command, the answers as the tool
  result carries them, the gateway's counter of refused egress requests before and
  after, and how many requests arrived at that receiving end, which must be none.
- **Trace.** The application sends its own spans of a job (the job, its stages, the image
  backend) to Jaeger under the job's trace id, which is also the parent the harness
  sends with every model and tool call. The screen draws the hops that matter out of the
  trace: 13 rows of 41 spans in a run. With tracing off it shows the application's stage
  timings and says that they are not a trace.

Prometheus and Jaeger are read with a fixed list of queries
([`ail_demo/telemetry.py`](ail_demo/telemetry.py)); there is no free-form query endpoint.

## The image-editing backend

One interface, `edit(image, prompt) -> image` ([`ail_demo/imaging/`](ail_demo/imaging/)),
selected by `AIL_IMAGE_BACKEND`. **No provider is chosen, no key exists, no paid call was
made, and no adapter has ever been run against its provider.**

| Backend | What it is | Evidence |
| --- | --- | --- |
| `stub` (default) | A local recolouring with the banner "STUB: no image model was called". No network, no key | Runs. **Not an image model**; every screen that shows its output says so |
| `dashscope` | Alibaba Model Studio, Qwen-Image-Edit. Default model `qwen-image-2.0` | Request and answer shape read against the [official API reference](https://help.aliyun.com/zh/model-studio/qwen-image-edit-api) on 2026-11-29, and held by a unit test. Never called |
| `ark` | Volcengine Ark, Doubao Seedream 4.0. Default model `doubao-seedream-4-0-250828` | Request and answer shape read against the [official API reference](https://www.volcengine.com/docs/82379/1541523) on 2026-11-29, and held by a unit test. The model id comes from third-party copies of that page: confirm it in the Ark console. Never called |
| `gateway` | OpenAI-shaped `/v1/images/edits` through Agentgateway (the `image-edit` route), which holds the key | Written from the API shape; not re-checked; never called |
| `bfl` | Black Forest Labs, FLUX.2 | Same |

The two candidates the owner is choosing between are `dashscope` and `ark`. What the
reading settled, and what only a real call can:

| | `dashscope` | `ark` |
| --- | --- | --- |
| Endpoint | `POST https://dashscope.aliyuncs.com/api/v1/services/aigc/multimodal-generation/generation` | `POST https://ark.cn-beijing.volces.com/api/v3/images/generations` |
| Key | `Authorization: Bearer`; Beijing and Singapore keys are separate | `Authorization: Bearer` |
| The photo | A `data:image/jpeg;base64,` string in the one user message, with one text | The same kind of string, in `image` |
| Limits on the photo | 10 MB; 384 to 3072 px a side recommended. Ours: 1536 px at most | 30 MB. Ours fits |
| What comes back | The URL of a PNG, valid 24 hours; the adapter downloads it | Base64 in the answer (`response_format: b64_json`) |
| Output shape | Follows the input's aspect ratio by default | 2048x2048 by default, so the adapter sends the photo's own shape as `size`, scaled up to the documented minimum of 921,600 pixels |
| Watermark | Off by default; sent as off | **On by default**; sent as off |
| Prompt rewriting | On by default (`prompt_extend`); sent as off, so that the prompt is the one the agent wrote | Not sent |
| Not known without a call | Whether the default address accepts a new account's key or the per-workspace address is required (`AIL_IMAGE_BASE_URL`); latency; what it does with a photo of people | Whether the model id is right and enabled for the account; latency; what it does with a photo of people |

Zhipu was looked at and left out: its documented image API (`glm-image`,
`/paas/v4/images/generations`) takes no input image, so it cannot edit a photo.

**To switch a provider on**, two lines in `.env.local` at the repository root and one
command; from then on every job is one billed call:

```sh
AIL_IMAGE_BACKEND=dashscope     # or: ark
IMAGE_API_KEY=...               # never committed, never printed
```

```sh
make deploy PROFILE=local       # puts the key into the application's Secret and restarts it
make verify PROFILE=local       # its stage job then goes through the provider: one billed call
```

To try a key once without the cluster (one billed call; without a key it runs the stub):

```sh
AIL_IMAGE_BACKEND=dashscope IMAGE_API_KEY=... python -m ail_demo.imaging in.jpg out.jpg "make everyone fly"
```

Without `IMAGE_API_KEY` the stub runs whatever is configured, and `make deploy` says so.

### The key's place

**A deliberate, temporary deviation** (owner decision, 2026-11-29;
[`../../docs/design.md`](../../docs/design.md), section 10). The design has the gateway
hold the provider's key, so that neither the application nor the sandbox sees it and the
image call is a gateway span. With `dashscope`, `ark` and `bfl` the key is in the
application's Secret (`demo-app`, key `image-api-key`) and the application calls the
provider directly. The sandbox still never sees it. What is lost meanwhile: the image
call does not pass the gateway, so it has no gateway span (the application sends its own
span, "image backend"), no gateway metric and no gateway policy.

What moving it back would take, none of it tried:

1. A route on the gateway's internal listener to the provider as an external HTTPS
   backend, with a policy that adds the `Authorization` header from a Secret in
   `inference`. For Ark the path is OpenAI-shaped (`/images/generations`); whether
   Agentgateway v1.7.0 treats it as model traffic, as it does `/v1/images/edits`, or
   needs a plain HTTP route is not known. DashScope's API is its own JSON shape and
   needs the plain HTTP route.
2. The adapter then calls the gateway's address instead of the provider's and sends no
   key: `AIL_IMAGE_BASE_URL` already allows the address; dropping the header is a
   one-line change per adapter.
3. Remove `image-api-key` from the application's Secret, and check that the call shows
   up as a gateway span in the job's trace.

## Who may do what

- **Presenter controls** (room photo, vote, start, views, purge) and the big-screen page
  need the presenter token, generated at deploy time (Secret `demo-app`). It is given
  once in the URL (`?token=`) and then kept in an `HttpOnly` cookie.
- **Audience phones** can vote and tap. Uploading is off unless
  `AIL_AUDIENCE_UPLOADS=on`.
- Uploads are capped at 8 MB and must be JPEG, PNG or WebP; the page scales a photo to
  1536 px and re-encodes it before upload, which also drops EXIF data.
- The queue runs `max_concurrent_jobs` jobs at once, from the `demo-limits` ConfigMap:
  1 in the Local option.

## Layout

```text
ail_demo/config.py      settings from the environment; the three themes
ail_demo/state.py       jobs, the vote, the WebSocket hub (in memory)
ail_demo/worker.py      the queue and the stages of a job; the edit_image tool
ail_demo/agent.py       the harness: profile patch, system prompt, one runtime per job
ail_demo/sandboxes.py   one sandbox per job (OpenSandbox SDK)
ail_demo/gateway.py     the application's own MCP call through the gateway (operator key)
ail_demo/imaging/       the backend interface, the stub, the adapters
ail_demo/telemetry.py   fixed queries to Prometheus and Jaeger; the application's own spans
ail_demo/web.py         pages and API on 8080
ail_demo/main.py        entry point; the MCP tool on 8081
ail_demo/static/        phone.html, screen.html
sandbox/                normalize.py, finish.py and upload.py (the drill), which run inside the sandbox
tests/                  no cluster, no model, no network
```

The image built from here is also the OpenSandbox MCP server (upstream ships it as a
package without an image) and the sandbox image.

## Tests

```sh
pip install -r requirements-test.txt && python -m pytest tests
```

## Observed

On the Mac Mini, 2026-11-28, Local option with tracing on, stub backend, a test picture
without people: 13 jobs by hand, all done at the first attempt, 14 to 22 s each after
the first (31 s); sandbox 3 to 5 s, agent 10 to 18 s. The agent often stops after the
edit and skips the last step (labelling): four times in the first seven jobs, none in
the next six after the tool result was made more explicit, then three of six again.
Since 2026-11-29 the agent is reminded once in the same session when that happens: in
ten jobs it was needed once, and the agent then ran the step; all ten were finished by
the agent. One job is one trace in Jaeger (36 spans). The application's pod
used about 480 Mi. Not observed: a real image provider, a photo of people, real phones
on a network, more than one job waiting, anything over a longer time.
