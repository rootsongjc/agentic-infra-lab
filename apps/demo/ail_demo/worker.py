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

from . import agent, gateway
from .config import Settings
from .imaging import ImageBackend
from .state import Job, State

if TYPE_CHECKING:   # imported where it is used, so this module loads without the OpenSandbox SDK
    from .sandboxes import JobSandbox

log = logging.getLogger("ail.worker")
MAX_ATTEMPTS = 2


class Worker:
    def __init__(self, settings: Settings, state: State, backend: ImageBackend) -> None:
        self.settings, self.state, self.backend = settings, state, backend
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
        started = time.monotonic()
        try:
            await work()
        finally:
            job.timings[name] = int((time.monotonic() - started) * 1000)

    async def run_job(self, job: Job) -> None:
        job.status = "running"
        job.backend, job.backend_real = self.backend.name, self.backend.real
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
            self.state.publish()

    async def _prepare(self, job: Job, box: JobSandbox) -> None:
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
        started = time.monotonic()
        edited = await self.backend.edit(source, prompt)
        job.timings["image_model"] = int((time.monotonic() - started) * 1000)
        await box.put("/work/edited.jpg", edited)
        job.edited, job.prompt = True, prompt
        self.state.publish()
        return {"ok": True, "status": "edited, NOT finished yet",
                "next": "one step is left: call the sandbox tool with the command: python3 /opt/ail/finish.py"}
