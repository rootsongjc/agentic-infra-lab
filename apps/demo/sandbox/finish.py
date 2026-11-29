#!/usr/bin/env python3
"""Runs INSIDE the job's sandbox: labels the edited picture.

/work/edited.jpg -> /work/final.jpg, with a label: "AI-edited", or what /work/label.txt
says the picture is. Waits for the edited picture, which the image step delivers.
"""
import json
import os
import sys
import time

from PIL import Image, ImageDraw, ImageFont

# The edit runs beside the agent: this step waits until the edited picture is there
# (the application writes it into the sandbox) or the edit is reported as failed.
picture, deadline = None, time.monotonic() + 90
while picture is None:
    if os.path.exists("/work/edit-error.txt"):
        print(json.dumps({"ok": False, "error": "the edit failed: " + open("/work/edit-error.txt").read()[:200]}))
        sys.exit(1)
    try:
        picture = Image.open("/work/edited.jpg")
        picture.load()                      # raises while the file is still being written
        picture = picture.convert("RGB")
    except Exception as exc:
        picture = None
        # label.txt is written when the image tool is called: without it, after a moment's
        # grace, no edit is under way and waiting would be for nothing.
        started = os.path.exists("/work/label.txt") or time.monotonic() < deadline - 87
        if time.monotonic() > deadline or not started:
            print(json.dumps({"ok": False, "error": f"no edited picture: {type(exc).__name__}; call the image tool first"}))
            sys.exit(1)
        time.sleep(0.1)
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
picture.save("/work/final.part", "JPEG", quality=90)
os.replace("/work/final.part", "/work/final.jpg")   # whole or not there: the application reads it at once
print(json.dumps({"ok": True, "done": True, "next": "answer with the one word: done"}))
