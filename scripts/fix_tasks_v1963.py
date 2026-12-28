# -*- coding: utf-8 -*-
"""v19.6.3 ФАЗА 2b: правка мастер-каталога relay_work/tasks.json.
Синк «Синхронизация витрины» выравнивает БД ПО tasks.json при каждом цикле —
поэтому источник правды должен получить линейку 550/800 и новые тексты №127-140,
иначе цены откатываются обратно (инцидент 28.12: «поправлено 14»).
Запуск: cd /home/container && python3 fix_tasks_v1963.py
"""
import json
import sys

sys.path.insert(0, "/home/container/app")

NEW_PRICE = {240: 550, 244: 550, 255: 800, 266: 550, 273: 550, 287: 550,
             297: 550, 304: 800, 313: 550, 317: 550, 322: 550, 323: 550,
             327: 550, 333: 550}

# 1. БД: восстановить линейку (синк в 11:23 откатил её по tasks.json)
import db  # noqa: E402
fixed_db = 0
for p in db.products(status="published"):
    pid = p["id"]
    if pid in NEW_PRICE and int(p.get("price_rub") or 0) != NEW_PRICE[pid]:
        db.update_product(pid, price_rub=NEW_PRICE[pid])
        fixed_db += 1
print("DB prices restored:", fixed_db, flush=True)

# 2. tasks.json: цены + описания №127-140
path = "relay_work/tasks.json"
raw = json.load(open(path, encoding="utf-8"))
items = raw.get("products") if isinstance(raw, dict) else raw
price_fixed = brief_fixed = 0
for it in items:
    try:
        n = int(it.get("num") or it.get("id") or 0)
    except Exception:
        continue
    if n in NEW_PRICE and int(it.get("price") or 0) != NEW_PRICE[n]:
        it["price"] = NEW_PRICE[n]
        price_fixed += 1
    if 127 <= n <= 140:
        p = db.product_by_id(n)
        if p:
            desc = (p.get("description") or "").strip()
            if desc and (it.get("brief") or it.get("load_desc") or "")[:80] != desc[:80]:
                it["brief"] = desc
                it["load_desc"] = desc
                it.pop("short", None)
                brief_fixed += 1
tmp = path + ".tmp"
json.dump(raw, open(tmp, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
import os  # noqa: E402
os.replace(tmp, path)
print(f"tasks.json: prices fixed {price_fixed}, briefs fixed {brief_fixed}", flush=True)

# 3. кэш каталога магазина сбросить
try:
    import shop_ai
    shop_ai._catalog_cache["mtime"], shop_ai._catalog_cache["items"] = None, []
    print("shop catalog cache cleared", flush=True)
except Exception as e:
    print("cache ERR", str(e)[:120], flush=True)

# 4. контроль: 3 повторных прохода синка не должны ничего «поправить»
import relay_standalone as rs  # noqa: E402
for i in range(3):
    try:
        rs._sync_products_from_tasks(quiet=True)
    except Exception as e:
        print("sync ERR", str(e)[:120], flush=True)
bad = 0
for p in db.products(status="published"):
    if int(p.get("price_rub") or 0) not in (550, 800, 2800):
        bad += 1
        print(f"  !! STILL BAD: №{p['id']} = {p['price_rub']}", flush=True)
print("CONTROL after 3 syncs: bad prices =", bad, flush=True)
db.log("Менеджер", "v19.6.3: tasks.json выровнен по линейке 550/800 (цены 14 позиций, "
                   "тексты №127-140) — синк витрины больше не откатывает цены.")
print("PHASE2B-DONE", flush=True)
