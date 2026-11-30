"""What the presenter's page is given: the steps of a job, the notes, the timeline's rows.

No cluster, no model, no network. The last tests run whole jobs through the stand-in of
ail_demo/simulate.py, which fills a job's record through the real worker's own methods.
"""
import asyncio
import dataclasses
import io

import httpx
import pytest
from PIL import Image

from ail_demo import i18n, pipeline, simulate, telemetry, web
from ail_demo.config import Settings
from ail_demo.state import State


def jpeg(size=(64, 48)) -> bytes:
    buffer = io.BytesIO()
    Image.new("RGB", size, (200, 30, 30)).save(buffer, "JPEG")
    return buffer.getvalue()


def settings(tmp_path, **changes) -> Settings:
    return dataclasses.replace(Settings(), data_dir=tmp_path, presenter_token="secret-token", **changes)


def en(message) -> str:
    """A message as the page shows it in English (ail_demo/i18n.py)."""
    return i18n.render(message, "en")


def shown(rows: list[dict]) -> list[dict]:
    return [{**row, "component": en(row["component"]), "label": en(row["label"])} for row in rows]


def timeline(*arguments) -> list[dict]:
    return shown(telemetry.timeline(*arguments))


def states(job) -> dict:
    return {step["id"]: step["state"] for step in pipeline.steps(job)}


def call(tool, detail, at):
    return {"tool": tool, "detail": detail, "at": at, "attempt": 1}


# -- the pipeline: a step is done only when the job's record says it happened
def test_a_step_that_has_not_happened_is_not_shown_as_done(tmp_path):
    order = ["upload", "sandbox", "normalize", "prompt", "image", "finish", "result"]
    assert [s["id"] for s in pipeline.steps(None)] == order and set(states(None).values()) == {"pending"}

    job = State(settings(tmp_path)).submit("put everyone on the Moon", "space", b"p" * 2048, origin="page")
    assert states(job) == dict(zip(order, ["done"] + ["pending"] * 6))              # queued: only the upload happened
    job.status, job.stage, job.backend, job.mode = "running", "sandbox", "azure", "edit"
    assert states(job)["sandbox"] == "active" and states(job)["normalize"] == "pending"
    job.timings["sandbox"], job.stage, job.prepared = 400, "agent", {"sandbox_ms": 3100, "runtime_ms": 5200, "age_s": 9}
    seen = pipeline.steps(job)
    assert states(job) == dict(zip(order, ["done", "done", "active"] + ["pending"] * 4))
    assert "started ahead in 3.1 s" in en(seen[1]["text"]) and "agent turn" in en(seen[2]["text"]) and seen[2]["since"] == 400

    job.steps.append(call("sandbox_command_run", "normalize", 2100))
    assert states(job)["normalize"] == "active" and states(job)["prompt"] == "pending"
    job.steps[-1]["returned"] = 2540          # the harness reported that the call came back: then the agent's turn
    seen = pipeline.steps(job)
    assert (seen[2]["state"], seen[2]["ms"]) == ("done", 440) and seen[3]["state"] == "active"
    assert en(seen[3]["text"]).startswith("agent turn") and seen[3]["since"] == 2540
    job.steps.append(call("image_edit_image", "put everyone on the Moon", 4300))
    job.has_source, job.prompt, job.edit_at, job.raced = True, "put everyone on the Moon", 4300, 3
    seen = {s["id"]: s for s in pipeline.steps(job)}
    assert [seen[i]["state"] for i in order] == ["done", "done", "done", "done", "active", "active", "pending"]
    assert en(seen["finish"]["text"]).startswith("agent turn")                           # the model is deciding its next call
    assert seen["image"]["since"] == 4300 and [r["outcome"] for r in seen["image"]["requests"]] == ["running"] * 3
    assert seen["normalize"]["at"] == 2100 and seen["normalize"]["ms"] == 440

    job.steps += [call("sandbox_command_run", "finish", 6200), call("sandbox_command_run", "finish", 13900)]
    seen = {s["id"]: s for s in pipeline.steps(job)}
    assert seen["finish"]["state"] == "active" and seen["finish"]["count"] == 2 and seen["result"]["state"] == "pending"

    job.race = [{"n": 1, "outcome": "cancelled", "ms": 13000}, {"n": 2, "outcome": "used", "ms": 13000},
                {"n": 3, "outcome": "refused", "ms": 9200}]
    job.edited, job.timings["image_model"] = True, 13100
    assert states(job)["image"] == "done" and states(job)["result"] == "pending"      # edited, not yet on the page
    job.timings["picture"], job.finished_by, job.status = 19400, "agent", "done"
    seen = {s["id"]: s for s in pipeline.steps(job)}
    assert set(states(job).values()) == {"done"} and en(seen["result"]["text"]) == "picture on screen at 19.4 s"
    job.spans.append({"id": job.span_id, "name": "demo app: job"})                     # the job let go: the sandbox is gone
    assert en(pipeline.steps(job)[6]["text"]) == "picture on screen at 19.4 s; sandbox deleted"
    assert seen["finish"]["by"] is None and seen["image"]["ms"] == 13100

    (note,) = pipeline.notes(job)
    assert note["kind"] == "race" and note["tone"] == "warn"                           # a refusal is said, in plain words
    assert en(note["text"]) == ("3 identical requests raced at azure: request 2 answered first (13.0 s) and is used; "
                            "request 1 was cancelled; request 3 was refused by the provider's safety system.")


