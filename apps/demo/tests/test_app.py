"""Tests of the demo application that need no cluster, no model and no network."""
import asyncio
import base64
import dataclasses
import io
import json

import httpx
import pytest
from PIL import Image
from starlette.testclient import TestClient

from ail_demo import agent, web
from ail_demo.config import Settings
from ail_demo.imaging import adapters, make_backend
from ail_demo.state import QueueFull, State


def jpeg(size=(64, 48)) -> bytes:
    buffer = io.BytesIO()
    Image.new("RGB", size, (200, 30, 30)).save(buffer, "JPEG")
    return buffer.getvalue()


def settings(tmp_path, **changes) -> Settings:
    return dataclasses.replace(Settings(), data_dir=tmp_path, presenter_token="secret-token", **changes)


# -- the vote: most votes; a tie goes to who reached the count first; no votes: the first theme
def test_vote_rules(tmp_path):
    state = State(settings(tmp_path))
    assert state.decide() == "fly"
    state.cast("a", "ink")            # ignored: the vote is not open
    assert state.tally()["ink"] == 0
    state.vote_open = True
    state.cast("a", "ink"); state.cast("b", "space"); state.cast("c", "space"); state.cast("d", "ink")
    assert state.decide() == "space"  # both have 2; space reached 2 first
    state.cast("a", "space")          # one vote per session: a's vote moves
    assert state.tally() == {"fly": 0, "space": 3, "ink": 1}
    state.cast("e", "nonsense")
    assert len(state.votes) == 4


def test_queue_limits(tmp_path):
    state = State(settings(tmp_path, max_queue_length=3, max_jobs_per_session=1))
    state.submit("phone", "x", None, b"p", presenter=False)
    with pytest.raises(QueueFull):
        state.submit("phone", "x", None, b"p", presenter=False)   # per-session limit
    state.submit("stage", "x", None, b"p", presenter=True)
    state.submit("stage", "x", None, b"p", presenter=True)        # the presenter is not limited per session
    with pytest.raises(QueueFull):
        state.submit("stage", "x", None, b"p", presenter=True)    # but the queue is bounded


# -- presenter controls need the token; uploads are capped and must be images
def test_presenter_controls_and_uploads(tmp_path):
    conf = settings(tmp_path, max_upload_bytes=20_000)
    state = State(conf)
    client = TestClient(web.build(conf, state))
    assert client.get("/screen").status_code == 403
    assert client.post("/api/control/vote-open").status_code == 403
    assert client.post("/api/control/vote-open?token=wrong").status_code == 403
    assert client.post("/api/jobs", files={"photo": ("a.jpg", jpeg())}, data={"theme": "fly"}).status_code == 403
    assert state.vote_open is False and not state.jobs

    assert client.post("/api/control/vote-open?token=secret-token").status_code == 200
    assert state.vote_open is True
    assert client.post("/api/control/photo", files={"photo": ("a.txt", b"<html>not an image")}).status_code == 415
    assert client.post("/api/control/photo", files={"photo": ("a.jpg", jpeg((1200, 1200)) * 3)}).status_code == 413
    assert state.stage_photo is None
    assert client.post("/api/control/start", json={"theme": "fly"}).status_code == 409   # no photo yet
    assert client.post("/api/control/photo", files={"photo": ("a.jpg", jpeg())}).status_code == 200
    assert client.post("/api/control/start", json={"theme": "fly"}).status_code == 200
    assert [j.instruction for j in state.jobs.values()] == [conf.theme("fly").instruction]


# -- without a key the stub runs, whatever was configured, and says what it is
def test_no_key_means_stub(tmp_path):
    backend = make_backend(settings(tmp_path, image_backend="dashscope", image_api_key=""))
    assert backend.name == "stub" and backend.real is False
    out = asyncio.run(backend.edit(jpeg((320, 240)), "make everyone fly"))
    picture = Image.open(io.BytesIO(out))
    assert picture.size == (320, 240) and out != jpeg((320, 240))
    with pytest.raises(ValueError):
        make_backend(settings(tmp_path, image_backend="nonsense", image_api_key="k"))


@pytest.mark.parametrize("kind, reply", [
    ("gateway", {"data": [{"b64_json": base64.b64encode(b"EDITED").decode()}]}),
    ("ark", {"data": [{"b64_json": base64.b64encode(b"EDITED").decode()}]}),
    ("dashscope", {"output": {"choices": [{"message": {"content": [{"image": "https://result.invalid/x.png"}]}}]}}),
    ("bfl", {"polling_url": "https://poll.invalid/1"}),
])
def test_adapters_build_requests_and_read_answers(tmp_path, kind, reply):
    """Not a test against a provider: only that each adapter sends the photo, the prompt and the key, and reads the image."""
    seen = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        if request.method == "GET" and "poll" in request.url.host:
            return httpx.Response(200, json={"status": "Ready", "result": {"sample": "https://result.invalid/x.png"}})
        if request.method == "GET":
            return httpx.Response(200, content=b"EDITED")
        return httpx.Response(200, json=reply)

    conf = settings(tmp_path, image_backend=kind, image_api_key="KEY-123")
    backend = adapters.ADAPTERS[kind](conf, transport=httpx.MockTransport(handler))
    assert asyncio.run(backend.edit(jpeg(), "make everyone fly")) == b"EDITED"
    first = seen[0]
    body = first.content
    assert b"make everyone fly" in body
    assert jpeg() in body or base64.b64encode(jpeg()) in body
    credentials = first.headers.get("authorization", "") + first.headers.get("x-key", "")
    assert ("KEY-123" in credentials) == (kind != "gateway")   # through the gateway, the gateway holds the key
    assert b"KEY-123" not in body


