"""The image-editing backend: one small interface, a local stub, and provider adapters.

`edit(image, prompt)` takes JPEG bytes and an editing prompt and returns image bytes.
Which implementation runs is configuration (AIL_IMAGE_BACKEND). Without a key the stub
runs, whatever was configured: nothing here calls a paid API unless a key was supplied.
"""
from __future__ import annotations

from typing import Protocol

from ..config import Settings


class ImageBackend(Protocol):
    name: str
    real: bool  # False for the stub: every screen that shows its output must say so

    async def edit(self, image: bytes, prompt: str) -> bytes: ...


class BackendError(RuntimeError):
    """The provider refused or failed. The message is safe to show; it never holds a key."""


def make_backend(settings: Settings) -> ImageBackend:
    from . import adapters, stub

    kind = settings.image_backend
    if kind == "stub" or not settings.image_api_key and kind != "gateway":
        return stub.StubBackend(requested=kind)
    if kind not in adapters.ADAPTERS:
        raise ValueError(f"unknown AIL_IMAGE_BACKEND '{kind}' (expected: stub, {', '.join(adapters.ADAPTERS)})")
    return adapters.ADAPTERS[kind](settings)
