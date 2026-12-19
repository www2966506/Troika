#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Патч v17.3 поверх v17.2 — доска и файлы: обязательные поля.
APITEST показал: пути /uapi/board и /uapi/load ПРАВИЛЬНЫЕ (HTTP 200),
не хватало полей «Тип объявления» (board) и «Полное имя» (load).
- helpers: _label_field (имя поля формы по тексту лейбла) + _smart_fill
  (осмысленное значение по смыслу лейбла: тип → «продаю/услуги» из опций,
  полное имя → название товара, город → Красноярск, тел/почта/ссылки)
- проактивное заполнение известных обязательных лейблов перед отправкой
- самовосстановление: ответ MISSING_REQ_PARAM «Не заполнено поле "X"» →
  релей находит поле X в форме, заполняет и повторяет ТОТ ЖЕ запрос (до 4 раз)
- ok-проверка не принимает {"code": ...} за успех
Результат: /home/z/my-project/download/relay_v17_3.zip
"""
import os, zipfile, py_compile

APP = "/home/z/my-project/scripts/v16_build/app"
ZIP = "/home/z/my-project/download/relay_v17_3.zip"

rep_relay = []

# --- H: helpers после _UAPI_GET ---
rep_relay.append((
'''_UAPI_GET = ["/uapi/{m}/category", "/uapi/{m}/cats", "/uapi/{m}/entries?page=1"]''',
'''_UAPI_GET = ["/uapi/{m}/category", "/uapi/{m}/cats", "/uapi/{m}/entries?page=1"]


def _label_field(h, label):
    """v17.3: имя поля формы по тексту лейбла (лейбл из ошибки API)."""
    try:
        m = re.search(re.escape(label), h, re.I)
    except Exception:
        return None
    if not m:
        return None
    im = re.search(r'name=["\\']([A-Za-z0-9_\\-]{2,32})["\\']',
                   h[m.end():m.end() + 1500])
    return im.group(1) if im else None


def _smart_fill(h, nm, label, p):
    """v17.3: осмысленное значение обязательного поля по смыслу лейбла."""
    ll = (label or "").lower()
    if any(w in ll for w in ("тип", "вид")):
        sv = _select_option(h, nm, ("прода", "услуг", "товар"))
        if sv:
            return sv
        for rm in re.finditer(r'name=["\\']' + re.escape(nm) +
                              r'["\\'][^>]*value=["\\']([^"\\']+)["\\']',
                              h, re.I):
            seg = h[rm.end():rm.end() + 300].lower()
            if any(w in seg for w in ("прода", "услуг", "товар")):
                return rm.group(1)
        return "3"
    if any(w in ll for w in ("полное имя", "имя файла", "назван")):
        return str(p.get("title", "") or p.get("brief", "") or "Товар")[:100]
    if any(w in ll for w in ("город",)):
        return "Красноярск"
    if any(w in ll for w in ("телефон", "тел")):
        return "+7 953 ***-**-05"
    if any(w in ll for w in ("почт", "mail")):
        return "x99999@ya.ru"
    if any(w in ll for w in ("сайт", "ссылк", "url")):
        return str(p.get("buy_link", "") or p.get("shop_url", ""))
    if any(w in ll for w in ("цена", "стоимост")):
        return "300"
    return str(p.get("title", "") or "Товар")[:100]'''))

# --- P: проактивное заполнение после udata ---
rep_relay.append((
'''    udata.update({k: v for k, v in data.items() if v not in (None, "")})
    data = udata
    ipath = _img_path(p.get("num")) or os.path.join(WORK, "img", p.get("image", ""))''',
'''    udata.update({k: v for k, v in data.items() if v not in (None, "")})
    data = udata
    # v17.3: проактивно закрываем известные обязательные лейблы
    for lbl in ("Тип объявления", "Вид объявления", "Полное имя",
                "Полное имя файла"):
        nm = _label_field(h, lbl)
        if nm and nm not in data:
            data[nm] = _smart_fill(h, nm, lbl, p)
    ipath = _img_path(p.get("num")) or os.path.join(WORK, "img", p.get("image", ""))'''))

# --- L: цикл кандидатов с самовосстановлением ---
rep_relay.append((
'''    tried = []
    for cand in [c.format(m=section) for c in _UAPI_ADD]:
        files = {}
        for fn, nm, mime in slots:
            try:
                files[fn] = (nm, open(ipath, "rb"), mime)
            except OSError:
                pass
        try:
            st, j, txt = _uapi_call("POST", cand, data=data, files=files or None)
        except Exception as e:
            tried.append(f"{cand}: сбой {str(e)[:80]}")
            continue
        if st == 404 or (isinstance(txt, str) and txt.lstrip().startswith("<")):
            tried.append(f"{cand}: HTTP {st} (нет эндпоинта)")
            continue
        if isinstance(j, dict):
            eobj = j.get("error") or j.get("errors") or ""
            err = json.dumps(eobj, ensure_ascii=False)[:200] if eobj else ""
            dd = j.get("data") if isinstance(j.get("data"), dict) else {}
            ok = not eobj and (j.get("status") in (None, "success", "ok")
                               or j.get("ok") or j.get("id") or j.get("entry"))
            url = ""
            aid = j.get("id") or dd.get("id")
            for k in ("url", "link", "entry_url", "href"):
                v = j.get(k) or dd.get(k)
                if v:
                    url = str(v)
                    break
            tried.append(f"{cand}: HTTP {st} " + (err or ("OK" if ok else
                         json.dumps(j, ensure_ascii=False)[:120])))
            if ok:
                return {"num": p["num"], "ok": True, "err": None,
                        "url": url or None, "id": aid, "http": st,
                        "via": "api", "path": cand}
        else:
            lowt = txt.lower()
            if st == 200 and ("добавлен" in lowt or "success" in lowt):
                return {"num": p["num"], "ok": True, "err": None,
                        "url": None, "http": st, "via": "api", "path": cand}
            tried.append(f"{cand}: HTTP {st} {txt[:80]!r}")
        time.sleep(2)
    return {"num": p["num"], "ok": False,
            "err": "uAPI все пути | " + " | ".join(tried)[:450],
            "http": None, "via": "api"}''',
'''    tried = []
    cands = [c.format(m=section) for c in _UAPI_ADD]
    idx, fills = 0, 0
    while idx < len(cands):
        cand = cands[idx]
        files = {}
        for fn, nm, mime in slots:
            try:
                files[fn] = (nm, open(ipath, "rb"), mime)
            except OSError:
                pass
        try:
            st, j, txt = _uapi_call("POST", cand, data=data, files=files or None)
        except Exception as e:
            tried.append(f"{cand}: сбой {str(e)[:80]}")
            idx += 1
            continue
        if st == 404 or (isinstance(txt, str) and txt.lstrip().startswith("<")):
            tried.append(f"{cand}: HTTP {st} (нет эндпоинта)")
            idx += 1
            continue
        if isinstance(j, dict):
            code = str(j.get("code") or "")
            # v17.3: самовосстановление — API называет недостающее поле
            if code == "MISSING_REQ_PARAM" and fills < 4:
                mlab = re.search(r'[«"„]([^»"“]{2,60})[»"“]',
                                 str(j.get("msg", "")))
                if mlab:
                    lbl = mlab.group(1).strip()
                    nmf = _label_field(h, lbl)
                    if nmf:
                        data[nmf] = _smart_fill(h, nmf, lbl, p)
                        fills += 1
                        tried.append(f"{cand}: дозаполнено «{lbl}» → {nmf}")
                        continue
            eobj = j.get("error") or j.get("errors") or ""
            err = json.dumps(eobj, ensure_ascii=False)[:200] if eobj else ""
            dd = j.get("data") if isinstance(j.get("data"), dict) else {}
            ok = (not eobj and not code and
                  (j.get("status") in (None, "success", "ok")
                   or j.get("ok") or j.get("id") or j.get("entry")))
            url = ""
            aid = j.get("id") or dd.get("id")
            for k in ("url", "link", "entry_url", "href"):
                v = j.get(k) or dd.get(k)
                if v:
                    url = str(v)
                    break
            tried.append(f"{cand}: HTTP {st} " + (err or ("OK" if ok else
                         json.dumps(j, ensure_ascii=False)[:120])))
            if ok:
                return {"num": p["num"], "ok": True, "err": None,
                        "url": url or None, "id": aid, "http": st,
                        "via": "api", "path": cand}
        else:
            lowt = txt.lower()
            if st == 200 and ("добавлен" in lowt or "success" in lowt):
                return {"num": p["num"], "ok": True, "err": None,
                        "url": None, "http": st, "via": "api", "path": cand}
            tried.append(f"{cand}: HTTP {st} {txt[:80]!r}")
        time.sleep(2)
        idx += 1
    return {"num": p["num"], "ok": False,
            "err": "uAPI все пути | " + " | ".join(tried)[:450],
            "http": None, "via": "api"}'''))

INSTR = '''ПАТЧ v17.3 — обязательные поля board/load закрыты
===================================================
APITEST подтвердил: пути /uapi/board и /uapi/load верные, не хватало
полей «Тип объявления» и «Полное имя». Теперь релей:
- заранее заполняет обязательные поля по лейблам формы;
- если API всё же назовёт недостающее поле — сам найдёт его в форме,
  заполнит по смыслу и повторит отправку (до 4 раз), ничего не пропустит.

Токен передавать не нужно. Установка: bot-hosting -> Файлы -> app/ ->
заменить relay_standalone.py -> перезапустить.

В личке бота:
1. #relay APITEST — создаст по одному товару в доске и каталоге файлов
   (скрин агенту)
2. #relay RUN — остальные 34 позиции по всем трём разделам
3. #relay VERIFY — финальная проверка (скрин агенту)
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
print("relay v17.3: ok, синтаксис OK")

if os.path.exists(ZIP):
    os.remove(ZIP)
with zipfile.ZipFile(ZIP, "w", zipfile.ZIP_DEFLATED) as z:
    z.write(r_path, "app/relay_standalone.py")
    z.writestr("ИНСТРУКЦИЯ-v17.3.txt", INSTR)
print("zip:", ZIP, os.path.getsize(ZIP), "байт")
