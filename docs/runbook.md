# Runbook: the reduced live demo, run from a Mac at home

For the AAIF Beijing Meetup, 2026-12-12, 13:30. The owner decided on 2026-11-28 that the
demo runs on the Mac Mini, which stays at his home, and that he drives it from his
MacBook at the venue. This page is how to run it that way, what can go wrong, and when
to stop and play the recording. Bring-up itself is in [`local.md`](local.md).

**Status of this page.** Everything in "What was run" was run on the Mac Mini on
localhost. **Nothing here was run over a network path from outside the Mac**: no
Tailscale route. Creating the route is the owner's step, listed under "What
the owner has to do".

**Since 2026-11-30 the show is one page on the presenter's MacBook** (owner's decisions
after that evening's rehearsal, [`design.md`](design.md), section 10): no audience vote,
no phone in the flow. The photo is taken in the page with the browser's camera; the
theme, the job, the timeline and both guardrail controls are on the same page, which is
what the big screen shows. That page was built against a stand-in for the stack and then
run once against the live stack on the Mac itself, with the synthetic test card ("What
was run", the last two entries). **The camera has not been tried with a real camera or
an iPhone, and nothing was run over Tailscale.**

## The show, reduced

| | What the room sees, on the one page | What the presenter does, on the MacBook | Observed on the Mac Mini |
| --- | --- | --- | --- |
| Before | - | `make demo PROFILE=local` at home; `hack/preshow.sh` from the MacBook, over Tailscale; then the page, opened with the link `make demo` prints | Check: about 3 s; with `--job`, 29 to 35 s with Azure (on the Mac itself) |
| Act 1 | The live camera in the left picture, then the still. After Start: the clock, and the seven steps lighting up one after another, each with its component, a few words and its time; the three raced requests in the image model's step; the normalised photo from about 5 s; the timeline filling in beside it; then the edited photo beside the photo | `C` camera on, `C` again takes the picture (`C` once more retakes). The Moon is chosen when the page opens (`1`); `2` is wool felt, `3` is cartoon. `Enter` starts. During the wait: talk through the steps as they light up; `T` shows the timeline large, `T` or `Esc` back. `F` shows the two pictures large | **25 to 28 s from "Start" to the picture with Azure** (2026-11-29, synthetic group pictures, a sandbox and a runtime standing ready; 29 and 35 s in the two checks later that day). About 8 s more when nothing stood ready. The owner's rehearsal with real photos on the evening of 2026-11-30, on the page before this one: 19 to 26 s a job (his report) |
| Act 3 a | Passed and rejected, counted up as the answers come in; the gateway's refusal as the page received it; a few seconds later the gateway's own count from Prometheus. In the timeline: when each of the 200 was answered | `B` | 200 requests at once: 40 passed, 160 answered 429 |
| Act 3 b | "REFUSED · 403", what the second attempt around the proxy got, how many arrived outside (0), the gateway's counter going up. In the timeline: the drill's rows, the refused request marked, and the command with its answer | `D` | Refused at once; the attempt around the proxy gives up after 4 s; counter on the page after the next scrape, at most about 5 s |
| Act 3 c | The timeline of the job, large: one row per hop, the slow one marked | `T`; the tabs Job, Burst and Drill choose which timeline | 16 rows for a job with an 18 s image step (seen against a stand-in, in the earlier trace view): the image model's long bar, and the agent asking for the last step three times |

Cut, and said on a slide instead: audience concurrency (Act 2), the audience's vote and
taps (owner decisions: no audience phones, 2026-11-29; no vote at all, the presenter
picks the theme, 2026-11-30), GPU sharing, memory.
The stage camera tool is dropped: the Mac with the cluster is not in the room. The room
photo is taken in the page, with a camera of the MacBook; an iPhone beside it is one of
them (Continuity Camera). A file is the fallback: the page takes one from a file dialog
(`P`) or dropped on the left picture.

**The provider for the show is Azure** (owner, 2026-11-29): `gpt-image-2.5-flare` on
his company's account. It edits the room photo itself, so the room sees itself, changed
as the theme asks, and it kept every one of eight synthetic people recognisable in every
test. **The aim of a job under 10 seconds is knowingly given up for it:** Azure answers
in 13 to 18 s (27 s once), so Act 1 is a wait of about 18 s (17.5 to 21 s measured on an idle Mac, 20 to 26 s on a loaded one), shown as what it is. Each edit sends three identical requests at once and uses the first picture, so that one refusal or dropped connection does not show (`AIL_AZURE_RACE`; the screen says so). Alibaba Model
Studio (Bailian) stays behind it: when Azure refuses the photo or fails, Bailian edits
it instead and the screen says so (that stays on; it costs the owner 0.2 yuan a time).
If the owner changes his mind, Bailian for the whole show is one line,
`AIL_IMAGE_BACKEND=dashscope` in `.env.local`, and `make deploy PROFILE=local`: 8 to 12 s
a job. **Without credentials the image step is a stub**, and the screen and the picture
both say that. Neither provider has seen a real group photo: that rehearsal is the
owner's
([`../apps/demo/README.md`](../apps/demo/README.md), "The image step"). Zhipu was chosen
for a few hours before that and set aside, because its image API takes no input image
and so cannot edit a photo; its backend stays in the code as an option that is not used.

## The eight minutes

A plan, not a measurement: only the job's 17.5 to 21 s and the check times were measured.
Rehearse it with a stopwatch.

| Minute | What happens | Note |
| --- | --- | --- |
| before | The page is open, in the language of the talk (`L`), and says "sandbox ready"; `C`: the camera is on, the right one is chosen in the list | The camera's permission question is answered before the talk, not during it |
| 0:00 | Turn the iPhone (or the MacBook) to the room; `C` takes the picture. It stays on the left; `C` again retakes | Nothing has left the MacBook yet: the page says "Not uploaded yet" |
| 0:30 | Name the theme (the Moon, already chosen; `2` wool felt, `3` cartoon), press `Enter` | One request: the photo and the theme. Upload: a second or two on the Mac itself; over Tailscale not measured |
| 0:30 to 1:00 | **The wait, about 18 s (17.5 to 21 s)** | See below |
| 1:00 | The edited photo beside the room photo; the clock turns green. `F` shows both large | Read out the prompt: the agent's short sentence, and what the application added to keep the people (`F` shows it whole) |
| 1:30 | Optional second theme: another number, `Enter` (the same photo), or `C` for a new one | 15 s for a sandbox to stand ready ("sandbox ready" at the top), then another 18 to 21 s: about 40 s in all. Skip it if the first took long |
| 2:30 | Act 3 a: `B` | The page's own count is there at once; the gateway's count follows with the next scrape, up to 5 s |
| 3:30 | Act 3 b: `D` | About 5 s, then up to 10 s for the counter |
| 4:30 | Act 3 c: the Job tab, `T`: the timeline of the job, large | The Drill tab for the drill's |
| 5:30 | Done; two and a half minutes in hand | For a slow job, a refusal, or a second theme |

**What to do during the wait.** The page is not idle, and nothing on it pretends: a step
lights up when the application reports it, and one that has not happened stays dim.

- 0 to 5 s: the steps light up left to right, each with its time: the upload, the
  sandbox that stood ready, the agent's turn, its call of `normalize`, its prompt and
  its call of the image tool. Say what each is: "this is the agent, a 4B model on this
  Mac, choosing its tool; every call goes through the gateway".
- From about 5 s: the photo as the sandbox normalised it is on the left. The image
  model's step is lit and counts, with its three requests as three lines; the right
  picture says "The image model is working: 7.2 s. Nothing is shown until the picture is
  whole." Say where the time goes: the picture is being made in a data centre on the
  other side of the world, three times at once, and the first one back is used.
- From about 7 s the agent asks the sandbox for the last step, is told the image model is
  still working, and asks again every 9 s; the step counts the calls ("×2"). That is the
  agent loop itself, visible: say so.
- **Beside it the timeline fills in every second**: each model call and tool call
  through the gateway as it ends, and the image model's bar growing. `T` shows it large
  (and `T` or `Esc` brings the page back; the picture arrives either way). With tracing
  off the timeline says "OWN TIMINGS" and shows when each tool call was made, not how
  long it took.
- The clock runs the whole time and stops at the picture.

Streaming partial pictures from Azure was tried and does not help: see
[`../apps/demo/README.md`](../apps/demo/README.md), "Azure".

## Reaching it from the venue

**Decided by the owner on 2026-11-29: Tailscale only, and the owner operates everything
himself.** There is no public entry and there are no audience phones. One of his devices
at the venue reaches one HTTP port on the Mac at home, over his tailnet: the MacBook's
browser, with the one page that is also the big screen (owner, 2026-11-30; until then
his phone was the second device, for the room photo and the controls). The room watches.

What that means for the show:

- **The theme** is chosen by the presenter. There is no vote (owner, 2026-11-30): the
  vote view, its page for phones and its counters are removed.
- **The rate limit (Act 3 a)** cannot be exceeded by one person tapping: the limit is 20
  requests a second. The page's "Send 200 at once" (`B`) sends 200 requests from the
  MacBook's browser. The gateway treats them like any others.
- **The language** of the page is English or Chinese: the switch "EN / 中文" at the top
  right, or the key `L`. English is the default, the choice is remembered in that
  browser, and switching in the middle of a job changes the texts and nothing else.
  Choose it before the talk; the prompt the agent wrote, the gateway's answers and
  the names of the projects stay as they are in either.
- **The camera** needs a page the browser trusts: `https://` (which `tailscale serve`
  gives) or `http://127.0.0.1` (on the Mac Mini itself). On any other `http://` address,
  such as the Mac Mini's address on the home network, the browser gives the page no
  camera: the page says so and takes a file instead.
- **Nothing from a stranger ever arrives**, so the protections listed below are not what
  the show rests on. They stay in place.

What is known about the path, read without changing anything on the Mac (2026-11-28):

- Tailscale is installed and running. Its network has this Mac, a MacBook (online, with
  a direct connection at the time) and an iPhone (offline at the time; no longer needed
  in the tailnet, see "The camera"). A `tailscale
  serve` entry already exists for another service, limited to the tailnet, on port 8443.
- The home line is China Unicom in Beijing. Whether its address is public or behind
  carrier NAT, and its uplink speed, were not measured. Tailscale needs neither a public
  address nor an open port at home.
- The Mac does not sleep (`sleep 0`), and does **not** restart by itself after a power
  cut (`autorestart 0`).
- The demo's entry (`make demo`) listens on 127.0.0.1 only unless told otherwise;
  `tailscale serve` puts it on the tailnet with TLS.

**Not verified:** that Tailscale connects from the venue's network, and how fast. If the
two devices cannot reach each other directly, Tailscale relays the traffic through its
own servers, the nearest of which are outside mainland China; the show would still run,
slower. Test from a phone hotspot before the day, and on the venue's Wi-Fi on arrival.

### The camera

The page asks the browser for a camera (`C`), shows it live in the left picture, and
`C` again takes a still. The list above the buttons chooses among the Mac's cameras and
is remembered. The still is scaled to 1536 px and re-encoded in the page (no EXIF, so
no position) and is uploaded only when the job starts.

**The iPhone as the camera** is Apple's Continuity Camera: the iPhone appears to the
MacBook as one more camera, under the iPhone's name. As Apple documents it, it needs an
iPhone XR or later with iOS 16 and a Mac with macOS 13 or later, both signed in to the
same Apple account, with Wi-Fi and Bluetooth on, the iPhone near the Mac (or connected
by cable), locked, and held still. **None of this was tried for this page**: the page
was only run with Chromium's fake camera, which shows that it lists cameras, shows the
picture, takes a still and uploads it, and what it says when the browser refuses. To
try, by the owner, on the MacBook, in the browser of the show:

1. Open the page over its `https://` tailnet address. `C`: the browser asks for the
   camera once. Allow it. (Safari asks again on a later visit unless the site is set to
   "Allow" under Settings, Websites, Camera; Chrome remembers.)
2. Does the iPhone appear in the list, and does choosing it show the room? How long
   after `C` is the picture there, and does it stay when the iPhone is turned around?
3. Take the picture, start a job, and compare the photo "as the sandbox normalised it"
   with the room: the right way up, wide enough, sharp enough at the back row.
4. Retake (`C`), and take a second picture after a job, to see that the camera comes
   back each time. The page stops the camera when a job starts.
5. The same once more with the MacBook on the iPhone's hotspot, if that is the way out
   at the venue: the iPhone is then the camera and the line at once.

**If the camera is not there** (not allowed, not found, the iPhone does not appear):
the left picture says which, and the way on is always the same. Take the picture with
the iPhone's own camera, send it to the MacBook (AirDrop), and give it to the page: `P`
for the file dialog, or drop the file on the left picture. A HEIC file is read by
Safari and not by Chrome; a JPEG is read by both (the iPhone sends one when "Most
Compatible" is set under Settings, Camera, Formats). The test card (the "test card" link
beside "Photo") stands in when there is no photo at all: eight people who do not exist.

### Options not used

Kept for the record; none of them is set up, and nothing in this repository creates one.

| Option | Who could reach it | Why not |
| --- | --- | --- |
| A public URL through a tunnel (Cloudflare Tunnel, Tailscale Funnel, or frp to a server in mainland China), for audience phones | Anyone with the URL | Puts a home machine on the internet, and whether such a URL loads on mainland mobile networks was never verified. Since 2026-11-30 it would also show a stranger nothing: the application has no page for an audience any more, and everything but a health word and two counters needs the presenter token |
| A port forward on the home router | Anyone | Publishes the home address, without TLS |

What an entry would rest on, in place from the start and checked by tests or by a run:

| Protection | Where | Checked |
| --- | --- | --- |
| The page, its state, the pictures and every control need the presenter token; a wrong or missing one gets 403. Without it only `/healthz` and the two counting routes of Act 3 answer | Demo application | Unit test |
| The token is taken out of the address when the page loads (into a cookie), so that it is not on the big screen | Demo application | Unit test; seen in headless Chromium |
| Uploads: the presenter only, 8 MB at most, JPEG, PNG or WebP only; one job at a time from the page | Demo application | Unit test |
| Tap route: 20 requests a second, burst 20, for everyone together | Gateway | Run: 40 of 200 passed |
| New jobs: 30 a minute | Gateway | Applied; not exercised |
| Everything else on the public listener: 100 requests a second | Gateway | Applied; not exercised |
| Model, tools and Jaeger are not on the public listener | Gateway | Probed earlier (`compatibility.md`, N23) |
| Queue: one job at a time, 30 waiting at most | Demo application | Unit test |

Not in place: any protection against a flood of connections below HTTP, and a way to
rotate the token without a redeploy.

Photo size and delay: the page scales the photo to 1536 px and re-encodes it, so
an upload is a few hundred kilobytes (estimate; not measured with a real camera). The
result picture was about 200 kB. Latency over the path was not measured.

## What the owner has to do

Nothing below was done. Each is a change to how this Mac is reached or kept running.

1. **On the Mac at home, with the demo's entry running** (`make demo PROFILE=local`,
   which prints this command too):
   `tailscale serve --bg --https=8446 http://127.0.0.1:8088`
   The port is a setting, `AIL_TAILSCALE_PORT`, default 8446: on this Mac 8443, 8444 and
   8445 already serve other things of the owner's (seen 2026-11-30), and
   `tailscale serve` on a port in use **replaces** what is served there. So `make demo`
   and `hack/preshow.sh` read `tailscale serve status` first: on a free port they print
   the command, on a port that serves something else they warn and print no command,
   and once the demo is served they print its tailnet URLs. Neither runs
   `tailscale serve`. The entry is then
   `https://<this Mac's tailnet name>:8446`, for devices in the tailnet only. Do **not**
   use `tailscale funnel`: that would publish it.
