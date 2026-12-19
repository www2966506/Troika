#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Патч v17.7 — ремонт ссылок и кнопки каталога.
F1: dir «Перейти на сайт» → страница магазина (был buy-линк)
F2: _max_url() — ссылка MAX задаётся командой #relay MAXSET
F3: шаблоны используют _max_url()
F4: RUN добирает URL созданных материалов (поиск по buy_<num>)
F5: #relay FIXLINKS [GO] — ремонт существующих материалов (dir-кнопка, старая MAX, добор URL)
F6: команды MAXSET / FIXLINKS в диспетчере
Результат: /home/z/my-project/download/relay_v17.7.zip
"""
import os, zipfile, py_compile

SRC = "/home/z/my-project/scripts/v17_build/relay_standalone.py"
ZIP = "/home/z/my-project/download/relay_v17.7.zip"

src = open(SRC, encoding="utf-8").read()
reps = []

# ---------- F1: кнопка каталога → магазин ----------
reps.append((
'''    elif section == "dir":
        for key in ("url", "link", "surl", "web"):
            if key in names:
                data[key] = buy
                break''',
'''    elif section == "dir":
        for key in ("url", "link", "surl", "web"):
            if key in names:
                data[key] = shop  # v17.7: «Перейти на сайт» → страница магазина
                break'''))

# ---------- F2: _max_url + _resolve_by_search ----------
reps.append((
'''MAX_URL = "https://max.ru/join/XAKkUYvdFyb1VR7u7LEcqLEmrFtEmVt7AfUa-_izNhs"
MAX_NAME = "«Полезные гайды | Тройка»"''',
'''MAX_URL = "https://max.ru/join/XAKkUYvdFyb1VR7u7LEcqLEmrFtEmVt7AfUa-_izNhs"
MAX_NAME = "«Полезные гайды | Тройка»"


def _max_url():
    """v17.7: актуальная ссылка MAX (#relay MAXSET) или базовая из кода."""
    try:
        j = json.load(open(os.path.join(WORK, "max_url.json"), encoding="utf-8"))
        u = str(j.get("url") or "").strip()
        if u:
            return u
    except Exception:
        pass
    return MAX_URL


def _resolve_by_search(num):
    """v17.7: URL материала — поиском по его уникальной ссылке buy_<num>."""
    import urllib.parse
    try:
        q = urllib.parse.quote("buy_{}".format(num))
        rr = requests.get(BASE + "/search/?q=" + q, timeout=40, headers=UA)
        for mm in re.finditer(
                r'href="((?:https?://x99999\\.ru)?/(?:board|load|dir)/[^"]+)"',
                rr.text):
            u = mm.group(1)
            if u.startswith("/"):
                u = BASE + u
            if re.search(r"/\\d+-\\d+-\\d+-\\d+/?$", u):
                return u
    except Exception:
        pass
    return None'''))

# ---------- F3: шаблоны → _max_url() ----------
reps.append((
r'''<a href=\"{MAX_URL}\">{MAX_NAME}</a> (MAX)''',
r'''<a href=\"{_max_url()}\">{MAX_NAME}</a> (MAX)'''))

reps.append((
'''Канал в MAX: {MAX_URL}''',
'''Канал в MAX: {_max_url()}'''))

# ---------- F4: RUN добирает URL ----------
reps.append((
'''            results.setdefault(section, {})[str(num)] = res
            if res["ok"]:
                good += 1
                total_new += 1''',
'''            results.setdefault(section, {})[str(num)] = res
            if res["ok"]:
                if not res.get("url"):
                    try:
                        _u = _resolve_by_search(num)
                    except Exception:
                        _u = None
                    if _u:
                        res["url"] = _u
                        results[section][str(num)] = res
                good += 1
                total_new += 1'''))