def test_the_notes_say_who_did_what(tmp_path):
    def done_job():
        job = State(settings(tmp_path)).submit("x", "space", b"p")
        job.status, job.stage, job.backend, job.mode, job.attempts = "running", "agent", "azure", "edit", 1
        job.timings["sandbox"] = 400
        job.steps += [call("sandbox_command_run", "normalize", 2000), call("image_edit_image", "x", 4000)]
        job.has_source, job.prompt, job.edit_at, job.raced = True, "x", 4000, 3
        return job

    # the application ran the last step: shown as done, and as the application's
    job = done_job()
    job.steps.append({"tool": "reminder", "detail": "reminded", "at": 9000})
    job.edited, job.status, job.finished_by, job.timings["picture"] = True, "done", "application", 15000
    finish = pipeline.steps(job)[5]
    assert (finish["state"], finish["by"], en(finish["component"])) == ("done", "application", "Demo app → sandbox")
    said = {n["kind"]: n for n in pipeline.notes(job)}
    assert en(said["application"]["text"]).startswith("The agent stopped before the last step, was reminded once and still skipped it")

    # the first provider gave no picture and the second edited
    job = done_job()
    job.race = [{"n": n, "outcome": "refused", "ms": 5000} for n in (1, 2, 3)]
    job.fallback, job.backend = {"from": "azure", "to": "dashscope", "reason": "all 3 requests failed"}, "dashscope"
    image = pipeline.steps(job)[4]
    assert image["state"] == "active" and en(image["component"]) == "Image model · dashscope" and "dashscope edits" in en(image["text"])
    said = {n["kind"]: en(n["text"]) for n in pipeline.notes(job)}
    assert said["race"] == ("3 identical requests raced at azure: none gave a picture; "
                            "requests 1, 2 and 3 were refused by the provider's safety system.")
    assert said["fallback"] == "azure gave no picture, so dashscope, the second provider, edited the photo instead."

    # every request refused and nothing behind: the job fails at the image step, and nothing after it is done
    job = done_job()
    job.steps.append(call("sandbox_command_run", "finish", 6000))
    job.edit_error, job.status = "all 3 requests failed (3 refused): the picture was refused", "failed"
    job.error, job.timings["agent"] = "agent: the image step failed: all 3 requests failed", 9000
    assert states(job) == {"upload": "done", "sandbox": "done", "normalize": "done", "prompt": "done", "image": "failed",
                           "finish": "stopped", "result": "pending"}
    assert [n["tone"] for n in pipeline.notes(job) if n["kind"] == "refusal"] == ["bad"]

    # the sandbox did not start: the job failed there, though the stage has a duration
    job = State(settings(tmp_path)).submit("x", "space", b"p")
    job.status, job.stage, job.error, job.timings["sandbox"] = "failed", "sandbox", "sandbox: did not start", 60000
    assert states(job)["sandbox"] == "failed" and set(list(states(job).values())[2:]) == {"pending"}

    # the stub and a re-imagining are named for what they are
    job = done_job()
    job.mode, job.backend = "stub", "stub"
    assert en(pipeline.notes(job)[0]["text"]).startswith("STUB image backend: no image model was called")
    assert en(pipeline.steps(job)[4]["component"]) == "Image STUB (no model)"