2. **The MacBook in the tailnet, and the iPhone as its camera** ("The camera": the five
   things to try). The iPhone no longer needs to be in the tailnet.
3. **Test from outside before 2026-12-05:** the MacBook on a phone hotspot, not on
   the home network: `hack/preshow.sh https://<tailnet name>:8446 --job`, then one full
   Act 1 and Act 3 by hand, on the page, with the camera.
4. **Power and restart:** decide whether to set the Mac to restart after a power cut
   (`sudo pmset autorestart 1`) and whether OrbStack starts at login. Without them, a
   power cut at home ends the live demo.
5. **A Mac with nothing else on it, from the day before** (decided 2026-11-30; the
   checklist and the threshold are under "A Mac with nothing else on it"). Until then: stop other work on it for the show. With its usual workload the
   stack stalled twice (`local.md`, "Observed").
6. **An Alibaba Model Studio (Bailian) API key of the Beijing region**, or the show runs
   the stub: one line in `.env.local` (`IMAGE_API_KEY=...`) and `make deploy
   PROFILE=local` ([`../apps/demo/README.md`](../apps/demo/README.md), "Switching it
   on"). Then, with test pictures without people first: a few jobs for the timing and
   the look of the result, and only then a rehearsal with a real group photo.
7. Someone who can be phoned at home, or the acceptance that nobody is.
8. After the talk: `tailscale serve --https=8446 off`.

## A Mac with nothing else on it

**Owner's decision, 2026-11-30: from the day before the show, every other task on this
Mac is stopped, and stays stopped until the talk is over.** The reason is that day's
rehearsal, which did not take place: the stack came up clean at 07:03 and passed every
check, and at 09:27 the entry stopped answering. Nothing in the demo had changed. Two
Supabase stacks of another workspace were running in the same OrbStack (one was started
at about 09:49), the Mac's swap grew from 24 to 32 GB within five minutes and its free
memory fell from 27 to 17 %; by 10:10 the cluster's API no longer answered, and inside
OrbStack's virtual machine the load was 165 with about 580 MB available. K3s never
restarted: it was starved, not broken.

What to stop, the day before, and leave stopped:

- [ ] **Every other container in OrbStack:** `docker ps` must list nothing.
      `docker stop $(docker ps -q)`; for a Supabase project, `supabase stop` in it.
- [ ] **Every other OrbStack machine:** `orb list` must show `ail-local` as the only one
      running. `orb stop <name>` for the rest.
- [ ] **Other agents' work on this Mac:** every Orca workspace and agent session other
      than the demo's is paused or closed, with no scheduled or background job left
      (builds, test runs, video renders, indexers). An agent that is merely open can
      start work on its own.
- [ ] **Heavy applications:** browsers with many tabs, IDEs, video tools, anything that
      syncs or indexes. Quit them; do not just hide them.
- [ ] Nothing new is started on this Mac until the talk is over: no deploy of anything
      else, no update, no restart of OrbStack.

**The threshold: the show does not start below it.** `hack/preshow.sh`, run on this Mac,
checks it and says `NO-GO` with the reason; `make demo` repeats the check every minute
and says `NO-GO` when the Mac stops being fit, once, and `GO: fit again` after three
checks in a row without a failure. A figure that hovers at its line gives one line, not
one a minute.

| Check | The show needs | 2026-11-30, morning (the stall) | 2026-11-30, evening (the rehearsal) |
| --- | --- | --- | --- |
| `vm memory` | **The one that decides.** At least **1500 MB available** in `ail-local` (`AIL_MIN_VM_AVAILABLE_MB`), and its load at most twice its processors. A warning below 3000 MB (`AIL_WARN_VM_AVAILABLE_MB`) | About 5000 MB of 10000 healthy; about 580 MB and load 165 when the cluster died | 6160 to 6470 MB from bring-up to teardown, load 1 to 5; no pod restarted, K3s did not restart, the entry was never reopened |
| `mac memory` | **A warning only,** below **15 % free** (`memory_pressure`; `AIL_MIN_MAC_FREE_PERCENT`). Never `NO-GO` by itself | 29 to 34 % while it worked (once 20 %); 17 to 19 % when it stalled | 19 to 28 % with nothing but the stack on the Mac; 55 % after teardown. Swap 12 to 16 GB |
| `orbstack` | `ail-local` running, and no other machine running | - | Passed |
| `containers` | No other container running in OrbStack | 28, from two Supabase stacks | Failed while the four image caches of the bring-up ran, passed once they were stopped |
| `cluster api` | `/readyz` answered within 5 s | Timed out | Passed |
| `reachable` | The demo answers through the entry within 10 s | Accepted connections and never answered | Passed throughout |

**Owner's decision, 2026-11-30, after the rehearsal: the machine's own memory decides,
and the Mac's figure is a warning at 15 %.** Until then the Mac's free percentage was a
`NO-GO` below 25 %. That evening it sat at that line for an hour (19 to 28 %) with only
the stack running, `make demo` said `NO-GO` and "fit again" every minute or two, and
every job ran normally: four of the owner's and four checks, 19.5 to 26.1 s. The same
figure was 17 to 19 % on the morning the cluster died. So it does not tell the two
apart; the stack itself takes about 30 points of it (55 % free after teardown). What did
tell them apart is the memory available inside `ail-local`: above 6000 MB all evening,
about 580 MB when it died.

Why these numbers: 15 % is under the lowest figure of an evening that worked (19 %).
1500 MB is unchanged. Nothing between 580 MB and 5000 MB was ever observed, so that
line and the warning at 3000 MB (half of a healthy evening) are choices inside a gap,
not measured limits: if the machine is ever seen working below 3000 MB, or failing
above 1500 MB, move them to what was seen. Swap in use is printed and not judged: it
was above 24 GB the whole morning and 12 to 16 GB in the evening, working or not.

From the venue the MacBook cannot see the Mac's memory. There `hack/preshow.sh --job`
is the check: a Mac in this state does not finish a stage job. Someone at home, or a
remote shell over Tailscale, can run `hack/host_check.py` on the Mac itself.

**The entry repairs itself.** `make demo` asks the demo for `/healthz` through the entry
every 5 s and opens the entry again after two misses (same address, same token). That
covers a port-forward gone dead or killed; it does not make a starved cluster answer.
Why a watchdog and not a NodePort in place of the port-forward: a NodePort takes
kubectl and the API server out of the path, which is sturdier in principle, but the
entry would then be the machine's address instead of 127.0.0.1 (the `tailscale serve`
command and the "this Mac only" default would both change), and it could not be tried
without a cluster. The watchdog was proven on a stand-in for both cases, a forward that
goes mute and one that is killed: back within about 5 to 10 s. A NodePort remains the
option to try at a bring-up if the forward keeps needing to be reopened.

