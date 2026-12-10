import asyncio
import json

import httpx

from ail_demo.model_usage import ModelProxy


class Chunks(httpx.AsyncByteStream):
    def __init__(self, *chunks):
        self.chunks = chunks

    async def __aiter__(self):
        for chunk in self.chunks:
            yield chunk


def test_model_proxy_preserves_sse_and_records_the_tool_token_and_final_usage(monkeypatch):
    ticks = iter([10.0, 10.4])
    monkeypatch.setattr("ail_demo.model_usage.monotonic", lambda: next(ticks))
    chunks = (
        b'data: {"choices":[{"delta":{"role":"assistant","content":""}}]}\r\n\r\n',
        b'data: {"choices":[{"delta":{"tool_calls":[{"index":0,"function":',
        b'{"name":"inspect"}}]}}]}\n\n',
        b'data: {"choices":[],"usage":{"prompt_tokens":25,"completion_tokens":8,'
        b'"total_tokens":33,"prompt_tokens_details":{"cached_tokens":9}},'
        b'"timings":{"prompt_ms":70,"predicted_per_second":31.5}}\n\n',
        b'data: [DONE]\n\n',
    )
    calls = []

    def upstream(request):
        assert str(request.url) == "http://gateway/v1/chat/completions"
        assert request.headers["traceparent"] == "job-trace"
        body = json.loads(request.content)
        assert body["stream_options"] == {"include_usage": True, "example": 1}
        assert body["messages"] == [{"role": "user", "content": "check"}]
        return httpx.Response(200, headers={"content-type": "text/event-stream"}, stream=Chunks(*chunks))

    async def run():
        async with httpx.AsyncClient(transport=httpx.MockTransport(upstream)) as client:
            proxy = ModelProxy("http://gateway", client)
            proxy.sessions["session"] = lambda: calls.append
            async with httpx.AsyncClient(transport=httpx.ASGITransport(app=proxy.app()),
                                         base_url="http://relay") as local:
                reply = await local.post("/session/v1/chat/completions", headers={"traceparent": "job-trace"},
                                         json={"model": "qwen3-4b", "stream": True,
                                               "stream_options": {"example": 1},
                                               "messages": [{"role": "user", "content": "check"}]})
                assert reply.content == b"".join(chunks)

    asyncio.run(run())
    assert calls == [{"model": "qwen3-4b", "ok": True, "input_tokens": 25, "output_tokens": 8,
                      "total_tokens": 33, "cached_tokens": 9, "ttft_ms": 400,
                      "prefill_ms": 70, "tokens_per_second": 31.5}]


def test_model_proxy_tracks_only_active_turns_and_preserves_missing_metrics():
    calls = []
    active = None

    def upstream(request):
        assert "stream_options" not in json.loads(request.content)
        return httpx.Response(200, json={"usage": {"prompt_tokens": 0, "completion_tokens": 0}})

    async def run():
        nonlocal active
        async with httpx.AsyncClient(transport=httpx.MockTransport(upstream)) as client:
            proxy = ModelProxy("http://gateway", client)
            proxy.sessions["session"] = lambda: active
            async with httpx.AsyncClient(transport=httpx.ASGITransport(app=proxy.app()),
                                         base_url="http://relay") as local:
                assert (await local.post("/unknown/v1/chat/completions", json={})).status_code == 404
                await local.post("/session/v1/chat/completions", json={"model": "qwen3-4b"})
                active = calls.append
                await local.post("/session/v1/chat/completions", json={"model": "qwen3-4b"})

    asyncio.run(run())
    assert calls == [{"model": "qwen3-4b", "ok": True, "input_tokens": 0,
                      "output_tokens": 0, "total_tokens": 0}]
