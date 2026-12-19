#!/usr/bin/env python3
# 1) Правит фразу про оплату в постах 16 и 20 (перевод по реквизитам вместо карты/СБП).
# 2) Удаляет технические тестовые посты 3-15.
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

CHANNEL = "@poleznye_gaidy"
ADMIN = 7109499454


def api(method, **params):
    req = urllib.request.Request(
        f"https://api.telegram.org/bot{token}/{method}",
        data=json.dumps(params).encode(),
        headers={"Content-Type": "application/json"},
    )
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.loads(r.read().decode())


def get_text(mid):
    m = api("forwardMessage", chat_id=ADMIN, from_chat_id=CHANNEL, message_id=mid)["result"]
    api("deleteMessage", chat_id=ADMIN, message_id=m["message_id"])
    return m.get("text") or m.get("caption") or ""


# --- пост 16 ---
t16 = get_text(16)
n16 = t16.replace(
    "Каждый материал — готовый PDF. Оплата картой в пару кликов, файл приходит ботом сразу после покупки.",
    "Каждый материал — готовый PDF. Оплата переводом по реквизитам (бот пришлёт их после кнопки "
    "«Купить»), файл приходит автоматически после подтверждения оплаты.",
)
if n16 != t16:
    print("post16 edit:", api("editMessageText", chat_id=CHANNEL, message_id=16, text=n16).get("ok"))
else:
    print("post16: фраза не найдена, не менял")

# --- пост 20 ---
t20 = get_text(20)
n20 = t20.replace(
    "✅ Оплата картой или СБП в пару кликов",
    "✅ Оплата переводом по реквизитам — бот выдаст их после кнопки «Купить»",
).replace(
    "✅ PDF-файл приходит ботом сразу после оплаты",
    "✅ PDF-файл приходит ботом сразу после подтверждения оплаты",
)
if n20 != t20:
    print("post20 edit:", api("editMessageText", chat_id=CHANNEL, message_id=20, text=n20).get("ok"))
else:
    print("post20: фраза не найдена, не менял")

# --- удаление тестовых постов ---
for mid in (3, 4, 5, 6, 7, 8, 9, 10, 11, 13, 14, 15):
    try:
        ok = api("deleteMessage", chat_id=CHANNEL, message_id=mid).get("ok")
    except Exception as ex:
        ok = f"skip ({ex})"
    print(f"delete {mid}: {ok}")

print("done")
