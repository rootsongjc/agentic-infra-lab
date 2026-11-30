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
import json
import time

import httpx

from ..config import Settings
from . import AVOID, BackendError


def _cause(exc: Exception, url: str) -> str:
    """What the transport said went wrong, without the signed URL: enough to tell a name
    that did not resolve from a connection that was refused or timed out."""
    return (str(exc).replace(url, "<url>").split("?")[0] or "no detail")[:80]


def _data_url(image: bytes) -> str:
    return "data:image/jpeg;base64," + base64.b64encode(image).decode()


class _Http:
    real = True
    mode = "edit"
    timeout = 120.0
    FETCH_WAITS = (0, 1, 2, 4, 8, 8, 10)   # seconds before each try to download a result
    WARM_WAITS = (0, 1, 2)                 # seconds before each try to look a name up ahead
    result_host: str | None = None         # where the last result was served from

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
        # provider twice: on 2026-11-29 the name of the result's host did not resolve in
        # the cluster, twice within 20 s; on 2026-11-30, in the owner's rehearsal, four
        # tries over 7 s all failed to connect, and 90 s later the same pod reached the
        # host in 0.1 s. So the tries now span FETCH_WAITS (33 s: longer than the 30 s for
        # which the cluster's DNS keeps an answer, a failed one included), and the error
        # says what kind of failure it was. The URL is signed: errors name the host only.
        host, problem = httpx.URL(url).host, ""
        self.result_host = host
        for wait in self.FETCH_WAITS:
            await asyncio.sleep(wait)
            try:
                got = await client.get(url)
            except httpx.TransportError as exc:
                problem = f"{type(exc).__name__} ({_cause(exc, url)})"
                continue
            if got.status_code < 500:
                if got.status_code >= 400:
                    raise BackendError(f"fetching the result from {host} failed: HTTP {got.status_code}")
                return got.content
            problem = f"HTTP {got.status_code}"
        raise BackendError(f"fetching the result from {host} failed {len(self.FETCH_WAITS)} times "
                           f"over {sum(self.FETCH_WAITS)} s: {problem}")

    async def _resolve(self, host: str) -> None:
        await asyncio.get_running_loop().getaddrinfo(host, 443)

    async def warm_names(self, hosts: list[str]) -> None:
        """Looks the names up ahead of their use, so that the cluster's DNS holds them when
        the request is made. A lookup that fails is tried again; nothing here raises."""
        async def one(host: str) -> None:
            for wait in self.WARM_WAITS:
                await asyncio.sleep(wait)
                try:
                    await self._resolve(host)
                    return
                except OSError:
                    continue
        await asyncio.gather(*(one(host) for host in dict.fromkeys(h for h in hosts if h)))


class GatewayBackend(_Http):
    name = "gateway"

    async def edit(self, image: bytes, prompt: str) -> bytes:
        url = self.settings.gateway_url.rstrip("/") + "/v1/images/edits"
        async with self._client() as client:
            body = self._check(await client.post(
                url, data={"model": self.settings.image_model or "image-edit", "prompt": prompt},
                files={"image": ("photo.jpg", image, "image/jpeg")}))
            return await self._fetch(client, body["data"][0])


def azure_size(image: bytes, pixels: int) -> str:
    """`size` for an Azure GPT-image deployment: the photo's own shape, both sides multiples
    of 16, at least 655,360 pixels in total (the documented minimum for an arbitrary size;
    1008x672 was accepted by gpt-image-2.5-flare on 2026-11-29), aspect ratio within 3:1."""
    import io
    import math

    from PIL import Image

    width, height = Image.open(io.BytesIO(image)).size
    ratio = min(max(width / height, 1 / 3), 3)
    pixels = min(max(pixels, 655_360), 8_294_400)
    h = math.ceil(math.sqrt(pixels / ratio) / 16) * 16
    w = math.ceil(h * ratio / 16) * 16
    return f"{w}x{h}"