## Before the show

The day before, at home:

- [ ] **First: everything else on this Mac stopped** ("A Mac with nothing else on it").
      `python3 hack/host_check.py` must print no `FAIL`.
- [ ] **No proxy on the Tailscale network service, on this Mac and on the MacBook**
      ("A proxy application and the tailnet", below). Do it again after the proxy
      application was restarted.
- [ ] `make provision bootstrap deploy verify PROFILE=local TRACING=on`. Allow 15 minutes.
- [ ] `make demo PROFILE=local` in a terminal that stays open (`tmux`, or `caffeinate -i`).
      Its check must end with `GO`; `NO-GO` names what failed. Watch that terminal: it
      says when the entry had to be opened again, and when the Mac stops being fit.
- [ ] **The tool list, on the cluster of the show.** The stage camera's target, rule
      and Secret were taken out of the gateway's manifest on 2026-11-30. **Verified on a
      running Local stack that evening** ("What was run"): `tools/list` with the `agent`
      key offered exactly `image_edit_image` and `sandbox_command_run`. Once more after
      the bring-up for the show, because it is a new cluster. After `make deploy`:
      `kubectl -n inference get agentgatewaybackend tools -o jsonpath='{.spec.mcp.targets[*].name}'`
      must print `sandbox image`, and one stage job must show its three steps
      (`normalize`, `edit_image`, `finish`): that is the agent finding exactly its two
      tools, `sandbox_command_run` and `image_edit_image`, through the gateway. Neither
      `make verify` nor `hack/preshow.sh` asks `tools/list` by itself; they check that
      `/mcp` refuses a request without a key, and run a job. On a cluster deployed before
      that day the Secret is left over and harmless:
      `kubectl -n inference delete secret stage-camera-key --ignore-not-found`.
