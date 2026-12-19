# -*- coding: utf-8 -*-
"""Тест v19.5.3: маршрутизация токенов «бот-магазин» (без реальной отправки).
Проверяем: ответы покупателю — токеном МАГАЗИНА; админу — токеном ПУЛЬТА;
файл покупателю — токеном магазина; BOT_SHOP — адрес магазина."""
import sys, types

sys.path.insert(0, "/home/container")
sys.path.insert(0, "/home/container/app")

ADMIN = 7109499454
BUYER = 555000111
SHOP = "1111111111:AAEC_FAKE_SHOP_TKN"

CAP = []


class FakeResp:
    def json(self):
        return {"ok": True, "result": {"message_id": 1, "username": "www5xxx_mk_75_bot"}}


import requests  # noqa: E402

def fake_post(url, json=None, timeout=None, **kw):
    CAP.append(("POST", url, json))
    return FakeResp()

def fake_get(url, params=None, timeout=None, **kw):
    CAP.append(("GET", url, params))
    return FakeResp()

requests.post = fake_post
requests.get = fake_get

import tgbot  # noqa: E402
import db  # noqa: E402
from app import relay_standalone as rs  # noqa: E402
import publisher  # noqa: E402

fails = []


def check(name, cond):
    print(("  ✓ " if cond else "  ⛔ ") + name)
    if not cond:
        fails.append(name)


# 1) резолвер токена
tgbot._SHOPCTX.token = SHOP
check("1a покупателю — токен магазина", tgbot._tok(BUYER) == SHOP)
check("1b админу — токен пульта", tgbot._tok(ADMIN) != SHOP)
tgbot._SHOPCTX.token = None
check("1c без режима магазина — токен пульта", tgbot._tok(BUYER) != SHOP)

# 2) воронка покупателя в режиме магазина
tgbot._SHOPCTX.token = SHOP
CAP.clear()
tgbot._handle_private(BUYER, "/start", force_shop=True)
check("2a /start → витрина от магазина", bool(CAP) and SHOP[:6] in CAP[0][1]
      and "МАГАЗИН" in ((CAP[0][2] or {}).get("text") or ""))

# 3) админ тоже видит МАГАЗИН на боте-магазине (а не пульт)
# (поллер перед диспетчем ставит _SHOPCTX.chat = id чата абонента)
CAP.clear()
tgbot._SHOPCTX.chat = ADMIN
tgbot._handle_private(ADMIN, "/start", force_shop=True)
check("3 админ на магазине видит витрину", bool(CAP) and SHOP[:6] in CAP[0][1]
      and "МАГАЗИН" in ((CAP[0][2] or {}).get("text") or ""))
tgbot._SHOPCTX.chat = None

# 4) выдача файла покупателю магазина — токеном магазина
db.set_setting(f"delivery_via_{BUYER}", "shop")
db.set_setting("tg_token_shop", SHOP)
open("/tmp/deliv_test.txt", "w").write("x")
CAP.clear()
try:
    publisher.send_document_to(BUYER, "/tmp/deliv_test.txt", "тест")
except Exception as e:  # noqa: BLE001 — фейковый токен, сетевой отказ ожидаем
    pass
check("4 файл уходит токеном магазина", bool(CAP) and SHOP[:6] in CAP[0][1])
db.set_setting(f"delivery_via_{BUYER}", "")
db.set_setting("tg_token_shop", "")

# 5) BOT_SHOP — адрес магазина
db.set_setting("shop_username", "www5xxx_mk_bot")
rs._refresh_bot_shop()
check("5a BOT_SHOP = адрес магазина", rs.BOT_SHOP.endswith("www5xxx_mk_bot"))
db.set_setting("shop_username", "")
rs._refresh_bot_shop()
print("   (отладка 5b: shop_username=", repr(db.get_setting("shop_username")),
      "BOT_SHOP =", rs.BOT_SHOP, ")")
check("5b без магазина — адрес пульта", rs.BOT_SHOP.endswith("www5xxx_mk_75_bot"))

# 6) команда SHOPBOT: статус и отказ на кривой токен
sent = []
rs._send = lambda *a, **k: sent.append(a[0] if a else "")
rs._cmd_shopbot("")
check("6a статус без токена", any("не подключён" in s for s in sent))
rs._cmd_shopbot("плохой-токен")
check("6b кривой токен отклонён", any("не похоже" in s for s in sent))

print("\nИТОГ:", "ТЕСТ ПРОЙДЕН ✅" if not fails else f"ПРОВАЛЫ: {fails}")
sys.exit(0 if not fails else 1)
