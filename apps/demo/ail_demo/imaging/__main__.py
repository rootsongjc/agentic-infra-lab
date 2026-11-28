"""Try the configured image backend once, outside the cluster:

    AIL_IMAGE_BACKEND=dashscope IMAGE_API_KEY=... python -m ail_demo.imaging in.jpg out.jpg "make everyone fly"

With a provider and a key this makes ONE call to that provider, which is billed. Without
a key it runs the stub and says so. The key is read from the environment and never printed.
"""
import asyncio
import sys
import time

from ..config import Settings
from . import make_backend


def main() -> int:
    if len(sys.argv) != 4:
        print(__doc__, file=sys.stderr)
        return 2
    source, target, prompt = sys.argv[1:]
    backend = make_backend(Settings())
    print(f"backend: {backend.name} ({'real provider, this call is billed' if backend.real else 'STUB, no image model'})")
    started = time.monotonic()
    try:
        result = asyncio.run(backend.edit(open(source, "rb").read(), prompt))
    except Exception as exc:
        print(f"failed after {time.monotonic() - started:.1f} s: {type(exc).__name__}: {exc}")
        return 1
    open(target, "wb").write(result)
    print(f"ok: {len(result)} bytes in {time.monotonic() - started:.1f} s -> {target}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
