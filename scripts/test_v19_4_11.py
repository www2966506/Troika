# -*- coding: utf-8 -*-
"""Тесты v19.4.11: VKRECOVER (воскрешение товаров из стены VK), оживление
закрепа канала buy_125, кнопки пульта, консультант с токеном из файла,
FILL для воскресших товаров, идемпотентность."""
import os
import shutil
import sys
import zipfile

SRC = "/home/z/my-project/download/relay_v19_4_11_ВСЁ-В-ОДНОМ.zip"
T = "/tmp/t411"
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
import shop_ai  # noqa: E402
import tgbot  # noqa: E402
import llm  # noqa: E402

sent = []
rs._tg_post = lambda method, payload: (sent.append((method, payload)), (True, None))[1]

os.makedirs(db.PRODUCTS_DIR, exist_ok=True)
shutil.copy(os.path.join(T, "relay_work", "tasks_seed.json"),
            os.path.join(T, "relay_work", "tasks.json"))

print("[A] База: восстановление + SYNC")
rs._restore_products_from_tasks(quiet=True)
rs._sync_products_from_tasks(quiet=True)
ok("20 товаров в базе", len(db.products()) == 20, str(len(db.products())))

print("[B] VKRECOVER: воскресение из стены VK")
WALL = {"response": {"items": [
    {"id": 501, "text": "🛍 «Семейный бюджет за 30 дней»\n\nПошаговый еженедельник "
     "для семьи, который вытаскивает деньги из «черной дыры» и вводит каждый "
     "рубль в категорию.\n\n💰 Цена: 390 ₽\n\n▶ Получить файл: "
     "https://t.me/www5xxx_mk_75_bot?start=buy_125"},
    {"id": 502, "text": "🛍 «Подарочные сертификаты: правила оформления»\n\n"
     "Гайд по оформлению сертификатов.\n\n💰 Цена: 350 ₽\n\n▶ Получить файл: "
     "https://t.me/www5xxx_mk_75_bot?start=buy_95"},
    {"id": 503, "text": "🛍 «Как распределить зарплату на месяц: пошаговый план "
     "бюджета»\n\n💰 Цена: 590 ₽\n\n▶ Получить файл: "
     "https://t.me/www5xxx_mk_75_bot?start=buy_36"},
    {"id": 504, "text": "Пост без товара, просто новости магазина"},
]}}
rs._vk_call = lambda method, **kw: (WALL if method == "wall.get" else {})
sent.clear()
n = rs._vk_recover_from_wall()
ok("воскрешено 2 товара (№95, №125)", n == 2, f"добавлено {n}")
p125 = db.product_by_id(125)
p95 = db.product_by_id(95)
ok("№125 «Семейный бюджет за 30 дней» 390 ₽ published",
   bool(p125) and p125["status"] == "published" and abs(p125["price_rub"] - 390) < 1,
   f"{(p125 or {}).get('title', '')[:40]} {(p125 or {}).get('price_rub')}₽")
ok("№95 тоже воскрес", bool(p95) and abs(p95["price_rub"] - 350) < 1)
vkres = rs._vk_results()
ok("трекер стены закрыт для 36/95/125 (post_id из старых постов)",
   all(vkres.get(str(x), {}).get("ok") == 1 for x in (36, 95, 125)),
   str({k: v.get("post_id") for k, v in vkres.items() if k in ("36", "95", "125")}))
n2 = rs._vk_recover_from_wall(quiet=True)
ok("повторный VKRECOVER не дублирует", n2 == 0, f"второй раз добавил {n2}")
ok("в базе 22 товара (20+2)", len(db.products()) == 22)

print("[C] Закреп канала оживает: клик покупателя buy_125")
sent.clear()
tgbot._send = lambda chat_id, text, kb=None: sent.append(
    ("tg", {"chat": chat_id, "text": text, "reply_markup": kb}))
tgbot._handle_private(7109499454, "/start buy_125")
tg_texts = " || ".join(str(s[1].get("text", "")) for s in sent if s[0] == "tg")
ok("buy_125 показывает карточку, а не «не в продаже»",
   "не в продаже" not in tg_texts and "Семейный бюджет" in tg_texts, tg_texts[:120])
ok("кнопка «Я оплатил» есть",
   any((s[1].get("reply_markup") or {}).get("inline_keyboard")
       for s in sent if s[0] == "tg"))

print("[D] Кнопки пульта")
ok("ВИТРИНА маршрутизируется", rs._pult_cmd("🏪 ВИТРИНА") == "vitrina")
ok("КОНСУЛЬТАНТЫ маршрутизируется", rs._pult_cmd("💬 КОНСУЛЬТАНТЫ") == "shopai")
ok("ОКУПАЕТ (старая раскладка) → отчёт", rs._pult_cmd("ОКУПАЕТ") == "report")
src = open(os.path.join(APP, "relay_standalone.py"), encoding="utf-8").read()
ok("ВИТРИНА: TypeError устранён (нет конфликтного позиционного True)",
   "args=(shop_ai.post_vitrina,\n                                              _vk_token()),"
   in src and '"include_channel": True' in src)
ok("КОНСУЛЬТАНТЫ: мгновенный ответ есть", "Запускаю консультантов" in src)
sent.clear()
real_tg2file = rs._tg2_file_token
rs._tg2_file_token = lambda: ""   # чистый сценарий: токена нет
rs._proc_private({"chat": {"id": 7109499454, "type": "private"},
                  "text": "💬 КОНСУЛЬТАНТЫ", "date": __import__("time").time()})
