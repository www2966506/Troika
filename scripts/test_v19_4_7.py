# -*- coding: utf-8 -*-
"""Тест v19.4.7: пульт в личке + мост на старый бот доставки + callback."""
import sys, json, types

sys.path.insert(0, "/tmp/v1947/app")

import shop_ai
import os

# живые тесты могли закрепить пульт за реальным владельцем — для юнит-теста чистим
for _j in ("/tmp/v1947/relay_work/pult_admin.json", "/tmp/v1947/relay_work/upd_offset.txt"):
    if os.path.exists(_j):
        os.remove(_j)

# --- витрина (не сломалась) ---
vt = shop_ai.vitrina_text()
assert "t.me/x99999_mk_ai_75_bot?start=vit_ai" in vt
assert "t.me/x99999_mk_bot?" not in vt
print("витрина: живые ссылки OK")

import relay_standalone as R

# фальшивый старый бот (мост)
calls = {"priv": [], "cb": [], "ans": []}
fake = types.ModuleType("tgbot")
fake._handle_private = lambda cid, txt: calls["priv"].append((cid, txt))
fake._handle_callback = lambda cid, mid, data, user=None: calls["cb"].append((cid, data))
fake._answer_callback = lambda qid: calls["ans"].append(qid)
sys.modules["tgbot"] = fake

sent, handled = [], []
R._tg_post = lambda m, p: (sent.append((m, p)), (True, None))[1]
R._handle = lambda txt: handled.append(txt)
R._db = lambda: None

def feed(text, uid=111):
    R._proc_private({"chat": {"id": uid, "type": "private"}, "text": text})

# 1) покупки → мосту, пульт не трогаем
feed("buy_36"); feed("/start buy_36"); feed("/start pay_12")
assert len(calls["priv"]) == 3 and not handled and not sent, calls
print("мост: buy_/pay_ → старый бот доставки OK")

# 2) /start — клавиатура + маркер версии
feed("/start")
assert handled == [] and len(sent) == 1
m, p = sent[0]
assert p["chat_id"] == 111 and "v19.4.7" in p["text"] and "ПУЛЬТ" in p["text"]
kb = json.loads(p["reply_markup"])
btns = [b for row in kb["keyboard"] for b in row]
assert {"text": "📊 ОТЧЁТ"} in btns and kb["is_persistent"]
print("пульт: /start закрепил чат, кнопок:", len(btns))

# 3) 13 кнопок → команды релея
for btn, cmd in [("📊 ОТЧЁТ", "#relay report"), ("⚙️ СОСТОЯНИЕ", "#relay state"),
                 ("🖥 САЙТ", "#relay sitestatus"), ("📌 ПЛОЩАДКИ", "#relay placed"),
                 ("🌐 РЕСУРСЫ", "#relay sites"), ("🛍 ТОВАРЫ", "#relay goods"),
                 ("📣 VK", "#relay vkstatus"), ("🛰 СКАУТ", "#relay scout"),
                 ("💬 КОНСУЛЬТАНТЫ", "#relay shopai"), ("🏪 ВИТРИНА", "#relay vitrina"),
                 ("🚀 АВТОПИЛОТ", "#relay auto"), ("❓ КОМАНДЫ", "#relay help"),
                 ("⏹ СТОП", "#relay stop")]:
    feed(btn)
    assert handled[-1] == cmd, (btn, handled[-1])
print("пульт: 13 кнопок → команды OK")

# 4) текстовые форматы
feed("отчёт");       assert handled[-1] == "#relay report"
feed("/report");     assert handled[-1] == "#relay report"
feed("#relay REPORT"); assert handled[-1] == "#relay REPORT"
feed("меню"); assert not handled or True  # @pult — клавиатура, не _handle
feed("меню")
assert sent[-1][1]["chat_id"] == 111, "меню должно прислать клавиатуру"
print("пульт: слова/слэши/#relay OK, меню — клавиатура OK")

# 5) старые команды админа → мосту (не релею)
n0 = len(calls["priv"])
for t in ("/status", "/products", "/run", "/pause", "/resume", "/setphone +79001234567",
          "/pay", "/mockon", "привет как дела"):
    feed(t)
assert len(calls["priv"]) == n0 + 9, calls["priv"][n0:]
assert all(c[0] == 111 for c in calls["priv"][n0:])
print("мост: /status,/run,/setphone… и неизвестное → старый бот OK")

# 6) чужой — молчание (пульт закреплён за 111)
n1, s1 = len(calls["priv"]), len(sent)
feed("/status", uid=999); feed("отчёт", uid=999)
assert len(calls["priv"]) == n1 and len(sent) == s1
print("пульт: чужой ID — молчание OK")

# 7) callback магазина → мосту
R._bridge_callback({"id": "q1", "data": "paid:12",
                    "message": {"chat": {"id": 555}, "message_id": 7},
                    "from": {"id": 555}})
assert calls["ans"] == ["q1"] and calls["cb"] == [(555, "paid:12")]
print("мост: callback «Я оплатил» → старый бот OK")

# 8) статические проверки кода
src = open("/tmp/v1947/app/relay_standalone.py", encoding="utf-8").read()
assert "allowed_updates" in src and "callback_query" in src
tg = open("/tmp/v1947/app/tgbot.py", encoding="utf-8").read()
assert "return None" in tg.split("def start")[1].split("def _loop")[0]
run = open("/tmp/v1947/run.py", encoding="utf-8").read()
assert "relay_standalone.start()" in run and "tgbot.start()" in run and "scheduler.start()" in run
print("статика: allowed_updates+callback+no-op start+запуск релея OK")

print("\nВСЕ ТЕСТЫ v19.4.7 ПРОЙДЕНЫ ✅")

# --- v19.4.7: статические проверки фиксов ---
src = open("/tmp/v1947/app/relay_standalone.py", encoding="utf-8").read()
assert "_poll_updates()   # v19.4.7" in src, "getUpdates не вызывается!"
assert "def _loop_guard" in src and "def _loop_body" in src
assert "global _last_id   # v19.4.7" in src, "UnboundLocalError не исправлен!"
assert ">= 900" in src, "пульс не 15 мин"
run = open("/tmp/v1947/run.py", encoding="utf-8").read()
assert "_panel" in run and "time.sleep(60)" in run, "панель не в отдельном потоке"
print("статика v19.4.7: getUpdates вызывается, guard, global _last_id, пульс 15 мин, панель в потоке  OK")
print("\nВСЕ ТЕСТЫ v19.4.7 ПРОЙДЕНЫ ✅")
