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

## The image step

One interface, `edit(image, prompt) -> image` ([`ail_demo/imaging/`](ail_demo/imaging/)),
selected by `AIL_IMAGE_BACKEND`. **The owner chose Alibaba Model Studio (Bailian), the
`dashscope` backend, on 2026-11-29: it edits the photo itself. It has been run against
the provider with pictures without people (below); a photo of people has not been
tried.** No other backend has ever been run against its provider. With a key and nothing else configured, `dashscope` runs; without a key, the stub.
Whatever runs, the big screen shows the photo and the result side by side and says what
the result is.

| Backend | What the result is | What it is | Evidence |
| --- | --- | --- | --- |
| `stub` (no key) | **Not an image model** | A local recolouring with the banner "STUB: no image model was called". No network, no key | Runs |
| `dashscope` (with a key) | **An edit of the photo** | Alibaba Model Studio, Qwen-Image-Edit. Default model `qwen-image-2.0` | Read twice against the [official API reference](https://help.aliyun.com/zh/model-studio/qwen-image-edit-api), held by unit tests; **run against the provider on 2026-11-29** (13 pictures, none with people) |
| `ark` | An edit of the photo | Volcengine Ark, Doubao Seedream 4.0. Default model `doubao-seedream-4-0-250828` | Read against the [official API reference](https://www.volcengine.com/docs/82379/1541523), held by a unit test. The model id comes from third-party copies of that page. Never called |
| `zhipu` | **A re-imagining, not an edit** | Zhipu's vision model describes the photo; `glm-image` draws a new picture from the description | Request shapes read against the official documentation on 2026-11-29 and held by unit tests; run in the cluster against a stand-in server only. Never called |
| `gateway` | An edit of the photo | OpenAI-shaped `/v1/images/edits` through Agentgateway (the `image-edit` route), which holds the key | Written from the API shape; not re-checked; never called |
| `bfl` | An edit of the photo | Black Forest Labs, FLUX.2 | Same |

### Alibaba Model Studio (Bailian): the provider

The `dashscope` backend sends the photo, after the sandbox normalised it, and the prompt
the agent wrote to Qwen-Image-Edit, and gets the edited photo back: the same room and the
same people, changed as the theme asks. On screen its result is labelled "AI-edited".

What the [official API reference](https://help.aliyun.com/zh/model-studio/qwen-image-edit-api)
says, read on 2026-11-29 (twice; the second time fact by fact from the page itself), and
what the adapter does with it. **Evidence status: every row verified by reading the
official page; the rows on endpoint, key, sync, request, how the photo is passed, output
and what comes back also confirmed by real calls on 2026-11-29 (below). Watermark and
prompt rewriting were only ever sent as off; the limits and the price were not tested.**

| | The reference says | The adapter |
| --- | --- | --- |
| Model | `qwen-image-2.0` (the faster one) and `qwen-image-2.0-pro`, plus dated snapshots of each | `qwen-image-2.0`; `AIL_IMAGE_MODEL` selects another |
| Endpoint, mainland-China account | Beijing region. Recommended: `https://{WorkspaceId}.cn-beijing.maas.aliyuncs.com/api/v1/...`; "the existing address can still be used" | The existing address, `https://dashscope.aliyuncs.com/api/v1/services/aigc/multimodal-generation/generation`, because it needs no workspace id. `AIL_IMAGE_BASE_URL` selects the other |
| Key | `Authorization: Bearer`. Beijing and Singapore have separate keys that do not work across regions | `IMAGE_API_KEY`, from the application's Secret |
| Sync or async | One synchronous `POST`. The page lists no asynchronous variant and says the SDK has none | One request, then one download |
| Request | `model`; `input.messages` with exactly one message of role `user`, whose `content` holds 1 to 3 `{"image": ...}` and exactly one `{"text": ...}` | Exactly that, with one image |
| How the photo is passed | A public URL, a temporary `oss://` URL, or `data:image/jpeg;base64,...` | The `data:` string. Nothing is uploaded anywhere else |
| Limits on the photo | JPG, PNG, BMP, TIFF, WEBP, GIF; at most 10 MB; 384 to 3072 px a side recommended | A JPEG of at most 1536 px on the long side: a few hundred kilobytes |
| Output | A PNG, about 1024x1024 pixels in total by default, in the input's aspect ratio; `size` can set 512x512 to 2048x2048 in total | The default; the sandbox then labels it and writes a JPEG |
| What comes back | `output.choices[0].message.content[].image`: a URL, valid 24 hours. A failure can come as `{"code", "message"}` | Downloads the URL at once; reports `code` and `message` |
| Watermark | `watermark`, off by default | Sent as off |
| Prompt rewriting | `prompt_extend`, **on** by default | Sent as off, so that the prompt is the one the agent wrote. Worth trying both once a key exists |
| Price | "Billed per picture produced"; failed calls are not billed | One picture a job |

**What the calls showed** (2026-11-29, 13 billed pictures, test pictures without
people; the owner's key, used with his permission):

- **The existing address accepts the key**, and the request and the answer are as read:
  HTTP 200, `output.choices[0].message.content[0].image`, a signed URL of a PNG on
  `dashscope-0484.oss-accelerate.aliyuncs.com`, `usage` with `image_count: 1` and the
  output's width and height. No workspace address was needed.
- **Latency:** the provider answered in 3.6 to 4.8 s in all 13 calls; the download took
  0.1 to 0.2 s (a PNG of 1.3 to 1.4 MB).
- **Output size:** 1248x832 for a 3:2 photo, 1184x896 for 4:3, 1024x1024 for a square.
- **Faithfulness depends on the prompt.** A style prompt (ink-wash) keeps the picture:
  the layout, every object's place and colour, and the text on the screen in the drawn
  room, letter for letter; the road photo stayed the same road. A prompt about
  "everyone" on a picture with no people makes the model **invent people**: on the
  drawn room it added a dozen figures and kept the room ("fly"), or kept the wall and
  replaced the floor and chairs with the moon ("astronauts on the moon"); on the road
  and the abstract picture it replaced the whole scene. What it does with real people
  in a real room is still not known: these pictures had none, on purpose.
- **Refusals, content policy:** none seen in 13 calls with harmless pictures and
  prompts. Nothing was done to provoke one.
- **Price:** not shown in the answer, and the console was not looked at. The page says
  "billed per picture produced".
- **One failure, not the provider's:** in one job the name of the result's host did not
  resolve in the cluster, twice within 20 s, after the provider had answered both
  times, so two paid pictures were lost and the job failed. The name resolved from the
  same pod minutes later and the cause was not established. The download is now tried
  four times over 7 s before a paid picture is given up, and the error names the host.
- **Signed URLs** of results were being written to the application's log by the HTTP
  library; that is off now.
- Not tried: `prompt_extend` on, `qwen-image-2.0-pro`, the per-workspace address, a
  larger `size`.

### Zhipu: looked at, built, and set aside

The owner chose Zhipu (bigmodel.cn) on 2026-11-29 and replaced it the same day with
Alibaba Model Studio, because of what follows. The backend stays, selectable with
`AIL_IMAGE_BACKEND=zhipu`, and is not the default.

**Zhipu cannot edit a photo.** Read in its documentation on 2026-11-29
([image generation API](https://docs.bigmodel.cn/api-reference/模型-api/图像生成),
[GLM-Image](https://docs.bigmodel.cn/cn/guide/models/image-generation/glm-image)): the
image models take text only ("input modality: text, at most 1000 characters"), and the
request has `model`, `prompt`, `quality`, `size`, `watermark_enabled` and `user_id`; no
field takes an input image. So the `zhipu` backend does something else, in two calls,
both to Zhipu ([`ail_demo/imaging/zhipu.py`](ail_demo/imaging/zhipu.py)):

1. **Describe.** A vision model (`glm-4.6v-flash` by default, which the documentation
   calls free; `AIL_ZHIPU_VISION_MODEL` selects another) gets the photo, after the
   sandbox normalised it, and is asked for one paragraph of at most 250 Chinese
   characters: about how many people and how they are arranged, the room, the colours
   and light, notable objects. It is told not to identify anyone or describe an
   individual's looks.
2. **Draw.** `glm-image` gets the theme the agent wrote, then that description, and
   draws a new picture in the recommended size closest to the photo's shape.

**What this means, and where it is said.** The result is a new picture of a room like
the one in the photo, with the theme applied. **The people in it are invented by the
image model and do not look like the people in the photo.** It is not an edit and must
not be called one:

- the big screen shows a banner saying so, the photo and the result side by side, and
  the vision model's description in full;
- the label the sandbox puts on the picture reads "AI-generated from a description of
  the photo", not "AI-edited";
- the phone page, the job's trace ("vision model: describe the photo", "image model:
  draw from the description"), `make deploy`, `make verify` and `hack/preshow.sh` each
  name it a re-imagining.

**What ran, and against what.** Not Zhipu. On 2026-11-29 the pipeline ran in the cluster
against a stand-in server on the Mac that answers the two paths with a fixed sentence
and a blank picture (it is not in the repository): eight stage jobs, all done, 22 to
37 s each with the stand-in's 1.5 s and 3 s delays; the stand-in received the photo as
base64 with the bearer header, and an image request with only `model`, `prompt` and
`size`; the screen, the label, the trace and the checks all named the result a
re-imagining. That shows the wiring. It shows nothing about Zhipu.

Not known without a key: whether the request shapes work as read; latency (the
documentation says about 20 s for a `glm-image` picture, to which the vision call adds);
what the pictures look like; whether the free vision model is fast and available enough
for a show; how the service treats a photo of people.

**The 1000-character prompt limit.** It does constrain the description, and how much
depends on something the documentation does not say: whether a Chinese character counts
as one character or as its three UTF-8 bytes. The image prompt is the theme (41 to 48
characters), a fixed sentence of 38, and the description. Counted in characters, about
915 are left for the description; counted in bytes, about 280 Chinese characters. The
backend stays within 1000 by both counts: the vision model is asked for at most 250
characters, which fits whole either way, and anything longer is cut at the end, which
the screen says. 250 characters is a few sentences: enough for the number and
arrangement of people, the room, colours and a few objects, not for much more.

**The probe: does the image endpoint take a photo after all?** One request, to be run
once when a key exists (billed as one picture if it is accepted):

```sh
IMAGE_API_KEY=... python -m ail_demo.imaging --probe-image-input test-card.jpg probe-out.jpg
```

It sends the documented request plus two undocumented fields carrying the picture, and
an instruction that only makes sense if the picture is seen ("keep this photo unchanged,
make it black and white, add a large red dot"). If the service refuses the request, the
answer is no. If a picture comes back, look at it: the test card in black and white with
a red dot means the endpoint edits, and real editing should then replace the two-step
pipeline; any other picture means the photo was ignored. Use a picture without people.

**The key.** The image API needs a *standard* API key. A GLM Coding Plan key is a
separate kind, not interchangeable since 2026-10-16, and the plan's quota is for the
listed coding tools only
([key management](https://docs.bigmodel.cn/cn/coding-plan/notice/api-key-management),
[usage notes](https://docs.bigmodel.cn/cn/coding-plan/usage-notes)). `glm-image` is
listed at 0.1 yuan a picture.

### Volcengine Ark: the other one that edits

`ark` (Doubao Seedream 4.0) also edits the photo itself. It stays selectable
(`AIL_IMAGE_BACKEND=ark`) and is not the default. What reading its
[API reference](https://www.volcengine.com/docs/82379/1541523) settled, once, and what
only a call can:

| | `ark` |
| --- | --- |
| Endpoint | `POST https://ark.cn-beijing.volces.com/api/v3/images/generations` |
| Key | `Authorization: Bearer` |
| The photo | The same kind of string, in `image` |
| Limits on the photo | 30 MB. Ours fits |
| What comes back | Base64 in the answer (`response_format: b64_json`) |
| Output shape | 2048x2048 by default, so the adapter sends the photo's own shape as `size`, scaled up to the documented minimum of 921,600 pixels |
| Watermark | **On by default**; sent as off |
| Prompt rewriting | Not sent |
| Not known without a call | Whether the model id is right and enabled for the account; latency; what it does with a photo of people |

### Switching it on

One line in `.env.local` at the repository root and one command; from then on every job
is one billed call to Alibaba Model Studio:

```sh
IMAGE_API_KEY=...               # a Model Studio API key of the Beijing region; never committed, never printed
```

```sh
make deploy PROFILE=local       # puts the key into the application's Secret and restarts it
make verify PROFILE=local       # its stage job then goes through the provider: one billed call
```

The key is read from that name only. A `DASHSCOPE_API_KEY` that is in the shell for
other tools is not picked up: using a key for this demo is a decision, made by putting
it in `.env.local`.

For another backend, add `AIL_IMAGE_BACKEND=ark` (or `zhipu`) and use that provider's
key. To try a key once without the cluster (one billed call; without a key it runs the
stub):

```sh
IMAGE_API_KEY=... python -m ail_demo.imaging in.jpg out.jpg "make everyone fly"
```

Without `IMAGE_API_KEY` the stub runs whatever is configured, and `make deploy` says so.

### The key's place

**A deliberate, temporary deviation** (owner decision, 2026-11-29;
[`../../docs/design.md`](../../docs/design.md), section 10). The design has the gateway
hold the provider's key, so that neither the application nor the sandbox sees it and the
image call is a gateway span. With `zhipu`, `dashscope`, `ark` and `bfl` the key is in the
application's Secret (`demo-app`, key `image-api-key`) and the application calls the
provider directly. The sandbox still never sees it. What is lost meanwhile: the image
call does not pass the gateway, so it has no gateway span (the application sends its own
span, "image backend"), no gateway metric and no gateway policy.

What moving it back would take, none of it tried:

0. (Only if the Zhipu backend were used: its vision call is an OpenAI-shaped chat
   completion and could be an `AgentgatewayModel` like the `qwen3-4b` route. Not done.)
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
ail_demo/imaging/       the backend interface, the stub, the editing adapters (Bailian is the default), Zhipu's re-imagining
ail_demo/telemetry.py   fixed queries to Prometheus and Jaeger; the application's own spans
ail_demo/web.py         pages and API on 8080
ail_demo/main.py        entry point; the MCP tool on 8081
ail_demo/static/        phone.html, screen.html
sandbox/                normalize.py, finish.py (labels the picture with what it is) and upload.py (the drill)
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
used about 480 Mi. With a stand-in in
Alibaba Model Studio's place (2026-11-29): the default selection, the documented
request, the PNG through the last step and the edit view on the screen, in two jobs
([`../../docs/runbook.md`](../../docs/runbook.md), "What was run"). With the real provider
(2026-11-29, tracing on, pictures without people): ten stage jobs, nine done at the
first attempt in 24 to 39 s (sandbox 5 to 14 s, agent 17 to 24 s, of which the image
model 3.8 to 4.8 s), one failed on the download described under "What the calls
showed", before the fix; at least one needed the reminder; one job is one
trace (43 spans) with the application's "image backend: dashscope" span in it. Not observed: a photo of people, real phones
on a network, more than one job waiting, anything over a longer time.
