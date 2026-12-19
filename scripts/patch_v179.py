#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""v17.9: FIXLINKS добавляет VK-ссылку; ID из хвоста URL; SYNC ALL;
полный текст ошибки API; пакетный режим GO (50 правок за прогон)."""
import os, zipfile, py_compile

SRC = "/home/z/my-project/scripts/v17_build/relay_standalone.py"
ZIP = "/home/z/my-project/download/relay_v17.9.zip"

src = open(SRC, encoding="utf-8").read()
reps = []

# S6: инициализация счётчиков
reps.append((
'''    rep = []
    need = 0
    for section in ("board", "load", "dir"):''',
'''    rep = []
    need = 0
    _nocard = 0
    _stop = False
    for section in ("board", "load", "dir"):'''))

# S1: карточка ищется ДО url-блока
reps.append((
'''            reasons = []
            if section == "dir" and not res.get("fixed_dir"):
                reasons.append("кнопка «Перейти на сайт» → магазин")
            if mx_changed and mx_old in json.dumps(res, ensure_ascii=""):
                reasons.append("старая ссылка MAX")
            url = res.get("url")''',
'''            reasons = []
            if section == "dir" and not res.get("fixed_dir"):
                reasons.append("кнопка «Перейти на сайт» → магазин")
            if mx_changed and mx_old in json.dumps(res, ensure_ascii=""):
                reasons.append("старая ссылка MAX")
            p = tasks.get(int(num))
            if not p:
                _nocard += 1
                continue
            url = res.get("url")'''))

# S2: url-блок — при чужом URL правка по карточке выполняется вслепую
reps.append((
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
                continue''',
'''            _urlnote = ""
            if not url:
                u = _resolve_by_search(num, section)
                if u:
                    url = u
                    _urlnote = (f"[{section}] №{num}: ✅ URL " +
                                ("исправлен: " if _was_foreign else "найден: ")
                                + u)
                    if apply:
                        res["url"] = u
                        results[section][num] = res
                        json.dump(results, open(os.path.join(
                            WORK, "results.json"), "w", encoding="utf-8"),
                            ensure_ascii=False, indent=1)
                elif not _was_foreign:
                    rep.append(f"[{section}] №{num}: 🔍 URL поиском не найден")
                    continue'''))

# S3: id из хвоста URL + VK-проверка + лимит 50
reps.append((
'''            if mx_changed and not any("MAX" in r for r in reasons):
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
                continue''',
'''            if not res.get("id") and url:
                mt = re.search(r"-(\\d+)/?$", url.split("?")[0])
                if mt:
                    res["id"] = int(mt.group(1))
                    if apply:
                        results[section][num] = res
                        json.dump(results, open(os.path.join(
                            WORK, "results.json"), "w", encoding="utf-8"),
                            ensure_ascii=False, indent=1)
            if url:
                if not url.startswith("http"):
                    url = BASE + url
                try:
                    hh = requests.get(url, timeout=40, headers=UA).text
                    if mx_changed and mx_old in hh and \
                            not any("MAX" in r for r in reasons):
                        reasons.append("старая ссылка MAX на странице")
                    if "vk.ru/club243065024" not in hh and \\
                            "vk.com/club243065024" not in hh:
                        reasons.append("нет VK-ссылки")
                except Exception as e:
                    rep.append(f"[{section}] №{num}: ⚠️ страница не открылась "
                               f"({str(e)[:50]})")
                    continue
            elif _was_foreign:
                reasons.append("URL чужого раздела")
            if _urlnote:
                rep.append(_urlnote)
            if not reasons:
                continue
            need += 1
            if apply and need > 50:
                _stop = True
                break
            if not apply:
                rep.append(f"[{section}] №{num}: " + ", ".join(reasons) +
                           " (нужна правка)")
                continue'''))

# S4: sleep 2 + выход из обоих циклов при лимите
reps.append((
'''            time.sleep(3)
    if len(rep) > 50:''',
'''            time.sleep(2)
        if _stop:
            break
    if len(rep) > 50:'''))

# S5: итоговые строки после cap
reps.append((
'''    if len(rep) > 50:
        rep = rep[:50] + [f"…и ещё {len(rep) - 50} строк"]
    total_ok = sum(1 for s in results.values()''',
'''    if len(rep) > 50:
        rep = rep[:50] + [f"…и ещё {len(rep) - 50} строк"]
    if _nocard:
        rep.append("— пропущено без карточек в tasks.json: " + str(_nocard) +
                   " (старые №53–72)")
    if _stop:
        rep.append("— лимит 50 правок за запуск: запустите #relay FIXLINKS GO "
                   "ещё раз для продолжения")
    total_ok = sum(1 for s in results.values()'''))

# S7: полный текст ошибки API
reps.append((
'''    if isinstance(j, dict):
        code = str(j.get("code") or "")
        eobj = j.get("error") or j.get("errors") or ""
        if code or eobj:
            return {"ok": False,
                    "err": (code + " " + str(j.get("msg", ""))[:120]).strip()}
    return {"ok": True}''',
'''    if isinstance(j, dict):
        code = str(j.get("code") or "")
        eobj = j.get("error") or j.get("errors") or ""
        if code or eobj:
            err = ((code + " " + str(j.get("msg", ""))[:80] + " " +
                    str(eobj)[:150]).strip() or str(j)[:180])
            return {"ok": False, "err": err}
        return {"ok": True}
    return {"ok": False, "err": "ответ не JSON: " + str(txt)[:150]}'''))

# S8a: _cmd_sync(full=False)
reps.append((
'''def _cmd_sync():''',
'''def _cmd_sync(full=False):'''))

# S8b: пересборка существующих карточек при full
reps.append((
'''        if t["num"] not in by_num:
            if not _img_path(t["num"]):
                # нет фото — объявление без картинки не публикуем (условие проекта)
                skipped += 1
                continue
            by_num[t["num"]] = t
            added.append(f"№{t['num']} «{t['title'][:40]}…»")''',
'''        if t["num"] not in by_num or full:
            if not _img_path(t["num"]):
                # нет фото — объявление без картинки не публикуем (условие проекта)
                skipped += 1
                continue
            by_num[t["num"]] = t
            added.append(f"№{t['num']} «{t['title'][:40]}…»")'''))

# S8c: заголовок ответа SYNC
reps.append((
'''    _send(f"#relay> 🔄 SYNC: tasks.json теперь {len(by_num)} товаров (№{nums[0]}–№{nums[-1]}). "''',
'''    _send(f"#relay> 🔄 SYNC{' ALL — карточки пересобраны по шаблону с VK-ссылкой' if full else ''}: tasks.json теперь {len(by_num)} товаров (№{nums[0]}–№{nums[-1]}). "'''))

# S8d: диспетчер — SYNC ALL
reps.append((
'''    elif cmd == "sync":
        threading.Thread(target=_bg, args=(_cmd_sync,), daemon=True).start()''',
'''    elif cmd == "sync":
        threading.Thread(target=_bg,
                         args=(_cmd_sync, rest.strip().lower() == "all"),
                         daemon=True).start()'''))

for i, (old, new) in enumerate(reps):
    n = src.count(old)
    if n != 1:
        raise SystemExit(f"замена {i+1}: найдено {n} вхождений (нужно 1) — стоп")
    src = src.replace(old, new)

open(SRC, "w", encoding="utf-8").write(src)
py_compile.compile(SRC, doraise=True)
print("v17.9: все", len(reps), "патчей применены, синтаксис OK")

INSTR = '''v17.9 — VK-ссылки во всех материалах + ремонт реестра

Порядок действий:
1) Загрузить relay_v17.9.zip на bot-hosting.net (проект troika).
2) #relay SYNC ALL      - пересобрать карточки по шаблону с VK-ссылкой
3) #relay FIXLINKS GO   - добавить VK-ссылку + кнопки каталога + ID.
   За один прогон максимум 50 правок: запускайте GO ещё раз,
   пока не останется строк "нужна правка".
4) #relay VERIFY        - контроль (цель: "чисто 171/171")

Что нового против 17.7/17.8:
- FIXLINKS проверяет VK-ссылку (vk.ru/club243065024) на странице
  и обновляет материалы, где её нет.
- ID материала восстанавливается из URL (dir №75-94 и др.).
- Чужие URL пере-ищутся в своём разделе; при неудаче правка всё равно
  выполняется по ID (материал перезаливается карточкой).
- Полный текст ошибки API в отчёте (видно, почему не прошла правка).
- SYNC ALL пересобирает ВСЕ карточки, включая существующие.
- Старые №53-72 (нет карточек в БД) пропускаются, считается строкой-итогом.
'''
if os.path.exists(ZIP):
    os.remove(ZIP)
with zipfile.ZipFile(ZIP, "w", zipfile.ZIP_DEFLATED) as z:
    z.write(SRC, "app/relay_standalone.py")
    z.writestr("ИНСТРУКЦИЯ-v17.9.txt", INSTR)
print("zip:", ZIP, os.path.getsize(ZIP), "байт")
