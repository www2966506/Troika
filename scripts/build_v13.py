# -*- coding: utf-8 -*-
"""Сборка деплой-пакета v13: отправка отчётов через бот-пульт (живой токен),
вход (getUpdates) остаётся на своём токене. Структура как у v12."""
import json, os, shutil, zipfile

REL = "/home/z/my-project/scripts/site_ads/relay_pkg"
OUT = "/home/z/my-project/download/troika-relay-v13.zip"
BUILD = "/home/z/my-project/scripts/v13_build"

# 1) синхронизация DEV -> PKG (токен вшивается, файл компилируется)
os.system("python3 /home/z/my-project/scripts/scout_v2/sync_pkg.py")

# 2) сборка zip
if os.path.exists(BUILD):
    shutil.rmtree(BUILD)
os.makedirs(os.path.join(BUILD, "app"), exist_ok=True)
os.makedirs(os.path.join(BUILD, "relay_work"), exist_ok=True)

shutil.copy2(os.path.join(REL, "run.py"), os.path.join(BUILD, "run.py"))
shutil.copy2(os.path.join(REL, "app", "relay_standalone.py"),
             os.path.join(BUILD, "app", "relay_standalone.py"))
shutil.copy2(os.path.join(REL, "relay_work", "results.json"),
             os.path.join(BUILD, "relay_work", "results.json"))
with open(os.path.join(BUILD, "relay_work", "last_id.json"), "w", encoding="utf-8") as f:
    json.dump({"last_id": 512}, f)

instr = """ТРОЙКА · ОБНОВЛЕНИЕ РЕЛЕЯ v13 — 2 шага (5 минут)

ЧТО ЭТО
Релей снова сможет ОТВЕЧАТЬ и публиковать отчёты: отправка теперь идёт
через бот-пульт (www5xxx_mk_bot), у которого связь с Telegram живая.
Приём команд не меняется. Всё остальное (товары, реестр, фото) — на месте.

ШАГ 1. Загрузить
1. Панель bot-hosting.net → ваш проект → Files (Файлы).
2. Загрузите файлы из архива с заменой:
   - run.py
   - app/relay_standalone.py
   - relay_work/results.json
   - relay_work/last_id.json
   (если панель умеет «Upload zip» целиком — просто загрузите архив и
   распакуйте/перезапишите им проект)

ШАГ 2. Перезапустить
Нажмите Restart (Перезапустить) проекта.

КАК ПОНЯТЬ, ЧТО РАБОТАЕТ
В канале @poleznye_gaidy появится строка
«#relay> 💡 жив (v3.6, отправка через пульт) …» — обычно в первые полминуты.
Затем я запускаю партию новых товаров (16 шт по утверждённому списку).

ЕСЛИ ЧТО-ТО НЕ ТАК
Напишите мне, что видно в канале — разберём.
"""
open(os.path.join(BUILD, "ИНСТРУКЦИЯ-v13.txt"), "w", encoding="utf-8").write(instr)

if os.path.exists(OUT):
    os.remove(OUT)
with zipfile.ZipFile(OUT, "w", zipfile.ZIP_DEFLATED) as z:
    for root, dirs, files in os.walk(BUILD):
        dirs[:] = [d for d in dirs if d != "__pycache__"]
        for fn in files:
            full = os.path.join(root, fn)
            z.write(full, os.path.relpath(full, BUILD))

print("v13:", OUT, os.path.getsize(OUT), "байт")
with zipfile.ZipFile(OUT) as z:
    for n in z.namelist():
        print(" ", n)
    code = z.read("app/relay_standalone.py").decode()
    checks = [
        ("v3.6 в PONG", "v3.6 отправка через бот-пульт" in code),
        ("v3.6 в пульсе", "жив (v3.6" in code),
        ("многотокенная отправка", 'd.get_setting("tg_bot_token")' in code),
        ("токен живой", '@@' not in code[:2000]),
    ]
    for name, ok in checks:
        print(" ", name, "->", "OK" if ok else "НЕТ!!!")
