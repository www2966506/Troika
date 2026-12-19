#!/usr/bin/env python3
"""Инспектор БД Тройки: настройки, продукты, последние события."""
import sqlite3, sys, json

DB = "/root/troika-agent/troika.db"
con = sqlite3.connect(DB)
con.row_factory = sqlite3.Row
cur = con.cursor()

print("=== TABLES ===")
tables = [r[0] for r in cur.execute("SELECT name FROM sqlite_master WHERE type='table' ORDER BY name")]
print(", ".join(tables))

for t in tables:
    cols = [c[1] for c in cur.execute(f"PRAGMA table_info({t})")]
    print(f"\n--- {t}: {', '.join(cols)}")

# Настройки
print("\n=== SETTINGS (ключи про оплату/канал/режим) ===")
for t in ("settings", "config", "kv"):
    if t in tables:
        for r in cur.execute(f"SELECT * FROM {t}"):
            d = dict(r)
            s = json.dumps(d, ensure_ascii=False)
            if any(k in s.lower() for k in ("pay", "card", "provider", "channel", "mode", "token", "admin")):
                # токен не печатаем полностью
                for k, v in list(d.items()):
                    if isinstance(v, str) and ("token" in k.lower()) and len(v) > 12:
                        d[k] = v[:8] + "..."
                print(t, dict(d))

# Продукты
pt = "products" if "products" in tables else None
if pt:
    print("\n=== PRODUCTS ===")
    for r in cur.execute(f"SELECT * FROM {pt} ORDER BY id DESC LIMIT 12"):
        d = dict(r)
        desc = (d.get("description") or d.get("summary") or "")[:60]
        for k in list(d):
            if isinstance(d[k], str) and len(d[k]) > 120:
                d[k] = d[k][:120] + "..."
        print(d)

# События/журнал
for t in ("events", "journal", "logs", "log", "history"):
    if t in tables:
        print(f"\n=== {t} (последние 30) ===")
        cols = [c[1] for c in cur.execute(f"PRAGMA table_info({t})")]
        order = "id DESC" if "id" in cols else "rowid DESC"
        for r in cur.execute(f"SELECT * FROM {t} ORDER BY {order} LIMIT 30"):
            d = dict(r)
            for k in list(d):
                if isinstance(d[k], str) and len(d[k]) > 200:
                    d[k] = d[k][:200] + "..."
            print(d)

con.close()
