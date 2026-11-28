"""Zhipu (bigmodel.cn): a two-step RE-IMAGINING of the photo, not an edit of it.

NOT THE DEFAULT. The owner chose Zhipu on 2026-11-29 and set it aside the same day for
Alibaba Model Studio, which edits the photo itself (imaging/adapters.py). This backend
stays selectable with AIL_IMAGE_BACKEND=zhipu.

Zhipu's image models take text only. Read on 2026-11-29 in the official documentation
(https://docs.bigmodel.cn; nothing was called): `glm-image` has input modality "text
(at most 1000 characters)", the request of POST /paas/v4/images/generations has `model`,
`prompt`, `quality`, `size`, `watermark_enabled` and `user_id`, and no documented field
takes an input image. So this backend cannot edit a photo. What it does instead:

  1. describe   A Zhipu vision model (POST /paas/v4/chat/completions; the photo as base64,
                the way the official example passes it) describes the photo in words:
                how many people and how they are arranged, the setting, colours, notable
                objects. It is told not to identify anyone.
  2. generate   `glm-image` draws a NEW picture from the theme plus that description.

The people in the result are invented by the image model: they will not look like the
people in the photo. Every place that shows the result must say so (`mode = "reimagine"`).

NEVER RUN AGAINST ZHIPU: no key existed when this was written. The request shapes are
held by unit tests; whether they work, how long they take and what comes out is unknown.

`probe_image_input` is one request that learns whether the image endpoint accepts an
undocumented input image after all; see its docstring.
"""
from __future__ import annotations

import base64
import io
import time

from ..config import Settings
from . import BackendError
from .adapters import _Http

BASE = "https://open.bigmodel.cn/api/paas/v4"
# "At most 1000 characters", per the glm-image page. Whether a Chinese character counts as
# one or as its three UTF-8 bytes is not documented, so the prompt is kept within 1000 by
# both counts: about 280 Chinese characters of description after the theme.
PROMPT_LIMIT = 1000

# The sizes the API reference recommends for glm-image, by shape.
SIZES = ((1280, 1280), (1568, 1056), (1056, 1568), (1472, 1088), (1088, 1472), (1728, 960), (960, 1728))

DESCRIBE = (
    "你在帮一位插画师。请用中文客观描述这张照片，供他据此重新画一张图，不超过250个字，只写一段话，不要标题和列表。"
    "依次写：大约有多少人、他们怎样排列和朝向（站或坐、前后排）；场地是什么样的空间；主要颜色和光线；显眼的物品。"
    "不要辨认或猜测任何人的身份、姓名、年龄、民族或职业，不要描述具体某个人的长相；把人只当作画面里的人物来写。"
)


def pick_size(image: bytes) -> str:
    """The recommended glm-image size whose shape is closest to the photo's."""
    from PIL import Image

    width, height = Image.open(io.BytesIO(image)).size
    best = min(SIZES, key=lambda s: abs(s[0] / s[1] - width / height))
    return f"{best[0]}x{best[1]}"


def compose(theme: str, description: str) -> tuple[str, bool]:
    """The image model's prompt: the theme first and whole, then as much of the description
    as the limit leaves, by characters and by UTF-8 bytes. Returns (prompt, whether the
    description was cut)."""
    head = f"{theme.strip()}。画面依据下面对一张现场照片的描述重新绘制，保持人数、排列和场地的大致样子："
    description = " ".join(description.split())
    kept = description[:max(0, PROMPT_LIMIT - len(head))]
    while kept and len((head + kept).encode()) > PROMPT_LIMIT:
        kept = kept[:-1]
    return (head + kept)[:PROMPT_LIMIT], len(kept) < len(description)


class ZhipuBackend(_Http):
    name = "zhipu"
    mode = "reimagine"   # not "edit": see the module docstring

    def _headers(self) -> dict:
        return {"Authorization": f"Bearer {self.settings.image_api_key}"}

    def _base(self) -> str:
        return (self.settings.image_base_url or BASE).rstrip("/")

    async def describe(self, client, image: bytes) -> str:
        payload = {"model": self.settings.zhipu_vision_model, "stream": False, "temperature": 0.2, "max_tokens": 1024,
                   "thinking": {"type": "disabled"},
                   "messages": [{"role": "user", "content": [
                       {"type": "image_url", "image_url": {"url": base64.b64encode(image).decode()}},
                       {"type": "text", "text": DESCRIBE}]}]}
        body = self._check(await client.post(f"{self._base()}/chat/completions", json=payload, headers=self._headers()))
        try:
            text = body["choices"][0]["message"]["content"]
        except (KeyError, IndexError, TypeError) as exc:
            raise BackendError("the vision model returned no description") from exc
        if not isinstance(text, str) or not text.strip():
            raise BackendError("the vision model returned no description")
        return text.strip()

    async def generate(self, client, prompt: str, size: str) -> bytes:
        payload = {"model": self.settings.image_model or "glm-image", "prompt": prompt, "size": size}
        body = self._check(await client.post(f"{self._base()}/images/generations", json=payload, headers=self._headers()))
        if not body.get("data"):
            detail = (body.get("error") or {}).get("message") or f"content filter: {body.get('content_filter')}"
            raise BackendError(f"the image model returned no picture: {str(detail)[:200]}")
        return await self._fetch(client, body["data"][0])

    async def edit_detailed(self, image: bytes, theme: str) -> tuple[bytes, dict]:
        """The picture, and what was done to get it: the description, the prompt, the timings."""
        async with self._client() as client:
            started = time.monotonic()
            description = await self.describe(client, image)
            described = time.monotonic()
            prompt, cut = compose(theme, description)
            picture = await self.generate(client, prompt, pick_size(image))
            done = time.monotonic()
        return picture, {"description": description, "image_prompt": prompt, "description_cut": cut,
                         "prompt_chars": len(prompt), "describe_ms": int((described - started) * 1000),
                         "generate_ms": int((done - described) * 1000)}

    async def edit(self, image: bytes, prompt: str) -> bytes:
        return (await self.edit_detailed(image, prompt))[0]

    async def probe_image_input(self, image: bytes) -> tuple[str, bytes | None]:
        """ONE request (billed like any picture if it is accepted): does the image endpoint
        take an input image, although the documentation lists none?

        It sends the documented request plus two undocumented fields carrying the photo,
        with an instruction that only makes sense if the photo is seen. Outcomes:
          refused   an error that names the extra fields or the request: no image input.
          accepted  a picture comes back. That alone proves nothing, because an API may
                    ignore fields it does not know: a person has to look at the picture.
                    If it is the photo with only the instructed change, the endpoint
                    edits, and real editing should replace the two-step pipeline.
        """
        data_url = "data:image/jpeg;base64," + base64.b64encode(image).decode()
        payload = {"model": self.settings.image_model or "glm-image", "size": pick_size(image),
                   "prompt": "保持这张照片完全不变，只把整个画面改成黑白，并在正中央加一个很大的红色圆点。",
                   "image": data_url, "image_url": data_url}
        async with self._client() as client:
            reply = await client.post(f"{self._base()}/images/generations", json=payload, headers=self._headers())
            if reply.status_code >= 400:
                return f"refused: HTTP {reply.status_code}: {reply.text[:300]}", None
            body = reply.json()
            if not body.get("data"):
                return f"refused or filtered: {str(body)[:300]}", None
            picture = await self._fetch(client, body["data"][0])
        return ("accepted: a picture came back. LOOK AT IT: if it is your photo in black and white with a red dot, "
                "the endpoint edits; if it is some other picture, the photo was ignored", picture)