class AzureBackend(_Http):
    """Azure, a GPT-image deployment (the owner's choice since 2026-11-29: gpt-image-2.5-flare).

    Read against the official reference and how-to on 2026-11-29 and then called:
    POST {endpoint}/openai/v1/images/edits, multipart form data, `api-key` header, `model`
    is the deployment's name; the answer carries the picture as base64. A picture the
    service's safety system rejects comes back as HTTP 400 with code `moderation_blocked`
    (seen: a synthetic group picture with child-like figures, rejected at the output stage).
    `input_fidelity`, documented for edits, is refused by gpt-image-2.5-flare ("does not
    support the 'input_fidelity' parameter") and is not sent.
    """
    name = "azure"
    # A new connection from Beijing to the resource (eastern United States) costs about a second before
    # the first byte is sent, and the answer then comes down a cold connection. So one
    # connection is kept, opened when a job starts (warm) and used by its edit some seconds later.
    KEEP_ALIVE = 120.0

    def __init__(self, settings: Settings, transport: httpx.AsyncBaseTransport | None = None) -> None:
        super().__init__(settings, transport)
        self._kept: httpx.AsyncClient | None = None
        self.timing: dict[str, int] = {}   # of the last edit's winning request, in ms: first_byte, download
        self.copies: list[dict] = []       # of the last edit: what became of each request of the race

    def _keep(self) -> httpx.AsyncClient:
        if self._kept is None or self._kept.is_closed:
            self._kept = httpx.AsyncClient(timeout=self.timeout, transport=self._transport, trust_env=False,
                                           limits=httpx.Limits(max_keepalive_connections=self.settings.azure_race + 1,
                                                               keepalive_expiry=self.KEEP_ALIVE))
        return self._kept

    async def warm(self) -> None:
        """Opens the connections, one for each request of the race, with requests that are
        not billed (the list of models)."""
        async def one() -> None:
            try:
                await self._keep().get(self.settings.azure_endpoint + "/openai/v1/models",
                                       headers={"api-key": self.settings.azure_key}, timeout=8.0)
            except httpx.HTTPError:
                pass   # the edit opens its own connection then
        await asyncio.gather(*(one() for _ in range(self.settings.azure_race)))

    async def _one(self, record: dict, image: bytes, data: dict, tries: int) -> bytes:
        """One request. Returns the picture or raises BackendError; `record` says what became of it."""
        conf = self.settings
        url = conf.azure_endpoint + "/openai/v1/images/edits"
        client, status, raw = self._keep(), 0, b""
        record["start_ns"] = time.time_ns()
        try:
            for attempt in range(1, tries + 1):
                started = time.monotonic()
                try:
                    async with client.stream("POST", url, data=data, files={"image": ("photo.jpg", image, "image/jpeg")},
                                             headers={"api-key": conf.azure_key}) as response:
                        first = time.monotonic()
                        status, raw = response.status_code, await response.aread()
                    record["first_byte"], record["download"] = int((first - started) * 1000), int((time.monotonic() - first) * 1000)
                    break
                except httpx.TransportError as exc:
                    # Seen from this Mac: the connection dropped with no answer, 2 times in 13.
                    # Whether a dropped request was billed is not known.
                    if attempt == tries:
                        record["outcome"] = "dropped"
                        raise BackendError("no answer from the image provider" + (", twice" if tries > 1 else "")
                                           + f": {type(exc).__name__}") from exc
            try:
                body = json.loads(raw)
            except ValueError as exc:
                record["outcome"] = "failed"
                raise BackendError(f"image provider answered HTTP {status} without JSON") from exc
            if status >= 400:
                error = body.get("error") or {}
                if error.get("code") == "moderation_blocked":
                    stage = (error.get("moderation_details") or {}).get("moderation_stage", "?")
                    record["outcome"] = "refused"
                    raise BackendError(f"the picture was refused by the provider's safety system (stage: {stage})")
                record["outcome"] = "failed"
                raise BackendError(f"image provider answered HTTP {status}: "
                                   f"{error.get('code', '')} {str(error.get('message', ''))[:160]}")
            try:
                picture = base64.b64decode(body["data"][0]["b64_json"])
            except (KeyError, IndexError, TypeError) as exc:
                record["outcome"] = "failed"
                raise BackendError("image provider returned no image") from exc
            record["outcome"] = "picture"
            return picture
        except asyncio.CancelledError:
            record["outcome"] = "cancelled"
            raise
        except BackendError as exc:
            record["error"] = str(exc)
            raise
        finally:
            record["end_ns"] = time.time_ns()
            record["ms"] = (record["end_ns"] - record["start_ns"]) // 1_000_000

    async def edit(self, image: bytes, prompt: str) -> bytes:
        picture, self.copies = await self.edit_raced(image, prompt)
        return picture

    async def edit_raced(self, image: bytes, prompt: str) -> tuple[bytes, list[dict]]:
        """Sends `azure_race` identical requests at once and returns the first picture, with
        what became of each request. A request that is refused or dropped does not matter
        while another is still under way; the edit fails only when all of them have, and the
        error then carries the same records as `copies`. The records belong to this call:
        edits that overlap (several jobs at once) do not see each other's."""
        conf = self.settings
        data = {"model": conf.azure_deployment, "prompt": prompt, "n": "1",
                "size": azure_size(image, conf.image_pixels), "quality": conf.azure_quality, "output_format": "jpeg"}
        race = conf.azure_race
        copies = [{"n": n, "outcome": "running", "won": False} for n in range(1, race + 1)]
        # Alone, a dropped request is sent once more; in a race the other requests are the second try.
        tasks = {asyncio.create_task(self._one(record, image, data, tries=2 if race == 1 else 1)): record
                 for record in copies}
        pending = set(tasks)
        try:
            while pending:
                done, pending = await asyncio.wait(pending, return_when=asyncio.FIRST_COMPLETED)
                # Two answers in the same instant: the lower number is used, the other is said to have answered too.
                for task in sorted(done, key=lambda t: tasks[t]["n"]):
                    if task.exception() is None:
                        record = tasks[task]
                        record["won"] = True
                        self.timing = {"first_byte": record["first_byte"], "download": record["download"]}
                        picture = task.result()
                        for other in pending:
                            other.cancel()
                        if pending:   # their records say "cancelled" before they are handed back
                            await asyncio.gather(*pending, return_exceptions=True)
                        return picture, copies
            failed = [record for record in copies if record.get("error")]
            first = next((r for r in failed if r["outcome"] == "refused"), failed[0])
            counts = ", ".join(f"{sum(r['outcome'] == o for r in failed)} {o}" for o in ("refused", "dropped", "failed")
                               if any(r["outcome"] == o for r in failed))
            error = BackendError(first["error"] if race == 1 else f"all {race} requests failed ({counts}): {first['error']}")
            error.copies = copies
            raise error
        finally:
            for task in tasks:
                if not task.done():
                    task.cancel()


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

    async def warm(self) -> None:
        """The provider's name, and the name its last result was served from (results come
        from a storage host of their own; it is not known before the first result)."""
        base = self.settings.image_base_url or "https://dashscope.aliyuncs.com/api/v1"
        await self.warm_names([httpx.URL(base).host, self.result_host])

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


ADAPTERS = {"azure": AzureBackend, "gateway": GatewayBackend, "dashscope": DashScopeBackend, "ark": ArkBackend, "bfl": BflBackend}
