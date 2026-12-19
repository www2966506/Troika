# -*- coding: utf-8 -*-
"""Сборка relay_v19_4_17_ВСЁ-В-ОДНОМ.zip (из /tmp/v19417)."""
import os
import shutil
import zipfile

DST = "/tmp/v19417"
OUT = "/home/z/my-project/download/relay_v19_4_17_ВСЁ-В-ОДНОМ.zip"

# очистка pycache
for root, dirs, files in os.walk(DST):
    if "__pycache__" in dirs:
        shutil.rmtree(os.path.join(root, "__pycache__"), ignore_errors=True)

open(os.path.join(DST, "ИНСТРУКЦИЯ-УСТАНОВКА.txt"), "w", encoding="utf-8").write(
"""УСТАНОВКА v19.4.17 «ВСЁ-В-ОДНОМ» (15.12.2026, 16:30) — 3 действия
===================================================================
1) Залить этот zip в корень приложения на bot-hosting (там, где run.py)
2) Распаковать С ЗАМЕНОЙ файлов — базу это НЕ трогает (troika.db в архиве нет)
3) Перезапустить приложение

ГЛАВНОЕ В 19.4.17 — ССЫЛКИ СТАНОВЯТСЯ ЖИВЫМИ (кликабельными):
   В 19.4.16 правки прошли, но адреса витрины/бота/канала остались простым
   текстом: uCoz показывает сообщения в html-режиме и голый URL ссылкой не
   делает. Теперь ВСЕ URL в объявлениях оборачиваются в <a href="...">,
   переводы строк → <br>. Правка запускается ЗАНОВО для всех материалов
   (новый флаг repaired_417) — просто повторяйте FIXLINKS GO.

ЧТО ДЕЛАТЬ ПОСЛЕ УСТАНОВКИ:
   #relay FIXLINKS      — отчёт (сколько требует правки)
   #relay FIXLINKS GO   — по 50 правок за запуск: живые ссылки + уникальная
                          обложка + (для dir) URL витрины в «Перейти на сайт»
   Повторять GO ~4 раза, пока отчёт не скажет «требуют правки: 0».
   dir-записи в КОНЦЕ очереди — кнопка «Перейти на сайт» починится в
   последнюю очередь; превью-скриншот обновится сам после правки URL.

ИЗ 19.4.16: правки шлют канонические поля uAPI (category вместо ocat) —
без них GO падал с «Не выбрана категория» (EXCLUSIVE_DATA_RANGE).
ИЗ 19.4.15: уникальные обложки cover_NN.png, категория «Цифровые товары».
""")
if os.path.exists(OUT):
    os.remove(OUT)
with zipfile.ZipFile(OUT, "w", zipfile.ZIP_DEFLATED) as z:
    for root, dirs, files in os.walk(DST):
        dirs[:] = [x for x in dirs if x != "__pycache__"]
        for f in files:
            if f == "troika.db":        # БД в архив не кладём — НИКОГДА
                continue
            p = os.path.join(root, f)
            z.write(p, os.path.relpath(p, DST))
with zipfile.ZipFile(OUT) as z:
    names = z.namelist()
    bad = z.testzip()
print(f"OK: {OUT} {os.path.getsize(OUT)/1024/1024:.1f} МБ, файлов {len(names)}, "
      f"целостность: {'OK' if bad is None else bad}")
print("troika.db в архиве:", "troika.db" in names, "(должно быть False)")
print("img_pool в архиве:", len([n for n in names if "/img_pool/" in n]), "шт")
