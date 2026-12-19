#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Патч v17.5 поверх v17.4 — по карте полей из APITEST:
R1: если своего фото нет — берём любое из WORK/img или PNG-заглушку;
    имя multipart-части = название товара («Полное имя» = имя файла);
    слоты: + img1/img2/img3/img0/file0/file4/ss1/scr1/screen1/fd1
R2: load: llink = «Ссылка для скачивания архива» (обязательное!);
    текст-кандидаты + fname1/fname2/nfile/filename
R3: self-heal файловых слотов: screen/img1 первыми
Результат: /home/z/my-project/download/relay_v17_5.zip
"""
import os, zipfile, py_compile

APP = "/home/z/my-project/scripts/v16_build/app"
ZIP = "/home/z/my-project/download/relay_v17_5.zip"

rep_relay = []

# --- R1: фолбэк изображения + имя файла = товар + расширенные слоты ---
rep_relay.append((
'''    ipath = _img_path(p.get("num")) or os.path.join(WORK, "img", p.get("image", ""))
    slots = []
    if ipath and os.path.exists(ipath):
        mime = "image/png" if ipath.lower().endswith(".png") else "image/jpeg"
        fnames = {"file1", "file2", "file3", "photo", "fphoto", "ss", "scr",
                  "screen", "skrin", "img", "image", "f1", "f2", "f3", "fd"}
        for fm in re.finditer(
                r'type=["\\']file["\\'][^>]*?name=["\\']([A-Za-z0-9_\\-]{2,32})["\\']'
                r'|name=["\\']([A-Za-z0-9_\\-]{2,32})["\\'][^>]*?type=["\\']file["\\']',
                h, re.I):
            fnames.add(fm.group(1) or fm.group(2))
        slots = [(fn, os.path.basename(ipath), mime) for fn in sorted(fnames)]''',
'''    ipath = _img_path(p.get("num")) or os.path.join(WORK, "img", p.get("image", ""))
    if not (ipath and os.path.exists(ipath)):
        # v17.5: своего фото нет — любое готовое изображение из img/
        try:
            _idir = os.path.join(WORK, "img")
            _cands = sorted((os.path.getmtime(os.path.join(_idir, f)), f)
                            for f in os.listdir(_idir)
                            if f.lower().endswith((".jpg", ".jpeg", ".png"))
                            and os.path.getsize(os.path.join(_idir, f)) > 1000)
            if _cands:
                ipath = os.path.join(_idir, _cands[-1][1])
        except Exception:
            pass
    if not (ipath and os.path.exists(ipath)):
        # v17.5: изображений нет вообще — PNG-заглушка
        try:
            os.makedirs(os.path.join(WORK, "img"), exist_ok=True)
            ipath = os.path.join(WORK, "img", "_placeholder.png")
            if not os.path.exists(ipath):
                import base64
                open(ipath, "wb").write(base64.b64decode(
                    "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNk"
                    "YPhfDwAChwGA60e6kgAAAABJRU5ErkJggg=="))
        except Exception:
            pass
    slots = []
    if ipath and os.path.exists(ipath):
        mime = "image/png" if ipath.lower().endswith(".png") else "image/jpeg"
        fnames = {"file1", "file2", "file3", "photo", "fphoto", "ss", "scr",
                  "screen", "skrin", "img", "image", "f1", "f2", "f3", "fd",
                  "img1", "img2", "img3", "img0", "file0", "file4",
                  "ss1", "scr1", "screen1", "fd1"}
        for fm in re.finditer(
                r'type=["\\']file["\\'][^>]*?name=["\\']([A-Za-z0-9_\\-]{2,32})["\\']'
                r'|name=["\\']([A-Za-z0-9_\\-]{2,32})["\\'][^>]*?type=["\\']file["\\']',
                h, re.I):
            fnames.add(fm.group(1) or fm.group(2))
        # v17.5: имя файла = название товара («Полное имя» = имя файла)
        _tfn = re.sub(r'[^\\w\\- ]', '', str(p.get("title", "") or "Товар"))[:60] or "Товар"
        _fext = ".png" if ipath.lower().endswith(".png") else ".jpg"
        slots = [(fn, _tfn + _fext, mime) for fn in sorted(fnames)]'''))

# --- R2: llink + расширенные текст-кандидаты ---
rep_relay.append((
'''    for cn in ("fname", "fullname", "file_name", "yname", "pname",
               "polnoe", "f_name"):
        if cn in nnames and cn not in data:
            data[cn] = str(p.get("title", "") or "Товар")[:100]''',
'''    for cn in ("fname", "fname1", "fname2", "fullname", "file_name", "yname",
               "pname", "polnoe", "f_name", "nfile", "filename"):
        if cn in nnames and cn not in data:
            data[cn] = str(p.get("title", "") or "Товар")[:100]
    if section == "load":
        # v17.5: «Ссылка для скачивания архива с другого сервера» = llink
        data.setdefault("llink", str(p.get("buy_link", "") or ""))'''))

# --- R3: self-heal — screen/img1 первыми ---
rep_relay.append((
'''                        fnames2 = ["ss", "scr", "screen", "skrinshot",
                                   "fphoto", "file1", "fd"]''',
'''                        fnames2 = ["screen", "img1", "ss", "scr", "file1",
                                   "fphoto", "fd", "img", "photo"]'''))

INSTR = '''ПАТЧ v17.5 — по точной карте полей (screen, llink, имена файлов)
==================================================================
Доска: «Скриншот» = слот screen/img1 — теперь изображение есть ВСЕГДА
(фолбэк на готовые картинки или заглушку) и грузится под нужными именами.
Файлы: llink (ссылка на архив) теперь заполняется, имя загружаемого
файла = название товара (так «Полное имя» получает значение).

Установка: bot-hosting -> Файлы -> app/ -> заменить relay_standalone.py
-> перезапустить. Токен передавать не нужно.

1. #relay APITEST — скрин агенту
2. Если ✅ — сразу #relay RUN
'''

r_path = os.path.join(APP, "relay_standalone.py")
src = open(r_path, encoding="utf-8").read()
for i, (old, new) in enumerate(rep_relay):
    n = src.count(old)
    if n != 1:
        raise SystemExit(f"замена {i+1}: найдено {n} вхождений (нужно 1) — стоп")
    src = src.replace(old, new)
open(r_path, "w", encoding="utf-8").write(src)
py_compile.compile(r_path, doraise=True)
print("relay v17.5: ok, синтаксис OK")

if os.path.exists(ZIP):
    os.remove(ZIP)
with zipfile.ZipFile(ZIP, "w", zipfile.ZIP_DEFLATED) as z:
    z.write(r_path, "app/relay_standalone.py")
    z.writestr("ИНСТРУКЦИЯ-v17.5.txt", INSTR)
print("zip:", ZIP, os.path.getsize(ZIP), "байт")
