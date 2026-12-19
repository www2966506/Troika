#!/usr/bin/env python3
"""Фикс после спасения БД: фабричный хлам id>140 снова в архив, лимит 0.
Затем повтор смока каталога магазина."""
import sqlite3, sys

con = sqlite3.connect("/home/container/troika.db")
con.execute("UPDATE products SET status='archived' WHERE id>140 AND status IN ('published','approved')")
con.commit()
n = con.execute("SELECT COUNT(*) FROM products WHERE status='published' AND id>140").fetchone()[0]
con.execute("UPDATE settings SET value='0' WHERE key='daily_product_limit'")
con.commit()
lim = con.execute("SELECT value FROM settings WHERE key='daily_product_limit'").fetchone()[0]
pub = con.execute("SELECT COUNT(*) FROM products WHERE status='published'").fetchone()[0]
p41 = con.execute("SELECT COUNT(*) FROM products WHERE status='published' AND id BETWEEN 100 AND 140").fetchone()[0]
print(f"fabrika published>140: {n} (нужно 0) | published всего: {pub} | пивот 100-140: {p41} | лимит: {lim}")

sys.path.insert(0, "/home/container/app")
import tgbot as T
items = T._shop_catalog()
from collections import Counter
print("каталог магазина:", len(items), dict(Counter(i["cat"] for i in items)))
assert len(items) == 41
assert all(i["cat"] != "other" for i in items)
print("OK: в магазине ровно 41 план «ГОТОВЫЙ СТАРТ»")
