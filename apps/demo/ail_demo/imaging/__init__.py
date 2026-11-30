"""The image-editing backend: one small interface, a local stub, and provider adapters.

`edit(image, prompt)` takes JPEG bytes and an editing prompt and returns image bytes.
Which implementation runs is configuration (AIL_IMAGE_BACKEND). With nothing configured
it is Azure (`azure`) when its settings are present, else Alibaba Model Studio
(`dashscope`) when there is a key, else the stub; with Azure and a key, Model Studio
steps in when Azure refuses or fails (`resolve_kind`, `make_backend`). A backend whose
credentials are missing never runs, the stub does instead: nothing here calls a paid API
unless credentials were supplied.
"""
from __future__ import annotations

from typing import Protocol

from ..config import Settings


class ImageBackend(Protocol):
    name: str
    real: bool  # False for the stub: every screen that shows its output must say so
    # What the result is, which every screen must say:
    #   "edit"       an image model changed the photo itself
    #   "reimagine"  a new picture drawn from a description of the photo; the people in it
    #                are not the people in the photo (the optional Zhipu backend)
    #   "stub"       no image model at all
    mode: str

    async def edit(self, image: bytes, prompt: str) -> bytes: ...


class BackendError(RuntimeError):
    """The provider refused or failed. The message is safe to show; it never holds a key."""


# One rule for every theme (owner, 2026-11-29): the people stay themselves, the world
# changes. This sentence is added by the application to every prompt for a backend that
# edits, so that it does not hang on how the small model words its prompt; the screen
# shows it as added. The wording follows the provider's own examples ("keep the facial
# features of the person in the input picture", "do not change the people in the photo").
KEEP_PEOPLE = ("Keep every person from the photo: the same number of people, each with their own face, hairstyle, "
               "skin tone, glasses, beard, body shape and clothing colours, every face fully visible. "
               "Do not add or remove anyone. Keep any banner or sign the people hold, with its text unchanged.")
# For providers that take a negative prompt (Alibaba's qwen-image-2.0 series does).
AVOID = "covered face, helmet on head, closed visor, mask, changed face, changed hairstyle, extra people, missing people"

# Owner decisions, 2026-11-29. First Alibaba Model Studio (Bailian), which edits the photo
# itself (Zhipu was chosen for a few hours before that and set aside: its image API takes
# no input image). Then, the same day, Azure (gpt-image-2.5) on the account of the owner's
# company, because Bailian is billed to him. Azure runs when its settings are present;
# Bailian is what runs without them, and what steps in when Azure refuses or fails.
DEFAULT_PROVIDER = "azure"
SECOND_PROVIDER = "dashscope"


def resolve_kind(configured: str, has_key: bool, has_azure: bool = False) -> str:
    """Which backend runs. Nothing configured: Azure if its settings are present, else
    Model Studio if there is a key, else the stub. A backend whose credentials are
    missing is never called: the stub runs instead (except `gateway`, where the gateway
    holds the key)."""
    kind = configured or (DEFAULT_PROVIDER if has_azure else SECOND_PROVIDER if has_key else "stub")
    if kind == "azure":
        return "azure" if has_azure else "stub"
    if kind != "gateway" and not has_key:
        return "stub"
    return kind


def kind_of(settings: Settings) -> str:
    return resolve_kind(settings.image_backend, bool(settings.image_api_key), settings.has_azure)


def make_backend(settings: Settings) -> ImageBackend:
    from . import adapters, stub, zhipu

    known = {**adapters.ADAPTERS, "zhipu": zhipu.ZhipuBackend}
    kind = kind_of(settings)
    if kind == "stub":
        return stub.StubBackend(requested=settings.image_backend or "stub")
    if kind not in known:
        raise ValueError(f"unknown AIL_IMAGE_BACKEND '{kind}' (expected: stub, {', '.join(sorted(known))})")
    backend = known[kind](settings)
    if kind == "azure" and settings.image_api_key and settings.image_fallback:
        backend.fallback = known[SECOND_PROVIDER](settings)   # used by the worker, which says so on the screen
    return backend