- [ ] Act 1 three times, each theme (the Moon, wool felt, cartoon), **with a real group photo, the larger the better: count the back row in each result**: nothing so far says how
      well real faces come through (only drawn and synthetic figures were tried). Note
      the times, and which themes keep people best.
- [ ] The burst (`B`) and the drill (`D`), on the page.
- [ ] Record one complete run of the page. This is the fallback.

At the venue, from the MacBook, 30 minutes before and again 5 minutes before:

```sh
AIL_PRESENTER_TOKEN=<token> hack/preshow.sh https://<this Mac's tailnet name>:8446 --job
```

It prints one line per check and ends with `GO` or `NO-GO`: that the address is the
tailnet's (a warning if it is not: the plan has no public entry), reachable, the model through
the gateway, the sandbox server, the tool endpoint, the gateway counters, whether the
image backend is real, whether tracing is on, and with `--job` one stage job with a test
card. It needs `curl` and `python3` and nothing from this repository's `.out/`.

**Starting a job.** Leave a few seconds between two jobs, and after a restart: a job is
quick only when a sandbox and an agent runtime stand ready, which takes 5 to 15 s. The
page says "sandbox ready" at the top when they do, and "sandbox warming up" until then;
`hack/preshow.sh` prints a `ready` line.
A job started too early still works; it takes about 8 s longer. After `hack/preshow.sh`
or `make verify`, wait a minute before Act 1: their model check pushes the agent's prompt
out of the model server's cache, and the application puts it back within 40 s.

