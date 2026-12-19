# -*- coding: utf-8 -*-
"""Сборка relay_v19_5_0 «ВСЁ-В-ОДНОМ» — пивот «ГОТОВЫЙ СТАРТ».

Источники:
- /tmp/v418 (ребрендированная копия 19.4.18: app + assets + relay_work + ключи)
- /home/z/my-project/scripts/pivot_tasks.json (новый каталог: 41 карточка)
- /home/z/my-project/download/ГОТОВЫЙ-СТАРТ-фото/start_100..140.jpg

Результат: download/relay_v19_5_0_ВСЁ-В-ОДНОМ.zip
"""
import os
import shutil
import zipfile

V418 = "/tmp/v418"
BUILD = "/tmp/relayfull50"
TASKS = "/home/z/my-project/scripts/pivot_tasks.json"
PHOTOS = "/home/z/my-project/download/ГОТОВЫЙ-СТАРТ-фото"
OUT = "/home/z/my-project/download/relay_v19_5_0_ВСЁ-В-ОДНОМ.zip"

shutil.rmtree(BUILD, ignore_errors=True)
shutil.copytree(V418, BUILD)

# 1. каталог: новый tasks.json в обоих файлах
data = open(TASKS, encoding="utf-8").read()
open(os.path.join(BUILD, "relay_work", "tasks.json"), "w", encoding="utf-8").write(data)
open(os.path.join(BUILD, "relay_work", "tasks_seed.json"), "w", encoding="utf-8").write(data)

# 2. чистка старых товаров: фото-превью и обложки prod_33..52, старые PDF
removed = 0
for d in ("relay_work/photos", "assets/covers"):
    full = os.path.join(BUILD, d)
    for f in os.listdir(full):
        if f.startswith("prod_") and f.endswith(".png"):
            os.remove(os.path.join(full, f))
            removed += 1
pd = os.path.join(BUILD, "products")
if os.path.isdir(pd):
    for f in os.listdir(pd):
        os.remove(os.path.join(pd, f))
print("старых фото/обложек удалено:", removed)

# 3. новые фото: start_N.jpg -> prod_N.png (JPEG-контент под .png — как в 19.4.x)
missing = []
for n in range(100, 141):
    src = os.path.join(PHOTOS, f"start_{n}.jpg")
    if not os.path.isfile(src) or os.path.getsize(src) < 20000:
        missing.append(n)
        continue
    for d in ("relay_work/photos", "assets/covers"):
        shutil.copy(src, os.path.join(BUILD, d, f"prod_{n}.png"))
if missing:
    raise SystemExit(f"НЕТ ФОТО: {missing} — дождись генерации и перезапусти")
print("фото разложены: 41 в photos + 41 в covers")

# 4. ИНСТРУКЦИЯ
open(os.path.join(BUILD, "ИНСТРУКЦИЯ-УСТАНОВКА.txt"), "w", encoding="utf-8").write(
"""ТРОЙКА · РЕЛЕЙ v19.5.0 «ВСЁ-В-ОДНОМ» — ПИВОТ «ГОТОВЫЙ СТАРТ» (16.12.2026)
=========================================================================
ЧТО ЭТО: тот же бот, но продукт сменился: вместо PDF-гайдов — ГОТОВЫЕ
БИЗНЕС-ПЛАНЫ «ГОТОВЫЙ СТАРТ» (40 планов + мега-пакет, цены 550/800/2800 ₽).

В архиве: код релея + ИИ-консультанты + ключи + новый каталог (41 товар,
контент вшит) + 41 уникальное фото (обложки PDF + фото для досок).

УСТАНОВКА (на bot-hosting):
1. Панель → Files → ЗАМЕНИ содержимое рабочей папки файлами из архива
   (app/, assets/, relay_work/, config.json, run.py, main.py, requirements.txt,
   ИНСТРУКЦИЯ-УСТАНОВКА.txt).
2. Restart. Через ~30 секунд релей сам выполнит пивот:
   - добавит 41 новый товар (id 100–140) с контентом и соберёт 41 PDF;
   - уведомит в личку: «ПИВОТ: старых товаров в архиве: N»;
   - старые товары (id<100) уйдут в архив — купившие сохраняют свои файлы.
3. Проверь в пульте: #relay catalog — должно быть 41 товар, цены 550/800/2800.
   Если что-то не поднялось: #relay sync (пересинк вручную).
4. Витрина на сайте: #relay uiapi (публикует 41 план на board/load/dir с фото).
5. Витрина-пост в VK и канал: #relay vitrina.

ПУЛЬТ (личка бота @www5xxx_mk_bot): #relay catalog / #relay sync /
#relay vitrina / #relay make 5 (фабрика выпускает новые бизнес-планы).

ПОСЛЕ УСТАНОВКИ (витрины — ручные шаги владельца, см. ПАСПОРТ-35):
- TG-канал @poleznye_gaidy: переименовать в «ГОТОВЫЙ СТАРТ | Готовые бизнес-планы»,
  заменить описание и закреп (тексты — файл «ТРОЙКА-витрины-ГОТОВЫЙ-СТАРТ.md»).
- VK club243065024: название/описание/закреп — те же тексты.
- MAX-сообщество: название «ГОТОВЫЙ СТАРТ | Тройка».
- Сайт x99999.ru: шапка и разделы — тексты в том же файле.
- Фото товаров: загрузить в файл-менеджер uCoz из «ГОТОВЫЙ-СТАРТ-фото.zip».

ТЕХПОДДЕРЖКА СТАРЫХ ПОКУПАТЕЛЕЙ: файлы не удалены, выдача работает.
""" )

# 5. zip
if os.path.exists(OUT):
    os.remove(OUT)
with zipfile.ZipFile(OUT, "w", zipfile.ZIP_DEFLATED) as z:
    for root, dirs, files in os.walk(BUILD):
        dirs[:] = [d for d in dirs if d not in ("__pycache__", "scout", "board_state")]
        for f in files:
            fp = os.path.join(root, f)
            arc = os.path.relpath(fp, BUILD)
            z.write(fp, arc)
sz = os.path.getsize(OUT) / 1024 / 1024
print(f"ZIP: {OUT} — {sz:.1f} МБ")

# контроль содержимого
with zipfile.ZipFile(OUT) as z:
    names = z.namelist()
    need = ["app/relay_standalone.py", "app/pdf.py", "app/shop_ai.py", "app/factory.py",
            "app/db.py", "relay_work/tasks.json", "relay_work/tasks_seed.json",
            "relay_work/vk_token", "relay_work/tg_token2", "relay_work/uapi_keys.json",
            "config.json", "run.py", "main.py",
            "assets/covers/prod_100.png", "assets/covers/prod_140.png",
            "relay_work/photos/prod_100.png", "relay_work/photos/prod_140.png",
            "ИНСТРУКЦИЯ-УСТАНОВКА.txt"]
    lost = [n for n in need if n not in names]
    covers = len([n for n in names if n.startswith("assets/covers/prod_")])
    photos = len([n for n in names if n.startswith("relay_work/photos/prod_")])
    print("обложки:", covers, "| фото досок:", photos, "| потеряно:", lost if lost else "нет")
    if lost:
        raise SystemExit("НЕДОСТАЮЩИЕ ФАЙЛЫ В ZIP")
    print("RELASE OK")
