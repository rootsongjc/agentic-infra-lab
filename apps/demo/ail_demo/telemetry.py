"""What the application reads from Prometheus and Jaeger, and the spans it sends.

A fixed list of queries, passed through to the screen; there is no free-form query
endpoint (docs/demo.md, section 6). Everything here is optional: without a Jaeger
address the application sends no spans and the trace view shows its own timings.
"""
from __future__ import annotations

import secrets
import time

import httpx

from .config import Settings

QUERIES = {
    # Act 3 (a): the tap route at the gateway, by answer.
    "tap_passed": 'sum(agentgateway_requests_total{route="demo/demo-tap",status!="429"})',
    "tap_limited": 'sum(agentgateway_requests_total{route="demo/demo-tap",status="429",reason="RateLimit"})',
    # Act 3 (b): requests the gateway's egress listener refused.
    "egress_denied": 'sum(agentgateway_requests_total{listener="egress",route="inference/sandbox-egress-deny",status="403"})',
}


class Telemetry:
    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self.http = httpx.AsyncClient(timeout=5, trust_env=False)

    async def counters(self) -> dict[str, float | None]:
        """Each query's value; None when Prometheus has no sample or cannot be reached."""
        out: dict[str, float | None] = {}
        for name, query in QUERIES.items():
            try:
                reply = await self.http.get(f"{self.settings.prometheus_url}/api/v1/query", params={"query": query})
                result = reply.json()["data"]["result"]
                out[name] = float(result[0]["value"][1]) if result else 0.0
            except Exception:
                out[name] = None
        return out

    async def trace(self, trace_id: str, origin_ms: int | None = None) -> list[dict] | None:
        """The spans of one trace as rows for the waterfall, or None when there is no Jaeger."""
        if not self.settings.jaeger_url:
            return None
        try:
            reply = await self.http.get(f"{self.settings.jaeger_url}/api/v3/traces/{trace_id}")
            resources = reply.json()["result"]["resourceSpans"]
        except Exception:
            return None
        rows = []
        for resource in resources:
            service = next((a["value"].get("stringValue") for a in resource.get("resource", {}).get("attributes", [])
                            if a["key"] == "service.name"), "?")
            for scope in resource.get("scopeSpans", []):
                for span in scope.get("spans", []):
                    attrs = {a["key"]: next(iter(a["value"].values())) for a in span.get("attributes", [])}
                    rows.append({"service": service, "name": label(span["name"], attrs), "id": span["spanId"],
                                 "parent": span.get("parentSpanId") or None,
                                 "start": int(span["startTimeUnixNano"]) // 1_000_000,
                                 "ms": (int(span["endTimeUnixNano"]) - int(span["startTimeUnixNano"])) / 1e6,
                                 "status": str(attrs.get("http.response.status_code", ""))})
        if not rows:
            return []
        # The job's root span is the origin. The job's runtime was started ahead with this
        # trace id, so its MCP session's set-up may lie minutes before the job: left out.
        # While the job still runs its root span is not there yet: the caller gives its start.
        origin = next((r["start"] for r in rows if r["name"] == "demo app: job"),
                      origin_ms if origin_ms is not None else min(r["start"] for r in rows))
        rows = [r for r in rows if r["start"] >= origin - 5]
        for row in rows:
            row["start"] -= origin
        return sorted(rows, key=lambda r: (r["start"], -r["ms"]))

    async def export(self, trace_id: str, spans: list[dict]) -> None:
        """Send the application's own spans to Jaeger (OTLP over HTTP, JSON). Best effort."""
        if not self.settings.otlp_url:
            return
        body = {"resourceSpans": [{
            "resource": {"attributes": [{"key": "service.name", "value": {"stringValue": "demo-app"}}]},
            "scopeSpans": [{"scope": {"name": "ail_demo"}, "spans": [{
                "traceId": trace_id, "spanId": s["id"], **({"parentSpanId": s["parent"]} if s.get("parent") else {}),
                "name": s["name"], "kind": 1, "startTimeUnixNano": str(s["start_ns"]), "endTimeUnixNano": str(s["end_ns"]),
                "attributes": [{"key": k, "value": {"stringValue": str(v)}} for k, v in s.get("attributes", {}).items()],
            } for s in spans]}]}]}
        try:
            await self.http.post(f"{self.settings.otlp_url}/v1/traces", json=body)
        except Exception:
            pass


def label(name: str, attrs: dict) -> str:
    """A span's row label: what the hop is, in the words of docs/demo.md section 10."""
    tool = attrs.get("gen_ai.tool.name") or attrs.get("mcp.tool.name")
    if tool:
        return f"tool call: {tool}"
    if attrs.get("gateway.listener") == "egress" or "egress" in str(attrs.get("route", "")):
        return f"egress refused: {attrs.get('server.address', '')}".strip()
    path = attrs.get("url.path") or attrs.get("http.path") or ""
    return f"{name} {path}".strip() if path and path not in name else name


HOUSEKEEPING = ("initialize", "notifications/", "server/discover", "tools/list", "subscriptions/listen")


def simplify(rows: list[dict]) -> list[dict]:
    """The rows worth a line on the big screen: the application's stages, each model call,
    each tool call, a refused egress request. Dropped: the MCP session's housekeeping, and
    the gateway's second span for a hop it already has a row for (its call to the backend).
    """
    kept = []
    for row in rows:
        name = row["name"]
        if row["service"] == "demo-app" or name.startswith("egress refused"):
            kept.append(row)
        elif name.startswith(HOUSEKEEPING):
            continue
        elif name.startswith("tool call") and row["status"]:
            kept.append(row)
        elif "/v1/" in name and row["status"]:
            kept.append({**row, "name": "model call" if "chat/completions" in name else name})
    return kept


def new_span_id() -> str:
    return secrets.token_hex(8)


def now_ns() -> int:
    return time.time_ns()
