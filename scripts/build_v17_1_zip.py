#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Патч v17.1 поверх v17 — клиент uAPI переписан по ОФИЦИАЛЬНОМУ примеру uCoz
(api.ucoz.net/files/uapi_example_04-tg-blog-ucoz-api.zip):
- эндпоинты: POST /uapi/{модуль} (создать), GET /uapi/{модуль}/category, PUT ?id=
- заголовки: Bearer + Accept: application/json
- поля: category/title/brief/message + pending=0 (без модерации) +
  description_type=message_type=html, html_message=html_brief=1 (HTML-ссылки живут)
- фото: multipart file1..file3
- проб печатает тела ответов (диагностика без гаданий)
Результат: /home/z/my-project/download/relay_v17_1.zip
"""
import os, zipfile, py_compile

APP = "/home/z/my-project/scripts/v16_build/app"
ZIP = "/home/z/my-project/download/relay_v17_1.zip"

rep_relay = []

# --- A1: списки эндпоинтов ---
rep_relay.append((
'''_UAPI_ADD = ["/uapi/{m}/add", "/uapi/{m}/entries", "/uapi/{m}/"]
_UAPI_GET = ["/uapi/{m}/entries?page=1", "/uapi/{m}/entries", "/uapi/{m}/cats", "/uapi/"]''',
'''_UAPI_ADD = ["/uapi/{m}", "/uapi/{m}/add", "/uapi/{m}/entries"]
_UAPI_GET = ["/uapi/{m}/category", "/uapi/{m}/cats", "/uapi/{m}/entries?page=1"]'''))

# --- A2: Accept-заголовок ---
rep_relay.append((
'''    h = dict(UA)
    h["Authorization"] = "Bearer " + (_uapi_token() or "")
    f = requests.request(meth, BASE + path, data=data, files=files,
                         headers=h, timeout=60)''',
'''    h = dict(UA)
    h["Authorization"] = "Bearer " + (_uapi_token() or "")
    h["Accept"] = "application/json"
    f = requests.request(meth, BASE + path, data=data, files=files,
                         headers=h, timeout=60)'''))

# --- A3: проб с телами ответов ---
rep_relay.append((
'''def _uapi_probe():
    """Какие API-эндпоинты отвечают JSON-ом (для APISTATUS)."""
    if not _uapi_token():
        return None, "нет токена — команда: #relay APISET <токен>"
    rep, good = [], []
    for m in ("board", "load", "dir"):
        for path in [q.format(m=m) for q in _UAPI_GET]:
            try:
                st, j, txt = _uapi_call("GET", path)
                isj = j is not None
                rep.append(f"GET {path} -> {st} " + ("JSON" if isj else f"html/{len(txt)}b"))
                if st == 200 and isj:
                    good.append(m)
                    break
            except Exception as e:
                rep.append(f"GET {path} -> сбой {str(e)[:60]}")
    return good, "\\n".join(rep[:16])''',
'''def _uapi_probe():
    """v17.1: категории модулей через uAPI + тела ответов для диагностики."""
    if not _uapi_token():
        return None, "нет токена — команда: #relay APISET <токен>"
    rep, good = [], []
    for m in ("board", "load", "dir"):
        for path in [q.format(m=m) for q in _UAPI_GET]:
            try:
                st, j, txt = _uapi_call("GET", path)
                snip = (json.dumps(j, ensure_ascii=False)[:110] if j is not None
                        else txt[:110])
                rep.append(f"GET {path} -> {st} {snip}")
                if st == 200 and j is not None:
                    good.append(m)
                    break
            except Exception as e:
                rep.append(f"GET {path} -> сбой {str(e)[:60]}")
    return good, "\\n".join(rep[:18])'''))

# --- A4: канонические поля uAPI в _post_one_api ---
rep_relay.append((
'''    for k in list(data):
        if k.lower() in ("code", "skey", "seckey", "captcha", "seccode"):
            data.pop(k)
    ipath = _img_path(p.get("num")) or os.path.join(WORK, "img", p.get("image", ""))''',
'''    for k in list(data):
        if k.lower() in ("code", "skey", "seckey", "captcha", "seccode"):
            data.pop(k)
    # v17.1: канонические поля uAPI (по официальному примеру) поверх полей формы
    cat = data.pop("ocat", None) or data.pop("category", None) or "1"
    title = data.pop("title", "") or data.pop("name", "")
    brief = data.pop("brief", "") or data.pop("description", "")
    msg = data.pop("message", "")
    udata = {"category": str(cat), "title": str(title),
             "description": str(brief), "brief": str(brief),
             "message": str(msg), "pending": "0", "comments": "0", "ontop": "0",
             "description_type": "html", "message_type": "html",
             "html_message": "1", "html_brief": "1"}
    udata.update({k: v for k, v in data.items() if v not in (None, "")})
    data = udata
    ipath = _img_path(p.get("num")) or os.path.join(WORK, "img", p.get("image", ""))'''))

INSTR = '''ПАТЧ v17.1 — клиент uAPI по официальной спецификации
=====================================================
Источник: официальный пример uCoz (api.ucoz.net, «Автопостинг из Telegram
в блог») — точные эндпоинты POST /uapi/<модуль>, GET /uapi/<модуль>/category,
заголовки Bearer + Accept: application/json, поля category/title/brief/
message, pending=0 (без модерации), HTML-режим включён.

Токен ПЕРЕДОВАТЬ НЕ НУЖНО — он уже сохранён в релее.

Установка: панель bot-hosting -> Файлы -> app/ -> заменить ТОЛЬКО
relay_standalone.py -> перезапустить.

Дальше в личке бота:
1. #relay APISTATUS  — должно ответить: uAPI отвечает для: board, load, dir
2. #relay RUN        — публикация 36 позиций через API
3. #relay VERIFY     — проверка страниц
Пришлите скрины после каждого шага.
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
print("relay v17.1: ok, синтаксис OK")

if os.path.exists(ZIP):
    os.remove(ZIP)
with zipfile.ZipFile(ZIP, "w", zipfile.ZIP_DEFLATED) as z:
    z.write(r_path, "app/relay_standalone.py")
    z.writestr("ИНСТРУКЦИЯ-v17.1.txt", INSTR)
print("zip:", ZIP, os.path.getsize(ZIP), "байт")
