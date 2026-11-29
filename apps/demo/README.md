# apps/demo

The demo application: the phone page, the big-screen page, a job queue and the agent
loop. One of the two pieces of first-party code the design allows
([`../../docs/demo.md`](../../docs/demo.md), section 6). This is the reduced demo for
the Local option: Act 1 (the group photo) and Act 3 (the rate limit, the blocked egress,
the trace of one request). How to run it as a show: [`../../docs/runbook.md`](../../docs/runbook.md).

## What a job does

1. The presenter's phone uploads the room photo and starts a job with a theme (chosen by
   the vote, or directly). Both go through Agentgateway's public listener.
2. The job takes the sandbox that stands ready (OpenSandbox SDK, gVisor, with the
   gateway's egress listener as its HTTP proxy) and puts the photo in it. One sandbox
   serves one job and is then deleted; it is only started ahead of its job.
3. The job takes the DeepSeek Harness runtime that stands ready, started through the SDK
   with a generated profile patch ([`ail_demo/agent.py`](ail_demo/agent.py)): the model
   provider and the one MCP server are Agentgateway, each with the job's `traceparent`;
   the harness's own tools (shell, files, web, subagents) are switched off, so the agent
   has exactly what the gateway's `/mcp` endpoint offers; session-log upload and
   telemetry are off. One runtime serves one job. Its trace id is chosen when it
   starts, and the job that takes the runtime takes that trace id.
4. The agent, with Qwen3-4B, makes three tool calls through the gateway, one per model
   turn: `normalize` in the sandbox (the first place the upload is decoded), `edit_image`
   with a prompt it writes from the theme's instruction, `finish` in the sandbox (the
   label). `edit_image` answers at once and the edit runs on while the agent makes its
   third call; `finish` waits in the sandbox for the edited picture.
5. The application shows the picture as soon as `finish` has written it, while the agent
   is still writing its closing word; then it deletes the sandbox, closes the runtime
   and starts the next sandbox and runtime.

The application does not trust the agent's own account. A job is done only if
`edit_image` really produced a picture; otherwise the agent gets one more attempt, and
then the job fails. If the agent stops after the edit without the last step, it is
reminded once in the same session, so that the step is still its own tool call; the
screen shows the reminder. If it still does not, the application runs the step and the
screen says so.

## How fast a job is

The owner's target (2026-11-29) is under 10 seconds from "Start" to the picture, with
the agent really planning and calling tools through the gateway, in a sandbox, traced.

**Measured, final configuration, real provider, the agent making all three calls:
8.5 to 9.7 s, median 8.8 s, in 11 jobs out of 11** (2026-11-29, Mac Mini, tracing on, a
synthetic group picture, themes in turn, each job started 3 s after the screen said a
sandbox and a runtime stood ready). After ten minutes without a job, which is what the show is like: 9.9 s, and 8.9 and
8.7 s for two more jobs a minute and a half apart. **It is not a guarantee:** on a
freshly built cluster a little later, four jobs took 11.5, 10.3, 8.2 and 10.7 s, with
the image provider at 3.5 to 4.5 s in three of them instead of 3. Of the 19 jobs run
with the final configuration, 15 were under 10 s and none over 11.5 s. Before these changes the same job took 24
to 39 s.

Where the 8.8 s go (one job, from its trace):

| | Seconds |
| --- | --- |
| Photo into the sandbox that stood ready | 0.1 |
| Harness, until its first model call | 0.3 |
| Model turn 1: decide to call `normalize` (about 65 tokens out) | 2.0 |
| `normalize` in the sandbox, through the gateway | 0.5 |
| Model turn 2: read the result, write the prompt, call `edit_image` (about 40 tokens out) | 2.5 |
| The image provider, at 0.4 megapixels | 2.9 to 3.2 |
| meanwhile: model turn 3, calling `finish`, which waits for the picture | (1.3) |
| Edited picture into the sandbox, label, picture read out | 0.3 |
| after the picture: the agent's closing word | (1.2) |

What was changed, and what each change was measured to do:

