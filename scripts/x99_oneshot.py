#!/usr/bin/env python3
"""Одноходовка: свежая форма → капча последним запросом → пауза для чтения → submit.
Использование: python3 x99_oneshot.py dir <ответ> <payload.json>
Без <ответ> — только подготовка (скачать форму+капчу и выйти).
"""
import json
import sys
sys.path.insert(0, "/home/z/my-project/scripts")
from x99_add import get_form, download_captcha, submit, curl  # noqa: E402

module = sys.argv[1]
answer = sys.argv[2] if len(sys.argv) > 2 and sys.argv[2] != "-" else None
payload_file = sys.argv[3] if len(sys.argv) > 3 else None

html, fields = get_form(module)
print("skey:", fields.get("skey"), "ssid:", fields.get("ssid"))
download_captcha(module, fields.get("skey", ""))
print("CAPTCHA saved: /tmp/captcha_%s.png" % module)
if not answer:
    sys.exit(0)

from PIL import Image, ImageEnhance, ImageOps  # noqa: E402
im = Image.open(f"/tmp/captcha_{module}.png").convert("L")
im = im.resize((im.width * 6, im.height * 6), Image.LANCZOS)
im = ImageEnhance.Contrast(im).enhance(2.0)
im = ImageOps.autocontrast(im)
im.save(f"/tmp/captcha_{module}_big.png")

payload = json.load(open(payload_file, encoding="utf-8"))
resp = submit(module, answer, payload)
print(resp[:1500])
