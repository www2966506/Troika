# -*- coding: utf-8 -*-
"""Диагностика Telegram-бота Тройки: getMe + getWebhookInfo (только чтение).
Токен не печатается. getUpdates НЕ вызываем, чтобы не создать конфликт опроса."""
import json
import sqlite3
import urllib.request

con = sqlite3.connect('/home/z/my-project/download/troika-agent/troika.db')
token = con.execute("SELECT value FROM settings WHERE key='tg_bot_token'").fetchone()[0]
con.close()

def call(method):
    url = f"https://api.telegram.org/bot{token}/{method}"
    try:
        with urllib.request.urlopen(url, timeout=20) as r:
            return json.load(r)
    except Exception as e:
        return {"ok": False, "description": str(e)}

me = call("getMe")
if me.get("ok"):
    u = me["result"]
    print("Бот по токену: @%s | имя: %s | id=%s" % (u.get("username"), u.get("first_name"), u.get("id")))
else:
    print("getMe ОШИБКА:", me.get("description"))

wh = call("getWebhookInfo")
if wh.get("ok"):
    w = wh["result"]
    print("webhook url:", repr(w.get("url")) or "(пусто — режим опроса, это норма)")
    print("сообщений в очереди (pending_update_count):", w.get("pending_update_count"))
    if w.get("last_error_message"):
        print("ПОСЛЕДНЯЯ ОШИБКА TELEGRAM:", w.get("last_error_date"), "|", w.get("last_error_message"))
else:
    print("getWebhookInfo ОШИБКА:", wh.get("description"))
