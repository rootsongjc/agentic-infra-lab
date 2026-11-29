"""The test card for the checks: a drawn room with six drawn figures. Nobody real.

`make verify` and `hack/preshow.sh --job` run one stage job with it. It has figures in it
because the themes are about people: an image provider's safety system refused a picture
without any when the prompt spoke of "everyone" (Azure, 2026-11-29, a plain gradient), and
accepted drawn figures.
"""
from __future__ import annotations

import io

FIGURES = (  # x, feet, scale, skin, hair, shirt, trousers
    (170, 520, 0.9, (241, 200, 170), (30, 24, 20), (200, 40, 40), (40, 40, 60)),
    (420, 520, 1.0, (141, 96, 70), (15, 15, 15), (40, 120, 200), (70, 60, 50)),
    (680, 520, 0.85, (250, 220, 190), (230, 190, 60), (40, 160, 80), (30, 30, 30)),
    (300, 650, 1.1, (255, 214, 180), (180, 180, 185), (90, 60, 150), (40, 40, 40)),
    (560, 650, 1.05, (110, 74, 54), (20, 20, 20), (240, 240, 240), (150, 40, 40)),
    (840, 650, 1.1, (225, 172, 130), (190, 60, 40), (250, 120, 30), (40, 70, 50)),
)


def draw() -> bytes:
    from PIL import Image, ImageDraw

    width, height = 1008, 672
    picture = Image.new("RGB", (width, height), (226, 220, 208))
    d = ImageDraw.Draw(picture)
    d.rectangle([0, 470, width, height], fill=(128, 104, 82))                                   # floor
    d.rectangle([330, 50, 690, 220], fill=(20, 24, 40), outline=(60, 60, 60), width=6)          # wall screen
    d.rectangle([70, 70, 210, 260], fill=(150, 200, 235), outline=(90, 90, 90), width=5)        # window
    for x, feet, scale, skin, hair, shirt, trousers in FIGURES:
        u = int(44 * scale)
        d.rectangle([x - u // 2, feet - int(u * 1.9), x - 4, feet], fill=trousers)
        d.rectangle([x + 4, feet - int(u * 1.9), x + u // 2, feet], fill=trousers)
        top = feet - int(u * 3.9)
        d.rounded_rectangle([x - u // 2 - 4, top, x + u // 2 + 4, feet - int(u * 1.8)], radius=u // 4, fill=shirt,
                            outline=(20, 20, 20), width=2)
        r = int(u * 0.6)
        cy = top - r + 4
        d.ellipse([x - r, cy - r, x + r, cy + r], fill=skin, outline=(20, 20, 20), width=2)
        d.pieslice([x - r, cy - r, x + r, cy + r], 180, 360, fill=hair)
        d.ellipse([x - r // 3 - 3, cy + 2, x - r // 3 + 3, cy + 8], fill=(20, 20, 20))
        d.ellipse([x + r // 3 - 3, cy + 2, x + r // 3 + 3, cy + 8], fill=(20, 20, 20))
    out = io.BytesIO()
    picture.save(out, "JPEG", quality=88)
    return out.getvalue()
