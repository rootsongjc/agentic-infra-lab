# The demo

The lab is shown as a live demo in a meetup talk: an agent edits a photo of the room
while one page on the big screen shows what the infrastructure does. The design has
three acts. Two are built and run, Act 1 and Act 3. Everything on this page runs in the
Local option, on one Mac.

## Act 1: the group photo

The presenter takes a photo of the room in a web page on his laptop, with the browser's
camera, and picks a theme: on the Moon, wool felt, or a cartoon. About 20 seconds later
the edited photo is beside it. The same page is on the big screen the whole time, and
shows each step of the job as it happens.

![Act 1 as built: the presenter's page, Agentgateway, the demo application and the harness, the model on the Mac, the sandbox, the image provider with three requests at once and its fallback, and the same page on the big screen](../docs/assets/diagrams/demo-act1.svg)

*Act 1 as built, in the order of a job (1 to 5). The dashed boxes at the bottom are in the design and not built. The figure shows the earlier three-request Azure setup.*

Behind each step:

1. **The photo arrives.** The page uploads it with the chosen theme, in one request
   through Agentgateway's public listener, and a job starts.
2. **A sandbox takes it.** The demo application puts the photo into a gVisor sandbox
   that OpenSandbox started ahead of the job. One sandbox serves one job and is then
   deleted.
3. **The agent starts.** DeepSeek Harness runs with Qwen3-4B. Its model calls and its
   tools all go through the gateway, and it has no other tools.
4. **Three tool calls, decided by the model.** It normalises the photo in the sandbox,
   calls the image tool with a prompt it writes itself, and labels the result in the
   sandbox.
5. **The picture appears.** The page lights up each step as the application reports it,
   with the component that does it and its time: the upload, the sandbox, each tool
   call of the agent through the gateway, the image edit. A
   step that has not happened is not shown as done. At the end the photo and the result
   are side by side.

## Act 3: guardrails

![Act 3 as built: the rate limit at the gateway, the blocked egress of a sandbox, and the trace of one job](../docs/assets/diagrams/demo-act3.svg)

*Act 3 as built. What the page reads for each part is on the right.*

- **The rate limit.** The presenter's page sends 200 requests at once. The gateway lets
  20 requests a second through and answers the rest with HTTP 429. The page counts the
  answers, shows the gateway's refusal, and then the gateway's own counters, read
  through Prometheus. Rejected requests never reach the application.
- **The blocked upload.** A command in a sandbox tries to send a picture to an outside
  host, as a tricked agent would. It goes to the gateway, which is the sandbox's proxy,
  and the gateway answers 403. A second attempt goes around the proxy and is stopped by
  a Kubernetes `NetworkPolicy`. The page shows the command, the 403, the gateway's
  counter of refused requests, and that nothing arrived.
- **The trace.** One job is one trace in Jaeger. The page draws it as a timeline, also
  while the job runs: one row for each hop on a common time axis, with the component
  and a label in plain words. The model turns, the tool calls and the image edit are
  there, the slow hop is marked, and so is a request that was refused.

<!-- source: docs/demo.md "20 requests a second, burst 20, one bucket for everyone" -->

## What is real

- **The agent loop.** The model plans and makes the tool calls itself. The application
  does not trust the agent's own account: a job counts only if the image tool really
  produced a picture. If the agent stops before the last step, it is reminded once. If
  it still does not take it, the application runs that step and the page says so.
- **The gateway on every call**, the sandbox, and the refusals. They are the same
  manifests the lab installs.
- **The image edit.** An external model edits the photo itself: Azure's
  `gpt-image-2.5-flare`. The demo submits one edit to Azure by default. Alibaba Model Studio steps
  in when that request is refused or fails and a fallback key is configured.
- **The time.** A job took 17.5 to 21 seconds in eight jobs, with a median of 18.4. That
  was measured on an idle Mac with a synthetic test picture using the earlier three-request setup.

<!-- source: README.md "A stage job took 17.5 to 21 s (eight jobs, median 18.4 s; 2026-11-29, an idle Mac, a synthetic test picture)" -->
<!-- source: README.md "Azure receives one image-edit request per job by default." -->

## What is not

- **Act 2**, in which the audience uploads its own photos to a gallery wall, is not
  built. Local runs one job at a time.
- **The audience does not take part.** The design has a vote on the theme and a button
  for everyone to tap. In the built demo the presenter does both on his own page.
- **Memory.** The design ends with "make it more dramatic", continuing from the first
  picture. PowerContext is not deployed, so that part does not exist.
- **The image model is not self-hosted**, and the application calls the provider itself
  instead of going through the gateway. The self-hosted model belongs to the Cloud
  option.
- **No GPU is involved.** GPU sharing with HAMi and routing between real replicas are in
  the Cloud design only.
- **The blocked upload is a drill.** The application starts it, with a generated test
  card, so that it is the same every time. It is not the agent being tricked live.
- **Without credentials for an image provider**, a local stub recolours the photo and
  writes on it that no image model was called.

Next: [run it on your own Mac](try-it.md).
