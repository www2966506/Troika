# -*- coding: utf-8 -*-
"""Сборка деплой-архива troika-relay-v2.zip:
run.py + app/relay_standalone.py + инструкция + данные relay_work
(tasks.json и фото товаров — для восстановления после очистки хостинга)."""
import os
import zipfile

PKG = "/home/z/my-project/scripts/site_ads/relay_pkg"
OUT = "/home/z/my-project/download/troika-relay-v2.zip"
INSTR = "/home/z/my-project/download/ИНСТРУКЦИЯ-РЕКЛАМЩИК-v2.txt"
TASKS = "/home/z/my-project/scripts/site_ads/deployed/tasks.json"
IMGDIR = "/home/z/my-project/scripts/site_ads/imgjpg"

if os.path.exists(OUT):
    os.remove(OUT)
with zipfile.ZipFile(OUT, "w", zipfile.ZIP_DEFLATED) as z:
    z.write(os.path.join(PKG, "run.py"), "run.py")
    z.write(os.path.join(PKG, "app", "relay_standalone.py"), "app/relay_standalone.py")
    z.write(INSTR, "ИНСТРУКЦИЯ-РЕКЛАМЩИК.txt")
    z.write(TASKS, "relay_work/tasks.json")
    for f in sorted(os.listdir(IMGDIR)):
        if f.startswith("gaid_") and f.endswith(".jpg"):
            z.write(os.path.join(IMGDIR, f), f"relay_work/img/{f}")

with zipfile.ZipFile(OUT) as z:
    names = z.namelist()
    print("zip:", OUT, os.path.getsize(OUT), "байт")
    for n in names:
        print("  ", n, z.getinfo(n).file_size, "байт")
    # токен не печатаем — только факт, что он вшит
    tok = z.read("app/relay_standalone.py").decode("utf-8")
    print("токен вшит:", '@@TOKEN@@' not in tok)
    print("команда EMAIL присутствует:", "#relay EMAIL" or ("elif cmd == \"email\"" in tok))
    print("старые команды на месте:", all(x in tok for x in ['"t64"', '"run"', '"verify"', '"code"', '"stop"']))