ok("нажатие КОНСУЛЬТАНТЫ даёт ack в личку",
   any("Запускаю консультантов" in str(s[1].get("text", ""))
       for s in sent if s[0] == "sendMessage"))

print("[D2] Кнопки реально выполняются (моки вместо сети)")
import time as _t  # noqa: E402
rs._tg2_file_token = real_tg2file   # вернуть настоящий после чистого сценария
open(os.path.join(T, "relay_work", "tg_token2"), "w").write("TEST_TG2_TOKEN_123")
real_shop_start = rs.shop_ai.shop_start
real_post_vitrina = rs.shop_ai.post_vitrina
calls = {"shop_start": [], "vitrina": []}
rs.shop_ai.shop_start = lambda send_fn=None, workdir=None, tg2_token=None: (
    calls["shop_start"].append((workdir, tg2_token)), ["тест"])[1]
rs.shop_ai.post_vitrina = lambda tok, send_fn=None, include_channel=True: (
    calls["vitrina"].append((tok, include_channel)), ["тест"])[1]
rs._vk_token = lambda: "FAKE_VK_TOKEN"
sent.clear()
rs._proc_private({"chat": {"id": 7109499454, "type": "private"},
                  "text": "💬 КОНСУЛЬТАНТЫ", "date": _t.time()})
rs._proc_private({"chat": {"id": 7109499454, "type": "private"},
                  "text": "🏪 ВИТРИНА", "date": _t.time()})
_t.sleep(1.5)   # демоны-потоки должны успеть отработать
ok("КОНСУЛЬТАНТЫ вызывает shop_start (раньше поток падал)",
   bool(calls["shop_start"]), str(calls["shop_start"]))
ok("shop_start получил tg2_token из файла",
   any(tok == "TEST_TG2_TOKEN_123" for _w, tok in calls["shop_start"]),
   str([tok for _w, tok in calls["shop_start"]]))
ok("ВИТРИНА вызывает post_vitrina без TypeError",
   bool(calls["vitrina"]), str(calls["vitrina"]))
ok("ВИТРИНА передаёт include_channel корректно",
   all(ic is True for _tk, ic in calls["vitrina"]))

print("[E] Консультант берёт токен из файла")
rs.shop_ai.shop_start = real_shop_start   # вернуть настоящий после мока [D2]
shop_ai.vk_longpoll_loop = lambda *a, **k: None      # без сети в тесте
shop_ai.tg2_loop = lambda *a, **k: None
shop_ai._threads_started["vk"] = shop_ai._threads_started["tg2"] = False
rep = shop_ai.shop_start(workdir=os.path.join(T, "relay_work"))
ok("TG-консультант ✅ (токен из tg_token2)",
   any("✅" in r and "TG-консультант" in r for r in rep), " · ".join(rep))
ok("VK-консультант ✅ (токен из vk_token)",
   any("VK-консультант" in r and "✅" in r for r in rep))

print("[F] FILL для воскресших товаров (мок LLM) + PDF нового дизайна")


def fake_chat_json(messages, temperature=0.5):
    ch = []
    for i in range(1, 6):
        ch.append({"title": f"Раздел {i}",
                   "text": ("Конкретный практический шаг, примеры и цифры для "
                            "покупателя, без воды и общих фраз. ") * 25})
    return {"chapters": ch}


llm.chat_json = fake_chat_json
sent.clear()
n_fill = rs._fill_contentless()
ok("FILL залил контент всем 22 (20 + 2 воскресших)", n_fill == 22, f"залито {n_fill}")
missing_pdf = [p["id"] for p in db.products()
               if not (p.get("file_path") and os.path.exists(db.resolve_path(p["file_path"])))]
ok("PDF есть у всех 22, включая №95 и №125", not missing_pdf, f"нет файлов: {missing_pdf}")
ok("PDF №125 существенного размера (новый дизайн)",
   os.path.getsize(db.resolve_path(db.product_by_id(125)["file_path"])) > 60 * 1024,
   f"{os.path.getsize(db.resolve_path(db.product_by_id(125)['file_path']))//1024} КБ")

print("[G] Автоцепочка старта и версии")
ok("старт-цепочка: restore→sync→vkrecover→fill→pdf",
   src.index("_restore_products_from_tasks(quiet=True)")
   < src.index("_sync_products_from_tasks(quiet=True)")
   < src.index("_vk_recover_from_wall(quiet=True)")
   < src.index("_fill_contentless(quiet=True)"))
ok("команда VKRECOVER в диспетчере", 'cmd == "vkrecover"' in src)
ok("помощь содержит VKRECOVER", "VKRECOVER" in src.split("КОМАНДЫ v2.1")[1][:1600])
sent.clear()
rs._proc_private({"chat": {"id": 7109499454, "type": "private"}, "text": "/start",
                  "date": __import__("time").time()})
ok("/start → пульт v19.4.11", any("v19.4.11" in str(s[1].get("text", ""))
                                  for s in sent
                                  if s[0] == "sendMessage" and s[1].get("chat_id") == 7109499454))
import zipfile as zf  # noqa: E402
zn = zf.ZipFile(SRC).namelist()
ok("архив без troika.db", "troika.db" not in zn)
ok("seed и обложки на месте", "relay_work/tasks_seed.json" in zn
   and sum(1 for x in zn if x.startswith("assets/covers/")) == 20)

print(f"\nИТОГ: ✅ {PASS}, ❌ {len(FAIL)}")
if FAIL:
    print("провалы:", FAIL)
    sys.exit(1)
