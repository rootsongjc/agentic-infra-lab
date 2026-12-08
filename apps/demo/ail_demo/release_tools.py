"""The rollout fixture's Kubernetes API clients. Reader and writer run in separate pods."""
from __future__ import annotations

from pathlib import Path
import ssl

import httpx
from starlette.applications import Starlette
from starlette.requests import Request
from starlette.responses import JSONResponse
from starlette.routing import Route

NS = "release-demo"
NAME = "checkout"
HEALTHY_PORT = 8080
BROKEN_PORT = 8081
SA = Path("/var/run/secrets/kubernetes.io/serviceaccount")
API = "https://kubernetes.default.svc"
DEPLOYMENT = f"/apis/apps/v1/namespaces/{NS}/deployments/{NAME}"
FIXTURE_URL = f"http://{NAME}.{NS}.svc.cluster.local/ready"
PROBE_PATH = "/spec/template/spec/containers/0/readinessProbe/httpGet/port"
SELECTOR = {"labelSelector": "app=release-checkout"}


async def kube(method: str, path: str, **kwargs) -> dict:
    tls = ssl.create_default_context(cafile=str(SA / "ca.crt"))
    headers = {"Authorization": "Bearer " + (SA / "token").read_text().strip(), **kwargs.pop("headers", {})}
    async with httpx.AsyncClient(verify=tls, trust_env=False, timeout=10) as client:
        response = await client.request(method, API + path, headers=headers, **kwargs)
        response.raise_for_status()
        return response.json()


async def deployment() -> dict:
    """Return readiness, observed generation and fixed deployment's probe configuration."""
    data = await kube("GET", DEPLOYMENT)
    meta, spec, status = data["metadata"], data["spec"], data.get("status", {})
    container = spec["template"]["spec"]["containers"][0]
    return {"name": NAME, "namespace": NS, "version": meta["resourceVersion"], "generation": meta["generation"],
            "observed": status.get("observedGeneration", 0), "desired": spec["replicas"],
            "ready": status.get("readyReplicas", 0), "updated": status.get("updatedReplicas", 0),
            "probe_port": container["readinessProbe"]["httpGet"]["port"],
            "container_port": container["ports"][0]["containerPort"]}


async def pods() -> dict:
    """Return the phase and Ready condition of non-terminating checkout pods."""
    data = await kube("GET", f"/api/v1/namespaces/{NS}/pods", params=SELECTOR)
    return {"pods": [{"name": pod["metadata"]["name"], "phase": pod["status"].get("phase"),
                      "uid": pod["metadata"]["uid"], "generation": pod["metadata"].get("labels", {}).get("pod-template-hash"),
                      "ready": any(c["type"] == "Ready" and c["status"] == "True"
                                   for c in pod["status"].get("conditions", []))}
                     for pod in data["items"] if not pod["metadata"].get("deletionTimestamp")]}


async def events() -> dict:
    """Read readiness-probe failures only for checkout pods that are currently unready."""
    unready = {pod["uid"] for pod in (await pods())["pods"] if not pod["ready"]}
    if not unready:
        return {"events": []}
    data = await kube("GET", f"/api/v1/namespaces/{NS}/events", params={"fieldSelector": "involvedObject.kind=Pod"})
    return {"events": [{"pod": event["involvedObject"]["name"], "reason": event["reason"],
                        "message": event["message"]}
                       for event in data["items"] if event["involvedObject"].get("uid") in unready
                       and event.get("reason") == "Unhealthy" and "Readiness probe failed" in event.get("message", "")][-5:]}


async def endpoints() -> dict:
    """Return the ready address count and the Pod targets of the checkout Service."""
    data = await kube("GET", f"/apis/discovery.k8s.io/v1/namespaces/{NS}/endpointslices",
                      params={"labelSelector": f"kubernetes.io/service-name={NAME}"})
    ready_addresses = 0
    pods = {}
    for item in data["items"]:
        for endpoint in item.get("endpoints") or []:
            ready = (endpoint.get("conditions") or {}).get("ready") is True
            if ready:
                ready_addresses += len(endpoint["addresses"])
            target = endpoint.get("targetRef") or {}
            name = target.get("name")
            if name and target.get("kind") == "Pod" and target.get("namespace", NS) == NS:
                pods[name] = pods.get(name, False) or ready
    return {"ready_endpoints": ready_addresses,
            "pod_endpoints": [{"name": name, "ready": ready} for name, ready in sorted(pods.items())]}


def reader_app():
    from mcp.server.mcpserver import MCPServer

    server = MCPServer("release", instructions="Read Kubernetes state for the checkout release fixture.")
    for tool in (deployment, pods, events, endpoints):
        server.tool()(tool)
    return server.streamable_http_app(stateless_http=True, json_response=True, host="0.0.0.0")


async def change(request: Request):
    """Patch only the fixture's known probe; a failed precondition leaves it untouched."""
    body = await request.json()
    version, action = body.get("version"), body.get("action")
    if not isinstance(version, str) or action not in ("repair", "reset"):
        return JSONResponse({"error": "invalid operation"}, 400)
    before, after = (BROKEN_PORT, HEALTHY_PORT) if action == "repair" else (HEALTHY_PORT, BROKEN_PORT)
    operations = [
        {"op": "test", "path": "/metadata/resourceVersion", "value": version},
        {"op": "test", "path": "/spec/template/spec/containers/0/name", "value": NAME},
        {"op": "test", "path": PROBE_PATH, "value": before},
        {"op": "replace", "path": PROBE_PATH, "value": after},
    ]
    try:
        data = await kube("PATCH", DEPLOYMENT, json=operations,
                          headers={"Content-Type": "application/json-patch+json"})
    except httpx.HTTPStatusError as exc:
        if exc.response.status_code in (409, 422):
            return JSONResponse({"error": "Kubernetes state changed. Diagnose the current release again."}, 409)
        raise
    return JSONResponse({"generation": data["metadata"]["generation"], "probe_port": after})


def fixture_app():
    async def ready(request: Request):
        return JSONResponse({"service": NAME, "status": "ready"})
    return Starlette(routes=[Route("/ready", ready)])


if __name__ == "__main__":
    import sys
    import uvicorn

    mode = sys.argv[1]
    if mode == "reader":
        app = reader_app()
    elif mode == "writer":
        app = Starlette(routes=[Route("/change", change, methods=["POST"])])
    else:
        app = fixture_app()
    uvicorn.run(app, host="0.0.0.0", port=8080, access_log=False)
