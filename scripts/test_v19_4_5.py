# -*- coding: utf-8 -*-
"""Тест v19.4.5: пульт (личка → команды → ответы в личку) + живая витрина."""
import sys, json, types
sys.path.insert(0, "/tmp/vz1945/app")

import shop_ai

# --- витрина ---
vt = shop_ai.vitrina_text()
assert "t.me/x99999_mk_ai_75_bot?start=vit_ai" in vt, "нет живой ссылки ai"
assert "t.me/x99999_mk_ai_75_bot?start=vit_family" in vt
assert "t.me/x99999_mk_bot?" not in vt, "мёртвая ссылка в витрине"
assert "@x99999_mk_ai_75_bot" in vt and "@www5xxx_mk_75_bot" in vt
sec = shop_ai.section_reply("money")
assert "t.me/www5xxx_mk_75_bot?start=buy_36" in sec
print("витрина: разделы → t.me/x99999_mk_ai_75_bot?start=vit_*  OK")

# --- релей: пульт ---
import relay_standalone as R

sent, handled = [], []
R._tg_post = lambda m, p: (sent.append((m, p)), (True, None))[1]
R._handle = lambda txt: handled.append(txt)

def feed(text, uid=111):
    R._proc_private({"chat": {"id": uid, "type": "private"}, "text": text})

# мёртвые форматы покупателя — молчание
feed("/start buy_36"); feed("buy_36")
assert not sent and not handled, "покупатель не должен трогать пульт"

# /start — закрепление пульта + клавиатура
feed("/start")
assert handled == [] and len(sent) == 1, "start должен дать клавиатуру"
m, p = sent[0]
assert p["chat_id"] == 111 and "ПУЛЬТ" in p["text"]
kb = json.loads(p["reply_markup"])
btns = [b for row in kb["keyboard"] for b in row]
assert {"text": "📊 ОТЧЁТ"} in btns and kb["is_persistent"]
print("пульт: /start закрепил чат 111, кнопок:", len(btns))

# кнопки → команды; ответы уходят В ЛИЧКУ пульта
for btn, cmd in [("📊 ОТЧЁТ", "#relay report"), ("⚙️ СОСТОЯНИЕ", "#relay state"),
                 ("🖥 САЙТ", "#relay sitestatus"), ("📌 ПЛОЩАДКИ", "#relay placed"),
                 ("🌐 РЕСУРСЫ", "#relay sites"), ("🛍 ТОВАРЫ", "#relay goods"),
                 ("📣 VK", "#relay vkstatus"), ("🛰 СКАУТ", "#relay scout"),
                 ("💬 КОНСУЛЬТАНТЫ", "#relay shopai"), ("🏪 ВИТРИНА", "#relay vitrina"),
                 ("🚀 АВТОПИЛОТ", "#relay auto"), ("❓ КОМАНДЫ", "#relay help"),
                 ("⏹ СТОП", "#relay stop")]:
    feed(btn)
    assert handled[-1] == cmd, (btn, handled[-1])
print("пульт: 13 кнопок → команды  OK")

# текст: слова, слэши, полный формат
feed("отчёт");      assert handled[-1] == "#relay report"
feed("/report");    assert handled[-1] == "#relay report"
feed("статус");     assert handled[-1] == "#relay state"
feed("витрина");    assert handled[-1] == "#relay vitrina"
feed("#relay REPORT"); assert handled[-1] == "#relay REPORT"
feed("#relay LIMIT 2 10"); assert handled[-1] == "#relay LIMIT 2 10"
feed("привет, какая погода?"); assert handled[-1] == "#relay LIMIT 2 10"  # молчание
print("пульт: текст/слэши/#relay/незнакомое  OK")

# чужой чат — не пульт
before = len(handled)
feed("REPORT", uid=999)
assert len(handled) == before, "чужой не должен управлять"
print("пульт: чужой чат отбит  OK")

# команда из канала возвращает ответы в канал
R._PULT_CHAT["id"] = 111
R._proc_channel_post(1, "#relay HELP", None)
assert R._PULT_CHAT["id"] is None and handled[-1] == "#relay HELP"
R._send("проверка маршрута")
m, p = sent[-1]
assert p["chat_id"] == "@poleznye_gaidy", p["chat_id"]
print("маршрут: канал-команда → ответы в канал  OK")

# REPORT-текст (с заглушками сети)
R._vk_call = lambda *a, **k: {}
class _SD:
    def get_setting(self, k): return None
R._db = lambda: _SD()
R.shop_ai = shop_ai
R._sc_load = lambda n, d: {} if n != "sites" else {"doska.ru": {"status": "ready"}}
R._scfg = lambda: {"per_site_day": 2, "total_day": 12, "auto": False}
R._uapi_token = lambda: "x"
class _SA:
    _threads_started = {"vk": True, "tg2": True}
    _stop = {"vk": False, "tg2": False}
    UAPI_DEFAULT_TOKEN = "x"
    @staticmethod
    def _uapi_req(base, tok, meth, path): return []
    UAPI_DEFAULT = 1
R.shop_ai = _SA
R._counters = lambda: {"total": 3}
R._images_count = lambda: 9
R._site_counts = lambda: "board 9"
rep = R._report_text()
assert "ПОЛНЫЙ ОТЧЁТ" in rep and "РЕСУРСЫ СКАУТА" in rep
print("REPORT: текст собирается  OK")
print("ВСЁ OK")
