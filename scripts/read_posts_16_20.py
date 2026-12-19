#!/usr/bin/env python3
# Читает полные тексты постов 16 и 20.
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


def api(method, **params):
    req = urllib.request.Request(
        f"https://api.telegram.org/bot{token}/{method}",
        data=json.dumps(params).encode(),
        headers={"Content-Type": "application/json"},
    )
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.loads(r.read().decode())


for mid in (16, 20):
    fwd = api("forwardMessage", chat_id=ADMIN, from_chat_id=CHANNEL, message_id=mid)
    m = fwd.get("result", {})
    print(f"===== POST {mid} =====")
    print(m.get("text") or m.get("caption") or "(нет текста)")
    api("deleteMessage", chat_id=ADMIN, message_id=m["message_id"])
print("done")
