#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Патч v17.6 поверх v17.5 — по осмотру форм пользователем:
R1: _label_field ищет лейблы с &nbsp;/неразрывным пробелом
    («Полное имя» в HTML uCoz = «Полное&nbsp;имя» — потому и не находилось!)
R2: фолбэк изображения: предпочитаем файлы <=400Kb (лимиты слотов 450-500Kb)
R3: слоты: + file (Файл-архив доски!), img4, img5
Результат: /home/z/my-project/download/relay_v17_6.zip
"""
import os, zipfile, py_compile

APP = "/home/z/my-project/scripts/v16_build/app"
ZIP = "/home/z/my-project/download/relay_v17_6.zip"

rep_relay = []

# --- R1: &nbsp/-варианты в поиске лейблов ---
rep_relay.append((
'''def _label_field(h, label):
    """v17.3: имя поля формы по тексту лейбла (лейбл из ошибки API)."""
    try:
        m = re.search(re.escape(label), h, re.I)
    except Exception:
        return None
    if not m:
        return None
    im = re.search(r'name=["\\']([A-Za-z0-9_\\-]{2,32})["\\']',
                   h[m.end():m.end() + 1500])
    return im.group(1) if im else None''',
'''def _label_field(h, label):
    """v17.3: имя поля формы по тексту лейбла (лейбл из ошибки API).
    v17.6: варианты с &nbsp;/неразрывным пробелом (uCoz так пишет лейблы)."""
    for variant in (label, label.replace(" ", "&nbsp;"),
                    label.replace(" ", "\\u00a0")):
        try:
            m = re.search(re.escape(variant), h, re.I)
        except Exception:
            continue
        if m:
            im = re.search(r'name=["\\']([A-Za-z0-9_\\-]{2,32})["\\']',
                           h[m.end():m.end() + 1500])
            if im:
                return im.group(1)
    return None'''))

# --- R2: размер фолбэк-изображения + R3: имена слотов ---
rep_relay.append((
'''        # v17.5: своего фото нет — любое готовое изображение из img/
        try:
            _idir = os.path.join(WORK, "img")
            _cands = sorted((os.path.getmtime(os.path.join(_idir, f)), f)
                            for f in os.listdir(_idir)
                            if f.lower().endswith((".jpg", ".jpeg", ".png"))
                            and os.path.getsize(os.path.join(_idir, f)) > 1000)
            if _cands:
                ipath = os.path.join(_idir, _cands[-1][1])
        except Exception:
            pass''',
'''        # v17.5/v17.6: своего фото нет — готовое изображение из img/
        # (предпочитаем <=400Kb: лимиты слотов 450-500Kb)
        try:
            _idir = os.path.join(WORK, "img")
            _all = [f for f in os.listdir(_idir)
                    if f.lower().endswith((".jpg", ".jpeg", ".png"))
                    and os.path.getsize(os.path.join(_idir, f)) > 1000]
            _ok = [f for f in _all
                   if os.path.getsize(os.path.join(_idir, f)) <= 400_000]
            _pool = _ok or _all
            if _pool:
                _pool.sort(key=lambda f: os.path.getmtime(
                    os.path.join(_idir, f)))
                ipath = os.path.join(_idir, _pool[-1])
        except Exception:
            pass'''))

rep_relay.append((
'''        fnames = {"file1", "file2", "file3", "photo", "fphoto", "ss", "scr",
                  "screen", "skrin", "img", "image", "f1", "f2", "f3", "fd",
                  "img1", "img2", "img3", "img0", "file0", "file4",
                  "ss1", "scr1", "screen1", "fd1"}''',
'''        fnames = {"file1", "file2", "file3", "photo", "fphoto", "ss", "scr",
                  "screen", "skrin", "img", "image", "f1", "f2", "f3", "fd",
                  "img1", "img2", "img3", "img0", "file0", "file4",
                  "ss1", "scr1", "screen1", "fd1",
                  "file", "img4", "img5"}'''))

INSTR = '''ПАТЧ v17.6 — неразрывный пробел в лейблах + Файл-архив + размер фото
=====================================================================
«Полное имя» не находилось, потому что uCoz пишет «Полное&nbsp;имя».
Теперь поиск лейблов понимает это. Фолбэк-фото выбирается <=400Kb
(лимиты слотов), в слоты добавлен file (Файл-архив доски).

Установка: bot-hosting -> Файлы -> app/ -> заменить relay_standalone.py
-> перезапустить. Токен передавать не нужно.

1. #relay APITEST — скрин агенту
2. Если появились ✅ — сразу #relay RUN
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
print("relay v17.6: ok, синтаксис OK")

if os.path.exists(ZIP):
    os.remove(ZIP)
with zipfile.ZipFile(ZIP, "w", zipfile.ZIP_DEFLATED) as z:
    z.write(r_path, "app/relay_standalone.py")
    z.writestr("ИНСТРУКЦИЯ-v17.6.txt", INSTR)
print("zip:", ZIP, os.path.getsize(ZIP), "байт")
