#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Пост-обработка сгенерированных фото: обложка 1590x400, аватар 800x800."""
from PIL import Image
import os

IMG = "/home/z/my-project/scripts/vkimg"

# Обложка: 1024x512 -> центр-кроп 1024x258 -> 1590x400
im = Image.open(os.path.join(IMG, "cover.png")).convert("RGB")
w, h = im.size
th = int(w * 400 / 1590)
top = max(0, (h - th) // 2 - 20)
im2 = im.crop((0, top, w, top + th)).resize((1590, 400), Image.LANCZOS)
im2.save(os.path.join(IMG, "cover_1590x400.png"), quality=92)

# Аватар: 800x800
im = Image.open(os.path.join(IMG, "avatar.png")).convert("RGB")
im.resize((800, 800), Image.LANCZOS).save(os.path.join(IMG, "avatar_800.png"), quality=92)

for f in ("cover_1590x400.png", "avatar_800.png"):
    p = os.path.join(IMG, f)
    print(f, os.path.getsize(p))
