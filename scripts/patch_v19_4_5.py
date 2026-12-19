# -*- coding: utf-8 -*-
"""Патч v19.4.5: 1) витрина — живые ссылки консультанта @x99999_mk_ai_75_bot;
2) ПУЛЬТ — кнопки и команды прямо в личке бота-пульта."""
R = "/tmp/v1945/app/relay_standalone.py"
S = "/tmp/v1945/app/shop_ai.py"

# ---------- 1. shop_ai.py: мёртвый юзернейм → реальный ----------
s = open(S, encoding="utf-8").read()
reps = [
    ('CONSULTANT_BOT = "t.me/x99999_mk_bot"',
     'CONSULTANT_BOT = "t.me/x99999_mk_ai_75_bot"'),
    ('"💬 Спросить ИИ-консультанта о товарах: @x99999_mk_bot")',
     '"💬 Спросить ИИ-консультанта о товарах: @x99999_mk_ai_75_bot")'),
    ('log("#relay> 💬 SHOPAI TG-консультант запущен (@x99999_mk_bot)")',
     'log("#relay> 💬 SHOPAI TG-консультант запущен (@x99999_mk_ai_75_bot)")'),
    ('rep.append("TG-консультант @x99999_mk_bot: ✅")',
     'rep.append("TG-консультант @x99999_mk_ai_75_bot: ✅")'),
]
for old, new in reps:
    assert old in s, "shop_ai: не найдено: " + old
    s = s.replace(old, new, 1)
assert "x99999_mk_bot" not in s.replace("x99999_mk_ai_75_bot", "").replace("www5xxx_mk_75_bot", ""), \
    "shop_ai: остались мёртвые ссылки"
open(S, "w", encoding="utf-8").write(s)
print("shop_ai.py: CONSULTANT_BOT и подписи исправлены")

# ---------- 2. relay_standalone.py: ПУЛЬТ ----------
t = open(R, encoding="utf-8").read()

# 2a. блок пульта перед «отправка в канал»
anchor = "# ---------------- отправка в канал ----------------"
assert anchor in t, "якорь отправки не найден"
PULT = '''# ---------------- v19.4.5: ПУЛЬТ (личка бота-пульта) ----------------
# Команды теперь работают и в личке бота: кнопки-клавиатура или текст
# («ОТЧЁТ», «/report», «#relay REPORT …»). Ответ уходит туда, откуда пришла
# команда: из лички — в личку, из канала — в канал (как раньше).
_PULT_FILE = os.path.join(WORK, "pult_admin.json")
_PULT_CHAT = {"id": None}   # чат для ответов (личка пульта)
_PULT_ROWS = [
    ["📊 ОТЧЁТ", "⚙️ СОСТОЯНИЕ"],
    ["🖥 САЙТ", "📌 ПЛОЩАДКИ", "🌐 РЕСУРСЫ"],
    ["🛍 ТОВАРЫ", "📣 VK", "🛰 СКАУТ"],
    ["💬 КОНСУЛЬТАНТЫ", "🏪 ВИТРИНА", "🚀 АВТОПИЛОТ"],
    ["❓ КОМАНДЫ", "⏹ СТОП"],
]
_PULT_BTN2CMD = {
    "ОТЧЁТ": "report", "ОТЧЕТ": "report", "REPORT": "report",
    "СОСТОЯНИЕ": "state", "СТАТУС": "state", "STATE": "state",
    "САЙТ": "sitestatus", "SITESTATUS": "sitestatus",
    "ПЛОЩАДКИ": "placed", "PLACED": "placed",
    "РЕСУРСЫ": "sites", "SITES": "sites",
    "ТОВАРЫ": "goods", "GOODS": "goods",
    "VK": "vkstatus", "VKSTATUS": "vkstatus",
    "СКАУТ": "scout", "SCOUT": "scout",
    "КОНСУЛЬТАНТЫ": "shopai", "SHOPAI": "shopai", "SHOPSTOP": "shopstop",
    "ВИТРИНА": "vitrina", "VITRINA": "vitrina",
    "АВТОПИЛОТ": "auto", "AUTO": "auto",
    "КОМАНДЫ": "help", "HELP": "help",
    "СТОП": "stop", "STOP": "stop",
    "ПУЛЬТ": "@pult", "МЕНЮ": "@pult",
}


def _pult_admin():
    """ID чата, закреплённого за пультом (кто первым нажал «ПУЛЬТ»)."""
    try:
        j = json.load(open(_PULT_FILE, encoding="utf-8"))
        return int(j.get("id") or 0)
    except Exception:
        return 0


def _pult_claim(chat_id):
    """Первое обращение закрепляет пульт; дальше — только владелец."""
    cur = _pult_admin()
    if cur:
        return cur == int(chat_id)
    json.dump({"id": int(chat_id), "since": time.strftime("%d.%m.%Y %H:%M")},
              open(_PULT_FILE, "w", encoding="utf-8"), ensure_ascii=False)
    return True


def _pult_send(chat_id, text):
    """Клавиатура пульта + текст прямо в личку."""
    kb = {"keyboard": [[{"text": w} for w in row] for row in _PULT_ROWS],
          "resize_keyboard": True, "is_persistent": True,
          "input_field_placeholder": "ОТЧЁТ / REPORT / #relay …"}
    _tg_post("sendMessage", {"chat_id": chat_id, "text": text[:3900],
                             "reply_markup": json.dumps(kb, ensure_ascii=False)})


def _pult_cmd(txt):
    """Текст из лички → команда релея. None — не команда (молчим).
    Мёртвые форматы покупок (buy_…) игнорируем всегда и первыми."""
    low = (txt or "").strip().lower()
    if not low or low.startswith("buy_") or low.startswith("/start buy"):
        return None
    if low.startswith("#relay"):
        return ("raw", txt.strip()[6:].strip())
    if low in ("пульт", "меню", "/пульт", "/меню", "start", "/start"):
        return "@start"
    word = re.sub(r"[^0-9a-zа-яё]+", " ", low).split()
    word = word[0] if word else ""
    word = word.replace("ё", "ё")
    cmd = _PULT_BTN2CMD.get(word.upper())
    if not cmd:
        # кнопка целиком (с эмодзи): берём самое длинное слово строки
        up = re.sub(r"[^0-9A-ZА-ЯЁ]+", " ", txt.strip().upper()).split()
        for w in sorted(up, key=len, reverse=True):
            if w in _PULT_BTN2CMD:
                return _PULT_BTN2CMD[w]
    return cmd


def _proc_private(msg):
    """Команда из лички бота-пульта: закрепление, клавиатура, запуск."""
    chat = msg.get("chat") or {}
    chat_id = chat.get("id")
    txt = (msg.get("text") or "").strip()
    if not chat_id or not txt:
        return
    low = txt.lower()
    if low.startswith("buy_") or low.startswith("/start buy"):
        return                      # это покупатель магазина — не мешаем
    admin = _pult_admin()
    if admin and admin != int(chat_id):
        return                      # пишут не с пульта
    c = _pult_cmd(txt)
    if not c:
        return                      # незнакомый текст — молчим
    if c == "@start":
        if _pult_claim(chat_id) or admin == int(chat_id):
            _PULT_CHAT["id"] = int(chat_id)
            _pult_send(chat_id,
                       "🎛 ПУЛЬТ «ТРОЙКА» готов. Жми кнопку внизу — или пиши слово "
                       "(ОТЧЁТ, СТАТУС, САЙТ…). Полный формат тоже работает: "
                       "#relay REPORT, #relay STATE, #relay HELP.")
        return
    if not _pult_claim(chat_id):
        return
    _PULT_CHAT["id"] = int(chat_id)   # ответы команды идут в личку пульта
    full = "#relay " + (c[1] if isinstance(c, tuple) else c)
    try:
        _handle(full)
    except Exception as e:
        _send("#relay> ошибка команды: " + str(e)[:160])


''' + anchor
t = t.replace(anchor, PULT, 1)

