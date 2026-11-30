# Runbook: the reduced live demo, run from a Mac at home

For the AAIF Beijing Meetup, 2026-12-12, 13:30. The owner decided on 2026-11-28 that the
demo runs on the Mac Mini, which stays at his home, and that he drives it from his
MacBook at the venue. This page is how to run it that way, what can go wrong, and when
to stop and play the recording. Bring-up itself is in [`local.md`](local.md).

**Status of this page.** Everything in "What was run" was run on the Mac Mini on
localhost. **Nothing here was run over a network path from outside the Mac**: no
Tailscale route, no phone. Creating the route is the owner's step, listed under "What
the owner has to do".

## The show, reduced

| | What the room sees | What the presenter does | Observed on the Mac Mini |
| --- | --- | --- | --- |
| Before | - | `make demo PROFILE=local` at home; `hack/preshow.sh` from the MacBook, over Tailscale | Check: about 3 s; with `--job`, 29 to 35 s with Azure (on the Mac itself) |
| Act 1 | A clock that runs throughout, the job's steps as they happen, the room photo from about 5 s, a line counting how long the image model has worked, then the edited photo beside it | His phone: take the room photo, then "Start:" with the theme he chooses. During the wait: talk through the steps, or key `4` for the trace filling in and `2` back | **25 to 28 s from "Start" to the picture with Azure** (2026-11-29, synthetic group pictures, a sandbox and a runtime standing ready; 29 and 35 s in the two checks later that day). About 8 s more when nothing stood ready |
| Act 3 a | Passed and rejected counters | Screen key `3`; his phone: "Send 200 taps at once" | 200 requests at once: 40 passed, 160 answered 429 |
| Act 3 b | The command, the gateway's `403`, its counter going up, a second attempt around the proxy that gets no connection, the receiver at 0 | Phone: "Start the egress drill" | Refused at once; the attempt around the proxy gives up after 4 s; counter on screen after the next scrape, at most about 5 s |
| Act 3 c | A waterfall of the last job | Screen key `4` (`d` shows the drill's trace, `j` the job's) | 16 rows for a job with an 18 s image step (seen against a stand-in): the image model's long bar, and the agent asking for the last step three times |

Cut, and said on a slide instead: audience concurrency (Act 2), the audience's vote and
taps (owner decision, 2026-11-29: no audience phones), GPU sharing, memory.
The stage camera is dropped: the Mac with the cluster is not in the room. The room photo
comes from the presenter's phone, which is the camera fallback the design already had.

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
| 0:00 | Screen key `2`. The room photo from the phone | Upload: a second or two on the Mac itself; over Tailscale not measured |
| 0:30 | Name the theme, press "Start" | Leave a few seconds after the upload: `ready` must be true |
| 0:30 to 1:00 | **The wait, about 18 s (17.5 to 21 s)** | See below |
| 1:00 | The edited photo beside the room photo; the clock turns green | Read out the prompt: the agent's short sentence, and what the application added to keep the people |
| 1:30 | Optional second theme | 15 s for a sandbox to stand ready, then another 18 to 21 s: about 40 s in all. Skip it if the first took long |
| 2:30 | Act 3 a: key `3`, "Send 200 taps at once" | Counters update with the next scrape, up to 5 s |
| 3:30 | Act 3 b: "Start the egress drill" | About 5 s, then up to 10 s for the counter |
| 4:30 | Act 3 c: key `4`, the trace of the job | `d` for the drill's trace |
| 5:30 | Done; two and a half minutes in hand | For a slow job, a refusal, or a second theme |

**What to do during the wait.** The screen is not idle, and nothing on it pretends:

- 0 to 5 s: the steps appear one by one with their times: the sandbox that stood ready,
  the agent calling `normalize`, the agent writing its prompt and calling the image model.
  Say what each is: "this is the agent, a 4B model on this Mac, choosing its tool".
- From about 5 s: the room photo is on the left, and a line counts: "image model (azure)
  is editing the photo, beside the agent: 7.2 s so far". Under the photo: "Nothing is
  shown until it is done." Say where the time goes: the picture is being made in a data
  centre on the other side of the world.
