#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Контактный лист 12 фото-кандидатов."""
from PIL import Image, ImageDraw
import os

base = "/tmp/imgs"
files = [
    "/u_1.webp", "/u_2.webp", "/u_3.webp",
    "/obrabotka_ot_tarakanov_krasnojarsk.webp", "/obrabotka_ot_tarakanov_v_kvartire.webp", "/obrabotka_ot_tarakanov_v_krasnojarske.webp",
    "/travit_klopov_krasnojarsk.webp", "/travit_klopov_v_kvartire.webp", "/travit_klopov_v_kvartire_krasnojarsk.webp",
    "/avatar00/sluzhba_unichtozhenija_nasekomykh_v_krasnojarske.jpg", "/avatar00/sluzhba_po_unichtozheniju_nasekomykh.jpg", "/avatar00/sluzhba_unichtozhenija_klopov_tarakanov.jpg",
]
CELL, PAD = 320, 34
cols, rows = 3, 4
W = cols * CELL + (cols + 1) * 8
H = rows * (CELL + PAD) + (rows + 1) * 8
sheet = Image.new("RGB", (W, H), "#f2f2f2")
dr = ImageDraw.Draw(sheet)
for i, f in enumerate(files):
    p = base + f
    r, c = divmod(i, cols)
    x = 8 + c * (CELL + 8)
    y = 8 + r * (CELL + PAD + 8)
    try:
        im = Image.open(p).convert("RGB")
        im.thumbnail((CELL, CELL))
        sheet.paste(im, (x + (CELL - im.width)//2, y + (CELL - im.height)//2))
    except Exception as e:
        dr.text((x+8, y+8), "ERR " + str(e)[:40], fill="red")
    label = os.path.basename(f)[:44]
    dr.text((x + 4, y + CELL + 6), f"[{i+1}] {label}", fill="black")
sheet.save("/tmp/imgs/contact_sheet.png")
print("saved", sheet.size)
