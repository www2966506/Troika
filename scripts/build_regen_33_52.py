# -*- coding: utf-8 -*-
"""Пакет ПЕРЕГЕНЕРАЦИЯ 33–52: regen_all.py + pdf.py + обложки 33–52 + иконки."""
import os
import zipfile

AGENT = "/home/z/my-project/troika-agent"
OUT = "/home/z/my-project/download/troika-agent-ПЕРЕГЕНЕРАЦИЯ-33-52.zip"

open(os.path.join(AGENT, "ИНСТРУКЦИЯ-ПЕРЕГЕНЕРАЦИЯ.txt"), "w", encoding="utf-8").write(
"""ПЕРЕГЕНЕРАЦИЯ PDF 33–52 в новой дизайн-системе «Тройки» (10.12.2026)
====================================================================
Обложки 33–52 уже в комплекте (42–52 — новые, сгенерированы 10.12).
Контент глав берётся РЕАЛЬНЫЙ — из базы troika-agent на VPS, ничего не выдумывается.

Установка и запуск (3 действия):
  1) Залить этот zip в КОРЕНЬ папки troika-agent на VPS
  2) Распаковать с заменой: unzip -o <имя>.zip
     (если ещё не ставили дизайн-систему, перезапуск агента не нужен —
      скрипт работает независимо)
  3) Запустить:  python3 regen_all.py
     (если просит Pillow:  pip3 install -r requirements.txt )

Скрипт напечатает по каждому товару: OK <номер> <стиль> -> products/<файл>
Стили: 1 премиум · 2 элегант · 3 тетрадь — по утверждённой карте 09.12.
База данных не меняется, файлы PDF перезаписываются по тем же путям.

Проверка результата:
  ls -la products/ — у 20 файлов свежая дата
  Открыть любой PDF — обложка с фото, стиль по категории.
""")

with zipfile.ZipFile(OUT, "w", zipfile.ZIP_DEFLATED) as z:
    z.write(os.path.join(AGENT, "ИНСТРУКЦИЯ-ПЕРЕГЕНЕРАЦИЯ.txt"),
            "ИНСТРУКЦИЯ-ПЕРЕГЕНЕРАЦИЯ.txt")
    z.write("/home/z/my-project/scripts/regen_all.py", "regen_all.py")
    z.write(os.path.join(AGENT, "app", "pdf.py"), "app/pdf.py")
    z.write(os.path.join(AGENT, "app", "db.py"), "app/db.py")  # pdf.py импортирует db
    z.write(os.path.join(AGENT, "requirements.txt"), "requirements.txt")
    covers = os.path.join(AGENT, "assets", "covers")
    for f in sorted(os.listdir(covers)):
        if f.startswith("prod_") and f.endswith(".png"):
            z.write(os.path.join(covers, f), f"assets/covers/{f}")
    icons = os.path.join(AGENT, "assets", "icons")
    for f in sorted(os.listdir(icons)):
        z.write(os.path.join(icons, f), f"assets/icons/{f}")

import py_compile
py_compile.compile("/home/z/my-project/scripts/regen_all.py", doraise=True)
print("OK:", OUT, round(os.path.getsize(OUT) / 1024 / 1024, 1), "МБ")
with zipfile.ZipFile(OUT) as z:
    names = z.namelist()
print("файлов в zip:", len(names),
      "| обложек:", sum(1 for n in names if n.startswith("assets/covers/")),
      "| иконок:", sum(1 for n in names if n.startswith("assets/icons/")),
      "| regen_all.py:", "regen_all.py" in names,
      "| pdf.py:", "app/pdf.py" in names)
