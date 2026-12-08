"""Release verification must tolerate empty EndpointSlices during a rollout."""
import asyncio

import httpx
from starlette.applications import Starlette
from starlette.routing import Route
from starlette.testclient import TestClient

from ail_demo import release_tools


def test_probe_events_only_describe_currently_unready_pods(monkeypatch):
    def pod(uid, ready):
        return {"metadata": {"name": uid, "uid": uid}, "status": {"phase": "Running",
                "conditions": [{"type": "Ready", "status": "True" if ready else "False"}]}}

    def warning(uid, message):
        return {"involvedObject": {"name": uid, "uid": uid}, "reason": "Unhealthy", "message": message}

    current = [pod("new", False), pod("recovered", True), pod("terminating", False)]
    current[-1]["metadata"]["deletionTimestamp"] = "2026-12-08T01:00:00Z"
    message = "Readiness probe failed: connection refused"
    history = [warning(uid, message) for uid in ("gone", "terminating", "recovered", "new")]
    history.append(warning("new", "Liveness probe failed"))

    async def get(method, path, **kwargs):
        return {"items": current if path.endswith("/pods") else history}

    monkeypatch.setattr(release_tools, "kube", get)
    assert asyncio.run(release_tools.events()) == {"events": [
        {"pod": "new", "reason": "Unhealthy", "message": message}]}
    current[0] = pod("new", True)
    assert asyncio.run(release_tools.events()) == {"events": []}


def test_endpoint_transition(monkeypatch):
    async def get(method, path, **kwargs):
        assert kwargs["params"] == {"labelSelector": "kubernetes.io/service-name=checkout"}
        return {"items": [{"endpoints": None}, {"endpoints": [
            {"addresses": ["10.0.0.1"], "conditions": {}},
            {"addresses": ["10.0.0.2"], "conditions": {"ready": False}},
            {"addresses": ["10.0.0.3"], "conditions": {"ready": True}},
        ]}]}

    monkeypatch.setattr(release_tools, "kube", get)
    assert asyncio.run(release_tools.endpoints()) == {"ready_endpoints": 1, "pod_endpoints": []}


def test_repair_is_scoped_and_stale_versions_fail(monkeypatch):
    app = Starlette(routes=[Route("/change", release_tools.change, methods=["POST"])])

    async def patch(method, path, *, json, headers):
        assert method == "PATCH"
        assert path == "/apis/apps/v1/namespaces/release-demo/deployments/checkout"
        assert headers["Content-Type"] == "application/json-patch+json"
        assert json == [
            {"op": "test", "path": "/metadata/resourceVersion", "value": "123"},
            {"op": "test", "path": "/spec/template/spec/containers/0/name", "value": "checkout"},
            {"op": "test", "path": release_tools.PROBE_PATH, "value": 8081},
            {"op": "replace", "path": release_tools.PROBE_PATH, "value": 8080},
        ]
        request = httpx.Request(method, "https://example.invalid" + path)
        raise httpx.HTTPStatusError("stale", request=request, response=httpx.Response(422, request=request))

    monkeypatch.setattr(release_tools, "kube", patch)
    with TestClient(app) as client:
        response = client.post("/change", json={"action": "repair", "version": "123", "port": 9999})
    assert response.status_code == 409


def test_trace_matches_overlapping_agent_reads_by_call_id():
    from ail_demo.release_console import Run

    run = Run()
    with run.stage("diagnose") as phase:
        for call_id in ("a", "b", "missing"):
            run.agent_tool({"type": "tool/call", "data": {"name": "mcp__tools__deployment", "callId": call_id}})
        rows = run.timeline()
        assert all(row["parent"] == phase["id"] and row["state"] == "running" for row in rows[1:])
        run.agent_tool({"type": "tool/result", "data": {"message": {"toolCallId": "b", "isError": True}}})
        run.agent_tool({"type": "tool/result", "data": {"message": {"toolCallId": "a", "content": [
            {"type": "text", "text": '{"ready":1,"desired":1,"probe_port":8080}'}]}}})
    rows = run.public()["timeline"]
    assert [row["state"] for row in rows] == ["done", "done", "failed", "sent"]
    assert rows[1]["detail"]["probe_port"] == 8080
    assert run.steps == ["deployment"] * 3


def test_checkout_endpoint_pod_evidence(monkeypatch):
    async def kube(*args, **kwargs):
        return {"items": [{"endpoints": [
            {"addresses": ["10.42.0.1"], "conditions": {"ready": False},
             "targetRef": {"kind": "Pod", "name": "old", "namespace": "release-demo"}},
            {"addresses": ["10.42.0.2"], "conditions": {"ready": True},
             "targetRef": {"kind": "Pod", "name": "new", "namespace": "release-demo"}},
        ]}]}

    monkeypatch.setattr(release_tools, "kube", kube)
    assert asyncio.run(release_tools.endpoints()) == {
        "ready_endpoints": 1, "pod_endpoints": [{"name": "new", "ready": True}, {"name": "old", "ready": False}],
    }