| Change | Before | After |
| --- | --- | --- |
| The sandbox is started ahead of its job | 5 to 14 s in the job | 0.04 to 0.4 s (the photo upload) |
| The harness runtime is started ahead, and one turn in a throwaway session pays for the harness's slow first turn and puts the system prompt and tool list into the model server's cache | 3.0 s before the first model call | 0.3 s |
| The edit runs beside the agent; `finish` waits for it | image time and model turn 3 one after the other | they overlap: about 1.3 s less |
| The picture is shown when `finish` has written it | the agent's last turn (1.2 to 2.5 s) was waited for | it is not |
| llama.cpp guesses runs of tokens from n-grams of the context and checks them in one batch (`--spec-type ngram-mod`): a tool call mostly repeats what the model has just read | 27 to 31 tokens a second; 2.6 s for the first tool call | 43 to 51 tokens a second; 1.65 s |
| Fewer tokens to write: `normalize` and `finish` instead of two paths; no `job_id` parameter (the model filled it with the 34-token sandbox id); short theme instructions; "done" as the last word | image call up to 104 tokens | about 40 |
| Output of 0.4 megapixels instead of the provider's default of 1 | 3.6 to 4.8 s | 2.7 to 3.3 s |
| While something stands ready, the path a job takes is walked every 40 s (a command in the waiting sandbox through the gateway, a file into it, a turn of the waiting runtime in a throwaway session) | first job after 12 idle minutes: 14.1 s (the model server took 4 s to read 100 tokens); with only the model kept awake: 12.8 s | 9.9 s after 10 idle minutes |
| Qwen3's thinking block off at the server (`--reasoning-budget 0`) | 1 job in 8 failed: the model wrote its tool call inside the empty thinking block | none in the 37 jobs since |

Tried and dropped:

- **A warm-up turn in the job's own session.** It left a turn in the job's context, and
  the model then called the tools in the wrong order (4 jobs of 4). The warm-up now
  runs in a session of its own.
- **All three tool calls in one model turn.** The model does that when asked less
  strictly. It is slower, not faster: nothing runs until the whole turn is written
  (about 210 tokens, 4.7 s), so the edit starts later.
- **Other models of the provider.** `qwen-image-2.0-pro`: 12.8 s. `qwen-image-2.1-turbo`:
  4.5 s at the same size. `qwen-image-3.0`: 32 s. The provider has no asynchronous
  variant for this API, and one would not be quicker.
- **Putting the photo into the sandbox while the agent already runs** (0.1 to 0.4 s):
  not done, because a prepared sandbox that turns out dead must be replaced before the
  agent is told its id.
- **A smaller local model** (Qwen3-1.7B, about twice as fast): downloaded, not tried;
  the under-10 figure was reached without it and tool-calling quality was the risk.
- Not tried: llama.cpp flash-attention and KV-cache settings, a second slot.

What it depends on, plainly:

- **Chance.** A job that starts in the second or two in which the waiting runtime is
  taking its keep-awake turn waits for it: seen once, 11.1 s. And a model check from
  outside (`hack/preshow.sh`, `make verify`) pushes the agent's prompt out of the model
  server's cache until the next keep-awake turn, up to 40 s later: a job started in
  between took 10 to 11 s.
- **Something must stand ready.** A job started while nothing does (right after another
  job, or after a restart) waits for it or creates its own, and takes about 8 s longer
  (measured: 19.9 s for a job started 1.5 s after the one before). The clock on the
  screen includes that wait. The pre-show check and the screen's state say whether something stands
  ready; after a job it takes 5 to 15 s. `AIL_WARM=off` switches starting ahead off.
- **A quiet Mac.** These figures were taken while other work ran on the same Mac (load
  average 3 to 5). Under heavier load the same job took 11 to 16 s, and with the node
  stalling far longer.
- **The provider.** 2.7 to 3.3 s in the final runs; 7 to 8 s was seen twice in about 80
  calls that day. Three requests at once drew one HTTP 429 (`Throttling.RateQuota`).
- **The agent.** Since the thinking block was switched off, 37 jobs of 37 were finished
  by the agent with three calls in order. Once, after a long idle, it passed on the description of
  the prompt parameter instead of a prompt; the tool now refuses that and tells it what
  to send.

### If more speed is wanted: what each mode still shows

`AIL_AGENT_MODE` selects how much of a job the agent does. The screen, the trace and the
pre-show check say which mode ran.

| Mode | Measured | The agent | No longer shown |
| --- | --- | --- | --- |
| `loop` (default) | 8.5 to 9.7 s, median 8.8 (11 jobs) | Plans; makes all three tool calls through the gateway, reading each result | - |
| `decide` | 6.8, 7.4, 8.8 and 11.8 s (4 jobs, measured before the last two changes above, so about 1 s more than it would be now; in the 11.8 s job the model call alone took 5.8 s) | Writes the prompt and makes the one image call | The agent using the sandbox: the application runs `normalize` and `finish` itself, through the same gateway tool with the operator key. No multi-step plan, no reaction to a tool result |
| `script` | 4.1, 4.2 and 4.3 s; 10.9 s once, when the provider took 8 s (4 jobs) | None. No model is called | An agent. The sandbox, the gateway's tool path and the trace are still real; the prompt is the theme's text |

Each further second in `loop`, and what it would cost: the two model turns before the
edit are 4.5 s. A model twice as fast (Qwen3-1.7B) could take about 1.5 s off, at the
risk of worse tool calls. Dropping turn 1 (the application normalises; that is most of
`decide`) takes about 2.5 s off and with it the agent's use of the sandbox. The image
provider's 3 s has no cheaper setting that was found; 0.26 megapixels is the documented
minimum and was not tried.

