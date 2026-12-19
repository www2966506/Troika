#!/usr/bin/env python3
# Сканирует последние посты канала на старые упоминания (Елена/самозанятость/Prodamus/СБП).
import json
import os
import urllib.request

import paramiko

PASS = os.environ.get("VPS_PASS", "")
cli = paramiko.SSHClient()
cli.set_missing_host_key_policy(paramiko.AutoAddPolicy())
cli.connect("170.168.10.185", username="root", password=PASS,
            timeout=25, banner_timeout=25, auth_timeout=25,
            look_for_keys=False, allow_agent=False)
_, out, _ = cli.exec_command(
    "cd /root/troika-agent && ./venv/bin/python -c "
    "\"import sys;sys.path.insert(0,'app');import db;print(db.get_setting('tg_bot_token'))\"",
    timeout=60,
)
token = out.read().decode().strip()
cli.close()

ADMIN = 7109499454
CHANNEL = "@poleznye_gaidy"
KEYS = ("Мешкова", "Елена", "мешкова", "самозанят", "Самозанят", "246211330426",
        "Prodamus", "prodamus", "СБП", "картой")


def api(method, **params):
    req = urllib.request.Request(
        f"https://api.telegram.org/bot{token}/{method}",
        data=json.dumps(params).encode(),
        headers={"Content-Type": "application/json"},
    )
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.loads(r.read().decode())


for mid in range(1, 45):
    try:
        fwd = api("forwardMessage", chat_id=ADMIN, from_chat_id=CHANNEL, message_id=mid)
    except Exception:
        continue
    m = fwd.get("result", {})
    text = (m.get("text") or m.get("caption") or "").strip()
    try:
        api("deleteMessage", chat_id=ADMIN, message_id=m["message_id"])
    except Exception:
        pass
    if not text:
        continue
    hits = sorted({k for k in KEYS if k in text})
    first = text.splitlines()[0][:60]
    if hits:
        print(f"[{mid}] {first}  <<< {hits}")
    else:
        print(f"[{mid}] {first}")
print("scan done")
