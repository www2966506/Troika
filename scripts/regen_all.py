# -*- coding: utf-8 -*-
"""ПЕРЕГЕНЕРАЦИЯ PDF 33–52 «Тройки» в новой дизайн-системе (3 стиля).

Запуск на VPS в корне troika-agent:
    cd /root/troika-agent && python3 regen_all.py

Что делает: читает РЕАЛЬНЫЙ контент товаров 33–52 из troika.db, печатает
PDF в утверждённых стилях (premium/elegant/workbook — автоматически по номеру),
кладёт файл по тому же пути (products/<файл>), что и раньше.
Базу данных НЕ меняет. Файлы перезаписывает. Обложки берёт из assets/covers.
"""
import json
import os
import sqlite3
import sys

BASE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(BASE, "app"))

import pdf as pdfmod  # noqa: E402

STYLE_NAMES = {"premium": "1 премиум", "elegant": "2 элегант", "workbook": "3 тетрадь"}


def clean_title(t):
    for a, b in (("Гайд «", ""), ("Чек-лист «", ""), ("Планер ", "Планер "),
                 ("Шаблон «", ""), ("Трекер «", ""), ("»", "")):
        t = t.replace(a, b)
    return t.strip()


def main():
    db_path = os.path.join(BASE, "troika.db")
    c = sqlite3.connect(db_path)
    c.row_factory = sqlite3.Row
    rows = c.execute("select * from products where id between 33 and 52 order by id").fetchall()
    print("товаров 33–52 в базе:", len(rows))
    if not rows:
        print("ПРОВЕРЬ: troika.db не в этой папке или товары в другом диапазоне")
        return
    ok = fail = 0
    for r in rows:
        try:
            content = json.loads(r["content_json"] or "[]")
            if not content:
                print("ПРОПУСК", r["id"], "— content_json пуст, файл не тронут")
                continue
            d = {
                "num": r["id"],
                "title": clean_title(r["title"] or ""),
                "subtitle": r["subtitle"] or "",
                "description": r["description"] or "",
                "content": content,
            }
            rel = (r["file_path"] or "").strip() or f"products/prod_{r['id']}.pdf"
            out = rel if rel.startswith("/") else os.path.join(BASE, rel)
            os.makedirs(os.path.dirname(out) or BASE, exist_ok=True)
            pdfmod.build(d, out)
            st = pdfmod.style_for(d)
            print("OK ", r["id"], STYLE_NAMES.get(st, st), "->", rel)
            ok += 1
        except Exception as e:  # noqa: BLE001 — один товар не должен валить остальные
            print("FAIL", r["id"], repr(e)[:160])
            fail += 1
    print(f"\nготово: {ok} пересобрано, {fail} с ошибкой. Файлы — в products/.")


if __name__ == "__main__":
    main()
