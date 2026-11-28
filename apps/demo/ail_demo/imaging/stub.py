"""The local stub: a visible, deterministic transformation with no network and no key.

It is NOT an image model and must never be shown as one: the picture it returns carries
a banner that says so. It exists so that the whole flow can be developed and rehearsed
before a provider is chosen.
"""
from __future__ import annotations

import asyncio
import hashlib
import io

from PIL import Image, ImageDraw, ImageFont, ImageOps


class StubBackend:
    name = "stub"
    real = False
    mode = "stub"

    def __init__(self, requested: str = "stub") -> None:
        self.requested = requested  # what was configured; differs when a key was missing

    async def edit(self, image: bytes, prompt: str) -> bytes:
        return await asyncio.to_thread(self._edit, image, prompt)

    @staticmethod
    def _edit(image: bytes, prompt: str) -> bytes:
        picture = Image.open(io.BytesIO(image)).convert("RGB")
        digest = hashlib.sha256(prompt.encode()).digest()
        # A duotone whose colours follow from the prompt, then posterised: obviously processed.
        dark = tuple(b // 3 for b in digest[:3])
        light = tuple(160 + b // 3 for b in digest[3:6])
        out = ImageOps.posterize(ImageOps.colorize(ImageOps.grayscale(picture), dark, light), 3)
        draw = ImageDraw.Draw(out)
        size = max(18, out.width // 28)
        try:
            font = ImageFont.load_default(size=size)
        except TypeError:  # older Pillow
            font = ImageFont.load_default()
        text = "STUB: no image model was called"
        draw.rectangle([0, 0, out.width, size * 2], fill=(0, 0, 0))
        draw.text((size // 2, size // 2), text, fill=(255, 220, 0), font=font)
        buffer = io.BytesIO()
        out.save(buffer, "JPEG", quality=88)
        return buffer.getvalue()
