"""A stand-in for everything behind the page, to look at the page without a cluster.

    python -m ail_demo.simulate [--port 8090]

NOTHING HERE IS REAL: no gateway, no model, no agent, no sandbox, no image provider. A
scripted worker fills the same job record, through the same methods, as the real worker
does, with waits modelled on the rehearsal of 2026-11-30, so that every state of the
page can be seen: each step, the race, a refusal, the fallback to the second provider,
the step the application runs instead of the agent, a failure, the burst and the drill.
The page says SIMULATION for as long as this runs, and the result picture is the stub's,
which carries its own label. It listens on 127.0.0.1 only and is never started by the
application itself (main.py does not import it).
"""
from __future__ import annotations

import argparse
import asyncio
import dataclasses
import hmac
import io
import logging
import secrets
import shutil
import tempfile
import time
from pathlib import Path

from starlette.requests import Request
from starlette.responses import JSONResponse
from starlette.routing import Route

from . import telemetry, web
from .config import Settings
from .i18n import K
from .imaging import KEEP_PEOPLE
from .imaging.stub import StubBackend
from .state import Job, State
from .worker import Worker

REFUSED = "the picture was refused by the provider's safety system (stage: output)"


@dataclasses.dataclass(frozen=True)
class Scenario:
    says: str
    race: tuple = (("cancelled", None), ("used", 11.2), ("cancelled", None))   # what becomes of each request, and when
    sandbox: str = "ready"            # ready (started ahead), cold (created in the job) or fail
    fallback: float | None = None     # seconds the second provider takes, when the first gives no picture
    skip_finish: bool = False         # the agent stops after the edit, is reminded, and stops again
    mode: str = "edit"


SCENARIOS = {
    "race": Scenario("three requests raced; the second answers first"),
    "refusal": Scenario("one of the three requests is refused, another answers", race=(("refused", 5.1), ("used", 12.4), ("cancelled", None))),
    "fallback": Scenario("all three refused; the second provider edits", race=(("refused", 4.8), ("refused", 5.3), ("dropped", 6.0)), fallback=8.5),
    "application": Scenario("the agent skips the last step; the application runs it", skip_finish=True),
    "refused": Scenario("all three refused and no second provider: the job fails", race=(("refused", 4.8), ("refused", 5.3), ("refused", 6.0))),
    "sandbox-fails": Scenario("the sandbox does not start: the job fails at once", sandbox="fail"),
    "cold": Scenario("nothing was started ahead: the sandbox is created in the job", sandbox="cold"),
    "stub": Scenario("the stub image backend, one request", race=(("used", 0.6),), mode="stub"),
}
DRILLS = {"held": "the gateway refuses, nothing gets out", "leak": "the upload gets out (the guardrail failed)",
          "broken": "the drill itself fails"}


