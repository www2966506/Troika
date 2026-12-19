# -*- coding: utf-8 -*-
"""Патч v19.4.17: ЖИВЫЕ ссылки — голые URL → <a href> (uCoz в html-режиме
не кликает простые адреса) + \n → <br>; перезапуск правки по новому флагу.

Симптом (скрины 15:56-16:14): правки GO прошли («исправлено» ~102), текст
содержит адреса витрины/бота/канала, но они НЕ кликабельны — сообщения
уходят с message_type=html, переводы строк схлопнулись (html-режим!), а
голый URL в html не превращается в ссылку. В каталоге сайтов кнопка
«Перейти на сайт» ещё ведёт на ту же страницу — dir-записи просто не дошли
до правки (лимит 50/запуск) — починится следующими прогонами GO.
"""
P = "/tmp/v19417/app/relay_standalone.py"
src = open(P, encoding="utf-8").read()
n0 = len(src)
log = []


def rep(old, new, tag=""):
    global src
    if src.count(old) < 1:
        log.append(f"❌ {tag}: якорь не найден")
        return
    src = src.replace(old, new, 1)
    log.append(f"✅ {tag}")


# ---------- 1) helper _htmlize перед _link_block ----------
rep(
'''def _link_block(p):''',
'''_RE_URL = re.compile(r'(?<!href=")(?<!">)(https?://[^\\s<"\\']+)')


def _htmlize(text):
    """v19.4.17: голые URL → <a href> (в html-режиме uCoz простые адреса
    НЕ кликаются — «ссылки не живые»), переводы строк → <br>.
    Уже размеченные ссылки не трогаем (lookbehind на href=" и ">)."""
    t = _RE_URL.sub(r'<a href="\\1">\\1</a>', str(text or ""))
    return t.replace("\\n", "<br>")


def _link_block(p):''',
"helper _htmlize")

# ---------- 2) _map_fields: htmlize для message/description ----------
rep(
'''    lb = _link_block(p)
    if section == "board":
        setf("title", p.get("title", ""))
        setf("brief", p.get("brief", ""))
        setf("description", p.get("brief", ""))
        msg_b = p.get("board_message", p.get("brief", ""))
        # v19.4.15: полное объявление ВСЕГДА с витриной, ботом и каналом
        if "x99999.ru/load" not in (msg_b or ""):
            msg_b = (msg_b or "") + lb
        setf("message", msg_b)
    elif section == "load":
        setf("title", p.get("load_title", p.get("title", "")))
        setf("brief", p.get("brief", ""))
        setf("description", p.get("brief", ""))
        msg_l = p.get("load_desc", p.get("board_message", p.get("brief", "")))
        if "x99999.ru/load" not in (msg_l or ""):
            msg_l = (msg_l or "") + lb
        setf("message", msg_l)
    else:
        setf("title", p.get("dir_title", p.get("title", "")))
        msg_d = p.get("dir_desc", p.get("brief", ""))
        if "x99999.ru/load" not in (msg_d or ""):
            msg_d = (msg_d or "") + lb
        setf("message", msg_d)
        setf("description", p.get("brief", "") + lb)  # и краткое в списке — с витриной''',
'''    lb = _link_block(p)
    if section == "board":
        setf("title", p.get("title", ""))
        setf("brief", p.get("brief", ""))
        setf("description", p.get("brief", ""))
        msg_b = p.get("board_message", p.get("brief", ""))
        # v19.4.15: полное объявление ВСЕГДА с витриной, ботом и каналом
        if "x99999.ru/load" not in (msg_b or ""):
            msg_b = (msg_b or "") + lb
        setf("message", _htmlize(msg_b))      # v19.4.17: живые ссылки
    elif section == "load":
        setf("title", p.get("load_title", p.get("title", "")))
        setf("brief", p.get("brief", ""))
        setf("description", p.get("brief", ""))
        msg_l = p.get("load_desc", p.get("board_message", p.get("brief", "")))
        if "x99999.ru/load" not in (msg_l or ""):
            msg_l = (msg_l or "") + lb
        setf("message", _htmlize(msg_l))      # v19.4.17: живые ссылки
    else:
        setf("title", p.get("dir_title", p.get("title", "")))
        msg_d = p.get("dir_desc", p.get("brief", ""))
        if "x99999.ru/load" not in (msg_d or ""):
            msg_d = (msg_d or "") + lb
        setf("message", _htmlize(msg_d))      # v19.4.17: живые ссылки
        # и краткое в списке — с витриной и живыми ссылками
        setf("description", _htmlize(p.get("brief", "") + lb))''',
"htmlize в _map_fields")

# ---------- 3) перезапуск правки: новый флаг repaired_417 ----------
rep(
'''            if not res.get("repaired_415"):
                reasons.append("ссылки витрины+уникальная обложка (19.4.16)")''',
'''            if not res.get("repaired_417"):
                # v19.4.17: перезапуск для ВСЕХ — теперь ссылки живые (<a href>)
                reasons.append("живые ссылки+уникальная обложка (19.4.17)")''',
"причина 19.4.17")

rep(
'''                res["repaired_415"] = 1''',
'''                res["repaired_417"] = 1''',
"флаг repaired_417")

# ---------- 4) версия ----------
cnt = src.count("v19.4.16")
src = src.replace("v19.4.16", "v19.4.17")
log.append(f"✅ версия: {cnt} вхождений → v19.4.17")

open(P, "w", encoding="utf-8").write(src)
print(f"размер: {n0} → {len(src)} байт")
print("|".join(log))

rp = "/tmp/v19417/run.py"
rs2 = open(rp, encoding="utf-8").read()
n2 = rs2.count("v19.4.16")
open(rp, "w", encoding="utf-8").write(rs2.replace("v19.4.16", "v19.4.17"))
print(f"run.py: {n2} замен")

ri = "/tmp/v19417/ИНСТРУКЦИЯ-УСТАНОВКА.txt"
it = open(ri, encoding="utf-8").read()
it = it.replace("УСТАНОВКА v19.4.16", "УСТАНОВКА v19.4.17").replace(
    "ГЛАВНОЕ В 19.4.16 — ПОЧИНЕНЫ ПРАВКИ FIXLINKS:",
    "ГЛАВНОЕ В 19.4.17 — ССЫЛКИ СТАНОВЯТСЯ ЖИВЫМИ (кликабельными):\n"
    "   В 19.4.16 правки прошли, но адреса витрины/бота/канала в объявлениях\n"
    "   остались ПРОСТЫМ ТЕКСТОМ: uCoz показывает сообщения в html-режиме и\n"
    "   голый URL ссылкой не делает. Теперь все URL оборачиваются в <a href>,\n"
    "   переводы строк → <br>. Правка запускается ЗАНОВО для всех материалов\n"
    "   (новый флаг) — просто повторяйте FIXLINKS GO до «требуют правки: 0».\n"
    "   Кнопка «Перейти на сайт» в каталоге починится, когда дойдут до dir-\n"
    "   записей (они в конце очереди — GO по 50 за запуск).\n\n"
    "ИЗ 19.4.16 — ПОЧИНЕНЫ ПРАВКИ FIXLINKS:")
open(ri, "w", encoding="utf-8").write(it)
print("ИНСТРУКЦИЯ обновлена")
