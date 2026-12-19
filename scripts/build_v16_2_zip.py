#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Патч v16.2 поверх v16.1 — три пути входа на сайт:
1) #relay COOKIE — куки из браузера админа → сессия без пароля (основной путь);
2) логин «Аббат» (настоящий аккаунт сайта, ID 1, админ) + tft999@ya.ru — первые в списке;
3) #relay AUTH логин|пароль — записать пары в site_auth.json без нового патча.
Результат: /home/z/my-project/download/relay_v16_2.zip
"""
import os, zipfile, py_compile

APP = "/home/z/my-project/scripts/v16_build/app"
ZIP = "/home/z/my-project/download/relay_v16_2.zip"

rep_relay = []

# --- R1: список пар — Аббат и tft999@ya.ru первыми ---
rep_relay.append((
'''    return [{"user": "TFT999@ya.ru", "pwd": "8Kn0R2H3SH"},
            {"user": SITE_USER, "pwd": "8Kn0R2H3SH"},
            {"user": "TFT999@ya.ru", "pwd": SITE_PASS},
            {"user": SITE_USER, "pwd": SITE_PASS}]''',
'''    return [{"user": "Аббат", "pwd": SITE_PASS},
            {"user": "Аббат", "pwd": "8Kn0R2H3SH"},
            {"user": "tft999@ya.ru", "pwd": SITE_PASS},
            {"user": "tft999@ya.ru", "pwd": "8Kn0R2H3SH"},
            {"user": "TFT999@ya.ru", "pwd": SITE_PASS},
            {"user": SITE_USER, "pwd": SITE_PASS}]'''))

# --- R2: сессия из куков + вызов в начале _site_login ---
rep_relay.append((
'''def _site_login():
    errs = []
    for cred in _site_auth_list():''',
'''def _cookie_session():
    """v16.2: сессия из куков браузера (relay_work/site_cookies.json).
    Куки сняты с x99999.ru уже вошедшего админа — вход без пароля."""
    p = os.path.join(WORK, "site_cookies.json")
    try:
        raw = json.load(open(p, encoding="utf-8"))
    except Exception:
        return None, "нет файла site_cookies.json (команда #relay COOKIE)"
    if isinstance(raw, dict):
        raw = [f"{k}={v}" for k, v in raw.items()]
    s = requests.Session()
    s.headers.update(UA)
    n = 0
    for line in raw:
        for kv in str(line).replace("\\t", "; ").replace("\\n", "; ").split(";"):
            kv = kv.strip()
            if "=" not in kv:
                continue
            k, v = kv.split("=", 1)
            k, v = k.strip(), v.strip().strip('"').strip("'")
            if k and v:
                try:
                    s.cookies.set(k, v, domain="x99999.ru")
                    n += 1
                except Exception:
                    pass
    if not n:
        return None, "в файле нет ни одной пары имя=значение"
    try:
        home = s.get(BASE + "/", timeout=40)
        t = home.text
        marks = [m for m in ("вы вошли как", ">выход<", ">выйти<")
                 if m in t.lower()]
        r2 = s.get(BASE + "/panel/?a=cp", timeout=40)
        pw = bool(re.search(r'name=["\\']?password', r2.text, re.I))
        if _site_logged(r2.text) or marks:
            return s, "куки " + str(n) + " шт приняты, вход признан: " + \\
                   (", ".join(marks) or "панель открыта без пароля")
        return None, ("куки " + str(n) + " шт есть, но вход не признан: "
                      "гл.стр " + str(len(t)) + "b " +
                      (", ".join(marks) or "без признаков входа") +
                      ", панель: пароль-форма " + ("есть" if pw else "нет"))
    except Exception as e:
        return None, "куки не применились: " + str(e)[:80]


def _cookie_probe():
    s, msg = _cookie_session()
    if s is not None:
        _send("#relay> 🍪 " + msg + " ✅ Можно запускать: #relay RUN")
    else:
        _send("#relay> 🍪 куки не сработали: " + msg +
              "\\nПроверь, что куки скопированы с x99999.ru при входе на ФРОНТЕНТ "
              "(главная, «Вы вошли как Аббат»), и пришли снова.")


def _site_login():
    # v16.2: сначала пробуем сессию из куков браузера
    try:
        sc_s, _sc_msg = _cookie_session()
        if sc_s is not None:
            return sc_s, True
    except Exception:
        pass
    errs = []
    for cred in _site_auth_list():'''))

# --- R3: команды COOKIE и AUTH в диспетчере ---
rep_relay.append((
'''    elif cmd == "sitestatus":''',
'''    elif cmd == "cookie":
        body = rest[len("cookie"):].strip()
        if not body:
            _send("#relay> пришли куки строкой или построчно (имя=значение): "
                  "F12 → Хранилище → Куки → https://x99999.ru → ПКМ → «Копировать всё»")
            return
        kvs = []
        for line in body.splitlines():
            if "=" not in line and "\\t" in line:
                cols = line.split("\\t")
                if len(cols) >= 2 and cols[0].strip() and cols[1].strip():
                    kvs.append([cols[0].strip(), cols[1].strip()])
                continue
            for kv in line.replace(";", "; ").split(";"):
                kv = kv.strip()
                if "=" in kv:
                    k, v = kv.split("=", 1)
                    k, v = k.strip(), v.strip().strip('"').strip("'")
                    if k and v:
                        kvs.append([k, v])
        if not kvs:
            _send("#relay> не нашёл ни одной пары имя=значение — пришли в виде имя=значение")
            return
        json.dump(kvs, open(os.path.join(WORK, "site_cookies.json"), "w",
                            encoding="utf-8"), ensure_ascii=False)
        _send(f"#relay> ✅ куки сохранены ({len(kvs)} шт), проверяю сессию…")
        threading.Thread(target=_bg, args=(_cookie_probe,), daemon=True).start()
    elif cmd == "auth":
        body = rest[len("auth"):].strip()
        pairs = []
        for tok in body.replace(";", " ").replace(",", " ").split():
            if "|" in tok:
                u, p = tok.split("|", 1)
                if u and p:
                    pairs.append({"user": u.strip(), "pwd": p.strip()})
        if pairs:
            json.dump(pairs, open(os.path.join(WORK, "site_auth.json"), "w",
                                  encoding="utf-8"), ensure_ascii=False)
            _send(f"#relay> ✅ пары входа записаны: {len(pairs)} шт. "
                  f"Проверка: #relay SITEPROBE")
        else:
            _send("#relay> формат: #relay AUTH логин|пароль логин2|пароль2")
    elif cmd == "sitestatus":'''))

# --- R4: help ---
rep_relay.append((
'''  #relay SITEPROBE            — диагностика входа на сайт (ответ в личку админа)
  (v16: вся техпереписка релея — в личку админа; канал магазина молчит)''',
'''  #relay SITEPROBE            — диагностика входа на сайт (ответ в личку админа)
  (v16: вся техпереписка релея — в личку админа; канал магазина молчит)
  #relay COOKIE …            — v16.2: куки из браузера → вход без пароля
  #relay AUTH логин|пароль   — v16.2: записать пары входа (site_auth.json)'''))

INSTR = '''ПАТЧ v16.2 (поверх v16.1) — установка
======================================
Вход на сайт теперь тремя путями:
1. КУКИ (основной): скопируй куки из своего браузера с x99999.ru и пришли
   боту в личку: строка "#relay COOKIE" + перенос строки + сами куки
   (F12 → Хранилище → Куки → https://x99999.ru → ПКМ → «Копировать всё»).
   Релей проверит: если «вход признан» — можно сразу #relay RUN.
2. Логин «Аббат» (настоящий админ-аккаунт сайта) теперь первый в списке пар.
3. #relay AUTH логин|пароль — перезаписать пары без нового патча.

Установка: панель bot-hosting → Файлы → app/ → заменить ТОЛЬКО
relay_standalone.py (tgbot.py не менялся). Перезапустить.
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
print("relay v16.2: ok, синтаксис OK")

if os.path.exists(ZIP):
    os.remove(ZIP)
with zipfile.ZipFile(ZIP, "w", zipfile.ZIP_DEFLATED) as z:
    z.write(r_path, "app/relay_standalone.py")
    z.writestr("ИНСТРУКЦИЯ-v16.2.txt", INSTR)
print("zip:", ZIP, os.path.getsize(ZIP), "байт")