### A proxy application and the tailnet

Seen in the rehearsal of 2026-11-30: for 24 minutes the owner could not open the demo's
tailnet address, while the stack was healthy and answered on `127.0.0.1`.

- **Symptom.** `https://<tailnet name>:8446/...` does not load in the browser (the
  connection is closed), on a machine where a proxy application sets a system proxy
  (here one listening on `127.0.0.1:7890`). `tailscale status` looks normal.
- **Cause.** The application sets its proxy on every macOS network service, the one
  named `Tailscale` included. macOS takes the proxy settings for the tailnet's `ts.net`
  domain from that service, so the browser hands the request to the proxy, which cannot
  reach a tailnet address and closes it.
- **Check.** `scutil --proxy`: a proxy entry whose `SupplementalMatchDomains` lists the
  tailnet's domain is the fault. Per service: `networksetup -getwebproxy Tailscale`
  (and `-getsecurewebproxy`, `-getsocksfirewallproxy`) must say `Enabled: No`.
- **Fix,** on the Mac at home and on the MacBook, each on its own:

  ```sh
  networksetup -setwebproxystate Tailscale off
  networksetup -setsecurewebproxystate Tailscale off
  networksetup -setsocksfirewallproxystate Tailscale off
  ```

  This switches the proxy off for that one service and leaves the others as they are.
  The proxy application may switch it on again when it starts: check after every start
  of it, and on the day at the venue.

Not verified: the MacBook (only the Mac at home was affected and fixed that evening),
the phone, and whether the application re-applies the setting. The owner ran the three
commands; the faulty state of `scutil --proxy` was described by him and not captured.

## What can go wrong

| Risk | Sign | Before | During |
| --- | --- | --- | --- |
| Home internet down | `preshow.sh`: not reachable | Nothing can be done from the venue | Recording |
| Power cut at home | Same | Item 5 above; a UPS if there is one | Recording |
| The Mac restarted or OrbStack stopped | Not reachable, or `model`/`sandbox` FAIL | Run `preshow.sh` early enough to phone home | Recording, unless someone at home runs `make demo` (and `make bootstrap deploy` if the machine is gone: 10 minutes) |
| The Mac under memory pressure | A job fails at "sandbox", or takes over a minute; `preshow.sh --job` takes much longer than the day before | **The risk seen most often.** Twice the stack stalled and K3s restarted, both times within minutes of a fresh deploy on a Mac that was swapping; once half the jobs failed at sandbox creation (`local.md`, "Observed"). Stop other work on the Mac; bring the stack up the day before and leave it | One retry, then recording |
| The venue's network blocks Tailscale | Not reachable from the venue Wi-Fi, reachable from a hotspot | Test on venue Wi-Fi on arrival | The MacBook on a hotspot |
| The camera is not there: the browser was not allowed, or the iPhone does not appear in the list | The left picture says "The camera is not allowed", "No camera found" or "The camera did not start" | "The camera": try it in the browser of the show, the day before and on arrival | A file: take the picture with the iPhone, AirDrop it, `P` or drop it on the left picture. The MacBook's own camera is the other way |
| A proxy application has put its proxy on the Tailscale network service | The tailnet address does not load in the browser; the Mac itself answers on `127.0.0.1` | "A proxy application and the tailnet", above: three `networksetup` commands on each Mac | The same three commands; they take effect at once |
| Tailscale connects through a relay abroad | Reachable, but slow | Check the latency line of `preshow.sh` | Carry on if a job stays under about a minute |
| The agent stops short | A note under the pictures says the agent was reminded of the last step, or that the application ran it (that step is then amber), or the step where the job failed is red | - | A reminder or the application's step needs nothing. A failed job: start it again once. Act 3 a and b do not need the agent |
| Azure refuses the photo (it refused 4 of 19 test pictures, once without a visible cause) | Three identical requests go out at once: if one or two are refused or dropped, their lines in the image model's step turn red, a note says so, and the picture comes from the one that answered. If all three fail, with a Bailian key present: the step says "azure failed: dashscope edits", a note says the second provider edited the photo, and the picture comes anyway. Without one: the job fails at that step | Keep the Bailian key in `.env.local`; rehearse with a real group photo | Start again; or switch to Bailian for the show |
| Azure refused, Bailian edited, and the picture could not be fetched (rehearsal of 2026-11-30: all three Azure requests refused a close-up portrait, Bailian answered, the download failed four times in 7 s) | The job fails with "fetching the result from ... failed" | The download is now tried seven times over 33 s and the error says what kind of failure it was; not proven against the provider. A group photo of a room passed Azure 9 times of 9 that evening: do not use a close-up of one face | Start again |
| The image provider is slow, or refuses a photo of people or a prompt | The job fails at "agent", or takes long | Rehearse with the real key and a real group photo; time it | Start again with another theme; then the recording of Act 1 |
| The edit changes faces more than the room likes | - | Rehearse the themes with a real group photo and keep the ones that read well | Carry on; the point of the act is the path |
| Tracing lost the trace | The timeline says "OWN TIMINGS: timings measured by the demo application, not a trace" | - | Say so; it is on the page |
| Nobody at home | - | Item 8 | Recording |

