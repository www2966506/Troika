#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Патч v17.2 поверх v17.1 — диагностика и перебор путей создания board/load:
R1: широкий список кандидатов пути (7 вариантов)
R2: _post_one_api собирает ответы ВСЕХ кандидатов (ничего не маскируется)
R4: команда #relay APITEST — точечный тест board/load с реальным pending-товаром
R5: VERIFY честно помечает «создан, URL не записан» вместо «не создался»
Результат: /home/z/my-project/download/relay_v17_2.zip
"""
import os, zipfile, py_compile

APP = "/home/z/my-project/scripts/v16_build/app"
ZIP = "/home/z/my-project/download/relay_v17_2.zip"

rep_relay = []

# --- R1: широкий список путей ---
rep_relay.append((
'''_UAPI_ADD = ["/uapi/{m}", "/uapi/{m}/add", "/uapi/{m}/entries"]''',
'''_UAPI_ADD = ["/uapi/{m}", "/uapi/{m}/add", "/uapi/{m}/entry", "/uapi/{m}/new",
             "/uapi/{m}/create", "/uapi/{m}/putadd", "/uapi/{m}/entries"]'''))

# --- R2: полный отчёт по всем кандидатам ---
rep_relay.append((
'''    last = "нет ответа"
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
            last = "сбой " + str(e)[:100]
            continue
        if st == 404 or (isinstance(txt, str) and txt.lstrip().startswith("<")):
            last = f"{cand} -> HTTP {st} (не API-эндпоинт)"
            continue
        if isinstance(j, dict):
            eobj = j.get("error") or j.get("errors") or ""
            err = json.dumps(eobj, ensure_ascii=False)[:160] if eobj else ""
            dd = j.get("data") if isinstance(j.get("data"), dict) else {}
            ok = not eobj and (j.get("status") in (None, "success", "ok")
                               or j.get("ok") or j.get("id") or j.get("entry"))
            url = ""
            for k in ("url", "link", "entry_url", "href"):
                v = j.get(k) or dd.get(k)
                if v:
                    url = str(v)
                    break
            last = f"{cand} -> HTTP {st} " + (err or ("ok" if ok else json.dumps(j, ensure_ascii=False)[:90]))
            if ok:
                return {"num": p["num"], "ok": True, "err": None,
                        "url": url or None, "http": st, "via": "api"}
        else:
            lowt = txt.lower()
            if st == 200 and ("добавлен" in lowt or "success" in lowt):
                return {"num": p["num"], "ok": True, "err": None,
                        "url": None, "http": st, "via": "api"}
            last = f"{cand} -> HTTP {st} {txt[:70]!r}"
        time.sleep(2)
    return {"num": p["num"], "ok": False, "err": "uAPI: " + last[:150],
            "http": None, "via": "api"}''',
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
            "http": None, "via": "api"}'''))

# --- R4: APITEST перед _verify ---
rep_relay.append((
'''def _verify():''',
'''def _apitest():
    """v17.2: точечный тест путей создания board/load с реальным pending-товаром."""
    if not _uapi_token():
        _send("#relay> нет токена — сначала #relay APISET <токен>")
        return
    try:
        j = json.load(open(os.path.join(WORK, "tasks.json"), encoding="utf-8"))
        ps = j.get("products") if isinstance(j, dict) else j
        products = {int(p["num"]): p for p in ps
                    if str(p.get("num", "")).isdigit()}
    except Exception as e:
        _send("#relay> нет tasks.json: " + str(e)[:80])
        return
    results = _site_results()
    rep = []
    for section in ("board", "load"):
        rep.append("== " + section + " ==")
        pend = [n for n in sorted(products)
                if not (results.get(section, {}).get(str(n)) or {}).get("ok")]
        if not pend:
            rep.append("нет pending товаров")
            continue
        res = _post_one_api(section, products[pend[0]])
        if res.get("ok"):
            rep.append(f"№{pend[0]}: ✅ СОЗДАН путь={res.get('path')} "
                       f"url={res.get('url')} id={res.get('id')}")
            results.setdefault(section, {})[str(pend[0])] = res
            json.dump(results, open(os.path.join(WORK, "results.json"), "w",
                                    encoding="utf-8"),
                      ensure_ascii=False, indent=1)
        else:
            rep.append(f"№{pend[0]}: ❌ " + str(res.get("err"))[:1200])
    _send("#relay> 🧪 APITEST (реальная публикация первого pending-товара):\\n" +
          "\\n".join(rep)[:3800] +
          "\\nЕсли где-то ✅ — сразу #relay RUN (готовое пропустит).")


def _verify():'''))

# --- R5: честная метка VERIFY ---
rep_relay.append((
'''                url = res.get("url")
                if not url:
                    lines.append(f"[{section}] №{num}: ✖ не создался (нет URL)")
                    continue''',
'''                url = res.get("url")
                if not url:
                    if res.get("ok"):
                        lines.append(f"[{section}] №{num}: 🟡 создан "
                                     f"(API, путь {res.get('path') or '—'}), "
                                     f"URL не записан")
                    else:
                        lines.append(f"[{section}] №{num}: ✖ не создался")
                    continue'''))

# --- R4b: команда apitest в диспетчер ---
rep_relay.append((
'''    elif cmd == "apistatus":''',
'''    elif cmd == "apitest":
        threading.Thread(target=_bg, args=(_apitest,), daemon=True).start()
    elif cmd == "apistatus":'''))

INSTR = '''ПАТЧ v17.2 — перебор путей создания + команда APITEST
======================================================
dir уже публикуется через API (2 позиции №93/94 размещены!). Для board/load
перебираются 7 путей создания, и в отчёт попадают ответы ВСЕХ путей —
больше ничего не маскируется.

Токен передавать не нужно. Установка: bot-hosting -> Файлы -> app/ ->
заменить relay_standalone.py -> перезапустить.

В личке бота:
1. #relay APITEST — публикует ПЕРВЫЙ pending-товар доски и каталога файлов,
   показывает все ответы API (если путь найдётся — товар реально создаётся)
2. Пришлите скрин APITEST агенту
3. #relay RUN — остальное разместится по найденным путям
4. #relay VERIFY — проверка (теперь честные метки для API-публикаций)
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
print("relay v17.2: ok, синтаксис OK")

if os.path.exists(ZIP):
    os.remove(ZIP)
with zipfile.ZipFile(ZIP, "w", zipfile.ZIP_DEFLATED) as z:
    z.write(r_path, "app/relay_standalone.py")
    z.writestr("ИНСТРУКЦИЯ-v17.2.txt", INSTR)
print("zip:", ZIP, os.path.getsize(ZIP), "байт")
