# -*- coding: utf-8 -*-
"""Переупаковка troika-agent.zip с корректными UTF-8 именами (флаг EFS).
zip из CLI не ставит UTF-8 флаг при пустой локали — имена ломаются на Windows."""
import os
import shutil
import zipfile

SRC = "/home/z/my-project/troika-agent"
DST = "/home/z/my-project/download/troika-agent.zip"
EXCLUDE_DIRS = {"__pycache__", ".git"}
EXCLUDE_EXT = {".pyc"}


def iter_files(root):
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = [d for d in dirnames if d not in EXCLUDE_DIRS]
        for name in filenames:
            if os.path.splitext(name)[1].lower() in EXCLUDE_EXT:
                continue
            full = os.path.join(dirpath, name)
            yield full, os.path.relpath(full, root)


def main():
    tmp = DST + ".tmp"
    count = 0
    with zipfile.ZipFile(tmp, "w", zipfile.ZIP_DEFLATED) as zf:
        for full, rel in iter_files(SRC):
            info = zipfile.ZipInfo.from_file(full, rel)
            info.compress_type = zipfile.ZIP_DEFLATED
            # Флаг UTF-8 zipfile ставит сам, если имя не ASCII — проверим:
            with open(full, "rb") as fh:
                zf.writestr(info, fh.read())
            count += 1
    shutil.move(tmp, DST)
    print("Записано файлов:", count)

    # Проверка: имена читаются как UTF-8, ключевые файлы на месте
    z = zipfile.ZipFile(DST)
    names = z.namelist()
    assert z.getinfo("ИНСТРУКЦИЯ-VPS.md") is not None
    assert any("планер-школьника" in n for n in names), "PDF планера не найден"
    assert "config.json" in names and "troika.db" in names
    import json
    cfg = json.loads(z.read("config.json"))
    assert cfg["defaults"]["tg_channel"] == "@poleznye_gaidy", "канал не в config.json"
    print("tg_channel в config.json архива:", cfg["defaults"]["tg_channel"])
    print("Кириллические имена корректны:")
    for n in names:
        if not n.isascii():
            print("  ", n)
    print("Размер архива: %.1f КБ" % (os.path.getsize(DST) / 1024))


if __name__ == "__main__":
    main()
