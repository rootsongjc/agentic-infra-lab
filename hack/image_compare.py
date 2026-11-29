#!/usr/bin/env python3
"""Send one photo and one prompt to several Azure image deployments at once and compare.

    hack/image_compare.py PHOTO --prompt-file moon.txt --out .out/compare/run1 \\
        gpt:<deployment> gpt:<deployment-2>:quality=low flux2:<deployment-3>:path=flux-2-pro

Each target is KIND:DEPLOYMENT[:key=value,...]. KIND says which API the deployment speaks:
  gpt    POST {endpoint}/openai/v1/images/edits, multipart (the GPT-image models, FLUX.1 Kontext)
  flux2  POST {endpoint}/providers/blackforestlabs/v1/{path}?api-version=preview, JSON (FLUX.2)
Options per target: size=WxH, quality=low|medium|high, maxside=N (scale the input down
first), compression=0..100 (JPEG output, gpt only), warm=1 (open the connection before
the timed request), path=flux-2-pro|flux-2-flex, steps=N, label=TEXT.

For every target it records, from the client's side: connection set-up (TCP and TLS), the
time the upload took, the time to the first byte of the answer, the download, the total;
the output's size; the token usage the service reports; a refusal or an error. All
requests start together, so the table also says what racing them would have given.
It writes results.json, each output, and a contact sheet (the input, then each output)
into --out.

Every request is billed. The endpoint and key are read from the environment or from the
git-ignored .env.local (AZURE_IMAGE_ENDPOINT, AZURE_IMAGE_KEY) and are never printed.
Keep --out under .out/: outputs derived from a photo of real people must not be committed.
Needs httpx and Pillow (apps/demo/requirements-test.txt has both).
"""
from __future__ import annotations

import argparse
import asyncio
import base64
import io
import json
import os
import sys
import time
from pathlib import Path

import httpx
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[1]


def setting(name: str) -> str:
    if os.environ.get(name):
        return os.environ[name]
    env = ROOT / ".env.local"
    if env.exists():
        for line in env.read_text().splitlines():
            if line.startswith(name + "="):
                return line.split("=", 1)[1].strip()
    sys.exit(f"{name} is not set (environment or .env.local)")


def size_for(width: int, height: int, pixels: int = 655_360) -> str:
    """The photo's shape, both sides multiples of 16, at least `pixels` in total."""
    import math
    ratio = min(max(width / height, 1 / 3), 3)
    h = math.ceil(math.sqrt(pixels / ratio) / 16) * 16
    return f"{math.ceil(h * ratio / 16) * 16}x{h}"


def jpeg(picture: Image.Image, maxside: int | None) -> bytes:
    picture = picture.copy()
    if maxside:
        picture.thumbnail((maxside, maxside))
    out = io.BytesIO()
    picture.save(out, "JPEG", quality=90)
    return out.getvalue()


async def one(spec: str, picture: Image.Image, prompt: str, endpoint: str, key: str, out: Path, started: float) -> dict:
    kind, deployment, *rest = spec.split(":", 2)
    opts = dict(item.split("=", 1) for item in rest[0].split(",")) if rest else {}
    label = opts.get("label") or deployment + "".join(f" {k}={v}" for k, v in opts.items() if k not in ("path", "label"))
    photo = jpeg(picture, int(opts["maxside"]) if "maxside" in opts else None)
    size = opts.get("size") or size_for(*picture.size)
    marks: dict[str, float] = {}

    async def trace(event: str, info: dict) -> None:   # httpcore's own events, timed
        marks.setdefault(event, time.monotonic())

    record = {"label": label, "kind": kind, "deployment": deployment, "options": opts, "input_bytes": len(photo), "size_asked": size}
    begun = time.monotonic()
    try:
        async with httpx.AsyncClient(timeout=300, trust_env=False) as client:
            if opts.get("warm"):   # open the connection first, with a request that costs nothing
                await client.get(f"{endpoint}/openai/v1/models", headers={"api-key": key})
                record["warmed_s"] = round(time.monotonic() - begun, 2)
                begun = time.monotonic()
            if kind == "gpt":
                data = {"model": deployment, "prompt": prompt, "n": "1", "size": size}
                if opts.get("quality", "low") != "none":
                    data["quality"] = opts.get("quality", "low")
                if opts.get("format", "jpeg") != "none":
                    data["output_format"] = opts.get("format", "jpeg")
                if "compression" in opts:
                    data["output_compression"] = opts["compression"]
                response = await client.post(f"{endpoint}/openai/v1/images/edits", data=data, headers={"api-key": key},
                                             files={"image": ("photo.jpg", photo, "image/jpeg")}, extensions={"trace": trace})
            elif kind == "flux2":
                width, height = (int(v) for v in size.split("x"))
                body = {"model": deployment, "prompt": prompt, "input_image": base64.b64encode(photo).decode(),
                        "output_format": "jpeg", "width": width, "height": height}
                if "steps" in opts:
                    body["steps"] = int(opts["steps"])
                response = await client.post(f"{endpoint}/providers/blackforestlabs/v1/{opts.get('path', 'flux-2-pro')}",
                                             params={"api-version": "preview"}, json=body, headers={"api-key": key},
                                             extensions={"trace": trace})
            else:
                raise ValueError(f"unknown kind '{kind}'")
            done = time.monotonic()
            answer = response.json() if "json" in response.headers.get("content-type", "") else {}
            record["status"] = response.status_code
            record["request_bytes"] = int(response.request.headers.get("content-length", 0))
            record["response_bytes"] = len(response.content)
            if response.status_code != 200:
                error = answer.get("error") or answer
                record["error"] = (f"{error.get('code', '')} {error.get('message', '')}".strip() or response.text)[:300].replace(key, "<key>")
                if isinstance(error, dict) and error.get("moderation_details"):
                    record["refused_at"] = error["moderation_details"].get("moderation_stage")
            else:
                item = (answer.get("data") or [{}])[0]
                raw = base64.b64decode(item["b64_json"]) if item.get("b64_json") else None
                if raw is None and (item.get("url") or answer.get("url")):
                    fetched = await client.get(item.get("url") or answer["url"])
                    raw, record["fetched_s"] = fetched.content, round(time.monotonic() - done, 2)
                if raw is None:
                    record["error"] = f"no picture in the answer; keys: {sorted(answer)[:8]}"
                else:
                    name = "".join(c if c.isalnum() else "-" for c in label) + ".jpg"
                    result = Image.open(io.BytesIO(raw)).convert("RGB")
                    result.save(out / name, "JPEG", quality=90)
                    record.update(file=name, output_px=f"{result.width}x{result.height}", output_bytes=len(raw))
                record["usage"] = answer.get("usage")
    except Exception as exc:   # a dropped connection, a timeout
        done = time.monotonic()
        record["error"] = f"{type(exc).__name__}: {str(exc)[:160]}".replace(key, "<key>")

    def at(event: str) -> float | None:
        return marks.get(event)

    def span(first: str, last: str) -> float | None:
        return round(at(last) - at(first), 2) if at(first) and at(last) else None

    record.update(
        connect_s=span("connection.connect_tcp.started", "connection.start_tls.complete"),
        tcp_s=span("connection.connect_tcp.started", "connection.connect_tcp.complete"),
        upload_s=span("http11.send_request_headers.started", "http11.send_request_body.complete"),
        # from the last byte sent to the first byte back: the service's own time, plus one network round trip
        wait_s=span("http11.send_request_body.complete", "http11.receive_response_headers.complete"),
        first_byte_s=round(at("http11.receive_response_headers.complete") - begun, 2) if at("http11.receive_response_headers.complete") else None,
        download_s=span("http11.receive_response_headers.complete", "http11.receive_response_body.complete"),
        total_s=round(done - begun, 2), finished_at_s=round(done - started, 2))
    return record


