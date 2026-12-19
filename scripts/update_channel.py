#!/usr/bin/env python3
# Обновляет описание канала и текст оферты (пост №18): убирает данные самозанятой,
# описывает оплату переводом по реквизитам. Токен берётся с сервера по SSH.
import json
import os
import sys
import urllib.request

import paramiko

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


me = api("getMe")
bot_un = me["result"].get("username", "?")
print("bot: @" + bot_un)

CHANNEL = "@poleznye_gaidy"

NEW_DESC = (
    "📚 Полезные материалы: гайды, чек-листы, шаблоны и планы в PDF. "
    "Скачивание сразу после оплаты.\n\n"
    "Публичная оферта и тарифы — в закреплённом посте 👆\n"
    "Оплата переводом, выдача файлов через бота."
)

NEW_OFFERTA = (
    "📜 ПУБЛИЧНАЯ ОФЕРТА И ТАРИФЫ\n\n"
    f"Продавец: владелец канала @poleznye_gaidy\n"
    f"Контакт: бот @{bot_un}\n\n"
    "1. Предмет\n"
    "Продавец предлагает приобретать цифровые информационные продукты (гайды, чек-листы, "
    "шаблоны, планы) в формате PDF («Товары») через канал @poleznye_gaidy.\n\n"
    "2. Акцепт\n"
    "Оплата товара покупателем означает полное и безоговорочное принятие настоящей оферты.\n\n"
    "3. Цены и оплата\n"
    "3.1. Цена каждого товара указана в публикации товара.\n"
    "3.2. Оплата производится переводом по реквизитам, которые бот выдаёт после нажатия "
    "кнопки «Купить». Заказ считается оплаченным после фактического поступления средств.\n\n"
    "4. Выдача товара\n"
    "Файл направляется покупателю ботом автоматически после подтверждения оплаты. "
    "При технических сбоях — не позднее 1 рабочего дня с момента подтверждения.\n\n"
    "5. Возвраты\n"
    "Товар является цифровым продуктом и после получения файла возврату и обмену "
    "не подлежит (п. 4 ст. 26.1 Закона РФ «О защите прав потребителей»). "
    "Если файл не открылся или повреждён — напишите боту: вышлем повторно или вернём оплату.\n\n"
    "6. Реквизиты\n"
    "Реквизиты для оплаты выдаются ботом в чате при оформлении каждого заказа."
)

r1 = api("setChatDescription", chat_id=CHANNEL, description=NEW_DESC)
print("setChatDescription:", r1.get("ok"))

r2 = api("editMessageText", chat_id=CHANNEL, message_id=18, text=NEW_OFFERTA)
print("editMessageText #18:", r2.get("ok"))

# Проверка: читаем описание и оферту заново
info = api("getChat", chat_id=CHANNEL)
print("=== NEW DESCRIPTION ===")
print(info.get("result", {}).get("description", ""))
fwd = api("forwardMessage", chat_id=7109499454, from_chat_id=CHANNEL, message_id=18)
m = fwd.get("result", {})
print("=== NEW OFFERTA (первые 300 знаков) ===")
print((m.get("text") or "")[:300])
api("deleteMessage", chat_id=7109499454, message_id=m["message_id"])
full = m.get("text") or ""
bad = [w for w in ("Мешкова", "Елена", "самозанят", "246211330426", "Prodamus") if w in full]
print("Проверка на старые данные:", "ЧИСТО" if not bad else f"НАЙДЕНО: {bad}")
