# -*- coding: utf-8 -*-
"""ПИВОТ · пробная сборка 3 PDF (линия A / линия B / мега) типографией v2.
Проверяем, что новый content_json отлично ложится на дизайн-систему 19.4.18."""
import json
import os
import sys

BASE = "/tmp/v418"
sys.path.insert(0, os.path.join(BASE, "app"))
os.chdir(BASE)

import pdf as pdfmod  # noqa: E402

cards = json.load(open("/home/z/my-project/scripts/pivot_tasks.json", encoding="utf-8"))["products"]
OUT = "/tmp/pivot_pdf_test"
os.makedirs(OUT, exist_ok=True)

for num in (100, 121, 140):
    c = next(x for x in cards if x["num"] == num)
    product = {
        "id": c["num"],
        "title": f"{c['short']}: готовый бизнес-план",
        "subtitle": f"Как заработать: {c['seo_hint']}. Пошаговый план запуска, вложения, доход и риски",
        "description": c["essence1"],
        "content": c["content"],
    }
    path = os.path.join(OUT, f"test_{num}.pdf")
    pdfmod.build(product, path)
    sz = os.path.getsize(path)
    print(f"OK num={num} {path} {sz//1024} КБ")

print("ГОТОВО")
