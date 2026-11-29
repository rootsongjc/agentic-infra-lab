"""Adapters for providers that EDIT the photo itself. `dashscope`, Alibaba Model Studio
(Bailian), is the provider the owner chose (2026-11-29) and the default when a key is
present. (Zhipu, in imaging/zhipu.py, cannot edit and is an option that is not used.)

`dashscope` HAS BEEN RUN AGAINST ITS PROVIDER (2026-11-29, pictures without people; see
apps/demo/README.md, "Observed"): the address, the key, the request and the answer are as
read below. The others have never been called; the tests cover only the request each one
builds and the answer it reads.

`dashscope` was read twice against the provider's current official API reference, `ark`
once, on 2026-11-29 (request and response shape, by reading, not by calling):

  dashscope  Alibaba Model Studio, Qwen-Image-Edit.
             https://help.aliyun.com/zh/model-studio/qwen-image-edit-api
             POST {base}/services/aigc/multimodal-generation/generation, `Authorization:
             Bearer`, one user message whose content is the image (a `data:` URL is
             accepted) and one text; the answer carries the URL of a PNG, valid 24 h.
             Models listed there: qwen-image-2.0 (faster; the default here) and
             qwen-image-2.0-pro. The call is synchronous: the page lists no asynchronous
             variant and says the SDK has none. Input: at most 10 MB, 384 to 3072 px a
             side recommended (ours: at most 1536 px). Output: PNG, about 1024x1024 pixels
             in total by default, in the input's aspect ratio. The watermark is off by
             default. For a mainland-China account the region is Beijing; its key does
             not work in Singapore. The page recommends a per-workspace address
             (https://{WorkspaceId}.cn-beijing.maas.aliyuncs.com) and says the address
             used here "can still be used"; AIL_IMAGE_BASE_URL selects the other.
  ark        Volcengine Ark, Doubao Seedream 4.0.
             https://www.volcengine.com/docs/82379/1541523
             POST {base}/images/generations, `Authorization: Bearer`, `image` as a
             `data:image/<lowercase format>;base64,` string, `response_format: b64_json`.
             `watermark` defaults to true there, so it is switched off; the default
             output is 2048x2048, so `size` is set to the photo's own shape. The model id
             `doubao-seedream-4-0-250828` was read on third-party copies of that page, not
             on the page itself: confirm it in the Ark console (AIL_IMAGE_MODEL overrides).

Written from the API shape only, not re-checked, kept as options:

  gateway    OpenAI-shaped /v1/images/edits through Agentgateway, the route the manifests
             already have (`image-edit`); the gateway holds the key.
  bfl        Black Forest Labs, FLUX.2 (asynchronous: submit, then poll).

`dashscope`, `ark` and `bfl` call the provider from the application with the key from its
environment. That is a deliberate, temporary deviation from "the gateway holds the
provider's key" (owner decision, 2026-11-29; docs/design.md, section 10).
"""
from __future__ import annotations

import asyncio
import base64

import httpx

from ..config import Settings
from . import AVOID, BackendError


def _data_url(image: bytes) -> str:
    return "data:image/jpeg;base64," + base64.b64encode(image).decode()


class _Http:
    real = True
    mode = "edit"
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
        # The picture exists and is paid for by now, so a passing failure to reach it is
        # retried rather than answered with a second paid request. Seen with the real
        # provider (2026-11-29): the name of the result's host did not resolve in the
        # cluster, twice within 20 s. The URL is signed: errors name the host only.
        host, problem = httpx.URL(url).host, ""
        for wait in (0, 1, 2, 4):
            await asyncio.sleep(wait)
            try:
                got = await client.get(url)
            except httpx.TransportError as exc:
                problem = type(exc).__name__
                continue
            if got.status_code < 500:
                if got.status_code >= 400:
                    raise BackendError(f"fetching the result from {host} failed: HTTP {got.status_code}")
                return got.content
            problem = f"HTTP {got.status_code}"
        raise BackendError(f"fetching the result from {host} failed four times: {problem}")


