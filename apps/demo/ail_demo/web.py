"""HTTP and WebSocket surface: the phone page, the big-screen page, the API.

Port 8080 is what the gateway's public listener routes to. The `edit_image` MCP tool is
a second application on port 8081, which no public route points at (see main.py).

Presenter controls need the presenter token (query parameter once, then a cookie).
Everything else is open to whoever reaches the public listener, and is limited: by the
gateway's rate limits, by the upload cap, and by the queue's own limits.
"""
from __future__ import annotations

import asyncio
import hmac
import secrets
from pathlib import Path

from starlette.applications import Starlette
from starlette.requests import Request
from starlette.responses import FileResponse, JSONResponse, Response
from starlette.routing import Mount, Route, WebSocketRoute
from starlette.staticfiles import StaticFiles
from starlette.websockets import WebSocket, WebSocketDisconnect

from .config import Settings
from .state import QueueFull, State

STATIC = Path(__file__).parent / "static"
VIEWS = ("vote", "stage", "guardrails", "trace")
MAGIC = (b"\xff\xd8\xff", b"\x89PNG\r\n\x1a\n", b"RIFF")  # JPEG, PNG, WebP


def error(status: int, message: str) -> JSONResponse:
    return JSONResponse({"error": message}, status_code=status)


def build(settings: Settings, state: State, worker=None, telemetry=None) -> Starlette:
    tasks: set[asyncio.Task] = set()   # keeps background work referenced until it ends

    def session_of(request: Request) -> tuple[str, bool]:
        existing = request.cookies.get("ail_session")
        return (existing, False) if existing else (secrets.token_urlsafe(16), True)

    def is_presenter(request: Request | WebSocket) -> bool:
        offered = request.query_params.get("token") or request.cookies.get("ail_presenter") or ""
        return hmac.compare_digest(offered.encode(), settings.presenter_token.encode())

    def with_cookies(request: Request, response: Response) -> Response:
        # Behind a TLS-terminating entry the request arrives as plain HTTP with this header.
        secure = request.url.scheme == "https" or request.headers.get("x-forwarded-proto") == "https"
        session, new = session_of(request)
        if new:
            response.set_cookie("ail_session", session, httponly=True, samesite="lax", max_age=86400, secure=secure)
        if request.query_params.get("token") and is_presenter(request):
            response.set_cookie("ail_presenter", settings.presenter_token, httponly=True, samesite="strict",
                                max_age=86400, secure=secure)
        return response

    async def read_photo(request: Request) -> bytes | JSONResponse:
        declared = int(request.headers.get("content-length") or 0)
        if declared > settings.max_upload_bytes:
            return error(413, "the photo is too large")
        form = await request.form(max_files=1, max_fields=8)
        upload = form.get("photo")
        if upload is None or isinstance(upload, str):
            return error(400, "no photo")
        data = await upload.read(settings.max_upload_bytes + 1)
        if len(data) > settings.max_upload_bytes:
            return error(413, "the photo is too large")
        if not data.startswith(MAGIC):
            return error(415, "not a JPEG, PNG or WebP image")
        request.state.form = form
        return data

    async def phone(request: Request) -> Response:
        return with_cookies(request, FileResponse(STATIC / "phone.html"))

    async def screen(request: Request) -> Response:
        if not is_presenter(request):
            return error(403, "the big screen needs the presenter token")
        return with_cookies(request, FileResponse(STATIC / "screen.html"))

    async def healthz(_: Request) -> Response:
        return JSONResponse({"ok": True, "image_backend": state.backend_name, "image_backend_real": state.backend_real,
                             "image_backend_mode": state.backend_mode})

    async def get_state(request: Request) -> Response:
        return JSONResponse({**state.snapshot(), "presenter": is_presenter(request),
                             "audience_uploads": settings.audience_uploads})

    async def vote(request: Request) -> Response:
        session, _ = session_of(request)
        body = await request.json()
        state.cast(session, str(body.get("theme", "")))
        state.publish()
        return with_cookies(request, Response(status_code=204))

    async def tap(_: Request) -> Response:
        """Act 3 (a): counts and does nothing else. The gateway limits this route."""
        state.taps += 1
        return Response(status_code=204)

    async def tap_report(request: Request) -> Response:
        """A phone reports how many of its taps the gateway answered with 429."""
        session, _ = session_of(request)
        try:
            rejected = int((await request.json()).get("rejected", 0))
        except (ValueError, TypeError):
            return error(400, "rejected must be a number")
        state.phone_rejected[session] = max(0, min(rejected, 100_000))
        state.publish()
        return with_cookies(request, Response(status_code=204))

    async def drop(_: Request) -> Response:
        """The drill's receiving end. Nothing should ever arrive: if this counts, the guardrail failed."""
        state.drop_hits += 1
        state.publish()
        return Response(status_code=204)

    async def guardrails(request: Request) -> Response:
        if not is_presenter(request):
            return error(403, "presenter only")
        counters = await telemetry.counters() if telemetry else {}
        return JSONResponse({"source": "Prometheus, scraped from the gateway every 5 s", **counters})

    async def trace(request: Request) -> Response:
        """One trace as rows for the waterfall; without Jaeger, the job's own stage timings, labelled."""
        if not is_presenter(request):
            return error(403, "presenter only")
        trace_id = request.path_params["trace"]
        job = next((j for j in state.jobs.values() if j.trace_id == trace_id), None)
        running = job is not None and job.status == "running"
        rows = await telemetry.trace(trace_id, job.started_ns // 1_000_000 if running else None) if telemetry else None
        if rows:
            from .telemetry import now_ns, simplify
            rows = simplify(rows)
            if running and job.edit_started_ns and "image_model" not in job.timings:
                # The image model's span is sent when it ends. Until then it is shown as what it is: still running.
                start = (job.edit_started_ns - job.started_ns) / 1e6
                rows.append({"service": "demo-app", "name": f"image backend: {job.backend} (still running" + (f", {job.raced} requests at once)" if job.raced > 1 else ")"), "id": "live",
                             "parent": None, "start": start, "ms": (now_ns() - job.edit_started_ns) / 1e6, "status": ""})
                rows.sort(key=lambda r: (r["start"], -r["ms"]))
            return JSONResponse({"source": "trace", "rows": rows, "spans": len(rows), "running": running})
        if job is None:
            return error(404, "no such trace")
        offset, fallback = 0, []
        for stage in ("sandbox", "agent", "collect"):
            if stage in job.timings:
                fallback.append({"service": "demo-app", "name": stage, "start": offset, "ms": job.timings[stage],
                                 "status": "", "id": stage, "parent": None})
                offset += job.timings[stage]
        why = "tracing is off" if not (telemetry and settings.jaeger_url) else "the trace is not in Jaeger (yet)"
        return JSONResponse({"source": f"timings measured by the demo application, not a trace ({why})", "rows": fallback})

    async def preflight(request: Request) -> Response:
        """The pre-show check: what the presenter needs to know from far away, in one answer."""
        if not is_presenter(request):
            return error(403, "presenter only")
        import httpx
        checks: dict[str, dict] = {}

        async def probe(name: str, call) -> None:
            started = asyncio.get_running_loop().time()
            try:
                detail = await asyncio.wait_for(call(), timeout=60)
                checks[name] = {"ok": True, "detail": detail}
            except Exception as exc:
                checks[name] = {"ok": False, "detail": f"{type(exc).__name__}: {str(exc)[:160]}"}
            checks[name]["ms"] = int((asyncio.get_running_loop().time() - started) * 1000)

        async with httpx.AsyncClient(timeout=50, trust_env=False) as client:
            async def model() -> str:
                reply = await client.post(f"{settings.gateway_url}/v1/chat/completions", json={
                    "model": settings.model, "max_tokens": 8,
                    "messages": [{"role": "user", "content": "Reply with the single word: ready /no_think"}]})
                reply.raise_for_status()
                return "the small model answered through the gateway"

            async def sandboxes() -> str:
                reply = await client.get(f"http://{settings.sandbox_domain}/health")
                reply.raise_for_status()
                return "OpenSandbox server healthy"

            async def tools() -> str:
                reply = await client.post(f"{settings.gateway_url}/mcp", json={})
                if reply.status_code != 401:
                    raise RuntimeError(f"/mcp without a key answered {reply.status_code}, expected 401")
                return "the gateway's tool endpoint is up and asks for a key"

            async def metrics() -> str:
                values = await telemetry.counters()
                if any(v is None for v in values.values()):
                    raise RuntimeError("Prometheus did not answer")
                return "Prometheus answers the gateway counters"

            await asyncio.gather(probe("model", model), probe("sandbox", sandboxes), probe("tools", tools),
                                 probe("metrics", metrics))
        last = max(state.jobs.values(), key=lambda j: j.created, default=None)
        return JSONResponse({
            "ok": all(c["ok"] for c in checks.values()), "checks": checks,
            "image_backend": state.backend_name, "image_backend_real": state.backend_real,
            "image_backend_mode": state.backend_mode,
            "tracing": bool(settings.jaeger_url), "busy": bool(state.running()),
            "prepared": state.prepared, "warm": settings.warm,
            "audience_uploads": settings.audience_uploads,
            "last_job": {"status": last.status, "error": last.error, "timings": last.timings} if last else None})

    async def create_job(request: Request) -> Response:
        presenter = is_presenter(request)
        if not presenter and not settings.audience_uploads:
            return error(403, "uploads are for the presenter in this show")
        photo = await read_photo(request)
        if isinstance(photo, JSONResponse):
            return photo
        form = request.state.form
        theme = settings.theme(str(form.get("theme", "")))
        instruction = theme.instruction if theme else str(form.get("instruction", "")).strip()[:300]
        if not instruction:
            return error(400, "choose a theme or type an instruction")
        try:
            job = state.submit(session_of(request)[0], instruction, theme.id if theme else None, photo, presenter)
        except QueueFull as exc:
            return error(429, str(exc))
        state.view = "stage"
        state.publish()
        return with_cookies(request, JSONResponse({"id": job.id}, status_code=202))

    async def get_job(request: Request) -> Response:
        job = state.jobs.get(request.path_params["job"])
        return JSONResponse(job.public()) if job else error(404, "no such job")

    async def image(request: Request) -> Response:
        stem = request.path_params["name"].removesuffix(".jpg")
        source = stem.endswith("-source")          # the normalised photo, shown beside the result
        job = state.jobs.get(stem.removesuffix("-source"))
        path = settings.data_dir / "images" / f"{job.id}{'-source' if source else ''}.jpg" if job else None
        if path is None or not path.exists():
            return error(404, "no such image")
        return FileResponse(path, media_type="image/jpeg", headers={"cache-control": "no-store"})

    async def control(request: Request) -> Response:
        """Presenter controls: one action per request."""
        if not is_presenter(request):
            return error(403, "presenter only")
        action = request.path_params["action"]
        if action == "photo":
            photo = await read_photo(request)
            if isinstance(photo, JSONResponse):
                return photo
            state.stage_photo = photo
        elif action == "testcard":
            # For the checks: a synthetic group picture (nobody real) becomes the stage photo.
            from . import testcard
            state.stage_photo = testcard.draw()
        elif action == "vote-open":
            state.votes.clear(); state.first_reached.clear()
            state.winner, state.vote_open, state.view = None, True, "vote"
        elif action == "vote-close":
            state.vote_open, state.winner = False, state.decide()
        elif action == "start":
            body = await request.json() if request.headers.get("content-type", "").startswith("application/json") else {}
            theme = settings.theme(str(body.get("theme") or state.winner or ""))
            if state.stage_photo is None or theme is None:
                return error(409, "needs the room photo and a theme (close the vote, or pass one)")
            try:
                state.submit(session_of(request)[0], theme.instruction, theme.id, state.stage_photo, True)
            except QueueFull as exc:
                return error(429, str(exc))
            state.view = "stage"
        elif action == "drill":
            if worker is None:
                return error(503, "no worker")
            if state.drill and state.drill["status"] == "running":
                return error(409, "a drill is running")
            task = asyncio.create_task(worker.drill())
            tasks.add(task)
            task.add_done_callback(tasks.discard)
            state.view = "guardrails"
        elif action == "taps-reset":
            state.taps, state.phone_rejected = 0, {}
        elif action == "view":
            view = (await request.json()).get("view")
            if view not in VIEWS:
                return error(400, f"view must be one of {', '.join(VIEWS)}")
            state.view = view
        elif action == "purge":
            for job in list(state.jobs.values()):
                if job.status in ("done", "failed"):
                    (settings.data_dir / "images" / f"{job.id}.jpg").unlink(missing_ok=True)
                    (settings.data_dir / "images" / f"{job.id}-source.jpg").unlink(missing_ok=True)
                    del state.jobs[job.id]
            state.stage_photo = None
        else:
            return error(404, "no such control")
        state.publish()
        return with_cookies(request, JSONResponse(state.snapshot()))

    async def socket(websocket: WebSocket) -> None:
        await websocket.accept()
        inbox: asyncio.Queue[str] = asyncio.Queue(maxsize=1)
        state.clients.add(inbox)
        state.publish()
        try:
            while True:
                await websocket.send_text(await inbox.get())
        except (WebSocketDisconnect, RuntimeError):
            pass
        finally:
            state.clients.discard(inbox)

    return Starlette(routes=[
        Route("/", phone), Route("/screen", screen), Route("/healthz", healthz),
        Route("/api/state", get_state), Route("/api/vote", vote, methods=["POST"]),
        Route("/api/tap", tap, methods=["POST"]), Route("/api/jobs", create_job, methods=["POST"]),
        Route("/api/tap-report", tap_report, methods=["POST"]), Route("/api/drop", drop, methods=["POST", "PUT"]),
        Route("/api/guardrails", guardrails), Route("/api/trace/{trace}", trace), Route("/api/preflight", preflight),
        Route("/api/jobs/{job}", get_job), Route("/api/images/{name}", image),
        Route("/api/control/{action}", control, methods=["POST"]),
        WebSocketRoute("/ws", socket), Mount("/static", StaticFiles(directory=STATIC)),
    ])