- From about 7 s the agent asks the sandbox for the last step, is told the image model is
  still working, and asks again every 9 s; the line says so. That is the agent loop
  itself, visible: say so.
- **Or press `4`:** the trace view shows the running job and fills in every second: each
  model call and tool call through the gateway as it ends, and one growing green bar,
  "image backend: azure (still running)". Press `2` again by about 20 s on the clock, or
  the picture arrives while the trace is up (then press `2`).
- The clock runs the whole time and stops at the picture.

Streaming partial pictures from Azure was tried and does not help: see
[`../apps/demo/README.md`](../apps/demo/README.md), "Azure".

## Reaching it from the venue

**Decided by the owner on 2026-11-29: Tailscale only, and the owner operates everything
himself.** There is no public entry and there are no audience phones. Two of his devices
at the venue reach one HTTP port on the Mac at home, over his tailnet: the MacBook's
browser (the big screen) and his phone (room photo and presenter controls). The room
watches.

What that means for the show:

- **The theme** is chosen by the presenter (the "Start: ..." buttons), or by a vote in
  which his phone is the only voter. The vote view stays; it is not the plan.
- **The rate limit (Act 3 a)** cannot be exceeded by one person tapping: the limit is 20
  requests a second. The presenter's tap view has a button, "Send 200 taps at once",
  which sends 200 requests from his phone. The gateway treats them like any others.
- **Nothing from a stranger ever arrives**, so the protections listed below are not what
  the show rests on. They stay in place.

What is known about the path, read without changing anything on the Mac (2026-11-28):

- Tailscale is installed and running. Its network has this Mac, a MacBook (online, with
  a direct connection at the time) and an iPhone (offline at the time). A `tailscale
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

### Options not used

Kept for the record; none of them is set up, and nothing in this repository creates one.

| Option | Who could reach it | Why not |
| --- | --- | --- |
| A public URL through a tunnel (Cloudflare Tunnel, Tailscale Funnel, or frp to a server in mainland China), for audience phones | Anyone with the URL | Puts a home machine on the internet, and whether such a URL loads on mainland mobile networks was never verified. It would let the room vote and tap. If it is ever wanted: keep Tailscale for the presenter's devices, add the tunnel for audience phones only, leave uploads presenter-only, test it from a phone on mobile data, and close it when the talk ends |
| A port forward on the home router | Anyone | Publishes the home address, without TLS |

What an entry would rest on, in place from the start and checked by tests or by a run:

| Protection | Where | Checked |
| --- | --- | --- |
| Presenter controls and the big screen need a token; a wrong or missing one gets 403 | Demo application | Unit test; by hand |
| Uploads: presenter only by default, 8 MB at most, JPEG, PNG or WebP only | Demo application | Unit test |
| Tap route: 20 requests a second, burst 20, for everyone together | Gateway | Run: 40 of 200 passed |
| New jobs: 30 a minute | Gateway | Applied; not exercised |
| Everything else on the public listener: 100 requests a second | Gateway | Applied; not exercised |
| Model, tools and Jaeger are not on the public listener | Gateway | Probed earlier (`compatibility.md`, N23) |
| Queue: one job at a time, 30 waiting at most | Demo application | Unit test |

Not in place: any protection against a flood of connections below HTTP, and a way to
rotate the token without a redeploy.

Photo size and delay: the phone page scales the photo to 1536 px and re-encodes it, so
an upload is a few hundred kilobytes (estimate; not measured on a phone). The result
picture was about 200 kB. Latency over the path was not measured.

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
2. **The iPhone in the tailnet and online**, and the MacBook as it is.
3. **Test from outside before 2026-12-05:** MacBook and phone on a phone hotspot, not on
   the home network: `hack/preshow.sh https://<tailnet name>:8446 --job`, then one full
   Act 1 and Act 3 by hand.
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
- [ ] Act 1 three times, each theme, **with a real group photo**: nothing so far says how
      well real faces come through (only drawn and synthetic figures were tried). Note
      the times, and which themes keep people best.
