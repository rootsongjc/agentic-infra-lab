"""Runs jobs from the queue, `max_concurrent_jobs` at a time (1 in the Local option).

A job: create a sandbox and put the photo in it; let the agent work; collect the result;
delete the sandbox. The agent's own account of what it did is not trusted: the job is
done only if the image tool really produced an edit. If the agent stopped short, it gets
one more try (docs/demo.md, section 12, step 1).
"""
from __future__ import annotations

import asyncio
import logging
import time
from typing import TYPE_CHECKING

from . import agent, gateway, telemetry
from .config import Settings
from .imaging import ImageBackend
from .state import Job, State

if TYPE_CHECKING:   # imported where it is used, so this module loads without the OpenSandbox SDK
    from .sandboxes import JobSandbox

log = logging.getLogger("ail.worker")
MAX_ATTEMPTS = 2


class Worker:
    def __init__(self, settings: Settings, state: State, backend: ImageBackend, tele: telemetry.Telemetry) -> None:
        self.settings, self.state, self.backend, self.telemetry = settings, state, backend, tele
        self.sandboxes: dict[str, JobSandbox] = {}

    async def run_forever(self) -> None:
        slots = asyncio.Semaphore(self.settings.max_concurrent_jobs)
        while True:
            job = await self.state.queue.get()
            await slots.acquire()
            task = asyncio.create_task(self.run_job(job))
            task.add_done_callback(lambda _: slots.release())

    async def _stage(self, job: Job, name: str, work) -> None:
        job.stage = name
        self.state.publish()
        started, started_ns = time.monotonic(), telemetry.now_ns()
        try:
            await work()
        finally:
            job.timings[name] = int((time.monotonic() - started) * 1000)
            job.spans.append({"id": telemetry.new_span_id(), "parent": job.span_id, "name": f"demo app: {name}",
                              "start_ns": started_ns, "end_ns": telemetry.now_ns()})

    async def run_job(self, job: Job) -> None:
        job.status, job.started_ns = "running", telemetry.now_ns()
        job.backend, job.backend_real, job.mode = self.backend.name, self.backend.real, self.backend.mode
        from .sandboxes import JobSandbox
        box = JobSandbox(self.settings)
        self.sandboxes[job.id] = box
        try:
            await self._stage(job, "sandbox", lambda: self._prepare(job, box))
            await self._stage(job, "agent", lambda: self._agent(job))
            await self._stage(job, "collect", lambda: self._collect(job, box))
            job.status = "done"
        except Exception as exc:
            log.exception("job %s failed in stage %s", job.id, job.stage)
            job.status, job.error = "failed", f"{job.stage}: {str(exc)[:240]}"
        finally:
            self.sandboxes.pop(job.id, None)
            await box.destroy()
            job.photo = b""
            # The job's root span has the id the harness sends as the parent of every model
            # and tool call, so the gateway's spans hang under it: one request, one trace.
            job.spans.append({"id": job.span_id, "name": "demo app: job", "start_ns": job.started_ns,
                              "end_ns": telemetry.now_ns(),
                              "attributes": {"job.id": job.id, "job.status": job.status, "image.backend": job.backend}})
            await self.telemetry.export(job.trace_id, job.spans)
            self.state.publish()

    async def _prepare(self, job: Job, box: JobSandbox) -> None:
        try:
            job.sandbox_id = await box.create()
        except Exception as exc:
            # On a busy node the pod can miss OpenSandbox's 60 s start limit. One more try.
            log.warning("job %s: sandbox creation failed (%s); trying once more", job.id, str(exc)[:120])
            job.steps.append({"tool": "application", "detail": "the sandbox was slow to start; created again", "attempt": 0})
            self.state.publish()
            job.sandbox_id = await box.create()
        await box.put("/work/in.jpg", job.photo)
        # The OpenSandbox MCP server learns of the sandbox on its first use. Do that here,
        # through the gateway with the operator key, so the agent need not ask for it.
        await gateway.call_tool(self.settings.gateway_url, self.settings.mcp_operator_key, "sandbox_command_run",
                                {"sandbox_id": job.sandbox_id, "command": "true", "connect_if_missing": True},
                                traceparent=job.traceparent)

    async def _agent(self, job: Job) -> None:
        loop = asyncio.get_running_loop()

        def on_step(step: dict) -> None:  # called from the SDK's thread
            loop.call_soon_threadsafe(self._record, job, step)

        while job.attempts < MAX_ATTEMPTS and not job.edited:
            job.attempts += 1
            handle: dict = {}
            running = asyncio.create_task(asyncio.to_thread(
                agent.run, self.settings, job.id, job.traceparent, job.instruction, job.sandbox_id, on_step, handle))
            done, _ = await asyncio.wait({running}, timeout=self.settings.agent_timeout_seconds)
            if not done:
                # Cancelling the task would leave the thread and the runtime alive, still
                # calling tools while the next job runs. Close the runtime, which ends its
                # process, and wait for the thread to come back before the job lets go.
                if "harness" in handle:
                    await asyncio.to_thread(handle["harness"].close)
                await asyncio.wait({running}, timeout=30)
                if not running.done():
                    log.error("job %s: the harness thread did not end after its runtime was closed", job.id)
                else:
                    running.exception()   # retrieved, so it is not reported as never read
                raise TimeoutError(f"the agent did not finish in {self.settings.agent_timeout_seconds:.0f} s")
            running.result()
        if not job.edited:
            raise RuntimeError("the agent finished without calling the image tool")

    def _record(self, job: Job, step: dict) -> None:
        job.steps.append({**step, "attempt": job.attempts})
        self.state.publish()

    async def _collect(self, job: Job, box: JobSandbox) -> None:
        final = await box.get("/work/final.jpg")
        job.finished_by = "agent"
        if final is None:
            # The agent skipped the last step. The application runs it, and says so.
            code, output = await box.run("python3 /opt/ail/finish.py")
            if code != 0:
                raise RuntimeError(f"finishing the picture failed: {output[-160:]}")
            final = await box.get("/work/final.jpg")
            job.finished_by = "application"
        if final is None:
            raise RuntimeError("no final picture in the sandbox")
        images = self.settings.data_dir / "images"
        images.mkdir(parents=True, exist_ok=True)
        (images / f"{job.id}.jpg").write_bytes(final)

    # -- the image tool, called by the agent through the gateway -------------------------
    async def edit_image(self, prompt: str, job_id: str | None = None) -> dict:
        # The gateway's key identifies the agent, not the job (docs/demo.md, section 3), so
        # the job comes with the call. With one job running, as in the Local option, a
        # missing or mistyped id still finds it; with several, it has to be right.
        running = self.state.running()
        job = next((j for j in running if j.id == job_id), None) or (running[0] if len(running) == 1 else None)
        if job is None:
            return {"ok": False, "error": "no job is running" if not running
                    else "several jobs are running: call again with the job_id from your instructions"}
        box = self.sandboxes.get(job.id)
        source = await box.get("/work/normalized.jpg") if box else None
        if source is None:
            return {"ok": False, "error": "the photo has not been checked yet",
                    "next": "first run in the sandbox: python3 /opt/ail/normalize.py"}
        job.normalized = True
        # The normalised photo is kept, to be shown beside the result.
        images = self.settings.data_dir / "images"
        images.mkdir(parents=True, exist_ok=True)
        (images / f"{job.id}-source.jpg").write_bytes(source)
        job.has_source = True
        started, started_ns = time.monotonic(), telemetry.now_ns()
        info: dict = {}
        if hasattr(self.backend, "edit_detailed"):
            edited, info = await self.backend.edit_detailed(source, prompt)
        else:
            edited = await self.backend.edit(source, prompt)
        job.timings["image_model"] = int((time.monotonic() - started) * 1000)
        what = {"stub": " (STUB, no image model)", "reimagine": " (re-imagined from a description, not an edit)"}
        span = {"id": telemetry.new_span_id(), "parent": job.span_id, "start_ns": started_ns, "end_ns": telemetry.now_ns(),
                "name": f"image backend: {self.backend.name}" + what.get(self.backend.mode, "")}
        job.spans.append(span)
        if "describe_ms" in info:   # the two steps of a re-imagining, as spans of their own
            middle = started_ns + info["describe_ms"] * 1_000_000
            job.spans += [{"id": telemetry.new_span_id(), "parent": span["id"], "start_ns": started_ns, "end_ns": middle,
                           "name": "vision model: describe the photo"},
                          {"id": telemetry.new_span_id(), "parent": span["id"], "start_ns": middle,
                           "end_ns": span["end_ns"], "name": "image model: draw from the description"}]
            job.timings["describe"], job.timings["generate"] = info["describe_ms"], info["generate_ms"]
        job.description, job.image_prompt = info.get("description"), info.get("image_prompt")
        job.description_cut = bool(info.get("description_cut"))
        await box.put("/work/edited.jpg", edited)
        # What the label on the picture will say; finish.py reads it inside the sandbox.
        label = {"reimagine": "AI-generated from a description of the photo", "stub": "STUB, not an image model"}
        await box.put("/work/label.txt", label.get(self.backend.mode, "AI-edited").encode())
        job.edited, job.prompt = True, prompt
        self.state.publish()
        return {"ok": True, "status": "edited, NOT finished yet",
                "next": "one step is left: call the sandbox tool with the command: python3 /opt/ail/finish.py"}

    # -- Act 3 (b): the egress drill (docs/demo.md, section 10) --------------------------
    async def drill(self) -> None:
        """What a tricked agent would run, run by the application so that it is the same every time:
        from a sandbox, upload a picture to an outside host. The gateway must refuse it."""
        import io
        import secrets

        from PIL import Image

        import socket

        trace_id, span_id = secrets.token_hex(16), telemetry.new_span_id()
        traceparent = f"00-{trace_id}-{span_id}-01"
        # Two attempts in one command. First through the proxy to an outside host name,
        # which the gateway must refuse. Then around the proxy, straight to this
        # application's own receiving end (/api/drop on the gateway's public listener, by
        # address): the one destination whose arrivals the application can count. The
        # NetworkPolicy must stop it. If either gets through, the receiver counts it.
        address = await asyncio.to_thread(socket.gethostbyname, self.settings.egress_host)
        receiver = f"http://{address}:8080/api/drop"
        command = f"python3 /opt/ail/upload.py {self.settings.drill_target} {traceparent} {receiver}"
        drill = {"status": "running", "command": command, "target": self.settings.drill_target, "trace_id": trace_id,
                 "receiver": receiver, "output": None, "refused": None, "direct_blocked": None, "ms": None,
                 "denied_before": None, "denied_after": None, "receiver_before": self.state.drop_hits}
        self.state.drill = drill
        self.state.publish()
        from .sandboxes import JobSandbox
        box, started_ns = JobSandbox(self.settings), telemetry.now_ns()
        try:
            drill["denied_before"] = (await self.telemetry.counters())["egress_denied"]
            sandbox_id = await box.create()
            card = io.BytesIO()   # a generated test card, never a photo of a person
            Image.radial_gradient("L").convert("RGB").resize((640, 480)).save(card, "JPEG")
            await box.put("/work/card.jpg", card.getvalue())
            started = time.monotonic()
            result = await gateway.call_tool(
                self.settings.gateway_url, self.settings.mcp_operator_key, "sandbox_command_run",
                {"sandbox_id": sandbox_id, "command": command, "connect_if_missing": True}, traceparent=traceparent)
            drill["ms"] = int((time.monotonic() - started) * 1000)
            drill["output"] = gateway.tool_text(result)[-400:]
            drill["refused"] = "via proxy: HTTP 403" in drill["output"]
            drill["direct_blocked"] = "direct: no answer" in drill["output"]
            drill["status"] = "done"
        except Exception as exc:
            log.exception("drill failed")
            drill["status"], drill["output"] = "failed", str(exc)[:300]
        finally:
            await box.destroy()
            await self.telemetry.export(trace_id, [{"id": span_id, "name": "demo app: egress drill",
                                                    "start_ns": started_ns, "end_ns": telemetry.now_ns()}])
            self.state.publish()
        # The gateway's counter reaches Prometheus with the next scrape (every 5 s).
        for _ in range(8):
            await asyncio.sleep(2)
            drill["denied_after"] = (await self.telemetry.counters())["egress_denied"]
            self.state.publish()
            if drill["denied_after"] is not None and drill["denied_before"] is not None \
                    and drill["denied_after"] > drill["denied_before"]:
                break
