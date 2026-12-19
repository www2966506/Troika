# -*- coding: utf-8 -*-
"""Сборка двух архивов:
1) troika-agent.zip       — полный проект, файлы строго в КОРНЕ архива (для bot-hosting.net)
2) troika-update.zip      — только 6 обновлённых файлов в правильных подпапках
                            (для загрузки поверх работающего деплоя через «Загрузить»)
"""
import os
import zipfile

SRC = "/home/z/my-project/download/troika-agent"
OUT_DIR = "/home/z/my-project/download"

EXCLUDE_DIRS = {"__pycache__"}
EXCLUDE_FILES = {"install.sh", "start-windows.bat", "start-mac-linux.sh",
                 "ИНСТРУКЦИЯ-VPS.md", "README.md"}

UPDATE_FILES = [
    "app/publisher.py",
    "app/tgbot.py",
    "app/accountant.py",
    "app/server.py",
    "static/index.html",
    "config.json",
]

def add_file(z, full, arcname):
    z.write(full, arcname)

# ---------- 1) полный архив (корень!) ----------
full_zip = os.path.join(OUT_DIR, "troika-agent.zip")
if os.path.exists(full_zip):
    os.remove(full_zip)
n = 0
with zipfile.ZipFile(full_zip, "w", zipfile.ZIP_DEFLATED) as z:
    for root, dirs, files in os.walk(SRC):
        dirs[:] = [d for d in dirs if d not in EXCLUDE_DIRS]
        for fn in sorted(files):
            if fn.endswith((".pyc", ".db-wal", ".db-shm")) or fn in EXCLUDE_FILES:
                continue
            full = os.path.join(root, fn)
            rel = os.path.relpath(full, SRC)  # строго в корень архива
            add_file(z, full, rel)
            n += 1
print(f"troika-agent.zip: {n} файлов (все в корне архива)")

# ---------- 2) пакет обновления (6 файлов) ----------
upd_zip = os.path.join(OUT_DIR, "troika-update.zip")
if os.path.exists(upd_zip):
    os.remove(upd_zip)
with zipfile.ZipFile(upd_zip, "w", zipfile.ZIP_DEFLATED) as z:
    for rel in UPDATE_FILES:
        full = os.path.join(SRC, rel)
        assert os.path.exists(full), f"нет файла {rel}"
        add_file(z, full, rel)
print(f"troika-update.zip: {len(UPDATE_FILES)} файла(ов)")

# ---------- проверка обоих архивов ----------
for path in (full_zip, upd_zip):
    with zipfile.ZipFile(path) as z:
        names = z.namelist()
        assert not any(n.startswith("/") or n.startswith("troika-agent/") for n in names), path
        bad = z.testzip()
        assert bad is None, f"битый файл в {path}: {bad}"
        print(f"\n--- {os.path.basename(path)} ---")
        for nm in sorted(names):
            print("  ", nm)
print("\n✅ Оба архива собраны и проверены")
