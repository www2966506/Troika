"""Downscale user screenshots for reading (keep text legible, cut token cost)."""
import os
from PIL import Image

SRC = "/home/z/my-project/upload"
DST = "/tmp/render/shots"
os.makedirs(DST, exist_ok=True)

files = [
    "2026-11-25_14-28-27.png",
    "2026-11-25_14-29-40.png",
    "2026-11-25_14-29-53.png",
    "2026-11-26_08-40-05.png",
    "Screenshot_20261125_134832_MAX[1].jpg",
    "Screenshot_20261126_084243_Telegram[1].jpg",
    "Screenshot_20261126_084301_Telegram[1].jpg",
    "Screenshot_20261126_084310_Telegram[1].jpg",
    "Screenshot_20261126_084320_Telegram[1].jpg",
    "Screenshot_20261126_084340_Telegram[1].jpg",
    "Screenshot_20261126_084349_Telegram[1].jpg",
]

for name in files:
    p = os.path.join(SRC, name)
    im = Image.open(p)
    w, h = im.size
    # desktop PNGs -> width 1200; tall phone shots -> width 760
    target_w = 1200 if w > h else 760
    if w > target_w:
        im = im.resize((target_w, round(h * target_w / w)), Image.LANCZOS)
    out = os.path.join(DST, name.replace("[1]", "").replace(" ", "_"))
    im.convert("RGB").save(out, "JPEG", quality=80)
    print(out, im.size)