def sheet(source: Image.Image, records: list[dict], out: Path, height: int = 480) -> None:
    font = ImageFont.load_default(size=18)
    tiles = [("input", source)]
    for record in records:
        if record.get("file"):
            tiles.append((f"{record['label']}  {record['total_s']} s", Image.open(out / record["file"])))
    scaled = [(text, picture.resize((round(picture.width * height / picture.height), height))) for text, picture in tiles]
    per_row = 3 if len(scaled) > 4 else len(scaled)
    rows = [scaled[i:i + per_row] for i in range(0, len(scaled), per_row)]
    width = max(sum(p.width for _, p in row) + 10 * (len(row) - 1) for row in rows)
    page = Image.new("RGB", (width, (height + 34) * len(rows)), "white")
    draw = ImageDraw.Draw(page)
    for r, row in enumerate(rows):
        x = 0
        for text, picture in row:
            page.paste(picture, (x, r * (height + 34) + 30))
            draw.text((x + 4, r * (height + 34) + 5), text, fill="black", font=font)
            x += picture.width + 10
    page.save(out / "sheet.jpg", "JPEG", quality=88)


async def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("photo")
    parser.add_argument("targets", nargs="+", help="KIND:DEPLOYMENT[:key=value,...]")
    parser.add_argument("--prompt")
    parser.add_argument("--prompt-file")
    parser.add_argument("--out", required=True)
    parser.add_argument("--stagger", type=float, default=0.0, help="seconds between two starts (default: all at once)")
    args = parser.parse_args()
    prompt = args.prompt or Path(args.prompt_file).read_text().strip()
    endpoint, key = setting("AZURE_IMAGE_ENDPOINT").rstrip("/"), setting("AZURE_IMAGE_KEY")
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    picture = Image.open(args.photo).convert("RGB")
    started = time.monotonic()

    async def delayed(index: int, spec: str) -> dict:
        await asyncio.sleep(index * args.stagger)
        return await one(spec, picture, prompt, endpoint, key, out, started)

    records = await asyncio.gather(*(delayed(i, spec) for i, spec in enumerate(args.targets)))
    (out / "results.json").write_text(json.dumps({"photo": Path(args.photo).name, "input_px": f"{picture.width}x{picture.height}",
                                                  "prompt": prompt, "results": records}, indent=1, ensure_ascii=False))
    sheet(picture, records, out)
    print(f"{'target':44} {'total':>6} {'conn':>5} {'upload':>6} {'wait':>6} {'down':>5} {'out px':>10} {'out kB':>6}  tokens in/out or error")
    for r in sorted(records, key=lambda r: r["total_s"]):
        usage = r.get("usage") or {}
        tail = r.get("error") or f"{usage.get('input_tokens', '?')}/{usage.get('output_tokens', '?')}"
        print(f"{r['label'][:44]:44} {r['total_s']:>6} {str(r['connect_s']):>5} {str(r['upload_s']):>6} {str(r['wait_s']):>6} "
              f"{str(r['download_s']):>5} {r.get('output_px', '-'):>10} {r.get('output_bytes', 0) // 1024:>6}  {tail[:110]}")
    good = [r for r in records if r.get("file")]
    if good:
        first = min(good, key=lambda r: r["finished_at_s"])
        print(f"first picture: {first['label']} after {first['finished_at_s']} s; contact sheet: {out / 'sheet.jpg'}")
    return 0


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
