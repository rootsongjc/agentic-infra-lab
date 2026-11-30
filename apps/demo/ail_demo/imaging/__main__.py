"""Try the configured image backend once, outside the cluster:

    python -m ail_demo.imaging in.jpg out.jpg "put everyone on the Moon"       (settings from the environment)
    IMAGE_API_KEY=... python -m ail_demo.imaging --probe-image-input in.jpg out.jpg

The first runs the backend once: with a key that is billed (Zhipu: one vision call and one
picture). Without a key it runs the stub and says so. The second is Zhipu only: ONE
request that learns whether its image endpoint accepts an input image although the
documentation lists none (imaging/zhipu.py, probe_image_input). Use test pictures
without people. The key is read from the environment and never printed.
"""
import asyncio
import sys
import time

from ..config import Settings
from . import make_backend


def main() -> int:
    args = sys.argv[1:]
    probe = args[:1] == ["--probe-image-input"]
    if probe:
        args = args[1:] + [""]
    if len(args) != 3:
        print(__doc__, file=sys.stderr)
        return 2
    source, target, prompt = args
    backend = make_backend(Settings())
    print(f"backend: {backend.name}, mode: {backend.mode} "
          f"({'real provider, this is billed' if backend.real else 'STUB, no image model'})")
    photo = open(source, "rb").read()
    started = time.monotonic()
    try:
        if probe:
            if backend.name != "zhipu":
                print("the probe is for the zhipu backend with a key; nothing was sent")
                return 2
            verdict, result = asyncio.run(backend.probe_image_input(photo))
            print(verdict)
            if result is None:
                return 0
        elif hasattr(backend, "edit_detailed"):
            result, info = asyncio.run(backend.edit_detailed(photo, prompt))
            for key, value in info.items():
                print(f"{key}: {value}")
        else:
            result = asyncio.run(backend.edit(photo, prompt))
    except Exception as exc:
        print(f"failed after {time.monotonic() - started:.1f} s: {type(exc).__name__}: {exc}")
        return 1
    open(target, "wb").write(result)
    print(f"ok: {len(result)} bytes in {time.monotonic() - started:.1f} s -> {target}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
