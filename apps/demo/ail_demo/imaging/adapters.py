"""Adapters for the candidate providers of docs/deployment-options.md, section 6.

None of them has been run against its provider: no key exists and no paid call was made.
Each is written from the provider's public API reference and is covered only by tests of
the request it builds and the response it reads.

  gateway    OpenAI-shaped /v1/images/edits through Agentgateway, the route the manifests
             already have (`image-edit`); the gateway holds the key. For OpenAI GPT Image
             and for any provider with that API shape.
  dashscope  Alibaba Model Studio, Qwen-Image-Edit (its own JSON API).
  ark        Volcengine Ark, Doubao Seedream (OpenAI-shaped /images/generations with an image).
  bfl        Black Forest Labs, FLUX.2 (asynchronous: submit, then poll).

`dashscope`, `ark` and `bfl` call the provider directly with the key from the environment,
because their APIs are not the model API the gateway route speaks. That is a deviation
from "the gateway holds the provider's key" and is listed in docs/local.md.
"""
from __future__ import annotations

import asyncio
import base64

import httpx

from ..config import Settings
from . import BackendError


def _data_url(image: bytes) -> str:
    return "data:image/jpeg;base64," + base64.b64encode(image).decode()


class _Http:
    real = True
    timeout = 120.0

    def __init__(self, settings: Settings, transport: httpx.AsyncBaseTransport | None = None) -> None:
        self.settings = settings
        self._transport = transport

    def _client(self) -> httpx.AsyncClient:
        # trust_env=False: the provider is called directly, never through an inherited proxy.
        return httpx.AsyncClient(timeout=self.timeout, transport=self._transport, trust_env=False)

    @staticmethod
    def _check(response: httpx.Response) -> dict:
        if response.status_code >= 400:
            raise BackendError(f"image provider answered HTTP {response.status_code}: {response.text[:200]}")
        return response.json()

    async def _fetch(self, client: httpx.AsyncClient, item: dict) -> bytes:
        """An image from a response entry that carries either base64 data or a URL."""
        if item.get("b64_json"):
            return base64.b64decode(item["b64_json"])
        url = item.get("url") or item.get("image") or item.get("sample")
        if not url:
            raise BackendError("image provider returned no image")
        got = await client.get(url)
        if got.status_code >= 400:
            raise BackendError(f"fetching the result failed: HTTP {got.status_code}")
        return got.content


class GatewayBackend(_Http):
    name = "gateway"

    async def edit(self, image: bytes, prompt: str) -> bytes:
        url = self.settings.gateway_url.rstrip("/") + "/v1/images/edits"
        async with self._client() as client:
            body = self._check(await client.post(
                url, data={"model": self.settings.image_model or "image-edit", "prompt": prompt},
                files={"image": ("photo.jpg", image, "image/jpeg")}))
            return await self._fetch(client, body["data"][0])


class DashScopeBackend(_Http):
    name = "dashscope"

    async def edit(self, image: bytes, prompt: str) -> bytes:
        base = self.settings.image_base_url or "https://dashscope.aliyuncs.com/api/v1"
        payload = {"model": self.settings.image_model or "qwen-image-edit",
                   "input": {"messages": [{"role": "user", "content": [{"image": _data_url(image)}, {"text": prompt}]}]},
                   "parameters": {"watermark": False}}
        async with self._client() as client:
            body = self._check(await client.post(
                base.rstrip("/") + "/services/aigc/multimodal-generation/generation", json=payload,
                headers={"Authorization": f"Bearer {self.settings.image_api_key}"}))
            try:
                content = body["output"]["choices"][0]["message"]["content"]
                item = next(c for c in content if "image" in c)
            except (KeyError, IndexError, StopIteration) as exc:
                raise BackendError("image provider returned no image") from exc
            return await self._fetch(client, item)


class ArkBackend(_Http):
    name = "ark"

    async def edit(self, image: bytes, prompt: str) -> bytes:
        base = self.settings.image_base_url or "https://ark.cn-beijing.volces.com/api/v3"
        payload = {"model": self.settings.image_model or "doubao-seedream-4-0", "prompt": prompt,
                   "image": _data_url(image), "response_format": "b64_json", "watermark": False}
        async with self._client() as client:
            body = self._check(await client.post(
                base.rstrip("/") + "/images/generations", json=payload,
                headers={"Authorization": f"Bearer {self.settings.image_api_key}"}))
            return await self._fetch(client, body["data"][0])


class BflBackend(_Http):
    name = "bfl"
    poll_seconds = 1.0

    async def edit(self, image: bytes, prompt: str) -> bytes:
        base = self.settings.image_base_url or "https://api.bfl.ai/v1"
        headers = {"x-key": self.settings.image_api_key}
        async with self._client() as client:
            task = self._check(await client.post(
                f"{base.rstrip('/')}/{self.settings.image_model or 'flux-2-klein-4b'}",
                json={"prompt": prompt, "input_image": base64.b64encode(image).decode()}, headers=headers))
            for _ in range(int(self.timeout / self.poll_seconds)):
                state = self._check(await client.get(task["polling_url"], headers=headers))
                if state.get("status") == "Ready":
                    return await self._fetch(client, state["result"])
                if state.get("status") not in ("Pending", "Queued", "Processing", None):
                    raise BackendError(f"image provider reported {state.get('status')}")
                await asyncio.sleep(self.poll_seconds)
        raise BackendError("image provider did not finish in time")


ADAPTERS = {"gateway": GatewayBackend, "dashscope": DashScopeBackend, "ark": ArkBackend, "bfl": BflBackend}
