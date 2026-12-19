# -*- coding: utf-8 -*-
"""Сборка relay_v19_4_15_ВСЁ-В-ОДНОМ.zip (из /tmp/v19414)."""
import os
import shutil
import zipfile

DST = "/tmp/v19414"
OUT = "/home/z/my-project/download/relay_v19_4_15_ВСЁ-В-ОДНОМ.zip"

# очистка pycache
for root, dirs, files in os.walk(DST):
    if "__pycache__" in dirs:
        shutil.rmtree(os.path.join(root, "__pycache__"), ignore_errors=True)

open(os.path.join(DST, "ИНСТРУКЦИЯ-УСТАНОВКА.txt"), "w", encoding="utf-8").write(
"""УСТАНОВКА v19.4.15 «ВСЁ-В-ОДНОМ» (15.12.2026) — 3 действия
===========================================================
1) Залить этот zip в корень приложения на bot-hosting (там, где run.py)
2) Распаковать С ЗАМЕНОЙ файлов — базу это НЕ трогает (troika.db в архиве нет)
3) Перезапустить приложение

Что нового v19.4.15 — «личное вмешательство»: объявления с ссылками и обложками
(по скринам от 15.12: текст без ссылок, витрины нет, фото одинаковые):
1. ТЕКСТ КАЖДОГО объявления (board/load/dir) теперь заканчивается блоком:
   🔗 Витрина гайдов «Тройки»: https://x99999.ru/load/
   🤖 Заказ и мгновенная выдача: бот покупок (deep-link buy_NN)
   💬 Канал новинок · ☎️ контакты магазина.
2. КАТАЛОГ САЙТОВ (dir): поле URL теперь заполняется витриной — раньше было
   ПУСТО (отсюда site-shot «Invalid query /» и мёртвая кнопка «Перейти на сайт»).
3. ФОТО: у каждого товара СВОЯ обложка (генерируется на лету, кэш
   relay_work/img/cover_NN.png): цвет и иконка по категории, название, цена,
   бренд «ТРОЙКА». Одинаковых картинок больше нет.
4. КАТЕГОРИЯ доски: «Цифровые товары/Услуги» вместо «Хозяйственные товары».
5. FIXLINKS ПОЧИНЕН (был сломан с NameError — никогда не работал):
   #relay FIXLINKS — отчёт → #relay FIXLINKS GO — правка уже размещённых
   материалов: новый текст со ссылками + новая обложка (лимит 50 за запуск,
   повторять до конца). Правки идут через uAPI по ID, ничего не удаляется.

Что вошло из 19.4.14: кликабельные ссылки в PDF-гайдах, шрифт 15pt, плотные
страницы (маршрут+инструкция на одной), лица/иконки из фотопула, без дублей
файла на /start (кнопка «Прислать файл ещё раз»).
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
