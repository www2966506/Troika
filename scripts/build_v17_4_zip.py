#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Патч v17.4 поверх v17.3 — файловые слоты и текст-кандидаты:
R1: фото -> все file-input формы + расширенный список имён (ss, scr, screen...)
R2: текст-кандидаты «Полное имя» (fname/fullname/...) по именам формы
R3: self-heal различает файловые лейблы (скрин/фото/файл) -> multipart,
    и после MISSING_REQ_PARAM перебор путей останавливается (экономия квоты)
R5: APITEST присылает карту полей формы (имена + лейблы) для точного патча
Результат: /home/z/my-project/download/relay_v17_4.zip
"""
import os, zipfile, py_compile

APP = "/home/z/my-project/scripts/v16_build/app"
ZIP = "/home/z/my-project/download/relay_v17_4.zip"

rep_relay = []

# --- R1: расширенные слоты + авто-обнаружение file-input в форме ---
rep_relay.append((
'''    ipath = _img_path(p.get("num")) or os.path.join(WORK, "img", p.get("image", ""))
    slots = []
    if ipath and os.path.exists(ipath):
        mime = "image/png" if ipath.lower().endswith(".png") else "image/jpeg"
        slots = [(fn, os.path.basename(ipath), mime)
                 for fn in ("file1", "file2", "file3", "photo", "fphoto")]''',
'''    ipath = _img_path(p.get("num")) or os.path.join(WORK, "img", p.get("image", ""))
    slots = []
    if ipath and os.path.exists(ipath):
        mime = "image/png" if ipath.lower().endswith(".png") else "image/jpeg"
        fnames = {"file1", "file2", "file3", "photo", "fphoto", "ss", "scr",
                  "screen", "skrin", "img", "image", "f1", "f2", "f3", "fd"}
        for fm in re.finditer(
                r'type=["\\']file["\\'][^>]*?name=["\\']([A-Za-z0-9_\\-]{2,32})["\\']'
                r'|name=["\\']([A-Za-z0-9_\\-]{2,32})["\\'][^>]*?type=["\\']file["\\']',
                h, re.I):
            fnames.add(fm.group(1) or fm.group(2))
        slots = [(fn, os.path.basename(ipath), mime) for fn in sorted(fnames)]'''))

# --- R2: текст-кандидаты для «Полное имя» ---
rep_relay.append((
'''    # v17.3: проактивно закрываем известные обязательные лейблы
    for lbl in ("Тип объявления", "Вид объявления", "Полное имя",
                "Полное имя файла"):
        nm = _label_field(h, lbl)
        if nm and nm not in data:
            data[nm] = _smart_fill(h, nm, lbl, p)''',
'''    # v17.3: проактивно закрываем известные обязательные лейблы
    for lbl in ("Тип объявления", "Вид объявления", "Полное имя",
                "Полное имя файла"):
        nm = _label_field(h, lbl)
        if nm and nm not in data:
            data[nm] = _smart_fill(h, nm, lbl, p)
    # v17.4: текст-кандидаты «Полное имя» по именам полей формы
    try:
        nnames = set(_form_names(h))
    except Exception:
        nnames = set()
    for cn in ("fname", "fullname", "file_name", "yname", "pname",
               "polnoe", "f_name"):
        if cn in nnames and cn not in data:
            data[cn] = str(p.get("title", "") or "Товар")[:100]'''))

# --- R3: self-heal файловых лейблов + стоп после валидации ---
rep_relay.append((
'''            code = str(j.get("code") or "")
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
                        continue''',
'''            code = str(j.get("code") or "")
            # v17.3/v17.4: самовосстановление — API называет недостающее поле
            if code == "MISSING_REQ_PARAM" and fills < 6:
                mlab = re.search(r'[«"„]([^»"“]{2,60})[»"“]',
                                 str(j.get("msg", "")))
                if mlab:
                    lbl = mlab.group(1).strip()
                    ll = lbl.lower()
                    if any(w in ll for w in ("скрин", "фото", "снимок",
                                             "изображ", "файл")):
                        # файловый слот — цепляем изображение
                        fnames2 = ["ss", "scr", "screen", "skrinshot",
                                   "fphoto", "file1", "fd"]
                        nmf = _label_field(h, lbl) or fnames2[min(
                            fills, len(fnames2) - 1)]
                        if ipath and os.path.exists(ipath):
                            files[nmf] = (os.path.basename(ipath),
                                          open(ipath, "rb"), mime)
                            fills += 1
                            tried.append(f"{cand}: файл-слот «{lbl}» → {nmf}")
                            continue
                    else:
                        nmf = _label_field(h, lbl)
                        if nmf:
                            data[nmf] = _smart_fill(h, nmf, lbl, p)
                            fills += 1
                            tried.append(f"{cand}: дозаполнено «{lbl}» → {nmf}")
                            continue
                # правильный путь найден, но поля не хватает — другие пути не нужны
                tried.append(f"{cand}: HTTP {st} " +
                             json.dumps(j, ensure_ascii=False)[:150])
                break'''))

# --- R5: APITEST присылает карту полей формы ---
rep_relay.append((
'''    results = _site_results()
    rep = []
    for section in ("board", "load"):
        rep.append("== " + section + " ==")
        pend = [n for n in sorted(products)''',
'''    results = _site_results()
    rep = []
    for section in ("board", "load"):
        rep.append("== " + section + " ==")
        # v17.4: карта полей формы для точной диагностики
        try:
            s2 = requests.Session()
            s2.headers.update(UA)
            h2 = _get_form(s2, section)
            nms = sorted(set(_form_names(h2)))
            lbls = []
            for lm in re.finditer(r'<t[dh][^>]*>([^<]{3,60})</t[dh]>', h2):
                lv = lm.group(1).strip()
                if lv and lv not in lbls:
                    lbls.append(lv)
            rep.append("имена: " + " ".join(nms)[:800])
            rep.append("лейблы: " + " | ".join(lbls)[:800])
        except Exception as e:
            rep.append("форма: " + str(e)[:80])
        pend = [n for n in sorted(products)'''))

INSTR = '''ПАТЧ v17.4 — файловые слоты + карта полей формы
=================================================
«Скриншот» (доска) — это файловый слот: теперь изображение цепляется
ко ВСЕМ файловым полям формы (включая автоматически найденные) и к
именам-кандидатам ss/scr/screen/... Для «Полное имя» (файлы) —
текст-кандидаты по именам формы. После ответа про незаполненное поле
перебор путей останавливается — экономия лимита запросов.
APITEST теперь присылает полную карту полей формы.

Установка: bot-hosting -> Файлы -> app/ -> заменить relay_standalone.py
-> перезапустить.

В личке бота:
1. #relay APITEST — скрин агенту (в отчёте теперь и карта полей формы)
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
print("relay v17.4: ok, синтаксис OK")

if os.path.exists(ZIP):
    os.remove(ZIP)
with zipfile.ZipFile(ZIP, "w", zipfile.ZIP_DEFLATED) as z:
    z.write(r_path, "app/relay_standalone.py")
    z.writestr("ИНСТРУКЦИЯ-v17.4.txt", INSTR)
print("zip:", ZIP, os.path.getsize(ZIP), "байт")
