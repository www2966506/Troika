# -*- coding: utf-8 -*-
"""Тест исходящей связи: бот отправляет одно короткое сообщение админу (7109499454).
Токен не печатается. Печатаем только результат Telegram API."""
import json
import sqlite3
import urllib.request

con = sqlite3.connect('/home/z/my-project/download/troika-agent/troika.db')
token = con.execute("SELECT value FROM settings WHERE key='tg_bot_token'").fetchone()[0]
con.close()

payload = {
    "chat_id": 7109499454,
    "text": "🔧 Тест связи от диагностики Тройки.\n\n"
            "Если вы видите это сообщение — значит бот МОЖЕТ писать вам, канал связи работает.\n\n"
            "Теперь напишите боту в этот чат команду /products — и посмотрите, ответит ли он.",
    "parse_mode": "HTML",
    "disable_web_page_preview": True,
}
req = urllib.request.Request(
    f"https://api.telegram.org/bot{token}/sendMessage",
    data=json.dumps(payload).encode(),
    headers={"Content-Type": "application/json"},
)
try:
    with urllib.request.urlopen(req, timeout=20) as r:
        res = json.load(r)
    print("Telegram ответил ok:", res.get("ok"))
    if res.get("ok"):
        m = res["result"]
        print("Сообщение доставлено в чат", m["chat"]["id"], "| message_id:", m["message_id"], "| дата:", m["date"])
    else:
        print("КОД ОШИБКИ:", res.get("error_code"), "|", res.get("description"))
except Exception as e:
    print("Сетевая ошибка:", str(e)[:200])
