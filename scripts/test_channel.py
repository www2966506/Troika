# -*- coding: utf-8 -*-
"""Тест публикации в канал: запускается из каталога troika-agent.
Отправляет пост ровно тем же способом, каким агент публикует продукты."""
import sys

sys.path.insert(0, "app")

import db  # noqa: E402
import publisher  # noqa: E402

db.init_db()

channel = db.get_setting("tg_channel")
print("Канал из БД:", channel or "(пусто!)")
print("tg_ready:", publisher.tg_ready())

POST = (
    "✅ <b>Канал подключён</b>\n\n"
    "Это техническая проверка: бот «ТРОЙКИ» умеет публиковать посты здесь.\n\n"
    "Скоро в этом канале появятся полезные материалы — гайды, чек-листы "
    "и шаблоны по цене чашки кофе ☕"
)

try:
    msg_id = publisher.send_message(POST)
    print("Пост отправлен! message_id =", msg_id)
    db.log("Система", "Тест канала пройден: тестовый пост опубликован в "
                      f"{channel} (message_id {msg_id}).")
    print("Запись в журнал добавлена.")
except Exception as e:  # noqa: BLE001
    print("ОШИБКА:", e)
    db.log("Система", f"Тест канала НЕ прошёл: {str(e)[:200]}", "error")
    sys.exit(1)
