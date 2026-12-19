# -*- coding: utf-8 -*-
"""Проверка подписи Prodamus против официальной демо-формы.
Док: https://help.prodamus.ru/payform/... (алгоритм: строки -> сортировка -> JSON -> экранирование / -> HMAC-SHA256).
Пробуем варианты сериализации и смотрим, какой демо-форма принимает."""
import hashlib
import hmac
import json

import requests

SECRET = "2y2aw4oknnke80bp1a8fniwuuq7tdkwmmuq7tdkwmmuq7vwi4nzbr8z1182ftbn6p8mhw3bhz"
FORM = "https://demo.payform.ru/"

DATA = {
    "do": "link",
    "order_id": "troika-sign-test-1",
    "products": [{"name": "Тестовый гайд «Проверка подписи»", "price": "100", "quantity": "1"}],
    "customer_extra": "Цифровой товар №1",
    "npd_income_type": "FROM_INDIVIDUAL",
    "paid_content": "Тестовый товар, стоимость 100 рублей",
    "sys": "",
}


def sign_a(d):  # текущий вариант: JSON без пробелов, кириллица как есть
    return hmac.new(SECRET.encode(), json.dumps(d, ensure_ascii=False, separators=(",", ":"), sort_keys=True).encode(), hashlib.sha256).hexdigest()

def sign_b(d):  # A + экранирование /
    return hmac.new(SECRET.encode(), json.dumps(d, ensure_ascii=False, separators=(",", ":"), sort_keys=True).replace("/", "\\/").encode(), hashlib.sha256).hexdigest()

def sign_c(d):  # PHP-стиль: юникод экранирован
    return hmac.new(SECRET.encode(), json.dumps(d, ensure_ascii=True, separators=(",", ":"), sort_keys=True).encode(), hashlib.sha256).hexdigest()

def sign_d(d):  # C + экранирование / (полное подражание дефолтному PHP json_encode)
    return hmac.new(SECRET.encode(), json.dumps(d, ensure_ascii=True, separators=(",", ":"), sort_keys=True).replace("/", "\\/").encode(), hashlib.sha256).hexdigest()


for name, fn in [("A json-uni-on", sign_a), ("B json-uni-on + /", sign_b),
                 ("C json-\\uXXXX", sign_c), ("D json-\\uXXXX + /", sign_d)]:
    payload = dict(DATA)
    payload["signature"] = fn(DATA)
    try:
        r = requests.get(FORM, params=payload, timeout=30)
        body = r.text.strip()
        ok = "payform.ru" in body and "error" not in body.lower()
        print(f"[{name}] HTTP {r.status_code} -> {body[:120]}")
    except Exception as e:
        print(f"[{name}] ИСКЛЮЧЕНИЕ: {e}")
