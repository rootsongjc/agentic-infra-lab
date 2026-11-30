"""What the page shows of a job: the steps of its path, and the notes that say what else happened.

Both are read off the job's own record, which the worker fills as things happen (the
stage it is in, the tool calls the harness reported, when the image model was started,
what became of each raced request, who ran the last step). Nothing here is timed or
animated: a step is `done` only when the record says it happened, and `pending` until
then. The page draws what it is given.

States of a step:
  pending  it has not happened
  active   it is under way (`since`: milliseconds into the job, where that is known)
  done     it happened (`by` says so when the application ran it instead of the agent)
  failed   the job failed here
  stopped  it was under way when the job failed somewhere else
"""
from __future__ import annotations

from .state import Job

OUTCOMES = {"used": "answered first and is used", "picture": "answered too, not used", "cancelled": "was cancelled",
            "refused": "was refused by the provider's safety system", "dropped": "lost its connection",
            "failed": "failed", "running": "running"}


def _seconds(ms: float) -> str:
    return f"{ms / 1000:.1f} s"


def _short(text: str, limit: int = 110) -> str:
    return text if len(text) <= limit else text[: limit - 1].rstrip() + "…"


def steps(job: Job | None) -> list[dict]:
    """The seven steps of a job's path, in order. Without a job: all pending."""
    def step(id: str, component: str, title: str, text: str) -> dict:
        return {"id": id, "component": component, "title": title, "text": text, "state": "pending",
                "ms": None, "at": None, "since": None, "by": None, "requests": None, "count": 1}

    upload = step("upload", "Browser → gateway", "Photo upload", "the photo goes to the demo app")
    sandbox = step("sandbox", "OpenSandbox · gVisor", "Sandbox", "one sandbox for this job; the photo is placed in it")
    normalize = step("normalize", "Agent → gateway → sandbox", "Check the photo",
                     "tool call: normalize (decode, drop metadata, scale)")
    prompt = step("prompt", "Agent → gateway → image tool", "Write the prompt",
                  "tool call: start the edit; it answers at once")
    image = step("image", "Image model", "Image model", "edits the photo while the agent goes on")
    finish = step("finish", "Agent → gateway → sandbox", "Label the picture",
                  "tool call: finish (waits for the edit, labels it)")
    result = step("result", "Demo app → this page", "Result", "the picture is shown; the sandbox is deleted")
    out = [upload, sandbox, normalize, prompt, image, finish, result]
    if job is None:
        return out

    running = job.status == "running"
    failed_stage = (job.error or "").split(":", 1)[0] if job.status == "failed" else None
    calls = [s for s in job.steps if s.get("tool") in ("sandbox_command_run", "image_edit_image")]
    last = calls[-1] if calls else None
    in_agent = running and job.stage == "agent" and "agent" not in job.timings

    upload["state"] = "done"
    upload["ms"] = job.upload_ms
    size = f"{max(1, round(job.upload_bytes / 1024))} kB"
    upload["text"] = f"{size} accepted by the demo app" if job.origin == "page" else f"{size}, set by a presenter control"

    ahead = job.prepared
    if "sandbox" in job.timings and failed_stage != "sandbox":
        sandbox["state"], sandbox["ms"] = "done", job.timings["sandbox"]
        sandbox["text"] = (f"was ready (started ahead in {_seconds(ahead['sandbox_ms'])}); photo placed in it" if ahead
                           else "created for this job; photo placed in it")
    elif failed_stage == "sandbox":
        sandbox["state"], sandbox["ms"] = "failed", job.timings.get("sandbox")
    elif job.stage == "sandbox":
        sandbox["state"], sandbox["since"] = "active", 0
        sandbox["text"] = "taking a sandbox and placing the photo in it"

    def agent_step(target: dict, mine: list[dict], settled: bool, waiting: str) -> None:
        """A tool call of the agent: active from the call until something later shows it came back."""
        if not mine:
            return
        target["at"], target["count"] = mine[0].get("at"), len(mine)
        back = mine[-1].get("returned")
        if len(mine) == 1 and back is not None and mine[0].get("at") is not None:
            target["ms"] = back - mine[0]["at"]       # the harness reported the call and its return
        if settled or back is not None or mine[-1] is not last or not in_agent:
            target["state"] = "done" if settled or back is not None or job.status != "failed" or mine[-1] is not last else "stopped"
        else:
            target["state"], target["since"], target["text"] = "active", mine[-1].get("at"), waiting

    normalized = [s for s in calls if s["tool"] == "sandbox_command_run" and "normalize" in s.get("detail", "")]
    prompted = [s for s in calls if s["tool"] == "image_edit_image"]
    finished = [s for s in calls if s["tool"] == "sandbox_command_run" and "finish" in s.get("detail", "")]
    agent_step(normalize, normalized, job.has_source, "running in the sandbox: normalize")
    agent_step(prompt, prompted, job.edit_at is not None, "the image tool is answering")
    if job.prompt:
        prompt["text"] = f"“{_short(job.prompt, 80)}”"
    if prompted and job.edit_at is None and prompt["state"] == "done":
        prompt["state"] = "stopped"   # the tool was called and did not start an edit

    # The agent's turn: the model is deciding its next call. Shown on the next step it has not made.
    if in_agent and (last is None or all(s["state"] != "active" for s in (normalize, prompt, finish))):
        for target, mine in ((normalize, normalized), (prompt, prompted), (finish, finished)):
            if not mine:
                target["state"] = "active"
                target["since"] = (last.get("returned") or last.get("at")) if last else job.timings.get("sandbox")
                target["text"] = "agent turn: the small model decides, through the gateway"
                break

    name = job.backend or "?"
    image["component"] = {"stub": "Image STUB (no model)"}.get(job.mode, f"Image model · {name}")
    if job.edit_at is not None:
        image["at"] = job.edit_at
        racing = f"{job.raced} identical requests race" if job.raced > 1 else "one request, beside the agent"
        if job.mode == "stub":
            racing = "a local placeholder, no image model"
        elif job.mode == "reimagine":
            racing = "a new picture from a description, not an edit"
        if job.fallback:
            racing = f"{job.fallback['from']} failed: {job.fallback['to']} edits"
        image["text"] = racing
        if job.race:
            image["requests"] = [{"n": r["n"], "outcome": r["outcome"], "ms": r["ms"]} for r in job.race]
        elif job.raced > 1:
            image["requests"] = [{"n": n, "outcome": "running", "ms": None} for n in range(1, job.raced + 1)]
        if job.edited:
            image["state"], image["ms"] = "done", job.timings.get("image_model")
        elif job.edit_error:
            image["state"], image["text"] = "failed", _short(job.edit_error)
        elif running:
            image["state"], image["since"] = "active", job.edit_at
        else:
            image["state"] = "stopped"

    picture = job.timings.get("picture")
    if picture is not None and job.finished_by == "application":
        finish.update(state="done", by="application", component="Demo app → sandbox", at=picture,
                      text="the agent skipped this step; the application ran it")
    elif finished:
        finish["at"], finish["count"] = finished[0].get("at"), len(finished)
        if picture is not None:
            finish["state"] = "done"
        elif running:
            finish["state"], finish["since"] = "active", finished[-1].get("at")
            finish["text"] = "waits in the sandbox for the edited picture"
        else:
            finish["state"] = "stopped"
        if len(finished) > 1:
            finish["text"] += f" (asked {len(finished)} times)"

    if job.status == "done":
        result["state"], result["at"] = "done", picture
        # The job's own span ends after the sandbox is deleted: only then is that said.
        ended = any(span.get("id") == job.span_id for span in job.spans)
        result["text"] = f"picture on screen at {_seconds(picture)}" + ("; sandbox deleted" if ended else "")
    elif failed_stage == "collect":
        result["state"] = "failed"
    elif running and job.stage == "collect":
        result["state"], result["text"] = "active", "collecting the picture from the sandbox"

    if job.status == "failed":
        # Whatever was under way when the job failed did not finish; where it failed is said once.
        named = any(s["state"] == "failed" for s in out)
        for s in out:
            if s["state"] == "active":
                s["state"] = "stopped" if named else "failed"
                named = True
    return out


