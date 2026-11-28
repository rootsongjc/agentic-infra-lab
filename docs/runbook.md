# Runbook: the reduced live demo, run from a Mac at home

For the AAIF Beijing Meetup, 2026-12-12, 13:30. The owner decided on 2026-11-28 that the
demo runs on the Mac Mini, which stays at his home, and that he drives it from his
MacBook at the venue. This page is how to run it that way, what can go wrong, and when
to stop and play the recording. Bring-up itself is in [`local.md`](local.md).

**Status of this page.** Everything in "What was run" was run on the Mac Mini on
localhost. **Nothing here was run over a network path from outside the Mac**: no tunnel,
no Tailscale route, no phone. Creating any of those is the owner's step, listed under
"What the owner has to approve or do".

## The show, reduced

| | What the room sees | What the presenter does | Observed on the Mac Mini |
| --- | --- | --- | --- |
| Before | - | `make demo PROFILE=local` at home; `hack/preshow.sh` from the MacBook | Check: about 3 s; with `--job`, 25 s |
| Act 1 | Vote bars, then the job's steps, then the picture | Phone: take the room photo, open the vote, close it, start. Or skip the vote and start with a theme | Upload to result: 14 to 29 s, with the stub backend |
| Act 3 a | Passed and rejected counters | Screen key `3`; the room (or the presenter's phone) taps | 200 requests at once: 40 passed, 160 answered 429 |
| Act 3 b | The command, the gateway's `403`, its counter going up, a second attempt around the proxy that gets no connection, the receiver at 0 | Phone: "Start the egress drill" | Refused at once; the attempt around the proxy gives up after 4 s; counter on screen after the next scrape, at most about 5 s |
| Act 3 c | A waterfall of the last job | Screen key `4` (`d` shows the drill's trace, `j` the job's) | 13 rows out of the trace's 41 spans |

Cut, and said on a slide instead: audience concurrency (Act 2), GPU sharing, memory.
The stage camera is dropped: the Mac with the cluster is not in the room. The room photo
comes from the presenter's phone, which is the camera fallback the design already had.

Not real yet: **the image model is a stub** until a provider and key are configured. The
screen and the picture both say so. A show with the stub is not a show of image editing.

## Reaching it from the venue

Three things at the venue must reach one HTTP port on the Mac at home: the MacBook's
browser (big screen), the presenter's phone (room photo and controls), and, only if the
room takes part, audience phones (vote, tap).

What is known, read without changing anything on the Mac (2026-11-28):

- Tailscale is installed and running. Its network has this Mac, a MacBook (online, with
  a direct connection at the time) and an iPhone (offline at the time). A `tailscale
  serve` entry already exists for another service, limited to the tailnet.
- `cloudflared` is installed; two instances were running for other things.
- The home line is China Unicom in Beijing. Whether its address is public or behind
  carrier NAT, and its uplink speed, were not measured.
- The Mac does not sleep (`sleep 0`), and does **not** restart by itself after a power
  cut (`autorestart 0`).
- The demo's entry (`make demo`) listens on 127.0.0.1 only unless told otherwise.

| Option | Who can reach it | What it needs | Trade-off |
| --- | --- | --- | --- |
| **A. Tailscale, presenter's devices only** | The MacBook and the presenter's phone | One `tailscale serve` entry on the Mac (tailnet only). Nothing public | No audience phones. No public exposure, no new account, no DNS. Depends on Tailscale connecting from the venue's network |
| B. A public URL through a tunnel, added to A | Anyone with the URL | A tunnel from the Mac (Cloudflare Tunnel, Tailscale Funnel, or frp to a server in mainland China) | The audience can vote and tap. The entry is on the internet: the presenter token, the rate limits and the upload cap are what stand in front of the home Mac. Whether the tunnel's domain loads on mainland mobile networks is **not verified** for any of the three |
| C. Port forward on the home router | Anyone | A public address at home and a router rule | No third party, but the home address is published and there is no TLS. Not recommended |

**Recommendation: A, and make it the plan, not the fallback.** In the reduced demo the
presenter can upload the photo, pick the theme and tap himself, and the room watches.
That removes the public entry entirely, and with it the largest unknown (does the URL
load on a phone in the room) and the largest exposure (a home machine on the internet).
Act 3 a still works from one phone: the limit is 20 a second with a burst of 20, and the
drill's flood can also be sent from the MacBook.

**If the room should take part (B):** keep A for the big screen and the presenter's
phone, and add the public URL for audience phones only. Then:

- Decide the tunnel by testing it from a phone on mobile data, not on the home Wi-Fi.
  A server in mainland China with frp is the only one of the three whose reachability
  does not depend on a foreign domain; it needs that server.
- Uploads stay presenter-only (`AIL_AUDIENCE_UPLOADS` off, the default), so a stranger
  with the URL can vote and tap and nothing else.
- Close the tunnel when the talk ends.

What exposure rests on, already in place and checked by tests or by a run:

| Protection | Where | Checked |
| --- | --- | --- |
| Presenter controls and the big screen need a token; a wrong or missing one gets 403 | Demo application | Unit test; by hand |
| Uploads: presenter only by default, 8 MB at most, JPEG, PNG or WebP only | Demo application | Unit test |
| Tap route: 20 requests a second, burst 20, for everyone together | Gateway | Run: 40 of 200 passed |
| New jobs: 30 a minute | Gateway | Applied; not exercised |
| Everything else on the public listener: 100 requests a second | Gateway | Applied; not exercised |
| Model, tools and Jaeger are not on the public listener | Gateway | Probed earlier (`compatibility.md`, N23) |
| Queue: one job at a time, 30 waiting at most | Demo application | Unit test |

Not in place: TLS on the entry itself (a tunnel or `tailscale serve` provides it), any
protection against a flood of connections below HTTP, and a way to rotate the token
without a redeploy.

Photo size and delay: the phone page scales the photo to 1536 px and re-encodes it, so
an upload is a few hundred kilobytes (estimate; not measured on a phone). The result
picture was about 200 kB. Latency over the path was not measured.

## What the owner has to approve or do

Nothing below was done. Each is a change to how this Mac is reached or kept running.

1. **Choose A or B.** With A, nothing is ever public.
2. **For A:** on the Mac at home, with the demo's entry running,
   `tailscale serve --bg --https=8444 http://127.0.0.1:8088` (8443 is taken by another
   service), and open `https://<this Mac's tailnet name>:8444/screen?token=...` on the
   MacBook. Make sure the iPhone is in the tailnet and online.
3. **For B:** pick and create the tunnel; it should point at `http://127.0.0.1:8088`.
4. **Test from outside before 2026-12-05:** MacBook and phone on a phone hotspot, not on
   the home network: `hack/preshow.sh <URL> --job`, then one full Act 1 by hand.
5. **Power and restart:** decide whether to set the Mac to restart after a power cut
   (`sudo pmset autorestart 1`) and whether OrbStack starts at login. Without them, a
   power cut at home ends the live demo.
6. **A quiet Mac:** stop other work on it for the show. With its usual workload the
   stack stalled once (`local.md`, "Observed").
7. **The image provider and key**, or the show runs the stub.
8. Someone who can be phoned at home, or the acceptance that nobody is.

## Before the show

The day before, at home:

- [ ] `make provision bootstrap deploy verify PROFILE=local TRACING=on`. Allow 15 minutes.
- [ ] `make demo PROFILE=local` in a terminal that stays open (`tmux`, or `caffeinate -i`).
- [ ] Act 1 three times, each theme. Note the times.
- [ ] The drill, and the tap from the presenter's phone.
- [ ] Record one complete run of both screens. This is the fallback.

At the venue, from the MacBook, 30 minutes before and again 5 minutes before:

```sh
AIL_PRESENTER_TOKEN=<token> hack/preshow.sh https://<the demo's address> --job
```

It prints one line per check and ends with `GO` or `NO-GO`: reachable, the model through
the gateway, the sandbox server, the tool endpoint, the gateway counters, whether the
image backend is real, whether tracing is on, and with `--job` one stage job with a test
card. It needs `curl` and `python3` and nothing from this repository's `.out/`.

## What can go wrong

| Risk | Sign | Before | During |
| --- | --- | --- | --- |
| Home internet down | `preshow.sh`: not reachable | Nothing can be done from the venue | Recording |
| Power cut at home | Same | Item 5 above; a UPS if there is one | Recording |
| The Mac restarted or OrbStack stopped | Not reachable, or `model`/`sandbox` FAIL | Run `preshow.sh` early enough to phone home | Recording, unless someone at home runs `make demo` (and `make bootstrap deploy` if the machine is gone: 10 minutes) |
| The Mac under memory pressure | A job fails at "sandbox", or takes over a minute; `preshow.sh --job` takes much longer than the day before | **The risk seen most often.** Twice the stack stalled and K3s restarted, both times within minutes of a fresh deploy on a Mac that was swapping; once half the jobs failed at sandbox creation (`local.md`, "Observed"). Stop other work on the Mac; bring the stack up the day before and leave it | One retry, then recording |
| The venue's network blocks the path | Not reachable from the venue Wi-Fi, reachable from a hotspot | Test on venue Wi-Fi on arrival | The MacBook on the phone's hotspot |
| Tailscale connects through a relay abroad | Reachable, but slow | Check the latency line of `preshow.sh` | Carry on if a job stays under about a minute |
| The agent stops short | The screen says the job failed, or that the application did the last step | - | Start the job again once. Act 3 a and b do not need the agent |
| The image provider is slow or refuses a photo of people | The job fails at "agent", or takes long | Rehearse with the real provider and a real group photo | Start again with another theme; then the recording of Act 1 |
| Tracing lost the trace | The trace view says "timings measured by the demo application" | - | Say so; it is on the screen |
| Nobody at home | - | Item 8 | Recording |

## When to switch to the recording

Decide by the check, not by hope. Switch, and say that it is a recording, when:

- 30 minutes before: `preshow.sh --job` ends with `NO-GO` twice, ten minutes apart, on
  both the venue network and a hotspot.
- 5 minutes before: `preshow.sh` (without `--job`) ends with `NO-GO`.
- During Act 1: the job has not finished after 90 seconds, or has failed twice.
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

Not run: any path from outside the Mac; a real phone; several phones; the real image
provider; a photo of people; a full show from start to end in one go; the recorded run.