## When to switch to the recording

Decide by the check, not by hope. Switch, and say that it is a recording, when:

- 30 minutes before: `preshow.sh --job` ends with `NO-GO` twice, ten minutes apart, on
  both the venue network and a hotspot. There is no other path to fall back to.
- 5 minutes before: `preshow.sh` (without `--job`) ends with `NO-GO`.
- During Act 1: the job has not finished after 90 seconds (with Azure a normal job is 25 to 35 s) (set this again once the
  provider's real timing is known), or has failed twice.
- At any time: the page stops updating ("reconnecting" at the top) and a reload does not
  bring it back.

Act 3 a and b can still be tried live after Act 1 fell back, if the page loads: they
need neither the agent nor the image model.

## What was run

On the Mac Mini, 2026-11-28, Local option with tracing on, stub image backend, reached
on 127.0.0.1 only:

- `make demo PROFILE=local`: prints the check and the URLs, listens on 127.0.0.1:8088.
- `hack/preshow.sh http://127.0.0.1:18088 --job`: `GO`, the job in 25 s; with a wrong
  token: `NO-GO`.
- Act 3 a: 200 `POST /api/tap` at once: 40 answered 204, 160 answered 429; the gateway's
  counters reached the screen through Prometheus.
- Act 3 b: the drill three times: each time `403` from the gateway in 0.4 to 0.5 s and
  nothing at the receiving end; the gateway's counter of refused egress requests went
  from 3 to 6 over the three.
- Act 3 c: the job's trace (41 spans) and the drill's (12 spans, the refused request
  among them) read from Jaeger and drawn.
- The four big-screen views and the phone page, opened in headless Chrome.

Later the same evening, on a fresh machine and a Mac under heavy swap: K3s restarted once
a few minutes after the deploy, and six of twelve stage jobs failed because the sandbox
did not start in 60 s. After it settled, five jobs in a row were done in 23 to 54 s. The
presenter's phone page was driven with real clicks in headless Chrome: photo upload,
vote, start, and a refused request shown as a message. An agent stopped at its time
limit left no runtime behind.

On 2026-11-29, for the owner-operated path, again on 127.0.0.1 with the stub: ten stage
jobs, all done in 16 to 19 s and finished by the agent (one after the reminder); "Send
200 taps at once" clicked in headless Chrome: 85 passed, 115 answered 429, the same
numbers at the gateway; `hack/preshow.sh --job`: `GO`, job in 23 s; `make verify` twice:
12 passed, 2 skipped. K3s did not restart in that session.

Later on 2026-11-29, for the Zhipu re-imagining that was then set aside, with **a
stand-in server in Zhipu's place** (no key exists; Zhipu was not called): eight stage jobs, all done in 22 to 37 s
including the stand-in's 4.5 s of delays; three of them needed the reminder for the last
step. The screen showed the banner, the photo beside the result and the description;
`hack/preshow.sh` and `make verify` named the result a re-imagining; the job's trace
had the two new rows. With the key removed again the stub ran.

Later still on 2026-11-29, for Alibaba Model Studio as the default, with **a stand-in
server in the provider's place** (no key exists; the provider was not called): with a
key set and no backend named, `make deploy` chose `dashscope`; two stage jobs, done in
33 s (the first) and 22 s, both finished by the agent; the stand-in received the
documented request (one user message holding the photo as a `data:image/jpeg;base64,`
string of 217 kB and one text; `qwen-image-2.0`; `n` 1, watermark off, prompt rewriting
off; a bearer key) and its PNG came back through the sandbox's last step; the screen
showed the photo beside the result, labelled "AI-edited", without the re-imagining
banner. The 4 s of "image model" in those jobs is the stand-in's own delay and says
nothing about the provider.

On 2026-11-29 with **the real provider** (Alibaba Model Studio, the owner's key, 13
billed pictures, none with people), Local option, tracing on, 127.0.0.1 only: two calls
outside the cluster (3.9 and 3.7 s); ten stage jobs across the three themes and four
pictures, nine done at the first attempt in 24 to 39 s, among them the following; `make verify` failed once on
its stage job (the result's host name did not resolve in the cluster, twice, after the
provider had answered) and passed, 12 of 12 with 2 skipped, after the download was made
to retry; `hack/preshow.sh --job`: `GO`, job done in 37 s; 200 taps at once: 53 passed,
147 answered 429, the gateway's counters the same; the egress drill: refused by the
gateway with 403, the direct attempt blocked, the counter up by one; the job's trace: 43
spans, with the image call as the application's own span. The key was passed by
environment to `make deploy` and lived only in the cluster Secret, which went with the
machine.

Later on 2026-11-29, for the owner's two points (people recognisable; under 10 s),
real provider, tracing on, 127.0.0.1 only, a synthetic group picture: about 70 stage
jobs while the changes were made and measured, then with the final configuration after
a full `make deploy`: 11 jobs of 11 done by the agent in 8.5 to 9.7 s (median 8.8 s).
After ten idle minutes: 9.9 s, then 8.9 and 8.7 s. On two freshly built clusters afterwards:
11.5, 10.3, 8.2 and 10.7 s (the provider was slower), then 10.6, 12.3 and 9.1 s; and
19.9 s for a job started 1.5 s after the one before. `make verify`: 12 passed, 2
skipped. `hack/preshow.sh --job`: `GO`. 200 taps at once: 40 passed, 160 answered 429.
The egress drill: refused, the direct attempt blocked, the counter up by one. A hybrid and a scripted variant, since removed by the owner's decision: 4 jobs each. About 95 pictures were
billed that day for this, 22 of them outside the cluster. Details and what was dropped:
[`../apps/demo/README.md`](../apps/demo/README.md), "How fast a job is" and "The people
stay themselves".

On 2026-11-30, **a rehearsal that did not take place** (6 billed Azure requests, no
Bailian): the stack up at 07:03, `make verify` 12 passed, 2 skipped (job 19 s),
`hack/preshow.sh --job` GO (21 s); as stage acts on the final code, 200 taps at once
(40 passed, 160 answered 429) and the egress drill (403 from the gateway, the direct
attempt blocked, the counter 1 to 2). No stage job by the owner: from 09:27 the entry
did not answer, and the stack was torn down at about 10:21 ("A Mac with nothing else
on it"). Nobody was watching the entry at that moment: the log shows the outage from
09:27, and it was read only at 10:20. Afterwards, without a cluster: the host check
run on the Mac as it was (28 other containers found, `NO-GO`), `hack/preshow.sh`
against a port that accepts and never answers (`NO-GO: ..., reachable`), and
`make demo`'s watchdog against a stand-in entry that goes mute (opened again within
seconds). Not run on a live stack: the watchdog and the host check with everything up.

Later on 2026-11-30, **the stage camera's configuration removed, without a cluster**
(the owner had cancelled runs for the day): the gateway's MCP manifest lost the `camera`
target, its rule and its Secret, and the local profile's own copy of the manifest went
with them. Checked by `make virtual-test` (render, schema, references, and the new
`mcp-tools`: the rule allows the agent exactly `sandbox_command_run` and
`image_edit_image`, the two tools the application's agent calls) and the unit tests.
Not run at that point: `make deploy`, `tools/list` and a stage job with the new manifest.

**That was run the same evening, on a running Local stack**, with the change as it then
stood (commit `1e9639a`): `make deploy` and `make verify` (13 passed, 1 skipped);
`tools/list` on the gateway's `/mcp` with the `agent` key offered exactly
`image_edit_image` and `sandbox_command_run`; the leftover Secret `stage-camera-key`
was deleted; one stage job, done in 25 s. The manifests, `hack/local/deploy.py` and the
virtual test's check are unchanged since that commit.

After that on 2026-11-29, **three requests at once** (42 billed Azure requests, three for
each job; synthetic test card; the Mac otherwise idle): `make verify` 12 passed, 2
skipped, twice, its job 19 and 20 s; `hack/preshow.sh --job` GO twice, 19 and 21 s;
ten stage jobs, eight in 17.5 to 20.0 s by the agent, and two in 27.3 and 28.9 s that
the application finished because the agent ran the last step in the background (fixed
after them; none in the 19 jobs since, 12 of those against a stand-in). Failure paths
against a stand-in: one request refused and one dropped, the third's picture used; all
three failing, the second provider's picture, each said on the screen and in the trace.
The deployment now has capacity 9. Not re-run: the 200 taps and the egress drill as
stage acts (the egress checks of `make verify` passed). Details:
[`../apps/demo/README.md`](../apps/demo/README.md), "Three requests at once".

Before that on 2026-11-29, **why a job takes so long, and other models** (30 billed Azure
requests; the owner's real group photo only directly against Azure, with the fallback
off; stage jobs with the synthetic test card): `make verify` 12 passed, 2 skipped (its
job 57 s, while another workspace on the Mac was rendering video and nothing stood
ready); `hack/preshow.sh --job` GO, its job 21 s, edited by Azure; seven stage jobs in
19.8 to 26.1 s, all by the agent, all edited by Azure, no refusal. Six other image
models were deployed, compared and deleted; none replaces `gpt-image-2.5-flare`. The
table of where the seconds go and the comparison:
[`../apps/demo/README.md`](../apps/demo/README.md), "Azure". Not re-run this time: the
200 taps and the egress drill as stage acts (the egress checks of `make verify` passed).

Later again on 2026-11-29, with **Azure** (`gpt-image-2.5-flare`, 21 billed requests in
all, drawn and synthetic people only): `make verify` 12 passed, 2 skipped, its job 26 s
and edited by Azure; five stage jobs, four of them in 25.0 to 28.1 s by the agent, one
in 49.5 s (nothing stood ready, and the application ran the last step);
`hack/preshow.sh --job`: Azure refused the drawn test card that it had passed minutes
before, Bailian edited it, 27 s (the check now reports that as a warning); 200 taps: 40
passed, 160 answered 429; the egress drill refused, the direct attempt blocked. While
this ran, other work on the Mac stalled the cluster three times for some minutes.

Last on 2026-11-29, after the owner chose Azure for the show (3 Azure requests, the
synthetic adults-only picture, everything else against a stand-in): `make verify` 12
passed, 2 skipped, its job 29 s, edited by Azure; `hack/preshow.sh --job`: `GO`, its job
35 s, edited by Azure; no fallback to Bailian. Against the stand-in (18 s delay): four
jobs in 25 to 27 s, one of them through `hack/preshow.sh --job`, with `AIL_AZURE_IMAGE_QUALITY=medium` reaching the request, and the
screen and the live trace photographed in the middle of a job. Not re-run then: the
rate-limit burst and the egress drill.

On 2026-11-30, in the evening, **the one page, against a stand-in and no cluster** (no
billed request; the Mac was short of memory and the stack stayed down). The page was
served by the application with `ail_demo/simulate.py` behind it, which is not the
stack: a scripted worker, a stand-in for the gateway's rate limit, a simulated trace.
In headless Chromium, at 1366x768 and at 1920x1080, 34 states each, photographed: idle;
the camera live (Chromium's fake camera), the still, Start hovered; uploading; a step
under way; the three requests racing; the timeline large during a job; done, with the
application's own timings and with the simulated trace; the two pictures large; one
request refused; the fallback to the second provider, during and after; the step the
application ran; every request refused (the job failed at the image step, nothing after
it shown as done); the sandbox not starting; nothing started ahead; the stub; the burst
(21 to 23 passed of 200 against the stand-in), running and done; the drill held, leaking
and broken; the camera refused by the browser, then a file instead, then a file that is
not a picture; a page that is not a secure context; no token. Checked there: nothing
off the window and no scrolling at either size; `Enter` four times and five clicks on
Start started one job; the token was not in the address after the page loaded. The
unit tests (41) and `make virtual-test` (224 passed, 14 skipped) passed. **Not run: the
page against the live stack; a real camera, the iPhone included; anything over
Tailscale; the real gateway's refusal and counters under the page's burst; a real trace
from Jaeger in the new timeline** (its reading of Jaeger's answer is tested against a
written example of that answer only).

On 2026-12-01, 00:03 to 00:24, **the one page against the live stack** (6 billed Azure
requests: two jobs of three; no Bailian; the synthetic test card; on 127.0.0.1, tracing
on; driven in headless Chromium and photographed at both sizes). Bring-up from a clean
Mac took 6 minutes with the model file and a package index set in `.env.local`
(the evening before, without them, the model was fetched again and the image build
alone took 50 minutes, and that attempt was torn down unused). `make demo`: every check
passed except `containers` (the four registry caches, left running on purpose), so it
said `NO-GO: containers`; `vm memory` 6315 MB available.
Two jobs through the page, **18.5 and 17.9 s to the picture**, both edited by Azure, both
finished by the agent: the seven steps lit up in order from the application's reports
(agent turn, `normalize` at 2.4 s, the prompt at 5.1 s, three requests racing for 13.1 s,
`finish` asked twice); the timeline was the real trace from Jaeger while the job ran and
after: five model turns, four tool calls with the harness's commands on the right rows,
the image model marked as the slow hop and inside it the request that was used.
The burst from the page: **40 passed, 160 answered 429**; the gateway's refusal as
received (`retry-after: 1`, `x-ratelimit-limit: 40`); Prometheus then gave +40 and +160,
and 40 reached the application. The drill from the page: refused by the gateway with
403, no connection around the proxy, 0 arrived, the counter 0 to 1, and the refused
request in the drill's trace. The camera refused by the browser, then a file instead:
as against the stand-in. The token was not in the address.
What differed from the stand-in, and was fixed: the harness does report when a tool
call returns (`tool/result`), so a step now ends at the return and shows how long the
call took, and the agent's next turn is shown on the next step (seen in the second job,
after a redeploy: `normalize` 0.5 s, as in the gateway's span); a finished trace was
taken for whole after two equal answers, but the gateway's spans reach Jaeger seconds
after the application's, so the drill's timeline kept only its first row (now twelve
equal answers); the gateway's own count read "+0" until its next scrape (now it says it
is waiting); the drill's answer did not fit its box. `make demo` opened the entry again
by itself when the application was restarted. **Not run again after those fixes: the
burst and the drill** (one of each was the limit), and the timeline from the
application's own timings on a live stack (tracing was on). Not run: a real camera,
anything over Tailscale. Outside `make demo`, `hack/host_check.py` reported the cluster's
API as not answering in a shell with proxy variables set; inside `make demo` it passed.

On 2026-12-01, in the morning, **the page in two languages, against the stand-in and no
cluster** (nothing billed): every state of the entry above again, in Chinese and in
English, at both sizes, in headless Chromium. Checked there: no text of the page cut off
in Chinese at either size (the line with the agent's prompt is one line by design, in
both languages, and `F` shows it whole); `L` in the middle of a job changed every text
and back, the job ran on and no second job started; no key without a sentence was
reported by the page. Texts that were cut in English at 1366x768 were shortened (the
captions under the photo, the theme buttons). **Not run: the Chinese page against the
live stack**; the texts a real job produces are the same messages the stand-in
produces, and the unit tests render each of them in both languages. The same day
the owner fixed the themes: three, the Moon first and chosen when the page opens, then
wool felt and cartoon (keys `1`, `2`, `3`); two earlier themes were removed, one of
them because another speaker had already shown it on that stage. The checks' job
(`hack/preshow.sh --job`, `make verify`) uses the Moon. Wool felt and cartoon were tried
outside the cluster on the test card, two requests each straight to Azure: four
pictures in 16.5 to 19.5 s, none refused, all eight people there in place and order
([`../apps/demo/README.md`](../apps/demo/README.md), the table of themes). **Not run:
any of the three themes through the one page on the live stack** (the two jobs of the
real run above used a theme since removed; the Moon ran in the rehearsals before it),
**and the two new themes on a large group or a real photo.**

Not run: a photo of real people; any image provider other than Alibaba Model Studio; any path from outside the Mac, Tailscale included; a real phone; several phones; the real image
provider; a photo of people; a full show from start to end in one go; the recorded run.
