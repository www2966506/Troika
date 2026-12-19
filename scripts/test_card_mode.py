# -*- coding: utf-8 -*-
"""Оффлайн-тест режима оплаты 'перевод на карту' в агенте ТРОЙКА.
Гоняется на КОПИИ проекта в /tmp/troika-test: публикация -> заказ -> «Я оплатил»
-> подтверждение админом -> выдача файла -> отклонение."""
import os
import shutil
import sys

SRC = "/home/z/my-project/troika-agent"
DST = "/tmp/troika-test"

if os.path.exists(DST):
    shutil.rmtree(DST)
shutil.copytree(SRC, DST, ignore=shutil.ignore_patterns("__pycache__", "venv"))

sys.path.insert(0, os.path.join(DST, "app"))

import db          # noqa: E402
import publisher   # noqa: E402
import tgbot       # noqa: E402

# --- перехватываем весь исходящий трафик ---
sent = []          # (chat_id, text, kb) из tgbot._send
posts = []         # тексты постов в канал
docs = []          # (chat_id, file_path)

publisher.send_message = lambda text: posts.append(text) or 777
publisher.bot_username = lambda: "www5xxx_mk_75_bot"
publisher.send_document_to = lambda chat_id, fp, caption="": docs.append((chat_id, fp)) or 555
tgbot._send = lambda chat_id, text, kb=None: sent.append((chat_id, text, kb)) or None

ADMIN = 7109499454
BUYER = 555001

db.set_setting("payment_provider", "card")
db.set_setting("pay_card_number", "2202200612345678")
db.set_setting("pay_card_holder", "Елена М.")
db.set_setting("pay_card_bank", "Сбер")
db.set_setting("admin_chat_id", str(ADMIN))

PDF = "products/чек-лист-ревизия-семейного-бюджета-за-один-вечер.pdf"
pid = db.add_product({"title": "Тестовый гайд", "subtitle": "подзаголовок",
                      "description": "Описание тестового продукта", "price_rub": 390,
                      "status": "approved", "file_path": PDF, "tg_post": ""})

# --- 1. публикация в режиме card ---
p = db.product_by_id(pid)
assert publisher.publish(p) is True, "publish() должен вернуть True"
assert "t.me/www5xxx_mk_75_bot?start=buy_" in posts[-1], "в посте нет ссылки-приглашения в бота"
assert "переводом на карту" in posts[-1], "в посте нет пояснения про карту"
p = db.product_by_id(pid)
assert p["status"] == "published", "продукт не перешёл в published"
sale_pub = [s for s in db.sales() if int(s["product_id"] or 0) == pid][0]
assert sale_pub["payment_id"].startswith("card-"), "платёж не в карточном режиме"
print("1. Публикация в card-режиме: OK")

# --- 2. покупатель жмёт «Купить» ---
tgbot._buyer_buy(BUYER, str(pid))
chat, text, kb = sent[-1]
assert chat == BUYER and "2202200612345678" in text and "Код заказа" in text
payment_id = kb["inline_keyboard"][0][0]["callback_data"].split(":", 1)[1]
assert payment_id.startswith("card-"), "нет callback_data paid:"
assert str(db.get_setting(f"delivery_chat_{payment_id}")) == str(BUYER)
print("2. Заказ с реквизитами и кодом: OK")

# --- 3. «Я оплатил» -> заявка админу ---
tgbot._buyer_paid(BUYER, payment_id)
chat, text, kb2 = sent[-1]
assert chat == ADMIN and "Заказ на проверку" in text
acts = {b["text"]: b["callback_data"] for row in kb2["inline_keyboard"] for b in row}
assert "ok:" in acts.get("✅ Подтвердить", "") and "no:" in acts.get("✖️ Отклонить", "")
print("3. Уведомление админу с кнопками: OK")

# --- 4. подтверждение -> продажа + выдача файла ---
tgbot._admin_review(ADMIN, "ok", payment_id)
sale = next(s for s in db.sales() if s["payment_id"] == payment_id)
assert sale["status"] == "succeeded" and sale["paid_at"], "продажа не стала succeeded"
assert docs and docs[-1][0] == BUYER, "файл не отправлен покупателю"
assert docs[-1][1].endswith(PDF), "отправлен не тот файл"
assert any(c == BUYER and "подтвердили" in t for c, t, _ in sent), "покупателю нет подтверждения"
print("4. Подтверждение и автовыдача файла: OK")

# --- 5. повторное нажатие после выдачи (чужой/повтор) ---
n_before = len(sent)
tgbot._buyer_paid(BUYER, payment_id)   # delivery_chat очищен -> тихий выход
assert len(sent) == n_before, "повторное «Я оплатил» не отброшено"
print("5. Повторное «Я оплатил» отброшено: OK")

# --- 6. отказ админа ---
tgbot._buyer_buy(BUYER, str(pid))
_, _, kb3 = sent[-1]
pid2 = kb3["inline_keyboard"][0][0]["callback_data"].split(":", 1)[1]
tgbot._buyer_paid(BUYER, pid2)
tgbot._admin_review(ADMIN, "no", pid2)
sale2 = next(s for s in db.sales() if s["payment_id"] == pid2)
assert sale2["status"] == "canceled", "отказ не записан"
assert any(c == BUYER and "не нашли" in t for c, t, _ in sent), "покупателю нет пояснения при отказе"
print("6. Отказ с пояснением покупателю: OK")

# --- 7. /status показывает карточный режим ---
status = tgbot._status_text()
assert "перевод на карту •5678" in status, "в /status нет карточного режима"
print("7. /status: OK")

st = db.stats()
print(f"Итог: продаж {st['sales']} на {st['revenue']:.0f} ₽, в ожидании {st['pending_payments']}")
print("ALL PASS")
