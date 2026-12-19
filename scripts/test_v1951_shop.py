#!/usr/bin/env python3
"""Смок-тест v19.5.1: пульт-магазин без реального Telegram (заглушка db/publisher)."""
import json, sys, types

BUILD = "/home/z/my-project/work/build/app"
sys.path.insert(0, BUILD)

# --- заглушки модулей контейнера ---
catalog = json.load(open("/home/z/my-project/work/pull/catalog41.json", encoding="utf-8"))
fake_db = types.ModuleType("db")
fake_db.products = lambda: [{"id": i["n"], "status": "published"} for i in catalog]
fake_db.product_by_id = lambda n: next(
    ({"id": i["n"], "title": i["t"], "subtitle": "Подзаголовок: суть, вложения, запуск за 14 дней.",
      "price_rub": i["pr"], "status": "published"} for i in catalog if i["n"] == n), None)
fake_db.get_setting = lambda k, d=None: "123:FAKE"
fake_db.set_setting = lambda *a, **k: None
fake_db.log = lambda *a, **k: None
fake_db.flag = lambda k: False
fake_db.sales = lambda: list(_SALES)
_SALES = []
fake_db.add_sale = lambda pid, pay, amt: _SALES.append(
    {"product_id": pid, "payment_id": pay, "amount": amt, "status": "pending"})
fake_db.stats = lambda: {"opportunities": 0, "products": 41, "published": 41, "sales": 0, "revenue": 0, "pending_payments": 0}
fake_db.journal = lambda n: []
sys.modules["db"] = fake_db
fake_pub = types.ModuleType("publisher")
fake_pub.manual_requisites_block = lambda: "СБП: +7 900 000-00-00"
fake_pub.pay_provider = lambda: "manual"
fake_pub.pay_ready = lambda: True
sys.modules["publisher"] = fake_pub
fake_req = types.ModuleType("requests")
class _R:
    status_code = 200
    def json(self): return {"ok": True}
    def raise_for_status(self): pass
fake_req.post = lambda *a, **k: _R()
fake_req.get = lambda *a, **k: _R()
sys.modules["requests"] = fake_req

import tgbot as T

sent = []
T._shop_send = lambda chat_id, text, kb=None: sent.append((chat_id, text, kb))

items = T._shop_catalog()
print("каталог:", len(items), "| папки:", {c: sum(1 for p in items if p["cat"] == c) for c in ("online", "services", "production", "mega")})

# приветствие
T._shop_welcome(111)
txt = sent[-1][1]
assert "МАГАЗИН «ГОТОВЫЙ СТАРТ»" in txt and "41 план" in txt, txt[:200]
print("--- WELCOME ---"); print(txt)

# страницы папок
for key in ("online", "services", "production", "mega", "all"):
    kb = None
    T._shop_send = lambda c, t, k=None, _k=key: None
    captured = {}
    def fake_send(chat_id, text, kb=None):
        captured["t"], captured["kb"] = text, kb
    T._shop_send = fake_send
    T._shop_folder_page(key, 0, chat_id=999)
    t, kb = captured["t"], captured["kb"]
    n_btn = len(kb["inline_keyboard"])
    print(f"folder {key}: строк в клавиатуре={n_btn}, заголовок={t.splitlines()[0][:40]}")
    assert "ГЛАВНОЕ МЕНЮ" in json.dumps(kb, ensure_ascii=False)

# карточка + оформление (вернуть регистратор сообщений)
T._shop_send = lambda chat_id, text, kb=None: sent.append((chat_id, text, kb))
T._shop_card(999, 140)
t, kb = sent[-1][1], sent[-1][2]
assert "ОФОРМИТЬ — 2800" in json.dumps(kb, ensure_ascii=False), kb
print("--- CARD 140 ---"); print(t[:400]); print("kb:", json.dumps(kb, ensure_ascii=False)[:300])

# buy-колбэк → реквизиты покупателя (заглушка accountant)
fake_acc = types.ModuleType("accountant")
fake_acc.try_deliver = lambda s: False
fake_acc._ensure_fresh_pdf = lambda p: "/tmp/fake.pdf"
sys.modules["accountant"] = fake_acc
T._send = lambda chat_id, text, kb=None: sent.append((chat_id, "BUY:" + text, kb))
T._buyer_manual_start(999, "/start buy_100")
buy_txt = sent[-1][1]
assert "BUY:" in buy_txt and "550" in buy_txt, buy_txt[:300]
assert "Я оплатил" in json.dumps(sent[-1][2], ensure_ascii=False), sent[-1][2]
print("--- BUY 100 OK ---")

# маршруты кнопок
for btn in T.SHOP_ROWS[0] + T.SHOP_ROWS[1] + T.SHOP_ROWS[2]:
    sent.clear()
    T._shop_route(999, btn)
    assert sent, f"кнопка {btn} ничего не дала"
print("все 6 кнопок пульта отвечают ✓")
for w in ("меню", "каталог", "привет", "что-то странное", "/start"):
    sent.clear(); T._shop_route(999, w); assert sent
print("текстовые маршруты отвечают ✓")
print("SMOKE v19.5.1 ПРОЙДЕН")