# ---------- F5: _uapi_update + _fixlinks перед _verify ----------
reps.append((
'''def _verify():''',
'''def _uapi_update(section, res, p):
    """v17.7: правка существующего материала — тот же путь, что создал, + id."""
    s = requests.Session()
    s.headers.update(UA)
    try:
        h = _get_form(s, section)
        data = _map_fields(section, h, p)
    except Exception as e:
        return {"ok": False, "err": "форма: " + str(e)[:100]}
    data["id"] = res.get("id") or res.get("num")
    for k in list(data):
        if k.lower() in ("code", "skey", "seckey", "captcha", "seccode"):
            data.pop(k)
    path = res.get("path") or "/uapi/" + section
    try:
        st, j, txt = _uapi_call("POST", path, data=data)
    except Exception as e:
        return {"ok": False, "err": str(e)[:120]}
    if st != 200:
        return {"ok": False, "err": "HTTP " + str(st)}
    if isinstance(j, dict):
        code = str(j.get("code") or "")
        eobj = j.get("error") or j.get("errors") or ""
        if code or eobj:
            return {"ok": False,
                    "err": (code + " " + str(j.get("msg", ""))[:120]).strip()}
    return {"ok": True}


def _fixlinks(apply=False):
    """v17.7: ремонт опубликованных материалов.
    Шаг 1: добор URL (поиск по уникальной buy-ссылке);
    Шаг 2: dir — «Перейти на сайт» → страница магазина (пере-заливка полей);
    Шаг 3: замена старой ссылки MAX на актуальную (#relay MAXSET).
    Без GO — только отчёт, ничего не меняет."""
    results = _site_results()
    tasks = {}
    try:
        j = json.load(open(os.path.join(WORK, "tasks.json"), encoding="utf-8"))
        ps = j.get("products") if isinstance(j, dict) else j
        tasks = {int(p["num"]): p for p in ps if str(p.get("num", "")).isdigit()}
    except Exception:
        pass
    mx_old = MAX_URL
    mx_new = _max_url()
    mx_changed = (mx_new != mx_old)
    rep = []
    need = 0
    for section in ("board", "load", "dir"):
        for num, res in sorted(results.get(section, {}).items(),
                               key=lambda kv: int(kv[0])):
            num = str(num)
            if not res.get("ok"):
                continue
            reasons = []
            if section == "dir" and not res.get("fixed_dir"):
                reasons.append("кнопка «Перейти на сайт» → магазин")
            if mx_changed and mx_old in json.dumps(res, ensure_ascii=""):
                reasons.append("старая ссылка MAX")
            url = res.get("url")
            if not url:
                u = _resolve_by_search(num)
                if u:
                    res["url"] = u
                    results[section][num] = res
                    json.dump(results, open(os.path.join(
                        WORK, "results.json"), "w", encoding="utf-8"),
                        ensure_ascii=False, indent=1)
                    rep.append(f"[{section}] №{num}: ✅ URL найден: {u}")
                else:
                    rep.append(f"[{section}] №{num}: 🔍 URL поиском не найден")
                continue
            if mx_changed and not any("MAX" in r for r in reasons):
                if not url.startswith("http"):
                    url = BASE + url
                try:
                    hh = requests.get(url, timeout=40, headers=UA).text
                    if mx_old in hh:
                        reasons.append("старая ссылка MAX на странице")
                except Exception as e:
                    rep.append(f"[{section}] №{num}: ⚠️ страница не открылась "
                               f"({str(e)[:50]})")
                    continue
            if not reasons:
                continue
            need += 1
            p = tasks.get(int(num))
            if not p:
                rep.append(f"[{section}] №{num}: " + ", ".join(reasons) +
                           " — нет карточки в tasks.json")
                continue
            if not apply:
                rep.append(f"[{section}] №{num}: " + ", ".join(reasons) +
                           " (нужна правка)")
                continue
            r2 = _uapi_update(section, res, p)
            if r2.get("ok"):
                if section == "dir":
                    res["fixed_dir"] = 1
                json.dump(results, open(os.path.join(
                    WORK, "results.json"), "w", encoding="utf-8"),
                    ensure_ascii=False, indent=1)
                rep.append(f"[{section}] №{num}: ✅ исправлено (" +
                           ", ".join(reasons) + ")")
            else:
                rep.append(f"[{section}] №{num}: ✖ правка не прошла: " +
                           str(r2.get("err"))[:120])
            time.sleep(3)
    total_ok = sum(1 for s in results.values()
                   for r in s.values() if r.get("ok"))
    head = ("#relay> 🔧 FIXLINKS " + ("ПРИМЕНЕНА ✅" if apply else "ОТЧЁТ (без GO)") +
            f"\nОпубликованных: {total_ok}, требуют правки: {need}" +
            ("" if mx_changed else "\\n(MAXSET не задан — замену ссылки MAX пропускаю)"))
    _send(head + "\\n" + "\\n".join(rep)[:3200])


def _verify():'''))

