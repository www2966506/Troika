# -*- coding: utf-8 -*-
"""Сборка relay_v19_4_18_ВСЁ-В-ОДНОМ.zip (из /tmp/v19418)."""
import os
import shutil
import zipfile

DST = "/tmp/v19418"
OUT = "/home/z/my-project/download/relay_v19_4_18_ВСЁ-В-ОДНОМ.zip"

# очистка артефактов тестов и pycache
for root, dirs, files in os.walk(DST):
    if "__pycache__" in dirs:
        shutil.rmtree(os.path.join(root, "__pycache__"), ignore_errors=True)
for junk in ("relay_work/tasks.json", "relay_work/outbox.json",
             "relay_work/last_id.txt", "relay_work/img",
             "relay_work/pult_admin.json", "relay_work/results.json"):
    p = os.path.join(DST, junk)
    if os.path.isdir(p):
        shutil.rmtree(p, ignore_errors=True)
    elif os.path.exists(p):
        os.remove(p)

open(os.path.join(DST, "ИНСТРУКЦИЯ-УСТАНОВКА.txt"), "w", encoding="utf-8").write(
"""УСТАНОВКА v19.4.18 «ВСЁ-В-ОДНОМ» (16.12.2026) — 3 действия
==========================================================
1) Залить этот zip в корень приложения на bot-hosting (там, где run.py)
2) Распаковать С ЗАМЕНОЙ файлов — базу это НЕ трогает (troika.db в архиве нет)
3) Перезапустить приложение

ШАГ 0 — ОДИН РАЗ, СРАЗУ ПОСЛЕ РЕСТАРТА:
   Открой ЛИЧКУ @www5xxx_mk_bot → нажми «СТАРТ» (или кнопку «📊 ОТЧЁТ»).
   Это привязывает ПУЛЬТ: с этого момента ВСЕ техотчёты релея (RUN,
   FIXLINKS, PDF, SHOPSYNC) приходят ТОЛЬКО в личку пульта. Публичный канал
   «Полезные материалы, гайды» служебные отчёты больше НЕ получает
   (жалоба 16.12: «[API load] ГОТОВО: новых 9...» выходил в канал дважды).
   Если пульт не привязан — отчёты копятся в очереди и доставятся сразу
   после первого нажатия кнопки. Ничего не теряется.

ГЛАВНОЕ В 19.4.18:
1) ТЕХОТЧЁТЫ — ТОЛЬКО В ПУЛЬТ (личка). Канал новинок — только продуктовые
   посты. Плюс дедуп тяжёлых команд: повтор той же команды раньше 5 минут
   не запускает вторую копию (двойные «ГОТОВО» исчезли).
2) #relay SHOPSYNC (кнопка пульта «🛍 СИНК») — МАГАЗИН ОЖИВАЕТ ИЗ БД:
   застрявшие черновики проходят контроль качества, ВСЕ одобренные товары
   дописываются в каталог (папки бота и витрина), кэш папок сбрасывается.
   Честный отчёт: сколько в продаже, черновиках, в магазине/папках.
   Автоматически — после каждой партии MAKE и в авто-фабрике (раз в 2 ч),
   чтобы магазин больше не замирал «с 10 декабря».
3) #relay PDF FORCE — ПЕРЕРАБОТКА ВСЕХ СТАРЫХ ФАЙЛОВ под новый стандарт
   (как образец, который похвален 16.12): у каждого товара СВОЙ дизайн
   (premium/elegant/workbook — по категории и номеру), обложки-фото из
   пула, живые ссылки, консультант, плотные страницы, крупный шрифт.
   Прогнать ОДИН раз; идёт неспешно, отчёт придёт в пульт.
   Обычный «#relay PDF» — по-прежнему чинит только битые/мелкие файлы.

ПОРЯДОК ПОСЛЕ УСТАНОВКИ:
   #relay SHOPSYNC      — оживить магазин, смотреть отчёт
   #relay PDF FORCE     — переработать все старые файлы (один раз)
   #relay FIXLINKS GO   — продолжать, пока отчёт не скажет «требуют правки: 0»
                          (живые ссылки 19.4.17 в силе)

ПРОВЕРКА ГЛАЗАМИ:
   • в канале «Полезные материалы, гайды» — НЕТ служебных отчётов;
   • магазин «Полезные гайды (наша тройка)» показывает новинки по папкам;
   • скачай любой СТАРЫЙ товар — файл нового образца, у каждого свой дизайн.

ИЗ 19.4.17: живые ссылки (<a href>) во всех объявлениях + <br>, перезапуск
правки по флагу repaired_417.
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
print("cover-фото в архиве:", len([n for n in names if "/covers/" in n]), "шт")
print("тестовых tasks.json в архиве:",
      sum(1 for n in names if n.endswith("tasks.json")), "(должно быть 0)")
