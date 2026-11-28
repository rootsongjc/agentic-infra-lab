#!/usr/bin/env python3
"""Runs INSIDE the job's sandbox: the first time the uploaded bytes are decoded.

Checks that /work/in.jpg is an image, applies its EXIF orientation, drops all metadata,
scales it to at most 1536 px on the long side and writes /work/normalized.jpg.
Prints one line of JSON with the facts. A file that is not an image exits non-zero.
"""
import json
import sys

from PIL import Image, ImageOps

MAX_SIDE = 1536
try:
    with Image.open("/work/in.jpg") as probe:
        probe.verify()
    picture = ImageOps.exif_transpose(Image.open("/work/in.jpg")).convert("RGB")
except Exception as exc:  # anything Pillow cannot read is refused
    print(json.dumps({"ok": False, "error": f"not a usable image: {type(exc).__name__}"}))
    sys.exit(1)
picture.thumbnail((MAX_SIDE, MAX_SIDE))
picture.save("/work/normalized.jpg", "JPEG", quality=90)
print(json.dumps({"ok": True, "width": picture.width, "height": picture.height,
                  "next": "now call the image tool with a precise editing prompt"}))
