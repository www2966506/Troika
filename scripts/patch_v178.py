#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Патч v17.8: поиск URL только своего раздела; запись URL только при GO;
пере-поиск чужих URL; ограничение длины отчёта."""
import os, zipfile, py_compile

SRC = "/home/z/my-project/scripts/v17_build/relay_standalone.py"
ZIP = "/home/z/my-project/download/relay_v17.8.zip"

src = open(SRC, encoding="utf-8").read()
reps = []

# R1: _resolve_by_search — раздел-осознанный
reps.append((
'''def _resolve_by_search(num):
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
    return None''',
'''def _resolve_by_search(num, section=None):
    """v17.8: URL материала СВОЕГО раздела — поиск по buy_<num>."""
    import urllib.parse
    try:
        q = urllib.parse.quote("buy_{}".format(num))
        rr = requests.get(BASE + "/search/?q=" + q, timeout=40, headers=UA)
        hits = []
        for mm in re.finditer(
                r'href="((?:https?://x99999\\.ru)?/(?:board|load|dir)/[^"]+)"',
                rr.text):
            u = mm.group(1)
            if u.startswith("/"):
                u = BASE + u
            if re.search(r"/\\d+-\\d+-\\d+-\\d+/?$", u.split("?")[0]):
                if u not in hits:
                    hits.append(u)
        if section:
            for u in hits:
                if "/" + section + "/" in u:
                    return u
            return None
        return hits[0] if hits else None
    except Exception:
        return None'''))

# R2: RUN-добор — передаём раздел
reps.append((
'''                    try:
                        _u = _resolve_by_search(num)
                    except Exception:
                        _u = None''',
'''                    try:
                        _u = _resolve_by_search(num, section)
                    except Exception:
                        _u = None'''))

# R3: _fixlinks — чужой URL пере-ищем, пишем только при GO
reps.append((
'''            url = res.get("url")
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
                continue''',
'''            url = res.get("url")
            _was_foreign = bool(url and ("/" + section + "/")
                                not in url.split("?")[0])
            if _was_foreign:
                url = None
            if not url:
                u = _resolve_by_search(num, section)
                if u:
                    rep.append(f"[{section}] №{num}: ✅ URL " +
                               ("исправлен: " if _was_foreign else "найден: ")
                               + u)
                    if apply:
                        res["url"] = u
                        results[section][num] = res
                        json.dump(results, open(os.path.join(
                            WORK, "results.json"), "w", encoding="utf-8"),
                            ensure_ascii=False, indent=1)
                else:
                    rep.append(f"[{section}] №{num}: 🔍 URL поиском не найден"
                               + (" (старый был чужого раздела)"
                                  if _was_foreign else ""))
                continue'''))

# R4: отчёт не длиннее 50 строк
reps.append((
'''    total_ok = sum(1 for s in results.values()
                   for r in s.values() if r.get("ok"))''',
'''    if len(rep) > 50:
        rep = rep[:50] + [f"…и ещё {len(rep) - 50} строк"]
    total_ok = sum(1 for s in results.values()
                   for r in s.values() if r.get("ok"))'''))

for i, (old, new) in enumerate(reps):
    n = src.count(old)
    if n != 1:
        raise SystemExit(f"замена {i+1}: найдено {n} вхождений (нужно 1) — стоп")
    src = src.replace(old, new)

open(SRC, "w", encoding="utf-8").write(src)
py_compile.compile(SRC, doraise=True)
print("v17.8: патчи применены, синтаксис OK")

INSTR = '''v17.8 — исправление подстановки URL (загрузка ОДИН раз)

1) Загрузить relay_v17.8.zip на bot-hosting.net (проект troika).
2) В личке бота:
   #relay FIXLINKS GO     - правки: кнопка каталога -> магазин,
                            исправление URL, добор недостающих
   #relay VERIFY          - контроль
3) Свежее приглашение MAX-канала:
   #relay MAXSET <ссылка max.ru/join/...>
   #relay FIXLINKS GO     - заменит старую ссылку MAX во всех материалах

Что нового против 17.7:
- URL ищется только в своём разделе (доска/файлы/каталог),
  чужие ссылки больше не подставляются.
- В отчёте (без GO) ничего не записывается.
- Записи с чужими URL (после 17.7) будут исправлены при GO.
- Отчёт компактнее (максимум 50 строк).
'''
if os.path.exists(ZIP):
    os.remove(ZIP)
with zipfile.ZipFile(ZIP, "w", zipfile.ZIP_DEFLATED) as z:
    z.write(SRC, "app/relay_standalone.py")
    z.writestr("ИНСТРУКЦИЯ-v17.8.txt", INSTR)
print("zip:", ZIP, os.path.getsize(ZIP), "байт")
