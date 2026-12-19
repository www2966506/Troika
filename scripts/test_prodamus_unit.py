# -*- coding: utf-8 -*-
"""Юнит-тест: подпись, php2dict и верификация webhook Prodamus в publisher.py."""
import hashlib
import hmac
import json
import os
import sys

sys.path.insert(0, "/home/z/my-project/troika-agent/app")

import publisher  # noqa: E402
import db  # noqa: E402

# ВАЖНО: DB_PATH строится от расположения db.py — переназначаем в изоляцию,
# иначе тест запишет мусор в боевую базу!
os.makedirs("/tmp/troika-test", exist_ok=True)
db.DB_PATH = "/tmp/troika-test/troika.db"
db._conn = None
db.init_db()
SECRET = "test_secret_key_123"
db.set_setting("prodamus_secret", SECRET)

# 1. Подпись совпадает с эталоном (prodamuspy / Ruby gem): sort_keys + JSON без пробелов
data = {"do": "link", "order_id": "T-1", "type": "json",
        "products": [{"name": "Гайд «Тест»", "price": "290", "quantity": "1"}]}
expected_json = json.dumps(data, ensure_ascii=False, separators=(",", ":"), sort_keys=True)
expected = hmac.new(SECRET.encode(), expected_json.encode(), hashlib.sha256).hexdigest()
got = publisher._prodamus_sign(data, SECRET)
assert got == expected, f"подпись не совпала:\n{got}\n{expected}"
print("1. Подпись совпадает с эталоном ✓")

# 2. php2dict разворачивает вложенные ключи
form = {"order_id": "troika-5-abc", "sum": "290", "payment_status": "success",
        "products[0][name]": "Гайд «Тест»", "products[0][price]": "290",
        "products[0][quantity]": "1", "customer_email": "a@b.ru"}
d = publisher._prodamus_php2dict(form)
assert d["order_id"] == "troika-5-abc"
assert isinstance(d["products"], list) and d["products"][0]["name"] == "Гайд «Тест»"
assert d["products"][0]["quantity"] == "1"
print("2. php2dict разворачивает вложенные ключи ✓")

# 3. Верификация webhook: сервер подписал то же, что и мы приняли
sign = publisher._prodamus_sign(d, SECRET)
assert publisher._prodamus_verify(form, sign), "валидная подпись отвергнута!"
assert not publisher._prodamus_verify(form, "deadbeef"), "невалидная подпись принята!"
assert not publisher._prodamus_verify(form, ""), "пустая подпись принята!"
print("3. Верификация webhook: валидная проходит, подделка отклоняется ✓")

# 4. Порядок слияния соседних продуктов не теряет данные
form2 = {"products[0][name]": "А", "products[0][price]": "100",
         "products[1][name]": "Б", "products[1][price]": "200", "products[1][quantity]": "1"}
d2 = publisher._prodamus_php2dict(form2)
assert d2["products"][0]["name"] == "А" and d2["products"][1]["name"] == "Б"
assert d2["products"][0]["price"] == "100" and d2["products"][1]["quantity"] == "1"
print("4. Несколько продуктов не путаются ✓")

print("\nВСЕ ТЕСТЫ ПРОШЛИ")
