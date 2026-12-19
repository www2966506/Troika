#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Патч v16.3 поверх v16.2 — вход без кук:
1) _site_auth_list: site_auth.json теперь ДОПОЛНЯЕТ базовый список,
   а не заменяет его — «Аббат» (настоящий админ-аккаунт) всегда участвует.
2) Проб: ответ ERR1 (отказ uID) больше не отменяет остальные попытки —
   помечается «неверная пара» и идём дальше.
3) Проб: после каждого POST проверяет /panel/?a=cp — при успехе сразу
   «ЭТОТ ВАРИАНТ РАБОТАЕТ».
Результат: /home/z/my-project/download/relay_v16_3.zip
"""
import os, zipfile, py_compile

APP = "/home/z/my-project/scripts/v16_build/app"
ZIP = "/home/z/my-project/download/relay_v16_3.zip"

rep_relay = []

# --- R1: слияние списков пар ---
rep_relay.append((
'''def _site_auth_list():
    """Варианты входа: relay_work/site_auth.json (если есть) или набор по умолчанию."""
    p = os.path.join(WORK, "site_auth.json")
    if os.path.exists(p):
        try:
            v = json.load(open(p, encoding="utf-8"))
            if isinstance(v, list) and v:
                return v
        except Exception:
            pass
    return [{"user": "Аббат", "pwd": SITE_PASS},''',
'''def _site_auth_list():
    """Варианты входа: site_auth.json + базовый набор. v16.3: файл ДОПОЛНЯЕТ
    список, а не заменяет — раньше из-за файла «Аббат» не тестировался вовсе."""
    p = os.path.join(WORK, "site_auth.json")
    base = [{"user": "Аббат", "pwd": SITE_PASS},'''))

rep_relay.append((
'''            {"user": "TFT999@ya.ru", "pwd": SITE_PASS},
            {"user": SITE_USER, "pwd": SITE_PASS}]


def _site_logged(t):''',
'''            {"user": "TFT999@ya.ru", "pwd": SITE_PASS},
            {"user": SITE_USER, "pwd": SITE_PASS}]
    if os.path.exists(p):
        try:
            v = json.load(open(p, encoding="utf-8"))
            if isinstance(v, list) and v:
                seen, out = set(), []
                for c in list(v) + base:
                    k = (str(c.get("user")), str(c.get("pwd")))
                    if k not in seen:
                        seen.add(k)
                        out.append(c)
                return out
        except Exception:
            pass
    return base


def _site_logged(t):'''))

# --- R2/R3: ERR1 -> продолжаем; успех -> по панели, а не по маркерам тела ---
rep_relay.append((
'''                    if len(sp.text.strip()) <= 8:
                        rep.append("↑ почти пустой ответ — похоже на "
                                   "флуд-контроль; остальные POST отменены")
                        break
                    if hm and not em:
                        rep.append("↑ ЭТОТ ВАРИАНТ РАБОТАЕТ — RUN пройдёт с ним")
                        break''',
'''                    if len(sp.text.strip()) <= 8:
                        if sp.text.strip():
                            rep.append("↑ код «" + sp.text.strip()[:12] +
                                       "» — неверная пара (отказ uID), пробую следующую")
                            time.sleep(2)
                            continue
                        rep.append("↑ пустой ответ — похоже на "
                                   "флуд-контроль; остальные POST отменены")
                        break
                    try:
                        r2p = s.get(BASE + "/panel/?a=cp", timeout=40)
                        if _site_logged(r2p.text):
                            rep.append("↑ ЭТОТ ВАРИАНТ РАБОТАЕТ [" + u +
                                       "] — RUN пройдёт с ним")
                            break
                    except Exception:
                        pass
                    if hm and not em:
                        rep.append("↑ ЭТОТ ВАРИАНТ РАБОТАЕТ [" + u +
                                   "] — RUN пройдёт с ним")
                        break'''))

INSTR = '''ПАТЧ v16.3 (поверх v16.2) — вход без кук
=========================================
Найдена настоящая причина: на контейнере лежит файл site_auth.json,
который ПОЛНОСТЬЮ заменял список пар — логин «Аббат» (настоящий
админ-аккаунт сайта) не тестировался никогда. Теперь файл только
ДОПОЛНЯЕТ список, и «Аббат» идёт первым.

Установка: панель bot-hosting → Файлы → app/ → заменить ТОЛЬКО
relay_standalone.py → перезапустить.

Дальше в личке бота:
1. #relay SITEPROBE  — ищи строку «ЭТОТ ВАРИАНТ РАБОТАЕТ»
2. Если появилась → #relay RUN (36 размещений)
3. Если НЕТ — пришли #relay AUTH Аббат|UcQ18KHn6a Аббат|8Kn0R2H3SH tft999@ya.ru|UcQ18KHn6a
   и снова #relay SITEPROBE
Куки из браузера больше НЕ нужны.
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
print("relay v16.3: ok, синтаксис OK")

if os.path.exists(ZIP):
    os.remove(ZIP)
with zipfile.ZipFile(ZIP, "w", zipfile.ZIP_DEFLATED) as z:
    z.write(r_path, "app/relay_standalone.py")
    z.writestr("ИНСТРУКЦИЯ-v16.3.txt", INSTR)
print("zip:", ZIP, os.path.getsize(ZIP), "байт")
