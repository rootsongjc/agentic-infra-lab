"""Calls to Agentgateway's MCP endpoint made by the application itself.

Used for one thing here: with the `operator` key, run a command in a sandbox through the
gateway, exactly as the agent would (docs/demo.md, sections 3 and 10).
"""
from __future__ import annotations

import json

import httpx

ACCEPT = "application/json, text/event-stream"


def _result(response: httpx.Response) -> dict:
    """The JSON-RPC message of a Streamable HTTP answer, plain JSON or a one-event stream."""
    if response.status_code >= 400:
        raise RuntimeError(f"gateway /mcp answered HTTP {response.status_code}: {response.text[:200]}")
    if response.headers.get("content-type", "").startswith("text/event-stream"):
        for line in response.text.splitlines():
            if line.startswith("data:"):
                message = json.loads(line[5:])
                if "result" in message or "error" in message:
                    return message
        raise RuntimeError("no JSON-RPC answer in the event stream")
    return response.json()


async def call_tool(gateway_url: str, key: str, tool: str, arguments: dict, *, traceparent: str | None = None,
                    timeout: float = 120.0) -> dict:
    """One MCP session: initialize, call one tool, return its result."""
    headers = {"Authorization": f"Bearer {key}", "Accept": ACCEPT, "Content-Type": "application/json"}
    if traceparent:
        headers["traceparent"] = traceparent
    url = gateway_url.rstrip("/") + "/mcp"
    async with httpx.AsyncClient(timeout=timeout, trust_env=False) as client:
        init = await client.post(url, headers=headers, json={
            "jsonrpc": "2.0", "id": 1, "method": "initialize",
            "params": {"protocolVersion": "2025-06-18", "capabilities": {},
                       "clientInfo": {"name": "ail-demo", "version": "0"}}})
        _result(init)
        if session := init.headers.get("mcp-session-id"):
            headers["Mcp-Session-Id"] = session
        await client.post(url, headers=headers, json={"jsonrpc": "2.0", "method": "notifications/initialized"})
        answer = _result(await client.post(url, headers=headers, json={
            "jsonrpc": "2.0", "id": 2, "method": "tools/call", "params": {"name": tool, "arguments": arguments}}))
        if "error" in answer:
            raise RuntimeError(f"tool {tool}: {answer['error'].get('message', answer['error'])}")
        return answer["result"]


def tool_text(result: dict) -> str:
    """The text a command printed, out of an MCP tool result, whatever shape the server gave it."""
    found: list[str] = []

    def walk(node) -> None:
        if isinstance(node, dict):
            if isinstance(node.get("text"), str):
                text = node["text"]
                try:
                    walk(json.loads(text))      # a JSON document carried as text
                except ValueError:
                    found.append(text)
            for key, value in node.items():
                if key != "text":
                    walk(value)
        elif isinstance(node, list):
            for item in node:
                walk(item)

    walk(result.get("structuredContent") or result.get("content") or result)
    return "\n".join(dict.fromkeys(found))


def exit_code(result: dict) -> int | None:
    """The exit code of the command an MCP tool result reports, or None when it reports none."""
    def walk(node):
        if isinstance(node, dict):
            if isinstance(node.get("exit_code"), int):
                return node["exit_code"]
            for key, value in node.items():
                if key == "text" and isinstance(value, str):
                    try:
                        value = json.loads(value)
                    except ValueError:
                        continue
                found = walk(value)
                if found is not None:
                    return found
        elif isinstance(node, list):
            for item in node:
                found = walk(item)
                if found is not None:
                    return found
        return None

    return walk(result.get("structuredContent") or result.get("content") or result)