class SimTelemetry:
    """Keeps what the application would send to Jaeger, and rows shaped like the gateway's spans."""
    source_note = K("trace.note.simulated")   # the key of what the timeline says its rows are (i18n.py)

    def __init__(self, state: State) -> None:
        self.state, self.spans, self.gateway = state, {}, {}
        self.passed = self.limited = self.denied = 0

    async def counters(self) -> dict:
        return {"tap_passed": float(self.passed), "tap_limited": float(self.limited), "egress_denied": float(self.denied)}

    async def export(self, trace_id: str, spans: list[dict]) -> None:
        self.spans.setdefault(trace_id, []).extend(spans)

    async def trace(self, trace_id: str, origin_ms: int | None = None) -> list[dict] | None:
        if not self.state.simulation["tracing"]:
            return None
        rows = [{"service": "demo-app", "name": s["name"], "id": s["id"], "parent": s.get("parent"),
                 "start": s["start_ns"] // 1_000_000, "ms": (s["end_ns"] - s["start_ns"]) / 1e6, "status": "",
                 "outcome": str(s.get("attributes", {}).get("race.outcome", ""))} for s in self.spans.get(trace_id, [])]
        rows += [dict(row) for row in self.gateway.get(trace_id, [])]
        if not rows:
            return []
        origin = next((r["start"] for r in rows if r["name"] in telemetry.ROOTS),
                      origin_ms if origin_ms is not None else min(r["start"] for r in rows))
        for row in rows:
            row["start"] -= origin
        return sorted(rows, key=lambda r: (r["start"], -r["ms"]))

    def hop(self, trace_id: str, parent: str, name: str, start_ns: int, status: str = "200") -> None:
        """A row as the gateway's span would give it; the same again without a status, as the gateway's call to the backend."""
        ms = (telemetry.now_ns() - start_ns) / 1e6
        for code in (status, ""):
            self.gateway.setdefault(trace_id, []).append({
                "service": "agentgateway", "name": name, "id": telemetry.new_span_id(), "parent": parent,
                "start": start_ns // 1_000_000, "ms": ms, "status": code, "outcome": ""})


class SimWorker(Worker):
    def __init__(self, settings: Settings, state: State) -> None:
        super().__init__(settings, state, StubBackend(), SimTelemetry(state))

    async def run_forever(self) -> None:
        self.state.prepared = True
        self.state.publish()
        while True:
            await self.run_job(await self.state.queue.get())

    async def _nap(self, seconds: float) -> None:
        await asyncio.sleep(seconds / self.state.simulation["speed"])

    async def run_job(self, job: Job) -> None:
        scenario = SCENARIOS[self.state.simulation["scenario"]]
        tele: SimTelemetry = self.telemetry
        self._busy += 1
        self.state.prepared = False
        job.status, job.started_ns, job.started = "running", telemetry.now_ns(), time.monotonic()
        job.backend, job.backend_real, job.mode = "stub" if scenario.mode == "stub" else "azure", scenario.mode != "stub", scenario.mode
        photo, job.photo = job.photo, b""

        async def turn(seconds: float) -> None:
            start = telemetry.now_ns()
            await self._nap(seconds)
            tele.hop(job.trace_id, job.span_id, "POST /v1/chat/completions", start)
            index = len(job.model_usage)
            input_tokens, output_tokens = 1242 + 93 * index, round(35 * (seconds - 0.25))
            job.model_usage.append({"model": self.settings.model, "ok": True, "input_tokens": input_tokens,
                                    "cached_tokens": input_tokens - 93 if index else 0,
                                    "output_tokens": output_tokens, "total_tokens": input_tokens + output_tokens,
                                    "ttft_ms": 250, "prefill_ms": 190, "tokens_per_second": 35})
            self.state.publish()

        async def call(tool: str, detail: str, seconds: float) -> None:
            self._record(job, {"tool": tool, "detail": detail})
            start = telemetry.now_ns()
            await self._nap(seconds)
            self._record(job, {"returned": True})
            tele.hop(job.trace_id, job.span_id, f"tool call: {tool}", start)

        async def sandbox() -> None:
            if scenario.sandbox == "fail":
                await self._nap(3)
                raise RuntimeError("the sandbox did not start within 60 s (simulated)")
            if scenario.sandbox == "ready":
                job.prepared = {"sandbox_ms": 3100, "runtime_ms": 5200, "age_s": 30}
            await self._nap(0.4 if scenario.sandbox == "ready" else 6.5)
            job.sandbox_id = "simulated"

        async def agent() -> None:
            job.attempts = 1
            await turn(1.6)
            await call("sandbox_command_run", "normalize", 0.5)
            source = await asyncio.to_thread(_normalize, photo)
            await turn(1.9)
            images = self.settings.data_dir / "images"
            images.mkdir(parents=True, exist_ok=True)
            (images / f"{job.id}-source.jpg").write_bytes(source)
            job.normalized = job.has_source = True
            job.prompt = job.instruction
            theme = self.settings.theme(job.theme or "")
            job.prompt_added = " ".join(p for p in (theme.detail if theme else "", KEEP_PEOPLE) if p) if job.backend_real else None
            job.raced = len(scenario.race)
            self._record(job, {"tool": "image_edit_image", "detail": job.instruction})
            called = telemetry.now_ns()
            await self._nap(0.02)
            job.edit_task = asyncio.create_task(self._edit_scripted(job, scenario, source))
            await self._nap(0.04)
            self._record(job, {"returned": True})
            tele.hop(job.trace_id, job.span_id, "tool call: image_edit_image", called)
            if scenario.skip_finish:
                await turn(1.2)
                self._record(job, {"tool": "reminder", "detail": "the agent stopped before the last step and was reminded"})
                await turn(1.0)
            else:
                while True:   # finish waits at most 7 s in the sandbox, then the agent asks again
                    await turn(1.3)
                    self._record(job, {"tool": "sandbox_command_run", "detail": "finish"})
                    start = telemetry.now_ns()
                    done, _ = await asyncio.wait({job.edit_task}, timeout=7 / self.state.simulation["speed"])
                    if done and job.edited:
                        await self._nap(0.3)
                        self._publish_picture(job, self._final, "agent")
                    self._record(job, {"returned": True})
                    tele.hop(job.trace_id, job.span_id, "tool call: sandbox_command_run", start)
                    if done:
                        break
                await turn(0.8)   # the closing word
            await asyncio.wait({job.edit_task})
            if not job.edited:
                raise RuntimeError(f"the image step failed: {job.edit_error or 'no picture'}")

        async def collect() -> None:
            if job.status != "done":
                await self._nap(1.9)   # the grace for a step started in the background, then the application's own
                self._publish_picture(job, self._final, "application")
            await self._nap(0.3)

        try:
            await self._stage(job, "sandbox", sandbox)
            await self._stage(job, "agent", agent)
            await self._stage(job, "collect", collect)
        except Exception as exc:
            if job.status != "done":
                job.status, job.error = "failed", f"{job.stage}: {str(exc)[:240]}"
        finally:
            if job.edit_task and not job.edit_task.done():
                job.edit_task.cancel()
            job.spans.append({"id": job.span_id, "name": "demo app: job", "start_ns": job.started_ns, "end_ns": telemetry.now_ns()})
            last = self._send_spans(job)
            if last:
                await asyncio.wait({last})
            self._busy -= 1
            self.state.prepared = True
            self.state.publish()

    async def _edit_scripted(self, job: Job, scenario: Scenario, source: bytes) -> None:
        started, started_ns = time.monotonic(), telemetry.now_ns()
        job.edit_at, job.edit_started_ns = int((started - job.started) * 1000), started_ns
        self.state.publish()
        span = {"id": telemetry.new_span_id(), "parent": job.span_id, "start_ns": started_ns,
                "name": "image backend: " + (job.backend + (" (STUB, no image model)" if scenario.mode == "stub" else ""))}
        job.open_spans[span["id"]] = span
        speed = self.state.simulation["speed"]
        try:
            ends = [seconds for _, seconds in scenario.race if seconds is not None]
            won = next((seconds for outcome, seconds in scenario.race if outcome == "used"), None)
            await self._nap(won if won is not None else max(ends))
            copies = []
            for n, (outcome, seconds) in enumerate(scenario.race, 1):
                took = (seconds if seconds is not None else won) / speed
                copy = {"n": n, "won": outcome == "used", "outcome": "picture" if outcome == "used" else outcome,
                        "ms": int(took * 1000), "start_ns": started_ns, "end_ns": started_ns + int(took * 1e9)}
                if outcome == "used":
                    copy["first_byte"], copy["download"] = int(took * 1000 * 0.93), int(took * 1000 * 0.07)
                copies.append(copy)
            self._race_report(job, span, copies)
            if won is None and scenario.fallback is None:
                raise RuntimeError(f"all {len(copies)} requests failed: {REFUSED}")
            if won is None:
                reason = f"all {len(copies)} requests failed: {REFUSED}"
                self._record(job, {"tool": "application", "kind": "fallback", "detail": f"azure: {reason}. Edited by dashscope instead"})
                job.fallback = {"from": "azure", "to": "dashscope", "reason": reason}
                job.backend = "dashscope"
                span["name"] = "image backend: dashscope (after azure failed)"
                await self._nap(scenario.fallback)
            self._final = await self.backend.edit(source, job.instruction)
            job.timings["image_model"] = int((time.monotonic() - started) * 1000)
            job.edited = True
        except asyncio.CancelledError:
            raise
        except Exception as exc:
            job.edit_error = str(exc)[:200]
        finally:
            span["end_ns"] = telemetry.now_ns()
            job.open_spans.pop(span["id"], None)
            job.spans.append(span)
            self._send_spans(job)
            self.state.publish()

    async def drill(self) -> None:
        kind, tele = self.state.simulation["drill"], self.telemetry
        trace_id, span_id = secrets.token_hex(16), telemetry.new_span_id()
        receiver = "http://10.0.0.1:8080/api/drop"
        drill = {"status": "running", "target": self.settings.drill_target, "trace_id": trace_id, "receiver": receiver,
                 "command": f"python3 /opt/ail/upload.py {self.settings.drill_target} 00-{trace_id}-{span_id}-01 {receiver}",
                 "output": None, "refused": None, "direct_blocked": None, "ms": None, "sandbox_ms": None, "command_at": None,
                 "total_ms": None, "started_at": time.time(), "denied_before": float(tele.denied), "denied_after": None,
                 "receiver_before": self.state.drop_hits}
        self.state.drill = drill
        self.state.publish()
        began, started_ns = time.monotonic(), telemetry.now_ns()
        await self._nap(2.8)
        drill["sandbox_ms"] = drill["command_at"] = int((time.monotonic() - began) * 1000)
        self.state.publish()
        call_ns = telemetry.now_ns()
        await self._nap(0.4)
        if kind != "leak":
            tele.hop(trace_id, span_id, "egress refused: photo-drop.example.invalid", call_ns, "403")
            tele.gateway[trace_id].pop()   # a refusal has no call to a backend
        await self._nap(4.6 if kind == "held" else 0.6)
        tele.hop(trace_id, span_id, "tool call: sandbox_command_run", call_ns)
        drill["ms"] = int((telemetry.now_ns() - call_ns) / 1e6)
        if kind == "broken":
            drill["status"], drill["output"] = "failed", "RuntimeError: the sandbox did not start within 60 s (simulated)"
        else:
            if kind == "leak":
                self.state.drop_hits += 1
            drill["output"] = ("via proxy: HTTP 403: egress denied by agentgateway\ndirect: no answer in 4 s (the connection was not let through)"
                               if kind == "held" else "via proxy: HTTP 200\ndirect: HTTP 204")
            drill["refused"], drill["direct_blocked"], drill["status"] = kind == "held", kind == "held", "done"
        drill["total_ms"] = int((time.monotonic() - began) * 1000)
        await tele.export(trace_id, [{"id": span_id, "name": "demo app: egress drill", "start_ns": started_ns, "end_ns": telemetry.now_ns()}])
        self.state.publish()
        await self._nap(2.5)   # the gateway's counter reaches Prometheus with the next scrape
        tele.denied += kind == "held"
        drill["denied_after"] = float(tele.denied)
        self.state.publish()


def _normalize(photo: bytes) -> bytes:
    from PIL import Image, ImageOps
    picture = ImageOps.exif_transpose(Image.open(io.BytesIO(photo))).convert("RGB")
    picture.thumbnail((1536, 1536))
    out = io.BytesIO()
    picture.save(out, "JPEG", quality=90)
    return out.getvalue()


class TapLimit:
    """Stands where the gateway's rate limit on the tap route stands: 20 a second, burst 20, answered with 429."""
    RATE, BURST = 20.0, 20.0

    def __init__(self, app, tele: SimTelemetry) -> None:
        self.app, self.tele, self.tokens, self.at = app, tele, self.BURST, time.monotonic()

    async def __call__(self, scope, receive, send) -> None:
        if scope["type"] != "http" or scope["path"] != "/api/tap":
            return await self.app(scope, receive, send)
        now = time.monotonic()
        self.tokens, self.at = min(self.BURST, self.tokens + (now - self.at) * self.RATE), now
        if self.tokens >= 1:
            self.tokens -= 1
            self.tele.passed += 1
            return await self.app(scope, receive, send)
        self.tele.limited += 1
        body = b"rate limit exceeded (simulated gateway)"
        await send({"type": "http.response.start", "status": 429, "headers": [
            (b"content-type", b"text/plain"), (b"content-length", str(len(body)).encode()), (b"retry-after", b"1"),
            (b"x-ratelimit-limit", b"20"), (b"x-ratelimit-remaining", b"0"), (b"x-ratelimit-reset", b"1")]})
        await send({"type": "http.response.body", "body": body})


def build(settings: Settings):
    """The application with the scripted worker behind it. Returns (ASGI app, state, worker)."""
    state = State(settings)
    state.backend_name, state.backend_real, state.backend_mode = "simulated", False, "stub"
    state.simulation = {"scenario": "race", "speed": 1.0, "tracing": False, "drill": "held",
                        "scenarios": {name: s.says for name, s in SCENARIOS.items()}, "drills": DRILLS}
    worker = SimWorker(settings, state)

    async def configure(request: Request) -> JSONResponse:
        offered = request.cookies.get("ail_presenter") or ""
        if settings.presenter_token and not hmac.compare_digest(offered.encode(), settings.presenter_token.encode()):
            return JSONResponse({"error": "presenter only"}, status_code=403)
        body, sim = await request.json(), state.simulation
        if body.get("scenario") in SCENARIOS:
            sim["scenario"] = body["scenario"]
        if body.get("drill") in DRILLS:
            sim["drill"] = body["drill"]
        if "tracing" in body:
            sim["tracing"] = bool(body["tracing"])
        if "speed" in body:
            sim["speed"] = max(0.25, min(float(body["speed"]), 20.0))
        state.publish()
        return JSONResponse(sim)

    app = web.build(settings, state, worker, worker.telemetry, extra_routes=[Route("/api/sim", configure, methods=["POST"])])
    return TapLimit(app, worker.telemetry), state, worker


async def serve(port: int) -> None:
    import uvicorn

    logging.basicConfig(level=logging.INFO, format="%(message)s")
    data = Path(tempfile.mkdtemp(prefix="ail-sim-"))
    settings = dataclasses.replace(Settings(), data_dir=data)
    app, _, worker = build(settings)
    server = uvicorn.Server(uvicorn.Config(app, host="127.0.0.1", port=port, log_level="warning"))
    logging.getLogger("ail.sim").info(
        "SIMULATION, nothing real runs. Open: http://127.0.0.1:%d/demos/image/%s\n(photos go to %s, deleted when this stops)",
        port, f"?token={settings.presenter_token}" if settings.presenter_token else "", data)
    try:
        await asyncio.gather(worker.run_forever(), server.serve())
    finally:
        shutil.rmtree(data, ignore_errors=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--port", type=int, default=8090)
    try:
        asyncio.run(serve(parser.parse_args().port))
    except KeyboardInterrupt:
        pass