# ---------- F6: диспетчер — MAXSET / FIXLINKS ----------
reps.append((
'''    elif cmd == "sitestatus":''',
'''    elif cmd == "maxset":
        body = rest[len("maxset"):].strip()
        if not body:
            _send("#relay> формат: #relay MAXSET <полная ссылка max.ru/join/…>")
            return
        json.dump({"url": body.split()[0],
                   "created": time.strftime("%d.%m.%Y")},
                  open(os.path.join(WORK, "max_url.json"), "w",
                       encoding="utf-8"), ensure_ascii=False)
        _send("#relay> ✅ ссылка MAX сохранена: " + body.split()[0] +
              "\\nДалее: #relay FIXLINKS (отчёт) → #relay FIXLINKS GO (правки)")
    elif cmd == "fixlinks":
        body = rest[len("fixlinks"):].strip().upper()
        threading.Thread(target=_bg,
                         args=(lambda: _fixlinks(body == "GO"),),
                         daemon=True).start()
    elif cmd == "sitestatus":'''))

INSTR = '''v17.7 — ремонт ссылок и кнопки каталога (загрузка ОДИН раз)

1) Загрузить relay_v17.7.zip на bot-hosting.net (проект troika).
2) В личке бота:
   #relay FIXLINKS        — ОТЧЁТ: что будет исправлено (ничего не меняет)
   #relay FIXLINKS GO     — правки: кнопка каталога → магазин, добор URL
   #relay VERIFY          — контроль результата
3) Если появится рабочее приглашение MAX-канала:
   #relay MAXSET <ссылка max.ru/join/…>
   #relay FIXLINKS GO     — заменит старую ссылку MAX во всех материалах

Что нового:
- Каталог сайтов: «Перейти на сайт» ведёт на страницу магазина
  «Тройки» (t.me/www5xxx_mk_75_bot) — и в новых, и в старых записях.
- RUN теперь записывает URL созданных материалов (VERIFY без «URL не записан»).
- MAXSET/FIXLINKS: смена ссылки MAX во всех материалах одной командой.
'''

for i, (old, new) in enumerate(reps):
    n = src.count(old)
    if n != 1 and not (i == 2 and n == 2):
        raise SystemExit(f"замена {i+1}: найдено {n} вхождений — стоп")
    src = src.replace(old, new)

open(SRC, "w", encoding="utf-8").write(src)
py_compile.compile(SRC, doraise=True)
print("relay v17.7: патчи применены, синтаксис OK")

os.makedirs(os.path.dirname(ZIP), exist_ok=True)
if os.path.exists(ZIP):
    os.remove(ZIP)
with zipfile.ZipFile(ZIP, "w", zipfile.ZIP_DEFLATED) as z:
    z.write(SRC, "app/relay_standalone.py")
    z.writestr("ИНСТРУКЦИЯ-v17.7.txt", INSTR)
print("zip:", ZIP, os.path.getsize(ZIP), "байт")