# 2b. _send: ответы идут в пульт, если команда пришла оттуда
old_send = 'def _send(text):\n    """Отправка техпереписки: личка админа; при сбое — канал; при полном сбое — очередь."""\n    chat = _admin_chat() or CHANNEL'
assert old_send in t, "якорь _send не найден"
t = t.replace(old_send,
              'def _send(text):\n    """Отправка техпереписки: пульт (личка) → админ из БД → канал; при полном сбое — очередь."""\n    chat = _PULT_CHAT.get("id") or _admin_chat() or CHANNEL', 1)

# 2c. getUpdates: обрабатываем и личные сообщения (пульт)
old_poll = '''        for u in ups:
            cp = u.get("channel_post") or u.get("edited_channel_post") or {}
            if not cp:
                continue'''
assert old_poll in t, "якорь getUpdates не найден"
new_poll = '''        for u in ups:
            cp = u.get("channel_post") or u.get("edited_channel_post") or {}
            if not cp:
                pm = u.get("message") or u.get("edited_message") or {}
                if (pm.get("chat") or {}).get("type") == "private":
                    try:
                        _proc_private(pm)
                    except Exception:
                        pass
                continue'''
t = t.replace(old_poll, new_poll, 1)

# 2d. команда из канала сбрасывает «отвечать в личку»
old_proc = "        if text.startswith(\"#relay \"):\n            try:\n                _handle(text)"
cnt = t.count(old_proc)
assert cnt == 2, "ожидались 2 места входа команд, найдено %d" % cnt
t = t.replace(old_proc,
              "        if text.startswith(\"#relay \"):\n            _PULT_CHAT[\"id\"] = None   # команда из канала — ответы в канал\n            try:\n                _handle(text)")

# 2e. help: строка про пульт
old_help = '"REPORT — ПОЛНЫЙ отчёт: VK, сайт, консультанты, площадки, публикации\\n"'
assert old_help in t, "якорь help не найден"
t = t.replace(old_help,
              '"REPORT — ПОЛНЫЙ отчёт: VK, сайт, консультанты, площадки, публикации\\n"\n'
              '            "ПУЛЬТ — в личке бота: кнопки ОТЧЁТ/САЙТ/ПЛОЩАДКИ… или просто слово\\n"', 1)

open(R, "w", encoding="utf-8").write(t)
print("relay_standalone.py: ПУЛЬТ + личка + перенаправление ответов готовы")
