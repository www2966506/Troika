# -*- coding: utf-8 -*-
"""Подбор варианта секретного ключа демо-формы Prodamus."""
import hashlib
import hmac
import json
import urllib.parse
import urllib.request

SECRET = "2y2aw4oknnke80bp1a8fniwuuq7tdkwmmuq7vwi4nzbr8z1182ftbn6p8mhw3bhz"
DEMO = "https://demo.payform.ru/"


def sign(data: dict, secret: str) -> str:
    s = json.dumps(data, ensure_ascii=False, separators=(",", ":"), sort_keys=True)
    return hmac.new(secret.encode(), s.encode(), hashlib.sha256).hexdigest()


def try_key(order_id: str, secret: str) -> bool:
    data = {
        "do": "link",
        "order_id": order_id,
        "products": [{"name": "Тестовый гайд", "price": "290", "quantity": "1"}],
        "type": "json",
        "signature": sign({
            "do": "link", "order_id": order_id,
            "products": [{"name": "Тестовый гайд", "price": "290", "quantity": "1"}],
            "type": "json",
        }, secret),
    }
    qs = urllib.parse.urlencode(data, doseq=True)
    try:
        with urllib.request.urlopen(f"{DEMO}?{qs}", timeout=25) as r:
            body = r.read().decode("utf-8", "replace")
    except Exception as e:  # noqa: BLE001
        body = f"ERR {e}"
    ok = '"status":"success"' in body or "link" in body.lower()
    print(f"key='{secret[:12]}...{secret[-6:]}' -> {'УСПЕХ: ' + body[:200] if ok else body[:80]}")
    return ok


if __name__ == "__main__":
    variants = [
        ("как в доках", SECRET),
        ("+demo", SECRET + "demo"),
        ("+_demo", SECRET + "_demo"),
        ("demo+", "demo" + SECRET),
        ("+_test", SECRET + "_test"),
    ]
    for name, key in variants:
        if not try_key(f"key-{name.replace('+','p').replace('-','m')}", key):
            pass
