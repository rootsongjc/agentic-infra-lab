"""Entry point: the web application on 8080 and the `edit_image` MCP tool on 8081."""
from __future__ import annotations

import asyncio
import logging

import uvicorn
from mcp.server.mcpserver import MCPServer

from . import web
from .config import Settings
from .telemetry import Telemetry
from .imaging import make_backend
from .state import State
from .worker import Worker


def tool_app(worker: Worker):
    server = MCPServer("image", instructions="Edits the current job's photo with the image model.")

    @server.tool()
    async def edit_image(prompt: str, job_id: str = "") -> dict:
        """Edit the photo of a job with the image model.

        prompt: one precise English sentence describing the edited picture.
        job_id: the job_id from your instructions.
        The photo must have been checked in the sandbox first.
        """
        return await worker.edit_image(prompt, job_id or None)

    return server.streamable_http_app(stateless_http=True, json_response=True, host="0.0.0.0")


async def serve() -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(name)s %(levelname)s %(message)s")
    # httpx logs every request's URL at INFO; the image provider's result URLs are signed.
    logging.getLogger("httpx").setLevel(logging.WARNING)
    settings = Settings()
    backend = make_backend(settings)
    state = State(settings)
    state.backend_name, state.backend_real, state.backend_mode = backend.name, backend.real, backend.mode
    tele = Telemetry(settings)
    worker = Worker(settings, state, backend, tele)
    log = logging.getLogger("ail")
    log.info("image backend: %s, mode %s (%s)", backend.name, backend.mode,
             "real provider" if backend.real else "STUB, no image model")
    log.info("jobs at once: %d; audience uploads: %s; tracing: %s", settings.max_concurrent_jobs,
             settings.audience_uploads, "on" if settings.jaeger_url else "off")
    servers = [uvicorn.Server(uvicorn.Config(web.build(settings, state, worker, tele), host="0.0.0.0", port=8080, log_level="warning")),
               uvicorn.Server(uvicorn.Config(tool_app(worker), host="0.0.0.0", port=8081, log_level="warning"))]
    await asyncio.gather(worker.run_forever(), *(s.serve() for s in servers))


if __name__ == "__main__":
    asyncio.run(serve())