def notes(job: Job | None) -> list[dict]:
    """What else happened, in plain words. `tone`: info, warn or bad."""
    if job is None:
        return []
    out: list[dict] = []

    def say(kind: str, tone: str, text: str) -> None:
        out.append({"kind": kind, "tone": tone, "text": text})

    if job.status in ("running", "done", "failed") and job.backend:
        if job.mode == "stub":
            say("stub", "warn", "STUB image backend: no image model was called. The picture is a local placeholder transformation.")
        elif job.mode == "reimagine":
            say("reimagine", "warn", "Re-imagined, not edited: a vision model described the photo in words and an image model "
                                     "drew a NEW picture from that description. The people in it are invented.")
    first = job.fallback["from"] if job.fallback else job.backend
    if job.race and len(job.race) > 1:
        # One sentence: who won and when, then what became of the others. A refusal is named as one.
        winner = next((r for r in job.race if r["outcome"] == "used"), None)
        others = []
        for outcome in dict.fromkeys(r["outcome"] for r in job.race if r is not winner):   # requests that ended alike, together
            same = [str(r["n"]) for r in job.race if r is not winner and r["outcome"] == outcome]
            said = OUTCOMES.get(outcome, outcome)
            others.append(f"request {same[0]} {said}" if len(same) == 1 else
                          f"requests {', '.join(same[:-1])} and {same[-1]} {said.replace('was ', 'were ').replace('its connection', 'their connections')}")
        refused = any(r["outcome"] == "refused" for r in job.race)
        say("race", "warn" if refused or not winner else "info",
            f"{len(job.race)} identical requests raced at {first}: "
            + (f"request {winner['n']} answered first ({_seconds(winner['ms'])}) and is used; " if winner else "none gave a picture; ")
            + "; ".join(others) + ".")
    elif job.raced > 1 and job.edit_at is not None and not job.edit_error and not job.edited:
        say("race", "info", f"{job.raced} identical requests are racing at {first}; the first picture that comes back is used.")
    if job.fallback:
        why = "" if job.race and len(job.race) > 1 else f" ({_short(job.fallback['reason'], 120)})"   # the race note has said why
        say("fallback", "warn", f"{job.fallback['from']} gave no picture{why}, so {job.fallback['to']}, the second provider, "
                                "edited the photo instead.")
    elif job.edit_error and not job.edited:
        refused = "refused" in job.edit_error
        say("refusal" if refused else "image", "bad",
            ("The image provider refused the picture: " if refused else "The image step failed: ") + _short(job.edit_error, 160))
    reminded = any(s.get("tool") == "reminder" for s in job.steps)
    if job.finished_by == "application":
        say("application", "warn", ("The agent stopped before the last step, was reminded once and still skipped it; "
                                    if reminded else "The agent skipped the last step; ")
            + "the application ran it and labelled the picture.")
    elif reminded:
        say("reminder", "warn", "The agent stopped before the last step and was reminded once; then it ran the step itself.")
    if job.attempts > 1:
        say("attempts", "warn", f"The agent needed {job.attempts} attempts.")
    for s in job.steps:
        if s.get("tool") == "application" and s.get("kind") not in ("race", "fallback"):
            say("application-step", "warn", f"The application: {_short(s.get('detail', ''), 160)}.")
    return out