### On the big screen

A clock runs from "Start" and turns green at the picture ("8.8 s to the picture"). Each
step appears as it starts, with its time; the sandbox line says that the sandbox stood
ready and what starting it had cost; the image line says the edit ran beside the agent.
The photo appears when the agent calls the image tool (about 5.5 s in), so the room sees
itself while the edit runs. This changes how the wait feels, not how long it is.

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

### The people stay themselves

One rule for every theme (owner, 2026-11-29): **the people stay themselves, the world
around them changes.** Closed spacesuits, in which nobody can be told apart, are out.

How it is done. A theme has a short `instruction`, which the agent is given and writes
its prompt from, and a `detail`, which the application adds to the agent's prompt
together with one sentence that is the same for every theme
([`ail_demo/config.py`](ail_demo/config.py), `imaging.KEEP_PEOPLE`):

> Keep every person from the photo: the same number of people, each with their own
> face, hairstyle, skin tone, glasses, beard, body shape and clothing colours, every
> face fully visible. Do not add or remove anyone.

The screen shows the agent's prompt and, marked as added by the application, the rest.
What must not change does not hang on how a 4B model words a sentence. A negative prompt
goes with it (covered face, helmet on head, changed face, extra or missing people).

What the provider's documentation offers for this, read on 2026-11-29
([guide](https://help.aliyun.com/zh/model-studio/qwen-image-edit-guide),
[API reference](https://help.aliyun.com/zh/model-studio/qwen-image-edit-api)): no
identity switch or parameter. Its own examples keep a person by saying so in the prompt
("the person perfectly keeps the facial features of the woman in the input picture",
"do not change the buildings, vehicles or people in the photo"); `negative_prompt`
exists for the `qwen-image-2.0` series (500 characters); `prompt_extend` is recommended
off for detailed prompts and where latency matters, which is how it is sent; the pro
model is described as stronger in text, realism and following the prompt, with no claim
about faces.

What was measured, **with drawn and synthetic figures only: no photo of a real person
was used.** Two test pictures: eight plainly different drawn figures in a drawn room,
and a photo-like picture of eight different synthetic people that the provider made
from that drawing. 16 calls outside the cluster, then the jobs of the timing runs.

| Theme, final wording | Drawn figures | Synthetic people |
| --- | --- | --- |
| On the Moon: "change only what is around them", own clothes, a helmet under the arm | 8 of 8 unchanged, each with a helmet | 8 of 8 recognisable (face, hair, clothes) in 4 of the 5 runs looked at, two or three of them holding a helmet; in the fifth, 6 of 8, one of them altered |
| Flying | not run | 8 of 8 recognisable; the room unchanged; some float above the table, some barely leave the floor |
| Ink painting | not run | 7 of 8 in each of 2 runs: one person at the edge is left out |

What did worse, on the same synthetic picture:

- The old Moon prompt ("turn everyone into astronauts on the moon"): on the drawing,
  eight closed suits with the faces barely visible, the owner's objection; on the
  synthetic picture it changed almost nothing.
- **Asking for spacesuits with the helmets off:** six tries, three kinds of result.
  Once nobody was in a suit; once half of them were; four times everyone was, but then
  only 4 to 6 of the 8 people came out, with weaker likeness, twice with the helmets
  back on (clear visors) and once with one person headless. The more of a person the
  prompt asks to change, the less of the person is kept. That is why the
  theme leaves the clothes alone and adds the helmet as something held.
- "Remove the furniture": the two people standing behind the table's corners went with it.
- `qwen-image-2.0-pro`, same prompt: every person unchanged, nobody in a suit, and 12.8 s
  instead of 3.8 s. It keeps people best and is too slow for the show.
- Drawn figures lose their features whenever they are redrawn in another style (hair
  colour and length went in the spacesuit versions); the synthetic people held up better.

**Real faces remain the owner's rehearsal.** Nothing here says how well a real room of
real people comes through: these were eight figures, evenly lit, each large in the
frame. A room photo has more people, smaller, some half hidden, and the model left
people out once the scene changed much. Expect it to keep the front rows better than
the back.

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
it in `.env.local`. On the owner's Mac that file holds the key since 2026-11-29, by his
decision, in the checkout he deploys from; it is git-ignored and must stay out of git.
Two guards: `make deploy` stops if a tracked file contains the key, and the self-check
that CI runs fails on anything in a tracked file that has the shape of such a key.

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
trace (43 spans) with the application's "image backend: dashscope" span in it. Since the changes for speed (2026-11-29; "How fast a job is"): about 70 more
jobs with the real provider; with the final configuration 11 in a row in 8.5 to 9.7 s. Not observed: a photo of real
people, real phones on a network, more than one job waiting, anything over a longer time.
