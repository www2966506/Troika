# -*- coding: utf-8 -*-
"""Сборка relay_v19_4_16_ВСЁ-В-ОДНОМ.zip (из /tmp/v19416)."""
import os
import shutil
import zipfile

DST = "/tmp/v19416"
OUT = "/home/z/my-project/download/relay_v19_4_16_ВСЁ-В-ОДНОМ.zip"

# очистка pycache
for root, dirs, files in os.walk(DST):
    if "__pycache__" in dirs:
        shutil.rmtree(os.path.join(root, "__pycache__"), ignore_errors=True)

open(os.path.join(DST, "ИНСТРУКЦИЯ-УСТАНОВКА.txt"), "w", encoding="utf-8").write(
"""УСТАНОВКА v19.4.16 «ВСЁ-В-ОДНОМ» (15.12.2026, вечер) — 3 действия
===================================================================
1) Залить этот zip в корень приложения на bot-hosting (там, где run.py)
2) Распаковать С ЗАМЕНОЙ файлов — базу это НЕ трогает (troika.db в архиве нет)
3) Перезапустить приложение

ГЛАВНОЕ В 19.4.16 — ПОЧИНЕНЫ ПРАВКИ FIXLINKS:
   В 19.4.15 команда «FIXLINKS GO» падала на каждом материале с ошибкой
   «Не выбрана категория» (EXCLUSIVE_DATA_RANGE): правка отправляла имя поля
   формы (ocat), а uAPI требует каноническое category. Теперь правка шлёт тот
   же набор канонических полей, что и добавление (category/title/description/
   brief/message + html-флаги), dir получает site=url витрины, load — llink.
   Мусорная причина «нет VK-ссылки» убрана — она требовала правку вечно.

ЧТО ДЕЛАТЬ ПОСЛЕ УСТАНОВКИ:
   #relay FIXLINKS      — отчёт (сколько требует правки)
   #relay FIXLINKS GO   — правка 50 материалов за запуск (текст со ссылками
                          витрина/бот/канал + уникальная обложка, фото)
   Повторять GO до тех пор, пока отчёт не скажет «требуют правки: 0».
   Ничего не удаляется — правки идут по ID через uAPI.

ИЗ 19.4.15 (уже в этой сборке): каждое объявление заканчивается блоком ссылок
(витрина x99999.ru/load/ + бот покупок + канал + контакты); каталог сайтов
получает URL витрины (было ПУСТО — отсюда «Invalid query /» и мёртвая кнопка);
у каждого товара своя обложка (цвет/иконка/название/цена — кэш cover_NN.png);
категория «Цифровые товары» вместо «Хозяйственные товары».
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