class GatewayBackend(_Http):
    name = "gateway"

    async def edit(self, image: bytes, prompt: str) -> bytes:
        url = self.settings.gateway_url.rstrip("/") + "/v1/images/edits"
        async with self._client() as client:
            body = self._check(await client.post(
                url, data={"model": self.settings.image_model or "image-edit", "prompt": prompt},
                files={"image": ("photo.jpg", image, "image/jpeg")}))
            return await self._fetch(client, body["data"][0])


def dashscope_size(image: bytes, pixels: int) -> str:
    """`size` for qwen-image-2.0: about `pixels` in total (the documented range is 512*512
    to 2048*2048), in the photo's own shape, both sides multiples of 16."""
    import io
    import math

    from PIL import Image

    width, height = Image.open(io.BytesIO(image)).size
    pixels = min(max(pixels, 512 * 512), 2048 * 2048)
    scale = math.sqrt(pixels / (width * height))
    return f"{max(16, round(width * scale / 16) * 16)}*{max(16, round(height * scale / 16) * 16)}"


class DashScopeBackend(_Http):
    name = "dashscope"

    async def edit(self, image: bytes, prompt: str) -> bytes:
        base = self.settings.image_base_url or "https://dashscope.aliyuncs.com/api/v1"
        payload = {"model": self.settings.image_model or "qwen-image-2.0",
                   "input": {"messages": [{"role": "user", "content": [{"image": _data_url(image)}, {"text": prompt}]}]},
                   # One picture, no provider watermark, and the prompt as the agent wrote it.
                   # A smaller output than the default megapixel is quicker (measured: about
                   # 2.8 s at 0.4 megapixels, 3.1 s at 0.6, 3.7 s at the default); the photo's shape is kept.
                   "parameters": {"n": 1, "watermark": False, "prompt_extend": False, "negative_prompt": AVOID,
                                  "size": dashscope_size(image, self.settings.image_pixels)}}
        async with self._client() as client:
            body = self._check(await client.post(
                base.rstrip("/") + "/services/aigc/multimodal-generation/generation", json=payload,
                headers={"Authorization": f"Bearer {self.settings.image_api_key}"}))
            if body.get("code"):   # a failure can come with HTTP 200: {"code": ..., "message": ...}
                raise BackendError(f"image provider refused: {body['code']}: {str(body.get('message', ''))[:160]}")
            try:
                content = body["output"]["choices"][0]["message"]["content"]
                item = next(c for c in content if "image" in c)
            except (KeyError, IndexError, StopIteration) as exc:
                raise BackendError("image provider returned no image") from exc
            return await self._fetch(client, item)


def ark_size(image: bytes) -> str:
    """`size` for Seedream 4.0: the photo's own shape, scaled up if needed to the documented
    minimum of 921,600 pixels (the maximum is 4096x4096; the aspect ratio must be within 1:16)."""
    import io
    import math

    from PIL import Image

    width, height = Image.open(io.BytesIO(image)).size
    scale = max(1.0, math.sqrt(921_600 / (width * height)))
    return f"{math.ceil(width * scale)}x{math.ceil(height * scale)}"


class ArkBackend(_Http):
    name = "ark"

    async def edit(self, image: bytes, prompt: str) -> bytes:
        base = self.settings.image_base_url or "https://ark.cn-beijing.volces.com/api/v3"
        payload = {"model": self.settings.image_model or "doubao-seedream-4-0-250828", "prompt": prompt,
                   "image": _data_url(image), "size": ark_size(image), "response_format": "b64_json",
                   "sequential_image_generation": "disabled", "stream": False, "watermark": False}
        async with self._client() as client:
            body = self._check(await client.post(
                base.rstrip("/") + "/images/generations", json=payload,
                headers={"Authorization": f"Bearer {self.settings.image_api_key}"}))
            if body.get("error") or not body.get("data"):
                detail = (body.get("error") or {}).get("message", "no image in the answer")
                raise BackendError(f"image provider refused: {str(detail)[:200]}")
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
