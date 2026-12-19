# -*- coding: utf-8 -*-
"""Пульт релея Тройки: отправка команды в канал и чтение последних постов.
Токен не печатается. Использование:
  python relay_cmd.py send PING            -> шлёт "#relay PING" в канал
  python relay_cmd.py read [N]             -> последние N постов канала (по умолч. 6)
"""
import json
import re
import sqlite3
import sys
import urllib.request

DB = "/home/z/my-project/download/troika-agent/troika.db"
CHANNEL = "@poleznye_gaidy"
UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"}


def _token():
    con = sqlite3.connect(DB)
    tok = con.execute(
        "SELECT value FROM settings WHERE key='tg_bot_token'").fetchone()[0]
    con.close()
    return tok


def send(text):
    tok = _token()
    req = urllib.request.Request(
        f"https://api.telegram.org/bot{tok}/sendMessage",
        data=json.dumps({"chat_id": CHANNEL, "text": text}).encode(),
        headers={"Content-Type": "application/json", **UA})
    with urllib.request.urlopen(req, timeout=30) as r:
        ok = json.load(r).get("ok", False)
    print("отправлено ✅" if ok else "ошибка отправки ❌")


def read(n=6):
    url = f"https://t.me/s/{CHANNEL.lstrip('@')}"
    with urllib.request.urlopen(urllib.request.Request(url, headers=UA),
                                timeout=30) as r:
        html = r.read().decode("utf-8", "replace")
    posts = []
    for m in re.finditer(
            r'class="tgme_widget_message_text js-message_text"[^>]*>(.*?)</div>',
            html, re.S):
        t = re.sub(r"<br/?>", "\n", m.group(1))
        t = re.sub(r"<[^>]+>", "", t)
        t = t.replace("&quot;", '"').replace("&amp;", "&")
        t = t.replace("&lt;", "<").replace("&gt;", ">").replace("&nbsp;", " ")
        posts.append(t.strip())
    for t in posts[-int(n):]:
        print("—" * 40)
        print(t[:1200])
    if not posts:
        print("постов не найдено (превью канала пусто?)")


if __name__ == "__main__":
    mode = sys.argv[1] if len(sys.argv) > 1 else "read"
    if mode == "send":
        send("#relay " + " ".join(sys.argv[2:]))
    else:
        read(sys.argv[2] if len(sys.argv) > 2 else 6)
