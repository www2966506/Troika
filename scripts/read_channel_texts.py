#!/usr/bin/env python3
# Читает описание канала и текст оферты (пост №18) через бота.
# Токен берётся с сервера пользователя по SSH (в файл не сохраняется).
import json
import sys
import urllib.request

sys.path.insert(0, "/home/z/my-project/scripts")
import paramiko  # noqa: E402

import os  # noqa: E402

PASS = os.environ.get("VPS_PASS", "")
if not PASS:
    print("ERROR: VPS_PASS not set")
    sys.exit(2)

cli = paramiko.SSHClient()
cli.set_missing_host_key_policy(paramiko.AutoAddPolicy())
cli.connect("170.168.10.185", username="root", password=PASS,
            timeout=25, banner_timeout=25, auth_timeout=25,
            look_for_keys=False, allow_agent=False)
_, out, err = cli.exec_command(
    "cd /root/troika-agent && ./venv/bin/python -c "
    "\"import sys;sys.path.insert(0,'app');import db;print(db.get_setting('tg_bot_token'))\"",
    timeout=60,
)
token = out.read().decode().strip()
e = err.read().decode().strip()
cli.close()
if not token:
    print("ERROR: token not read:", e)
    sys.exit(2)


def api(method: str, **params):
    req = urllib.request.Request(
        f"https://api.telegram.org/bot{token}/{method}",
        data=json.dumps(params).encode(),
        headers={"Content-Type": "application/json"},
    )
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.loads(r.read().decode())


CHANNEL = "@poleznye_gaidy"
ADMIN = 7109499454

info = api("getChat", chat_id=CHANNEL)
desc = info.get("result", {}).get("description", "")
print("=== DESCRIPTION CHANNEL ===")
print(desc)
print("=== END DESCRIPTION ===")

fwd = api("forwardMessage", chat_id=ADMIN, from_chat_id=CHANNEL, message_id=18)
msg = fwd.get("result", {})
text = msg.get("text") or msg.get("caption") or ""
print("=== OFFERTA #18 ===")
print(text)
print("=== END OFFERTA ===")
api("deleteMessage", chat_id=ADMIN, message_id=msg["message_id"])
print("forward-copy deleted OK")
