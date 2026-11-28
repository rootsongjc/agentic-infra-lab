"""One sandbox per job, through the OpenSandbox SDK (docs/demo.md, section 3).

Creating, filling and deleting sandboxes is the application's work, not a tool call.
Every sandbox gets the gateway's egress listener as its HTTP proxy, by address, because
sandboxes have no DNS.
"""
from __future__ import annotations

import asyncio
import socket
from datetime import timedelta

from opensandbox import Sandbox
from opensandbox.config import ConnectionConfig

from .config import Settings

RETRIES = 8  # a command right after create can fail (docs/compatibility.md, M8)


class JobSandbox:
    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self.sandbox: Sandbox | None = None

    @property
    def id(self) -> str:
        assert self.sandbox is not None
        return self.sandbox.id

    async def create(self) -> str:
        address = await asyncio.to_thread(socket.gethostbyname, self.settings.egress_host)
        proxy = f"http://{address}:3128"
        config = ConnectionConfig(api_key=self.settings.sandbox_api_key, domain=self.settings.sandbox_domain,
                                  use_server_proxy=True, request_timeout=timedelta(seconds=120))
        self.sandbox = await Sandbox.create(
            self.settings.sandbox_image, entrypoint=["sleep", "900"],
            env={"http_proxy": proxy, "https_proxy": proxy, "HTTP_PROXY": proxy, "HTTPS_PROXY": proxy},
            resource={"cpu": "1", "memory": "512Mi"}, timeout=timedelta(minutes=10),
            ready_timeout=timedelta(seconds=120), connection_config=config)
        return self.sandbox.id

    async def _retry(self, call):
        last: Exception | None = None
        for _ in range(RETRIES):
            try:
                return await call()
            except Exception as exc:
                last = exc
                await asyncio.sleep(1.5)
        raise RuntimeError(f"sandbox not reachable: {last}")

    async def put(self, path: str, data: bytes) -> None:
        await self._retry(lambda: self.sandbox.files.write_file(path, data))

    async def get(self, path: str) -> bytes | None:
        try:
            return await self.sandbox.files.read_bytes(path)
        except Exception:
            return None

    async def run(self, command: str) -> tuple[int, str]:
        execution = await self._retry(lambda: self.sandbox.commands.run(command))
        text = "\n".join(m.text for m in execution.logs.stdout + execution.logs.stderr)
        return (execution.exit_code or 0), text

    async def destroy(self) -> None:
        if self.sandbox is None:
            return
        try:
            await self.sandbox.kill()
            await self.sandbox.close()
        except Exception:
            pass
        self.sandbox = None
