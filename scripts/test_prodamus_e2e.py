# -*- coding: utf-8 -*-
"""E2E-тест webhook Prodamus: подписанный запрос -> продажа -> доставка."""
import hashlib
import hmac
import json
import os
import sys

sys.path.insert(0, "/home/z/my-project/troika-agent/app")
os.makedirs("/tmp/troika-e2e", exist_ok=True)

import db  # noqa: E402
# ВАЖНО: DB_PATH строится от расположения db.py, поэтому переназначаем вручную,
# иначе тест запишет мусор в боевую базу!
db.DB_PATH = "/tmp/troika-e2e/troika.db"
db._conn = None
db.init_db()
SECRET = "e2e_secret_123"
db.set_setting("prodamus_secret", SECRET)
db.set_setting("tg_bot_token", "9195823571:TEST")
db.set_setting("tg_channel", "@test")
db.set_setting("owner_notify", "0")

# продукт + незавершённая продажа
pid = db.add_product({"title": "Гайд «Тест E2E»", "subtitle": "s", "description": "d",
                      "price_rub": 290, "file_path": "", "tg_post": ""})
order_id = f"troika-{pid}-abc123"
db.add_sale(pid, order_id, 290.0)

# подписанный webhook от Prodamus
form = {
    "order_id": order_id, "sum": "290", "payment_status": "success",
    "customer_email": "buyer@mail.ru", "payment_date": "2026-11-05 12:00:00",
    "products[0][name]": "Гайд «Тест E2E»", "products[0][price]": "290",
    "products[0][quantity]": "1",
}
sign = publisher_sign = None
import publisher  # noqa: E402
sign = publisher._prodamus_sign(publisher._prodamus_php2dict(form), SECRET)

from fastapi.testclient import TestClient  # noqa: E402
import server  # noqa: E402
client = TestClient(server.app)

# 1. Подделка (неверная подпись) -> 403
r = client.post("/api/pay/prodamus", data=form, headers={"Sign": "deadbeef"})
assert r.status_code == 403, f"подделка не отклонена: {r.status_code}"
print("1. Поддельный webhook отклонён (403) ✓")

# 2. Правильная подпись -> 200, продажа стала succeeded
r = client.post("/api/pay/prodamus", data=form, headers={"Sign": sign})
assert r.status_code == 200, r.text
sales = db.sales()
assert sales[0]["status"] == "succeeded", sales[0]
print("2. Валидный webhook принят, продажа помечена succeeded ✓")

# 3. Повторный webhook не дублирует событие
r = client.post("/api/pay/prodamus", data=form, headers={"Sign": sign})
assert r.status_code == 200
assert len([s for s in db.sales() if s["payment_id"] == order_id]) == 1
print("3. Повторный webhook идемпотентен ✓")

print("\nE2E WEBHOOK ПРОЙДЕН")
