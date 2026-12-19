# -*- coding: utf-8 -*-
"""Сборка пакета исправления «ссылка в постах» для bot-hosting:
1) troika-fix-link.zip — только app/publisher.py (загрузка поверх работающего деплоя);
2) пересборка troika-agent.zip — полный проект с той же правкой (для установки с нуля).
"""
import os
import zipfile

SRC = "/home/z/my-project/download/troika-agent"
OUT_DIR = "/home/z/my-project/download"
EXCLUDE_DIRS = {"__pycache__"}
EXCLUDE_FILES = {"install.sh", "start-windows.bat", "start-mac-linux.sh",
                 "ИНСТРУКЦИЯ-VPS.md", "README.md"}

# ---------- 1) пакет исправления: один файл ----------
fix_zip = os.path.join(OUT_DIR, "troika-fix-link.zip")
if os.path.exists(fix_zip):
    os.remove(fix_zip)
with zipfile.ZipFile(fix_zip, "w", zipfile.ZIP_DEFLATED) as z:
    z.write(os.path.join(SRC, "app", "publisher.py"), "app/publisher.py")
print("troika-fix-link.zip: 1 файл (app/publisher.py)")

# ---------- 2) полный архив (все файлы в корне архива, подпапки сохранены) ----------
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
            z.write(full, os.path.relpath(full, SRC))
            n += 1
print(f"troika-agent.zip: {n} файлов")

# ---------- проверка ----------
for path in (fix_zip, full_zip):
    with zipfile.ZipFile(path) as z:
        assert z.testzip() is None, f"битый файл в {path}"
        print(f"OK {os.path.basename(path)}: {len(z.namelist())} файлов, целостность проверена")

# ---------- копия одного файла для варианта «вставить текст» ----------
import shutil
shutil.copy(os.path.join(SRC, "app", "publisher.py"), os.path.join(OUT_DIR, "publisher.py"))
print("download/publisher.py — копия для вставки в редактор готова")
