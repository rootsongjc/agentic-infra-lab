#!/usr/bin/env python3
"""Runs INSIDE the job's sandbox: labels the edited picture and makes a thumbnail.

/work/edited.jpg -> /work/final.jpg (with a label: "AI-edited", or what /work/label.txt
says the picture is) and /work/thumb.jpg.
"""
import json
import sys

from PIL import Image, ImageDraw, ImageFont

try:
    picture = Image.open("/work/edited.jpg").convert("RGB")
except Exception as exc:
    print(json.dumps({"ok": False, "error": f"no edited picture yet: {type(exc).__name__}; call the image tool first"}))
    sys.exit(1)
size = max(14, picture.width // 48)
try:
    font = ImageFont.load_default(size=size)
except TypeError:
    font = ImageFont.load_default()
draw = ImageDraw.Draw(picture)
try:  # the application says what the picture is: an edit, or a picture drawn from a description
    text = open("/work/label.txt").read().strip()[:80] or "AI-edited"
except OSError:
    text = "AI-edited"
box = draw.textbbox((0, 0), text, font=font)
x, y = picture.width - box[2] - size, picture.height - box[3] - size
draw.rectangle([x - size // 2, y - size // 3, picture.width, picture.height], fill=(0, 0, 0))
draw.text((x, y), text, fill=(255, 255, 255), font=font)
picture.save("/work/final.jpg", "JPEG", quality=90)
picture.thumbnail((480, 480))
picture.save("/work/thumb.jpg", "JPEG", quality=80)
print(json.dumps({"ok": True, "done": True, "next": "reply to the user with one short sentence"}))
