# -*- coding: utf-8 -*-
"""Тесты v19.4.9: точный повтор инцидента 11.12 — пустая БД → автоподъём."""
import os
import shutil
import sys
import zipfile

SRC = "/home/z/my-project/download/relay_v19_4_9_ВСЁ-В-ОДНОМ.zip"
T = "/tmp/t49"
if os.path.exists(T):
    shutil.rmtree(T)
os.makedirs(T)
with zipfile.ZipFile(SRC) as z:
    z.extractall(T)
APP = os.path.join(T, "app")
sys.path.insert(0, APP)
os.chdir(T)

PASS = 0
FAIL = []


def ok(name, cond, extra=""):
    global PASS
    if cond:
        PASS += 1
        print(f"  ✅ {name} {extra}")
    else:
        FAIL.append(name)
        print(f"  ❌ {name} {extra}")


import db  # noqa: E402
db.init_db()
n0 = db.products()
ok("свежая БД пуста (как после инцидента)", len(n0) == 0, str(len(n0)))

import relay_standalone as rs  # noqa: E402

sent = []
rs._tg_post = lambda method, payload: (sent.append((method, payload)), (True, None))[1]
rs._PULT_FILE = os.path.join(T, "relay_work", "pult_test_admin.json")

# уцелевшие на хостинге файлы PDF (старая вёрстка) — имитация
os.makedirs(db.PRODUCTS_DIR, exist_ok=True)
with open(os.path.join(db.PRODUCTS_DIR, "планер-домашние-задания-без-слёз.pdf"), "wb") as f:
    f.write(b"%PDF-1.4" + b" " * 42000)
with open(os.path.join(db.PRODUCTS_DIR, "чек-лист-семейный-бюджет-на-30-дней.pdf"), "wb") as f:
    f.write(b"%PDF-1.4" + b" " * 41000)

# tasks.json на хостинге уцелел: кладём копию seed как tasks.json
shutil.copy(os.path.join(T, "relay_work", "tasks_seed.json"),
            os.path.join(T, "relay_work", "tasks.json"))

print("[A] Подъём витрины")
n = rs._restore_products_from_tasks()
ok("товаров восстановлено 20", n == 20, str(n))
prods = db.products()
ok("в БД 20 товаров", len(prods) == 20, str(len(prods)))
by_id = {p["id"]: p for p in prods}
ok("id = номерам buy_<num> (36 и 38 есть)", 36 in by_id and 38 in by_id)
ok("№36 в продаже", by_id.get(36, {}).get("status") == "published")
p38 = by_id.get(38, {})
ok("№38 цена из tasks.json", p38 and abs(float(p38["price_rub"]) - 390) < 1,
   str(p38.get("price_rub")))
ok("№33 файл привязан по имени", "планер-домашние-задания" in str(by_id.get(33, {}).get("file_path")),
   str(by_id.get(33, {}).get("file_path")))
ok("№38 файл привязан", "бюджет-на-30-дней" in str(p38.get("file_path")),
   str(p38.get("file_path")))

print("[B] Повторный RESTORE — не дублирует")
sent.clear()
rs._restore_products_from_tasks()
ok("сообщение «уже есть товары»", any("уже есть товары" in str(p.get("text", ""))
                                       for _m, p in sent))
ok("товаров по-прежнему 20", len(db.products()) == 20)

print("[C] Покупка buy_36 видит товар")
p = db.product_by_id(36)
ok("product_by_id(36) найден", bool(p) and p["status"] in ("published", "approved"))
ok("не «Файл ещё готовится» навсегда: у 33–38 файлы или статус ok",
   all(by_id[i]["status"] == "published" for i in (33, 36, 38)))

print("[D] Пульт и версии v19.4.9")
rs._pult_claim(7109499454)
sent.clear()
rs._proc_private({"chat": {"id": 7109499454, "type": "private"}, "text": "/start",
                  "date": __import__("time").time()})
ok("/start → пульт v19.4.9", any("v19.4.9" in str(p.get("text", ""))
                                 for _m, p in sent if _m == "sendMessage"))
src = open(os.path.join(APP, "relay_standalone.py"), encoding="utf-8").read()
ok("MASTER-режим на месте (4.8)", "master_list_only" in src)
ok("поток ввода Telegram на месте (4.8)", "_tg_input_loop" in src)

print("[E] Мастер-список площадок не потерялся")
rs._seed_board_registry()
sites = rs._sc_load("sites", {})
ok("20 площадок вшиты", len(sites) >= 20, str(len(sites)))
ok("1000do.ru — master", sites.get("1000do.ru", {}).get("source") == "master")

print(f"\nИТОГ: ✅ {PASS}, ❌ {len(FAIL)}")
if FAIL:
    print("провалы:", FAIL)
    sys.exit(1)
