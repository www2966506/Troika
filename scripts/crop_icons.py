#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Нарезка иконок из Тройка 2.png: цифры 1-10 (2 стиля) + эмодзи (2 стиля), круглая маска."""
from PIL import Image, ImageDraw
import os

SRC = '/tmp/foto/к/Тройка 2.png'
OUT = '/home/z/my-project/scripts/assets/icons'
os.makedirs(OUT, exist_ok=True)
im = Image.open(SRC).convert('RGBA')
W, H = im.size  # 1536x1024

def crop_circle(cx, cy, r, name, ss=4):
    box = (int(cx-r), int(cy-r), int(cx+r), int(cy+r))
    tile = im.crop(box).resize((int(2*r*ss), int(2*r*ss)), Image.LANCZOS)
    mask = Image.new('L', tile.size, 0)
    d = ImageDraw.Draw(mask)
    d.ellipse([ss, ss, tile.size[0]-ss-1, tile.size[1]-ss-1], fill=255)
    tile.putalpha(mask)
    tile = tile.resize((int(2*r), int(2*r)), Image.LANCZOS)
    tile.save(f'{OUT}/{name}.png')

num_xs = [95, 240, 385, 530, 675, 828, 973, 1118, 1263, 1408]
# цифры: ряд 1 (синие кольца) y=180; ряд 2 (чёрные) y=345
for i, x in enumerate(num_xs, start=1):
    crop_circle(x, 180, 70, f'n{i}')
    crop_circle(x, 345, 70, f'nb{i}')
# эмодзи: 9 шт, ряд 3 (синие) y=512+115; ряд 4 (чёрные) y=512+310
emo_xs = [100, 268, 437, 605, 773, 941, 1110, 1278, 1446]
names = ['monitor', 'notebook', 'car', 'lightning', 'home', 'pencil', 'book', 'boy', 'girl']
for x, nm in zip(emo_xs, names):
    crop_circle(x, 627, 80, f'e_{nm}')
    crop_circle(x, 822, 80, f'eb_{nm}')

# контрольный лист
files = sorted(os.listdir(OUT))
cols, cell = 5, 150
rows = (len(files)+cols-1)//cols
sheet = Image.new('RGB', (cols*cell, rows*(cell+18)), '#e8e8e8')
d = ImageDraw.Draw(sheet)
for i, f in enumerate(files):
    x, y = (i % cols)*cell, (i//cols)*(cell+18)
    ic = Image.open(f'{OUT}/{f}'); ic.thumbnail((cell-10, cell-10))
    sheet.paste(ic, (x+5, y+18), ic if ic.mode == 'RGBA' else None)
    d.text((x+4, y+2), f[:20], fill='black')
sheet.save('/tmp/icons_check.png')
print('cropped', len(files), 'icons ->', OUT)
