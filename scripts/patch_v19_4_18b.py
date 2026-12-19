# -*- coding: utf-8 -*-
"""Добивка 4.18b: _flush_outbox — доставка очереди только админу (не в канал)."""
P = "/tmp/v19418/app/relay_standalone.py"
src = open(P, encoding="utf-8").read()
old = '''            rest = []
            sent_any = False
            for item in ob[-20:]:
                ts, txt = item
                ok, _err = _tg_post("sendMessage",
                                    {"chat_id": CHANNEL, "text": txt[:3900]})'''
new = '''            chat = _PULT_CHAT.get("id") or _admin_chat()
            if not chat:
                return      # v19.4.18: некуда доставлять — ждём привязки пульта
            rest = []
            sent_any = False
            for item in ob[-20:]:
                ts, txt = item
                ok, _err = _tg_post("sendMessage",
                                    {"chat_id": chat, "text": txt[:3900]})'''
assert src.count(old) == 1, f"якорей: {src.count(old)}"
src = src.replace(old, new, 1)
open(P, "w", encoding="utf-8").write(src)
print("✅ _flush_outbox: очередь уходит только пульту/админу")
