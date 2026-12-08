"""What the application reads from Prometheus and Jaeger, and the spans it sends.

A fixed list of queries, passed through to the page; there is no free-form query
endpoint (docs/demo.md, section 6). Everything here is optional: without a Jaeger
address the application sends no spans and the timeline shows its own timings.
"""
from __future__ import annotations

import re
import secrets
import time

import httpx

from .config import Settings
from .i18n import K, m, raw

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
        """The spans of one trace as rows for the timeline, or None when there is no Jaeger."""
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
                                 "status": str(attrs.get("http.response.status_code", "")),
                                 "outcome": str(attrs.get("race.outcome", ""))})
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

    async def export(self, trace_id: str, spans: list[dict], *, service_name: str = "demo-app") -> None:
        """Send the application's own spans to Jaeger (OTLP over HTTP, JSON). Best effort."""
        if not self.settings.otlp_url:
            return
        body = {"resourceSpans": [{
            "resource": {"attributes": [{"key": "service.name", "value": {"stringValue": service_name}}]},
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
    """The rows worth a line of the timeline: the application's stages, each model call,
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


ROOTS = ("demo app: job", "demo app: egress drill")
STAGE_LABELS = {"demo app: sandbox": K("tl.stage.sandbox"), "demo app: agent": K("tl.stage.agent"),
                "demo app: collect": K("tl.stage.collect")}
MARKS = {"used": "won", "refused": "refused", "cancelled": "cancelled", "dropped": "error", "failed": "error",
         "picture": "unused"}
OUTCOME_TEXT = {"used": K("tl.outcome.used"), "picture": K("tl.outcome.picture"), "cancelled": K("tl.outcome.cancelled"),
                "refused": K("tl.outcome.refused"), "dropped": K("tl.outcome.dropped"), "failed": K("tl.outcome.failed")}
# Spans of the application that are named for what they are: who, what, and the row's colour family.
NAMED = {"image provider: upload and processing, to the first byte": (K("tl.who.provider"), K("tl.provider.processing"), "image"),
         "image provider: download": (K("tl.who.provider"), K("tl.provider.download"), "image"),
         "vision model: describe the photo": (K("tl.who.vision"), K("tl.describe"), "image"),
         "image model: draw from the description": (K("tl.who.image"), K("tl.draw"), "image"),
         "OpenSandbox: a sandbox for the drill": (K("tl.who.opensandbox"), K("tl.drill.sandbox"), "sandbox")}
IMAGE_SPAN = re.compile(r"image backend: (?P<name>[^ ]+)(?: \((?P<note>.*)\))?$")
REQUEST_SPAN = re.compile(r"image request (?P<n>\d+) of (?P<total>\d+)")


def own_rows(spans: list[dict], origin_ns: int, now: int, open_spans: list[dict] = ()) -> list[dict]:
    """The application's own spans as rows, with the same keys as the rows read from Jaeger.
    A span that has not ended runs to `now` and is marked live."""
    rows = []
    for span, live in [(s, False) for s in spans] + [(s, True) for s in open_spans]:
        end = now if live else span["end_ns"]
        rows.append({"service": "demo-app", "name": span["name"], "id": span["id"], "parent": span.get("parent"),
                     "start": (span["start_ns"] - origin_ns) / 1e6, "ms": (end - span["start_ns"]) / 1e6, "status": "",
                     "outcome": str(span.get("attributes", {}).get("race.outcome", "")), "live": live})
    return rows


def timeline(rows: list[dict], calls: list[tuple[float | None, str]] = ()) -> list[dict]:
    """Rows for the page's timeline, in reading order: who did what, when, for how long.

    Each row gets a component and a label, as messages for plain words (i18n.py), a depth (a call made inside
    another is indented under it), and a mark where there is something to point at: a
    request the gateway refused or rate-limited, an error, the image request that won
    and the ones that did not. The longest hop that contains no other is `slowest`.

    The gateway's spans all hang directly under the job, because the harness sends the
    job's span as the parent of every call. For reading they are placed under the
    application's stage during which they began; that is a grouping by time, not a claim
    about who called whom. `calls` are the agent's tool calls as the harness reported
    them: when (milliseconds into the job) and what (the command, or the prompt; or a
    message, i18n.py, where the application made the call itself). Each is
    given to the first tool call of the trace that began at or just after that moment;
    without times, in order, and then only when the numbers match. A tool call of the
    trace that no reported call fits keeps a general label.
    """
    rows = [dict(r) for r in rows]
    by_id = {r["id"]: r for r in rows}
    stages = [r for r in rows if r["name"] in STAGE_LABELS]
    root = next((r for r in rows if r["name"] in ROOTS), None)
    tool_rows = [r for r in rows if r["service"] != "demo-app" and r["name"].startswith("tool call")]
    tool_rows.sort(key=lambda r: r["start"])
    details: dict[str, str] = {}
    if calls and all(at is not None for at, _ in calls):
        free = list(tool_rows)
        for at, detail in calls:
            # The harness reports a call when the model has decided on it; the gateway's span begins a moment later.
            fit = next((r for r in free if at - 250 <= r["start"] <= at + 3000), None)
            if fit is not None:
                details[fit["id"]] = detail
                free.remove(fit)
    elif len(tool_rows) == len(calls):
        details = {r["id"]: detail for r, (_, detail) in zip(tool_rows, calls)}
    turn = 0
    for row in sorted(rows, key=lambda r: (r["start"], -r["ms"])):
        name, status = row["name"], row.get("status") or ""
        row["kind"], row["mark"], row["detail"], row["family"] = "hop", "", None, "demo"
        if row["service"] == "demo-app":
            row["component"] = m("tl.who.app")
            if name in ROOTS:
                row["kind"], row["label"] = "job", m("tl.job") if name == ROOTS[0] else m("tl.drill")
            elif name in STAGE_LABELS:
                row["kind"], row["label"] = "stage", m(STAGE_LABELS[name])
            elif name in NAMED:
                who, what, row["family"] = NAMED[name]
                row["component"], row["label"] = m(who), m(what)
            elif found := IMAGE_SPAN.match(name):
                # "image backend: azure", with what the worker added in brackets
                backend, note = found["name"], found["note"] or ""
                row["component"], row["family"] = m("tl.who.image"), "image"
                row["label"] = (m("tl.image.stub", name=backend) if note.startswith("STUB")
                                else m("tl.image.reimagine", name=backend) if note.startswith("re-imagined")
                                else m("tl.image.after", name=backend, first=note.removeprefix("after ").removesuffix(" failed"))
                                if note.startswith("after ") else raw(name.removeprefix("image backend: ")))
            elif name.startswith("image request"):
                found = REQUEST_SPAN.match(name)
                outcome = row.get("outcome") or ""
                row["component"], row["family"] = m("tl.who.image"), "image"
                row["label"] = (m("tl.request", n=int(found["n"]), total=int(found["total"]),
                                  what=m(OUTCOME_TEXT.get(outcome, OUTCOME_TEXT["failed"]))) if found else m("tl.request.single"))
                row["mark"] = MARKS.get(outcome, "")
            elif ": " in name and not name.startswith("demo app"):
                who, what = name.split(": ", 1)       # a span this table does not know: as it is named
                row["component"], row["label"] = raw(who[:1].upper() + who[1:]), raw(what)
            else:
                row["label"] = raw(name.removeprefix("demo app: "))
        elif name.startswith("egress refused"):
            host = name.removeprefix("egress refused:").strip()
            row["component"], row["label"], row["family"] = m("tl.who.egress"), m("tl.refused"), "gateway"
            row["detail"] = m("tl.refused.detail", host=host) if host else m("tl.refused.detail_any")
        elif name.startswith("tool call"):
            tool, detail = name.removeprefix("tool call:").strip(), details.get(row["id"])
            row["family"] = "gateway"
            if "image" in tool:
                row["component"], row["label"], row["detail"] = m("tl.who.image_tool"), m("tl.edit"), m("tl.edit.detail")
            else:
                # the command, as the harness reported it; or a message, where the application made the call
                what = detail if isinstance(detail, dict) else raw(detail) if detail else None
                row["component"], row["detail"] = m("tl.who.sandbox"), m("tl.tool.detail")
                row["label"] = m("tl.tool", detail=what) if what else m("tl.tool.any")
        elif name == "model call":
            turn += 1
            row["component"], row["label"], row["detail"], row["family"] = m("tl.who.model"), m("tl.turn", n=turn), m("tl.turn.detail"), "gateway"
        else:
            row["component"], row["label"], row["family"] = m("tl.who.gateway"), raw(name), "gateway"
        if status == "429":
            row["mark"] = "rate-limited"
        elif status == "403" or name.startswith("egress refused"):
            row["mark"] = "refused"
        elif status[:1] in ("4", "5"):
            row["mark"] = "error"

    def parent_of(row: dict) -> dict | None:
        parent = by_id.get(row.get("parent") or "")
        if row["kind"] in ("job", "stage"):
            return root if row["kind"] == "stage" else None
        if parent is None or parent is root:
            inside = [s for s in stages if s["start"] - 1 <= row["start"] <= s["start"] + s["ms"] + 1]
            return max(inside, key=lambda s: s["start"]) if inside else root
        return parent

    children: dict[str | None, list[dict]] = {}
    for row in rows:
        parent = parent_of(row)
        children.setdefault(parent["id"] if parent and parent is not row else None, []).append(row)
    out: list[dict] = []

    def walk(parent_id: str | None, depth: int) -> None:
        for row in sorted(children.get(parent_id, []), key=lambda r: (r["start"], -r["ms"])):
            if any(row is seen for seen in out):
                continue
            row["depth"] = depth
            out.append(row)
            walk(row["id"], depth + 1)

    walk(None, 0)
    # The slow hop: the longest call. Where a call made inside it took most of its time,
    # that one is marked as part of it, and so on down.
    counted = [r for r in out if r["kind"] == "hop" and not r.get("instant") and r["mark"] not in ("cancelled", "unused")]
    top = [r for r in counted if r["depth"] == min((c["depth"] for c in counted), default=0)]
    if top and len(out) > 1:
        slow = max(top, key=lambda r: r["ms"])
        slow["slowest"] = True
        while True:
            inside = [c for c in children.get(slow["id"], []) if c in counted and c["ms"] >= 0.8 * slow["ms"]]
            if not inside:
                break
            slow = max(inside, key=lambda r: r["ms"])
            slow["slow_part"] = True
    return [{"id": r["id"], "depth": r["depth"], "kind": r["kind"], "component": r["component"], "label": r["label"],
             "detail": r["detail"], "family": r["family"],
             "start": round(r["start"], 1), "ms": round(r["ms"], 1), "status": r.get("status") or "", "mark": r["mark"],
             "live": bool(r.get("live")), "instant": bool(r.get("instant")), "slowest": bool(r.get("slowest")),
             "slow_part": bool(r.get("slow_part"))}
            for r in out]


def new_span_id() -> str:
    return secrets.token_hex(8)


def now_ns() -> int:
    return time.time_ns()
