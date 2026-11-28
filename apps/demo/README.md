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
then the job fails. If the agent skips the last step, the application runs it and the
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
selected by `AIL_IMAGE_BACKEND`:

| Backend | What it is | Status |
| --- | --- | --- |
| `stub` (default) | A local recolouring with the banner "STUB: no image model was called". No network, no key | Runs. **Not an image model**; every screen that shows its output says so |
| `gateway` | OpenAI-shaped `/v1/images/edits` through Agentgateway (the `image-edit` route), which holds the key | Written from the API shape; never run against a provider |
| `dashscope` | Alibaba Model Studio, Qwen-Image-Edit | Same |
| `ark` | Volcengine Ark, Doubao Seedream | Same |
| `bfl` | Black Forest Labs, FLUX.2 | Same |

No provider is chosen and no paid call was made. Without `IMAGE_API_KEY` the stub runs
whatever is configured. `dashscope`, `ark` and `bfl` call the provider from the
application with the key from its environment, because their APIs are not the model API
the gateway route speaks: **a deviation from "the gateway holds the provider's key"**,
to be settled when the provider is chosen. Keys come from the environment only and are
never logged.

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
the first (31 s); sandbox 3 to 5 s, agent 10 to 18 s. In the first seven the agent
skipped the last step four times; after the tool result was made more explicit it did
not in the next six. One job is one trace in Jaeger (36 spans). The application's pod
used about 480 Mi. Not observed: a real image provider, a photo of people, real phones
on a network, more than one job waiting, anything over a longer time.