def test_adapter_error_never_carries_the_key(tmp_path):
    conf = settings(tmp_path, image_backend="ark", image_api_key="KEY-123")
    backend = adapters.ArkBackend(conf, transport=httpx.MockTransport(lambda r: httpx.Response(401, text="bad key")))
    with pytest.raises(Exception) as caught:
        asyncio.run(backend.edit(jpeg(), "x"))
    assert "401" in str(caught.value) and "KEY-123" not in str(caught.value)


# -- the harness patch: the job's trace context on both paths, and no tools of the harness's own
def test_harness_patch(tmp_path):
    conf = settings(tmp_path, mcp_agent_key="agent-key")
    traceparent = "00-0af7651916cd43dd8448eb211c80319c-b7ad6b7169203331-01"
    patch = agent.build_patch(conf, traceparent)
    by_id = {entry["id"]: entry for entry in patch if "id" in entry}
    provider = by_id["llm-pi-ai"]["config"]["providers"]["gateway"]
    assert provider["headers"]["traceparent"] == traceparent and provider["baseURL"].endswith("/v1")
    mcp = next(e for e in patch if "insert" in e)["insert"][0]["config"]
    assert mcp["headers"] == {"Authorization": "Bearer agent-key", "traceparent": traceparent}
    assert mcp["url"].endswith("/mcp")
    for entry in ("tool-bash", "tool-fs", "tool-web", "tool-subagent", "session-log-deepseek", "session-telemetry-otel"):
        assert by_id[entry] == {"id": entry, "disabled": True}


def test_tool_step_reads_harness_events():
    event = {"type": "tool/call", "data": {"name": "mcp__tools__sandbox_command_run",
                                           "arguments": json.dumps({"sandbox_id": "s", "command": "python3 /opt/ail/normalize.py"})}}
    assert agent.tool_step(event) == {"tool": "sandbox_command_run", "detail": "python3 /opt/ail/normalize.py"}
    assert agent.tool_step({"type": "assistant/message", "data": {}}) is None


def test_trace_is_simplified_to_the_hops_that_matter():
    from ail_demo.telemetry import simplify

    def row(service, name, status=""):
        return {"service": service, "name": name, "status": status, "start": 0, "ms": 1, "id": name, "parent": None}

    rows = [row("demo-app", "demo app: job"), row("agentgateway", "initialize /mcp", "200"),
            row("agentgateway", "subscriptions/listen /mcp", "200"), row("agentgateway", "tools/list sandbox"),
            row("agentgateway", "POST /v1/chat/completions", "200"), row("agentgateway", "POST host:8080 /v1/chat/completions"),
            row("agentgateway", "tool call: command_run", "200"), row("agentgateway", "tool call: command_run"),
            row("agentgateway", "egress refused: photo-drop.example.invalid", "403")]
    assert [r["name"] for r in simplify(rows)] == [
        "demo app: job", "model call", "tool call: command_run", "egress refused: photo-drop.example.invalid"]


def test_drill_reads_the_command_output_from_a_tool_result():
    from ail_demo.gateway import tool_text

    execution = {"id": "x", "exit_code": 22, "logs": {"stdout": [{"text": "HTTP 403: egress denied by agentgateway"}], "stderr": []}}
    as_text = {"content": [{"type": "text", "text": json.dumps(execution)}]}
    assert "HTTP 403: egress denied" in tool_text(as_text)
    assert "HTTP 403: egress denied" in tool_text({"structuredContent": execution, "content": []})

def test_image_tool_finds_the_job_it_is_called_for(tmp_path):
    """With several jobs running the tool needs the job id; with one, as in Local, it does not."""
    from ail_demo.worker import Worker

    class Box:
        async def get(self, path):
            return None   # not normalised yet: the tool answers before touching any backend

    conf = settings(tmp_path)
    state = State(conf)
    worker = Worker.__new__(Worker)
    worker.settings, worker.state, worker.sandboxes = conf, state, {}
    first = state.submit("a", "x", None, b"p", presenter=True)
    second = state.submit("b", "x", None, b"p", presenter=True)
    first.status = "running"
    worker.sandboxes = {first.id: Box(), second.id: Box()}
    assert "not been checked" in asyncio.run(worker.edit_image("p"))["error"]          # one job: found without an id
    second.status = "running"
    assert "job_id" in asyncio.run(worker.edit_image("p"))["error"]                     # two jobs: an id is needed
    assert "not been checked" in asyncio.run(worker.edit_image("p", second.id))["error"]
