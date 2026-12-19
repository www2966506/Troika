# -*- coding: utf-8 -*-
"""Тесты v19.4.10: SYNC витрина↔БД, самолечение при клике покупателя,
LLM-заливка контента (мок), печать PDF нового дизайна, идемпотентность."""
import os
import shutil
import sys
import zipfile

SRC = "/home/z/my-project/download/relay_v19_4_10_ВСЁ-В-ОДНОМ.zip"
T = "/tmp/t410"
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
ok("свежая БД пуста", len(db.products()) == 0)

import relay_standalone as rs  # noqa: E402
import tgbot  # noqa: E402

sent = []
rs._tg_post = lambda method, payload: (sent.append((method, payload)), (True, None))[1]
tgbot._send = lambda chat_id, text, kb=None: sent.append(
    ("tg", {"chat": chat_id, "text": text, "reply_markup": kb}))
tgbot._answer_callback = lambda qid: None

# уцелевшие файлы (старая вёрстка ~41 КБ) + каталог
os.makedirs(db.PRODUCTS_DIR, exist_ok=True)
for name in ("планер-домашние-задания-без-слёз.pdf", "чек-лист-семейный-бюджет-на-30-дней.pdf"):
    with open(os.path.join(db.PRODUCTS_DIR, name), "wb") as f:
        f.write(b"%PDF-1.4" + b" " * 41500)
shutil.copy(os.path.join(T, "relay_work", "tasks_seed.json"),
            os.path.join(T, "relay_work", "tasks.json"))

print("[A] Восстановление + SYNC")
rs._restore_products_from_tasks(quiet=True)
ok("восстановлено 20", len(db.products()) == 20, str(len(db.products())))
res = rs._sync_products_from_tasks(quiet=True)
ok("SYNC на чистой витрине: 0 добавлений, 0 правок, 20 карточек", res == (0, 0, 20), str(res))
spurious = [s for s in sent if "SYNC" in str(s[1].get("text", ""))]
ok("SYNC тихий — не спамит", not spurious)

print("[B] Дрейф витрина↔БД (инцидент-класс)")
db.update_product(36, status="draft", price_rub=999)
db.execute_direct = None
import sqlite3  # noqa: E402
cn = sqlite3.connect(os.path.join(T, "troika.db"))
cn.execute("delete from products where id=38")
cn.commit()
cn.close()
res = rs._sync_products_from_tasks(quiet=True)
ok("SYNC вернул №38 (добавление) и починил №36 (статус+цена)", res == (1, 1, 20), str(res))
p36 = db.product_by_id(36)
ok("№36 снова published и 590 ₽", p36["status"] == "published" and abs(p36["price_rub"] - 590) < 1,
   f"{p36['status']} {p36['price_rub']}₽")
ok("№38 снова на месте", bool(db.product_by_id(38)))

print("[C] Самолечение при клике покупателя")
cn = sqlite3.connect(os.path.join(T, "troika.db"))
cn.execute("delete from products where id=40")
cn.commit()
cn.close()
sent.clear()
tgbot._handle_private(555000111, "/start buy_40")
tg_texts = " || ".join(str(s[1].get("text", "")) for s in sent if s[0] == "tg")
ok("покупатель НЕ увидел «не в продаже»", "не в продаже" not in tg_texts, tg_texts[:120])
want_price = str(int(db.product_by_id(40)["price_rub"]))
ok("покупатель увидел карточку товара с ценой " + want_price,
   "Цена" in tg_texts and want_price in tg_texts, tg_texts[:150])
ok("появилась кнопка «Я оплатил»",
   any((s[1].get("reply_markup") or {}).get("inline_keyboard")
       for s in sent if s[0] == "tg"))

print("[D] FILL: LLM-контент (мок) + PDF нового дизайна")
import llm  # noqa: E402


def fake_chat_json(messages, temperature=0.5):
    ch = []
    for i in range(1, 6):
        body = (f"Практический шаг номер {i}. Конкретные действия, примеры, цифры и "
                "чек-пункты для покупателя, без воды и общих фраз. ") * 25
        ch.append({"title": f"Раздел {i}", "text": body})
    return {"chapters": ch}


llm.chat_json = fake_chat_json
sent.clear()
n = rs._fill_contentless()
ok("залито контентом все 20 безконтентных", n == 20, f"залито {n}")
restored = db.products()
with_content = sum(1 for p in restored if db.content_of(p))
ok("все 20 товаров теперь с главами", with_content == 20, str(with_content))
ok("FILL отчитался и запустил печать", any("КОНТЕНТ ЗАЛИТ" in str(s[1].get("text", ""))
                                           for s in sent))
missing = [p["id"] for p in restored
           if not (p.get("file_path") and os.path.exists(db.resolve_path(p["file_path"])))]
ok("файлы на месте у всех", not missing, f"нет файлов: {missing}")
rebuilt = [p["id"] for p in restored
           if os.path.getsize(db.resolve_path(p["file_path"])) != 41500]
ok("PDF пересобраны (не заглушки 41,5 КБ)", len(rebuilt) >= 18, f"пересобрано {len(rebuilt)}")

print("[E] Идемпотентность и тишина второго старта")
sent.clear()
rs._restore_products_from_tasks(quiet=True)
rs._sync_products_from_tasks(quiet=True)
rs._fill_contentless(quiet=True)
ok("второй прогон не добавил товаров", len(db.products()) == 20)
ok("второй прогон молчит (без «ЗАЛИВКА»/«ВИТРИНА»)",
   not [s for s in sent if ("ЗАЛИВКА" in str(s[1].get("text", ""))
                            or "ВИТРИНА" in str(s[1].get("text", "")))])

print("[F] Пульт и версии")
rs._pult_claim(7109499454)
sent.clear()
rs._proc_private({"chat": {"id": 7109499454, "type": "private"}, "text": "/start",
                  "date": __import__("time").time()})
ok("/start → пульт v19.4.10", any("v19.4.10" in str(s[1].get("text", ""))
                                  for s in sent
                                  if s[0] == "sendMessage" and s[1].get("chat_id") == 7109499454))
src = open(os.path.join(APP, "relay_standalone.py"), encoding="utf-8").read()
ok("диспетчер SYNC и FILL на месте", 'cmd == "sync"' in src and 'cmd == "fill"' in src)
ok("мастер-список на месте", "master_list_only" in src
   and os.path.exists(os.path.join(T, "relay_work", "board_registry_seed.json")))
ok("фичи 4.8-4.9 живы", "_tg_input_loop" in src and "_ensure_fresh_pdf"
   in open(os.path.join(APP, "accountant.py"), encoding="utf-8").read())

print(f"\nИТОГ: ✅ {PASS}, ❌ {len(FAIL)}")
if FAIL:
    print("провалы:", FAIL)
    sys.exit(1)