# -- the timeline: one row per hop, nested, the slow one and the refused ones marked
def row(id, name, start, ms, parent="root", service="demo-app", status="", outcome="", **more):
    return {"service": service, "name": name, "id": id, "parent": parent, "start": start, "ms": ms, "status": status,
            "outcome": outcome, **more}


def test_timeline_rows_are_labelled_nested_and_marked():
    gateway = dict(service="agentgateway", status="200")
    rows = [
        row("root", "demo app: job", 0, 20000, parent=None), row("sb", "demo app: sandbox", 0, 400),
        row("ag", "demo app: agent", 400, 19000), row("co", "demo app: collect", 19400, 300),
        row("m1", "model call", 500, 1600, **gateway), row("t1", "tool call: sandbox_command_run", 2100, 500, **gateway),
        row("m2", "model call", 2600, 1700, **gateway), row("t2", "tool call: image_edit_image", 4300, 50, **gateway),
        row("im", "image backend: azure", 4320, 13100),
        row("q1", "image request 1 of 3: cancelled, another had answered", 4320, 13000, parent="im", outcome="cancelled"),
        row("q2", "image request 2 of 3: answered first and is used", 4320, 13000, parent="im", outcome="used"),
        row("q2a", "image provider: upload and processing, to the first byte", 4320, 12100, parent="q2"),
        row("q2b", "image provider: download", 16420, 900, parent="q2"),
        row("q3", "image request 3 of 3: refused by the safety system", 4320, 4900, parent="im", outcome="refused"),
        row("m3", "model call", 4400, 1500, **gateway), row("t3", "tool call: sandbox_command_run", 5900, 7000, **gateway),
        row("x", "POST /api/tap", 6000, 2, service="agentgateway", status="429"),
    ]
    reported = [(2050, "normalize"), (4250, "put everyone on the Moon"), (5880, "finish")]
    out = {r["id"]: r for r in timeline(rows, reported)}
    assert list(out)[:4] == ["root", "sb", "ag", "m1"]                                  # reading order: a call under what it was made in
    assert [out[i]["depth"] for i in ("root", "sb", "ag", "m1", "t1", "im", "q2", "q2a", "co")] == [0, 1, 1, 2, 2, 2, 3, 4, 1]
    assert (out["m2"]["component"], out["m2"]["label"]) == ("Gateway → model", "agent turn 2")
    assert (out["t1"]["component"], out["t1"]["label"]) == ("Gateway → sandbox", "tool call: normalize")
    assert (out["t2"]["component"], out["t2"]["label"]) == ("Gateway → image tool", "start the edit")
    assert out["t3"]["label"] == "tool call: finish" and out["im"]["component"] == "Image model"
    assert {i: out[i]["mark"] for i in ("q1", "q2", "q3", "x", "t1")} == {
        "q1": "cancelled", "q2": "won", "q3": "refused", "x": "rate-limited", "t1": ""}
    # the slow hop: the image model, and inside it the request that was used, and inside that the provider's own work
    assert [i for i, r in out.items() if r["slowest"]] == ["im"]
    assert [i for i, r in out.items() if r["slow_part"]] == ["q2", "q2a"]
    # a tool call in the trace that the harness did not report (the application's own) keeps a general label
    extra = rows + [row("op", "tool call: sandbox_command_run", 300, 90, **gateway)]
    labels = {r["id"]: r["label"] for r in timeline(extra, reported)}
    assert (labels["op"], labels["t1"], labels["t3"]) == ("tool call: a command", "tool call: normalize", "tool call: finish")
    # without times: in order, and only when the numbers match
    assert {r["label"] for r in timeline(rows, [(None, "normalize")]) if r["id"] in ("t1", "t3")} == {"tool call: a command"}

    refused = timeline([row("d", "demo app: egress drill", 0, 8000, parent=None),
                                  row("c", "tool call: sandbox_command_run", 2800, 5000, parent="d", **gateway),
                                  row("e", "egress refused: photo-drop.example.invalid", 3200, 3, parent="d",
                                      service="agentgateway", status="403")], [(None, "the upload")])
    assert [(r["component"], r["label"], r["mark"]) for r in refused] == [
        ("Demo app", "the egress drill", ""), ("Gateway → sandbox", "tool call: the upload", ""),
        ("Gateway · egress", "upload refused", "refused")]


