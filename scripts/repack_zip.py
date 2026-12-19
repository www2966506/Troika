# -*- coding: utf-8 -*-
"""Пересборка troika-agent.zip с корректными UTF-8 именами файлов (Windows-safe)."""
import os
import zipfile

SRC = "/home/z/my-project/download/troika-agent"
DST = "/home/z/my-project/download/troika-agent.zip"
EXCLUDE_DIRS = {"__pycache__"}

if os.path.exists(DST):
    os.remove(DST)

count = 0
with zipfile.ZipFile(DST, "w", zipfile.ZIP_DEFLATED) as z:
    for root, dirs, files in os.walk(SRC):
        dirs[:] = [d for d in dirs if d not in EXCLUDE_DIRS]
        for fn in files:
            if fn.endswith((".pyc", "-wal", "-shm")):
                continue
            full = os.path.join(root, fn)
            rel = os.path.relpath(full, os.path.dirname(SRC))
            z.write(full, rel)
            count += 1

print("Упаковано файлов:", count)

# Проверка: имена должны декодироваться как UTF-8 (флаг EFS)
with zipfile.ZipFile(DST) as z:
    bad = []
    for info in z.infolist():
        enc = "utf-8" if info.flag_bits & 0x800 else "cp437"
        name = info.filename.encode(enc).decode(enc)
        if any(ord(c) > 127 for c in info.filename) and enc != "utf-8":
            bad.append(name)
    print("Флаг UTF-8 у юникодных имён:", "OK" if not bad else f"ПРОБЛЕМА: {bad}")
    assert "troika-agent/config.json" in z.namelist()
    assert "troika-agent/install.sh" in z.namelist()
    assert any(n.endswith("ИНСТРУКЦИЯ-VPS.md") for n in z.namelist())
    assert any(n.endswith(".pdf") for n in z.namelist())
    print("Ключевые файлы на месте: config.json, install.sh, ИНСТРУКЦИЯ-VPS.md, PDF ✓")

print("Размер архива: %.0f КБ" % (os.path.getsize(DST) / 1024))
