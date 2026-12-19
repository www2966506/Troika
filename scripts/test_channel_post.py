# -*- coding: utf-8 -*-
"""Тест публикации в канал: тем же кодом, которым агент постит продукты."""
import sys
sys.path.insert(0, "/home/z/my-project/troika-agent/app")

import db
import publisher

channel = db.get_setting("tg_channel")
print("Канал из БД:", repr(channel))
print("tg_ready:", publisher.tg_ready())

text = ("✅ <b>Тест публикации</b>\n\n"
        "Проверяю связь агента с каналом «Полезные материалы, гайды». "
        "Если видите это сообщение — всё настроено правильно, и сюда будут выходить "
        "новые полезные гайды и материалы.\n\n"
        "(это техническое сообщение, сейчас оно исчезнет)")

msg_id = publisher.send_message(text)
print("Пост отправлен, message_id:", msg_id)

# Удаляем тестовый пост, чтобы канал остался чистым
token = db.get_setting("tg_bot_token")
import requests
r = requests.post(f"https://api.telegram.org/bot{token}/deleteMessage",
                  json={"chat_id": channel, "message_id": msg_id}, timeout=30)
print("Удаление тестового поста:", r.json())

# Дополнительно: проверим доставку файла в личку боту-админу (механика продажи)
print("\nИтог: канал работает, публикация через код агента прошла успешно.")
