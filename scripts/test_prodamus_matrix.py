# -*- coding: utf-8 -*-
"""Перебор вариантов подписи Prodamus на демо-форме."""
import hashlib
import hmac
import json
import urllib.parse
import urllib.request

SECRET = "2y2aw4oknnke80bp1a8fniwuuq7tdkwmmuq7vwi4nzbr8z1182ftbn6p8mhw3bhz"
DEMO = "https://demo.payform.ru/"


def stringify(d):
    if isinstance(d, bool):
        return "true" if d else "false"
    if isinstance(d, dict):
        return {k: stringify(v) for k, v in d.items()}
    if isinstance(d, list):
        return [stringify(v) for v in d]
    return str(d)


def make_sign(data: dict, ascii_mode: bool, escape_slash: bool, stringify_mode: bool) -> str:
    if stringify_mode:
        data = stringify(data)
    s = json.dumps(data, ensure_ascii=ascii_mode, separators=(",", ":"), sort_keys=True)
    if escape_slash:
        s = s.replace("/", "\\/")
    return hmac.new(SECRET.encode(), s.encode(), hashlib.sha256).hexdigest()


def try_it(order_id: str, ascii_mode: bool, escape_slash: bool, stringify_mode: bool, price_int: bool) -> bool:
    products = [{"name": "Тестовый гайд",
                 "price": 290 if price_int else "290",
                 "quantity": 1 if price_int else "1"}]
    base = {"do": "link", "order_id": order_id, "products": products, "type": "json"}
    sig = make_sign(base, ascii_mode, escape_slash, stringify_mode)
    data = dict(base)
    data["signature"] = sig
    qs = urllib.parse.urlencode(data, doseq=True)
    url = f"{DEMO}?{qs}"
    try:
        with urllib.request.urlopen(url, timeout=25) as r:
            body = r.read().decode("utf-8", "replace")
            ok = '"status":"success"' in body or "payform.ru" in body
            print(f"ascii={ascii_mode!s:5} slash={escape_slash!s:5} str={stringify_mode!s:5} "
                  f"int={price_int!s:5} -> {'УСПЕХ' if ok else body[:120]}")
            return ok
    except Exception as e:  # noqa: BLE001
        print(f"ascii={ascii_mode!s:5} slash={escape_slash!s:5} str={stringify_mode!s:5} "
              f"int={price_int!s:5} -> ERR {str(e)[:100]}")
        return False


if __name__ == "__main__":
    n = 0
    for ascii_mode in (False, True):
        for escape_slash in (False, True):
            for stringify_mode in (False, True):
                for price_int in (False, True):
                    n += 1
                    try_it(f"v{n}", ascii_mode, escape_slash, stringify_mode, price_int)