def test_a_trace_from_jaeger_keeps_the_status_and_the_outcome(tmp_path):
    def attr(key, value):
        return {"key": key, "value": {"stringValue" if isinstance(value, str) else "intValue": value}}

    def span(id, name, start_ms, ms, parent=None, attributes=()):
        return {"spanId": id, "name": name, "startTimeUnixNano": str(start_ms * 1_000_000), "attributes": list(attributes),
                "endTimeUnixNano": str((start_ms + ms) * 1_000_000), **({"parentSpanId": parent} if parent else {})}

    def resource(service, spans):
        return {"resource": {"attributes": [attr("service.name", service)]}, "scopeSpans": [{"spans": spans}]}

    answer = {"result": {"resourceSpans": [
        resource("demo-app", [span("root", "demo app: job", 1000, 9000),
                              span("q3", "image request 3 of 3: refused by the safety system", 3000, 4000, "root",
                                   [attr("race.outcome", "refused")])]),
        resource("agentgateway", [span("old", "initialize", 10, 5, "root"),      # the runtime's set-up, before the job
                                  span("m1", "POST", 1200, 800, "root", [attr("url.path", "/v1/chat/completions"),
                                                                         attr("http.response.status_code", 200)]),
                                  span("lim", "POST", 2500, 2, "root", [attr("url.path", "/api/jobs"),
                                                                        attr("http.response.status_code", 429)])])]}}
    tele = telemetry.Telemetry(settings(tmp_path, jaeger_url="http://jaeger.invalid"))
    tele.http = httpx.AsyncClient(transport=httpx.MockTransport(lambda request: httpx.Response(200, json=answer)))
    rows = asyncio.run(tele.trace("0" * 32))
    assert [r["id"] for r in rows] == ["root", "m1", "lim", "q3"] and rows[1]["start"] == 200
    assert {r["id"]: r["status"] for r in rows} == {"root": "", "m1": "200", "lim": "429", "q3": ""}
    assert rows[3]["outcome"] == "refused" and rows[1]["name"] == "POST /v1/chat/completions"


# -- whole jobs through the stand-in: the page's states come from the same record the real worker fills
def simulated(tmp_path, scenario, tracing=False, drill=None):
    conf = settings(tmp_path)
    app, state, worker = simulate.build(conf)
    state.simulation.update(scenario=scenario, speed=20.0, tracing=tracing, drill=drill or "held")

    async def play():
        work = asyncio.create_task(worker.run_forever())
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://demo",
                                     cookies={"ail_presenter": "secret-token"}) as client:
            if drill:
                assert (await client.post("/api/control/drill")).status_code == 200
                assert (await client.post("/api/control/drill")).status_code == 409        # one drill at a time
                seen = None
                while state.drill is None or state.drill["denied_after"] is None:
                    if state.drill and state.drill["status"] == "running" and state.drill["command_at"] is not None and seen is None:
                        seen = (await client.get(f"/api/trace/{state.drill['trace_id']}")).json()
                    await asyncio.sleep(0.02)
                return state.drill, seen, (await client.get(f"/api/trace/{state.drill['trace_id']}")).json(), None
            started = await client.post("/api/jobs", files={"photo": ("a.jpg", jpeg((640, 480)))}, data={"theme": "space"})
            assert started.status_code == 202
            job, during = state.jobs[started.json()["id"]], None
            while not any(span["name"] == "demo app: job" for span in job.spans):
                if job.edit_at is not None and during is None and job.status == "running":
                    during = (await client.get(f"/api/trace/{job.trace_id}")).json()
                await asyncio.sleep(0.02)
            picture = await client.get(f"/api/images/{job.id}.jpg")
            trace = (await client.get(f"/api/trace/{job.trace_id}")).json()
            snapshot = (await client.get("/api/state")).json()
        work.cancel()
        return snapshot, during, trace, picture

    first, during, trace, last = asyncio.run(play())
    for answer in (during, trace):     # as the page shows them in English
        if answer:
            answer["rows"], answer["note"] = shown(answer["rows"]), en(answer["note"])
    return first, during, trace, last