- [ ] The drill, and the tap from the presenter's phone.
- [ ] Record one complete run of both screens. This is the fallback.

At the venue, from the MacBook, 30 minutes before and again 5 minutes before:

```sh
AIL_PRESENTER_TOKEN=<token> hack/preshow.sh https://<this Mac's tailnet name>:8446 --job
```

It prints one line per check and ends with `GO` or `NO-GO`: that the address is the
tailnet's (a warning if it is not: the plan has no public entry), reachable, the model through
the gateway, the sandbox server, the tool endpoint, the gateway counters, whether the
image backend is real, whether tracing is on, that uploads are presenter-only, and with `--job` one stage job with a test
card. It needs `curl` and `python3` and nothing from this repository's `.out/`.

**Starting a job.** Leave a few seconds between the photo and "Start", and between two
jobs: a job is quick only when a sandbox and an agent runtime stand ready, which takes 5
to 15 s after the previous job or a restart. `hack/preshow.sh` prints a `ready` line.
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
| The venue's network blocks Tailscale | Not reachable from the venue Wi-Fi, reachable from a hotspot | Test on venue Wi-Fi on arrival | The MacBook and the phone on a hotspot |
| A proxy application has put its proxy on the Tailscale network service | The tailnet address does not load in the browser; the Mac itself answers on `127.0.0.1` | "A proxy application and the tailnet", above: three `networksetup` commands on each Mac | The same three commands; they take effect at once |
| Tailscale connects through a relay abroad | Reachable, but slow | Check the latency line of `preshow.sh` | Carry on if a job stays under about a minute |
| The agent stops short | The screen says the agent was reminded of the last step, or that the application did it, or that the job failed | - | A reminder or the application's step needs nothing. A failed job: start it again once. Act 3 a and b do not need the agent |
| Azure refuses the photo (it refused 4 of 19 test pictures, once without a visible cause) | Three identical requests go out at once: if one or two are refused or dropped, a line on the screen says so and the picture comes from the one that answered. If all three fail, with a Bailian key present: a line on the screen, "azure: refused ... Edited by dashscope instead", and the picture comes anyway. Without one: the job fails | Keep the Bailian key in `.env.local`; rehearse with a real group photo | Start again; or switch to Bailian for the show |
| Azure refused, Bailian edited, and the picture could not be fetched (rehearsal of 2026-11-30: all three Azure requests refused a close-up portrait, Bailian answered, the download failed four times in 7 s) | The job fails with "fetching the result from ... failed" | The download is now tried seven times over 33 s and the error says what kind of failure it was; not proven against the provider. A group photo of a room passed Azure 9 times of 9 that evening: do not use a close-up of one face | Start again |
| The image provider is slow, or refuses a photo of people or a prompt | The job fails at "agent", or takes long | Rehearse with the real key and a real group photo; time it | Start again with another theme; then the recording of Act 1 |
| The edit changes faces more than the room likes | - | Rehearse the themes with a real group photo and keep the ones that read well | Carry on; the point of the act is the path |
| Tracing lost the trace | The trace view says "timings measured by the demo application" | - | Say so; it is on the screen |
| Nobody at home | - | Item 8 | Recording |

## When to switch to the recording

Decide by the check, not by hope. Switch, and say that it is a recording, when:

- 30 minutes before: `preshow.sh --job` ends with `NO-GO` twice, ten minutes apart, on
  both the venue network and a hotspot. There is no other path to fall back to.
- 5 minutes before: `preshow.sh` (without `--job`) ends with `NO-GO`.
- During Act 1: the job has not finished after 90 seconds (with Azure a normal job is 25 to 35 s) (set this again once the
  provider's real timing is known), or has failed twice.
- At any time: the big screen stops updating and a reload does not bring it back.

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

Not run: a photo of real people; any image provider other than Alibaba Model Studio; any path from outside the Mac, Tailscale included; a real phone; several phones; the real image
provider; a photo of people; a full show from start to end in one go; the recorded run.
