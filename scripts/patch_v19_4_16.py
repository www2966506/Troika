# -*- coding: utf-8 -*-
"""Патч v19.4.16: починка правок FIXLINKS — канонические поля uAPI в _uapi_update.

Симптом (скрины 14:28-14:31): #relay FIXLINKS GO — 51 правка, ВСЕ упали:
  {'msg': 'Не выбрана категория', 'code': 'EXCLUSIVE_DATA_RANGE'}
Причина: _uapi_update отправлял сырые поля формы (ocat), а uAPI требует
каноническое category (в _post_one_api конверсия есть, в правке — нет).
Заодно убрана мусорная причина «нет VK-ссылки» (VK-ссылки в объявлениях
нет и не планируется — она вечно требовала правку у каждого материала).
"""
import re

P = "/tmp/v19416/app/relay_standalone.py"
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


# ---------- 1) _uapi_update: канонические поля ----------
rep(
'''    data["id"] = res["id"]
    for k in list(data):
        if k.lower() in ("code", "skey", "seckey", "captcha", "seccode"):
            data.pop(k)
    path = res.get("path") or "/uapi/" + section''',
'''    data["id"] = res["id"]
    for k in list(data):
        if k.lower() in ("code", "skey", "seckey", "captcha", "seccode"):
            data.pop(k)
    # v19.4.16: канонические поля uAPI — как при добавлении (_post_one_api).
    # Без них правка падала: {'msg': 'Не выбрана категория',
    # 'code': 'EXCLUSIVE_DATA_RANGE'} — update шлёт ocat, а API ждёт category.
    cat = data.pop("ocat", None) or data.pop("category", None) or "1"
    ttl = str(data.pop("title", "") or data.pop("name", "")
              or p.get("title", "") or "")
    brf = str(data.pop("brief", "") or data.pop("description", "")
              or p.get("brief", "") or "")
    msg = str(data.pop("message", "")
              or p.get("board_message", p.get("brief", "")) or "")
    udata = {"id": res["id"], "category": str(cat), "title": ttl,
             "description": brf, "brief": brf, "message": msg,
             "pending": "0", "comments": "0", "ontop": "0",
             "description_type": "html", "message_type": "html",
             "html_message": "1", "html_brief": "1"}
    if section == "dir":
        udata["site"] = _VITRINA          # кнопка «Перейти на сайт» → витрина
        udata.setdefault("url", _VITRINA)
    if section == "load":
        udata.setdefault("llink", str(p.get("buy_link", "") or ""))
    udata.update({k: v for k, v in data.items() if v not in (None, "")})
    data = udata
    path = res.get("path") or "/uapi/" + section''',
"канонические поля в _uapi_update")

# ---------- 2) убрать причину «нет VK-ссылки» из _fixlinks ----------
rep(
'''                    if "vk.ru/club243065024" not in hh and \\
                            "vk.com/club243065024" not in hh:
                        reasons.append("нет VK-ссылки")
''',
'''                    # v19.4.16: VK-ссылка в объявлениях не публикуется —
                    # проверка «нет VK-ссылки» вечно требовала правку — убрана
''',
"причина «нет VK-ссылки» убрана")

# ---------- 3) версия ----------
cnt = src.count("v19.4.15")
src = src.replace("v19.4.15", "v19.4.16")
log.append(f"✅ версия: {cnt} вхождений → v19.4.16")

open(P, "w", encoding="utf-8").write(src)
print(f"размер: {n0} → {len(src)} байт")
print("|".join(log))

rp = "/tmp/v19416/run.py"
rs2 = open(rp, encoding="utf-8").read()
n2 = rs2.count("v19.4.15")
open(rp, "w", encoding="utf-8").write(rs2.replace("v19.4.15", "v19.4.16"))
print(f"run.py: {n2} замен")

ri = "/tmp/v19416/ИНСТРУКЦИЯ-УСТАНОВКА.txt"
it = open(ri, encoding="utf-8").read()
it = it.replace("УСТАНОВКА v19.4.15", "УСТАНОВКА v19.4.16").replace(
    "Что нового v19.4.15",
    "v19.4.16 (над 4.15): ПОЧИНЕНЫ ПРАВКИ FIXLINKS — они падали с «Не выбрана "
    "категория» (EXCLUSIVE_DATA_RANGE): правка теперь шлёт канонические поля "
    "uAPI (category вместо ocat), плюс dir/load получают site/llink. Убрана "
    "мусорная причина «нет VK-ссылки». Порядок тот же: FIXLINKS → FIXLINKS GO "
    "(по 50 правок за запуск, повторять пока отчёт не скажет «требуют правки: 0»).\n\n"
    "Что нового v19.4.15")
open(ri, "w", encoding="utf-8").write(it)
print("ИНСТРУКЦИЯ обновлена")