def test_a_simulated_job_shows_every_step_and_says_it_is_simulated(tmp_path):
    snapshot, during, trace, picture = simulated(tmp_path, "refusal")
    assert snapshot["simulation"]["scenario"] == "refusal" and snapshot["backend"]["name"] == "simulated"
    job = snapshot["job"]
    assert job["status"] == "done" and {s["state"] for s in job["pipeline"]} == {"done"}
    assert [r["outcome"] for r in job["pipeline"][4]["requests"]] == ["refused", "used", "cancelled"]
    assert "refused by the provider's safety system" in en(job["notes"][0]["text"])
    assert picture.status_code == 200 and Image.open(io.BytesIO(picture.content)).size == (640, 480)
    # without a trace store the timeline is the application's own timings, and says so
    assert trace["source"] == "application" and "not a trace (tracing is off)" in trace["note"] and not trace["running"]
    kinds = [(r["component"], r["label"]) for r in trace["rows"]]
    assert kinds[0] == ("Demo app", "the whole job") and ("Gateway → sandbox", "tool call: normalize") in kinds
    calls = [r for r in trace["rows"] if r["component"].startswith("Gateway")]
    assert len(calls) >= 3 and not any(r["instant"] for r in calls) and all(r["ms"] > 0 for r in calls)   # call to return, as the harness reported
    # while it ran: the hops under way run to now and are marked, and nothing is called the slowest yet by the page
    assert during["running"] and {r["label"] for r in during["rows"] if r["live"]} >= {"the whole job", "the agent at work", "azure"}


def test_simulated_failures_fallback_and_the_real_trace_shape(tmp_path):
    snapshot, _, trace, picture = simulated(tmp_path, "refused", tracing=True)
    job = snapshot["job"]
    assert job["status"] == "failed" and job["error"].startswith("agent: the image step failed: all 3 requests failed")
    assert [s["state"] for s in job["pipeline"]] == ["done", "done", "done", "done", "failed", "stopped", "pending"]
    assert picture.status_code == 404
    assert trace["source"] == "trace" and trace["note"].startswith("SIMULATED trace")
    turns = [r["label"] for r in trace["rows"] if r["component"] == "Gateway → model"]
    assert turns == [f"agent turn {n}" for n in range(1, len(turns) + 1)] and len(turns) >= 3
    assert sum(r["mark"] == "refused" for r in trace["rows"]) == 3

    snapshot, _, _, picture = simulated(tmp_path, "fallback")
    job = snapshot["job"]
    assert job["status"] == "done" and job["backend"] == "dashscope" and job["fallback"]["from"] == "azure"
    assert [n["kind"] for n in job["notes"]] == ["race", "fallback"] and picture.status_code == 200

    snapshot, _, _, _ = simulated(tmp_path, "application")
    finish = snapshot["job"]["pipeline"][5]
    assert (finish["state"], finish["by"]) == ("done", "application") and snapshot["job"]["finished_by"] == "application"

    snapshot, _, _, _ = simulated(tmp_path, "sandbox-fails")
    assert [s["state"] for s in snapshot["job"]["pipeline"]][:3] == ["done", "failed", "pending"]


@pytest.mark.parametrize("tracing", [False, True])
def test_the_drill_has_its_rows_with_and_without_a_trace(tmp_path, tracing):
    drill, during, trace, _ = simulated(tmp_path, "race", tracing=tracing, drill="held")
    assert drill["status"] == "done" and drill["refused"] and drill["direct_blocked"] and drill["denied_after"] == 1
    assert trace["source"] == ("trace" if tracing else "application")
    refused = [r for r in trace["rows"] if r["mark"] == "refused"]
    assert [(r["component"], r["label"], r["status"]) for r in refused] == [("Gateway · egress", "upload refused", "403")]
    assert any(r["label"] == "tool call: the upload" for r in trace["rows"])
    if not tracing:
        assert during["running"] and any(r["live"] for r in during["rows"])
