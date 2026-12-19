#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Патч v17 — публикация через официальный uAPI (без входа, капч и форм).
R1: _send_photo -> сначала в личку админа (капчи больше не идут в магазин) + _send_doc
R2: uAPI-блок: токен, вызовы, проб эндпоинтов, _post_one_api, _run_api, _apiset_probe
R3: _run — при наличии токена публикует через API
R4: команды APISET / APISTATUS / DUMP
R5: help
Результат: /home/z/my-project/download/relay_v17.zip
"""
import os, zipfile, py_compile

APP = "/home/z/my-project/scripts/v16_build/app"
ZIP = "/home/z/my-project/download/relay_v17.zip"

rep_relay = []

# ---------- R1: фото в личку + отправка файлов ----------
rep_relay.append((
'''def _send_photo(path, caption=""):
    try:
        with open(path, "rb") as f:
            requests.post(f"https://api.telegram.org/bot{TOKEN}/sendPhoto",
                          data={"chat_id": CHANNEL, "caption": caption[:900]},
                          files={"photo": (os.path.basename(path), f)}, timeout=120)
    except Exception as e:
        _send(f"#relay> фото не ушло: {str(e)[:120]}")''',
'''def _send_photo(path, caption=""):
    """v17: фото и капчи — сначала в ЛИЧКУ админа (техпереписка только там),
    при сбое — канал."""
    chat = _admin_chat() or CHANNEL
    try:
        with open(path, "rb") as f:
            r = requests.post(f"https://api.telegram.org/bot{TOKEN}/sendPhoto",
                              data={"chat_id": chat, "caption": caption[:900]},
                              files={"photo": (os.path.basename(path), f)}, timeout=120)
            okj = True
            try:
                okj = bool(r.json().get("ok"))
            except Exception:
                okj = False
            if not okj and chat != CHANNEL:
                f.seek(0)
                requests.post(f"https://api.telegram.org/bot{TOKEN}/sendPhoto",
                              data={"chat_id": CHANNEL, "caption": caption[:900]},
                              files={"photo": (os.path.basename(path), f)}, timeout=120)
    except Exception as e:
        _send(f"#relay> фото не ушло: {str(e)[:120]}")


def _send_doc(path, caption=""):
    """v17: файл (tasks.json / results.json) — в личку админа."""
    chat = _admin_chat() or CHANNEL
    try:
        with open(path, "rb") as f:
            requests.post(f"https://api.telegram.org/bot{TOKEN}/sendDocument",
                          data={"chat_id": chat, "caption": caption[:900]},
                          files={"document": (os.path.basename(path), f)}, timeout=180)
    except Exception as e:
        _send(f"#relay> файл не ушёл: {str(e)[:120]}")'''))

# ---------- R2: uAPI-блок перед _post_one ----------
rep_relay.append((
'''def _post_one(s, section, p):''',
'''# ---------------- uAPI (v17): публикация без входа и капч ----------------
def _uapi_token():
    try:
        j = json.load(open(os.path.join(WORK, "uapi_keys.json"), encoding="utf-8"))
        t = str(j.get("token") or "").strip()
        return t or None
    except Exception:
        return None


_UAPI_ADD = ["/uapi/{m}/add", "/uapi/{m}/entries", "/uapi/{m}/"]
_UAPI_GET = ["/uapi/{m}/entries?page=1", "/uapi/{m}/entries", "/uapi/{m}/cats", "/uapi/"]


def _uapi_call(meth, path, data=None, files=None):
    h = dict(UA)
    h["Authorization"] = "Bearer " + (_uapi_token() or "")
    f = requests.request(meth, BASE + path, data=data, files=files,
                         headers=h, timeout=60)
    try:
        j = f.json()
    except Exception:
        j = None
    return f.status_code, j, f.text


def _uapi_probe():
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
    return good, "\\n".join(rep[:16])


def _apiset_probe():
    ok, rep = _uapi_probe()
    if ok is None:
        _send("#relay> 🟡 uAPI: " + rep)
    elif ok:
        _send("#relay> 🟢 uAPI отвечает для: " + ", ".join(ok) +
              "\\n" + rep[:700] +
              "\\nЗапуск: #relay RUN — публикация пойдёт через API (без капч и входа)")
    else:
        _send("#relay> 🟡 uAPI эндпоинты не ответили:\\n" + rep[:700] +
              "\\nПроверь в панели: Сайт -> uAPI -> модули включены "
              "(доска/файлы/каталог сайтов), ключ создан от имени Аббат; "
              "токен прислать целиком: #relay APISET <токен>")


def _post_one_api(section, p):
    """Один товар через uAPI: те же поля, что строит _map_fields для веб-формы
    (uCoz API зеркалит поля формы), минус капча/skey; фото — multipart-слотами."""
    s = requests.Session()
    s.headers.update(UA)
    try:
        h = _get_form(s, section)
        data = _map_fields(section, h, p)
    except Exception as e:
        return {"num": p["num"], "ok": False,
                "err": "форма/поля: " + str(e)[:120], "via": "api"}
    for k in list(data):
        if k.lower() in ("code", "skey", "seckey", "captcha", "seccode"):
            data.pop(k)
    ipath = _img_path(p.get("num")) or os.path.join(WORK, "img", p.get("image", ""))
    slots = []
    if ipath and os.path.exists(ipath):
        mime = "image/png" if ipath.lower().endswith(".png") else "image/jpeg"
        slots = [(fn, os.path.basename(ipath), mime)
                 for fn in ("file1", "file2", "file3", "photo", "fphoto")]
    last = "нет ответа"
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
            "http": None, "via": "api"}


def _run_api(sections, frm, to, products):
    """v17: публикация через uAPI — без входа, капч и гостевого режима."""
    results = _site_results()
    rp = os.path.join(WORK, "results.json")
    _send("#relay> 🚀 API-RUN начат: разделы " + ", ".join(sections) +
          f", товары №{frm}–№{to} (uAPI, права ключа «Аббат»)")
    total_new = 0
    for section in sections:
        good, bad, skip = 0, [], 0
        for num in range(frm, to + 1):
            if _abort.is_set():
                _send("#relay> ⏹ остановлено")
                break
            p = products.get(num)
            if not p:
                continue
            if (results.get(section, {}).get(str(num)) or {}).get("ok"):
                skip += 1
                continue
            try:
                res = _post_one_api(section, p)
            except Exception as e:
                res = {"num": num, "ok": False, "err": str(e)[:160], "via": "api"}
            results.setdefault(section, {})[str(num)] = res
            if res["ok"]:
                good += 1
                total_new += 1
            else:
                bad.append(f"№{num}: {res.get('err') or '—'}")
            json.dump(results, open(rp, "w", encoding="utf-8"),
                      ensure_ascii=False, indent=1)
            time.sleep(4)
            if (good + len(bad)) % 7 == 0:
                _send(f"#relay> [API {section}] новых {good}, ошибок {len(bad)}, "
                      f"пропущено {skip}")
        msg = f"#relay> ✅ [API {section}] ГОТОВО: новых {good}, ошибок {len(bad)}, " \\
              f"пропущено (было раньше) {skip}."
        if bad:
            msg += "\\n" + "\\n".join(bad[:10])
        _send(msg)
    _send("#relay> 🏁 API-RUN завершён: новых публикаций " + str(total_new) +
          ". Проверка страниц: #relay VERIFY")


def _post_one(s, section, p):'''))

# ---------- R3: API-first в _run ----------
rep_relay.append((
'''        s, logged = _site_login()
        if s is None:''',
'''        # v17: с API-токеном публикуем через uAPI — вход и капчи не нужны
        if _uapi_token():
            _run_api(sections, frm, to, products)
            return
        s, logged = _site_login()
        if s is None:'''))

# ---------- R4: команды APISET / APISTATUS / DUMP ----------
rep_relay.append((
'''    elif cmd == "sitestatus":''',
'''    elif cmd == "apiset":
        body = rest[len("apiset"):].strip()
        if not body:
            _send("#relay> формат: #relay APISET <токен> "
                  "(панель: Сайт -> uAPI -> Создать ключ, от имени Аббат)")
            return
        json.dump({"token": body.split()[0],
                   "created": time.strftime("%Y-%m-%d %H:%M")},
                  open(os.path.join(WORK, "uapi_keys.json"), "w", encoding="utf-8"),
                  ensure_ascii=False)
        _send("#relay> ✅ API-токен сохранён, проверяю эндпоинты…")
        threading.Thread(target=_bg, args=(_apiset_probe,), daemon=True).start()
    elif cmd == "apistatus":
        threading.Thread(target=_bg, args=(_apiset_probe,), daemon=True).start()
    elif cmd == "dump":
        for fn in ("tasks.json", "results.json"):
            fp = os.path.join(WORK, fn)
            if os.path.exists(fp):
                _send_doc(fp, "#relay> " + fn)
        _send("#relay> 📤 файлы в личке: tasks.json — карточки товаров, "
              "results.json — статус размещения")
    elif cmd == "sitestatus":'''))

# ---------- R5: help ----------
rep_relay.append((
'''  #relay RUN [board|load|dir] [от] [до] — разместить товары на x99999.ru (готовое пропускается)''',
'''  #relay RUN [board|load|dir] [от] [до] — разместить товары на x99999.ru (готовое пропускается)
  #relay APISET <токен>       — v17: ключ uAPI (Сайт -> uAPI) -> публикация без входа/капч
  #relay APISTATUS            — v17: проверка API-эндпоинтов
  #relay DUMP                 — v17: выслать tasks.json/results.json в личку'''))

INSTR = '''ПАТЧ v17 — публикация через официальный uAPI
=============================================
Вход в панель больше НЕ НУЖЕН. Публикация идёт через официальный API
uCoz (uAPI) с Bearer-токеном от имени админ-аккаунта «Аббат»: без капч,
без форм входа, без гостевого режима, под админом.

Установка: панель bot-hosting -> Файлы -> app/ -> заменить ТОЛЬКО
relay_standalone.py -> перезапустить.

Подготовка ключа (1-2 минуты, ты уже в панели сайта):
1. Панель x99999.ru -> верхнее меню Сайт -> uAPI
2. «Создать ключ»: название relay, логин пользователя АББАТ
3. Скопировать токен ключа целиком
4. Там же включить модули uAPI галочками: доска объявлений,
   каталог файлов, каталог сайтов -> Сохранить

Дальше в ЛИЧКЕ бота:
5. #relay APISET <токен>   — релей проверит эндпоинты и ответит
6. #relay RUN              — публикация 36 позиций через API
7. #relay VERIFY           — проверка страниц

Починено также: капчи и любые фото-запросы теперь шлются ТОЛЬКО
в личку админа, в канал магазина — ничего технического.
Команды: #relay DUMP (выслать карточки/статус файлами), #relay STOP.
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
print("relay v17: ok, синтаксис OK")

if os.path.exists(ZIP):
    os.remove(ZIP)
with zipfile.ZipFile(ZIP, "w", zipfile.ZIP_DEFLATED) as z:
    z.write(r_path, "app/relay_standalone.py")
    z.writestr("ИНСТРУКЦИЯ-v17.txt", INSTR)
print("zip:", ZIP, os.path.getsize(ZIP), "байт")
