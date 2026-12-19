# -*- coding: utf-8 -*-
"""SMOKE-тест sync v19.5.0: чистая БД + 3 старых товара → sync нового каталога."""
import json
import os
import sqlite3
import sys

os.chdir("/tmp/smoke")
sys.path.insert(0, "/tmp/smoke/app")

# чистая БД: schema
import db  # noqa: E402

if os.path.exists(db.DB_PATH):
    os.remove(db.DB_PATH)
db._get_conn()
# создаём schema из db.py
import db as _db  # noqa: E402
_db.init_db() if hasattr(_db, "init_db") else None

c = sqlite3.connect(db.DB_PATH)
for i, t in [(1, "Старый гайд 1"), (2, "Старый гайд 2"), (52, "Старый гайд 52")]:
    try:
        c.execute("INSERT INTO products (id, created_at, title, price_rub, status) "
                  "VALUES (?, datetime('now'), ?, 490, 'published')", (i, t))
    except Exception as e:
        print("seed старых:", e)
        break
c.commit()
c.close()

import relay_standalone as R  # noqa: E402

added, fixed, total = R._sync_products_from_tasks(quiet=True)
print(f"sync: added={added} fixed={fixed} total_in_tasks={total}")

# проверки
conn = sqlite3.connect(db.DB_PATH)
conn.row_factory = sqlite3.Row
rows = conn.execute("SELECT id, title, price_rub, status, content_json, file_path, subtitle "
                    "FROM products ORDER BY id").fetchall()
new_cnt = sum(1 for r in rows if r["id"] >= 100)
arch_cnt = sum(1 for r in rows if r["status"] == "archived")
pub_new = sum(1 for r in rows if r["id"] >= 100 and r["status"] == "published")
with_content = sum(1 for r in rows if r["id"] >= 100 and (r["content_json"] or "").count("title") > 0)
pdfs = [f for f in os.listdir("products") if f.endswith(".pdf")] if os.path.isdir("products") else []
print(f"всего в БД: {len(rows)} | новых (>=100): {new_cnt} (published {pub_new}) | архив: {arch_cnt}")
print(f"с content_json: {with_content} | PDF собрано: {len(pdfs)}")
print("примеры:", [(r["id"], r["price_rub"], r["status"], (r['file_path'] or '')[:28]) for r in rows[:2] + rows[-2:]])
assert new_cnt == 41, "должно быть 41 новых товаров"
assert arch_cnt == 3, "3 старых должны уйти в архив"
assert pub_new == 41, "все новые — published"
assert len(pdfs) == 41, "все 41 PDF должны собраться"
print("SMOKE OK")
