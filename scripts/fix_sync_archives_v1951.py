#!/usr/bin/env python3
"""v19.5.1 фикс: sync витрины больше не реанимирует архивный хлам.
Статус published принудителен ТОЛЬКО для пивот-каталога id 100-140."""
import py_compile

P = "/home/container/app/relay_standalone.py"
src = open(P, encoding="utf-8").read()

OLD = """        if cur.get("status") not in ("published", "approved"):
            upd["status"] = "published"
"""
NEW = """        if (100 <= pid <= 140) and cur.get("status") not in ("published", "approved"):
            upd["status"] = "published"   # v19.5.1: вне пивот-каталога архив уважаем
"""
cnt = src.count(OLD)
if cnt == 0 and "v19.5.1: вне пивот-каталога архив уважаем" in src:
    print("sync-патч уже стоит")
else:
    assert cnt >= 1, "паттерн статуса не найден: " + str(cnt)
    src = src.replace(OLD, NEW, 1)
    print(f"sync-патч применён (вхождений {cnt}, заменили 1)")

OLD2 = '"status": "published", "file_path": fp,'
NEW2 = '"status": "published" if 100 <= pid <= 140 else "archived",  # v19.5.1\n                               "file_path": fp,'
if OLD2 in src:
    src = src.replace(OLD2, NEW2, 1)
    print("add-ветка: не-пивот добавляется сразу в архив")
elif "v19.5.1" in src and '100 <= pid <= 140 else "archived"' in src:
    print("add-ветка уже запатчена")
else:
    print("add-ветка: паттерн не найден (не критично — добавление не-пивота редкость)")

open(P, "w", encoding="utf-8").write(src)
py_compile.compile(P, doraise=True)
print("COMPILE OK:", P)

# --- снова убрать хлам из продажи (sync при прошлом старте вернул его) ---
import sqlite3
con = sqlite3.connect("/home/container/troika.db")
con.execute("UPDATE products SET status='archived' WHERE id>140 AND status IN ('published','approved')")
con.commit()
pub = con.execute("SELECT COUNT(*) FROM products WHERE status='published'").fetchone()[0]
p41 = con.execute("SELECT COUNT(*) FROM products WHERE status='published' AND id BETWEEN 100 AND 140").fetchone()[0]
print(f"published: {pub} (пивот {p41})")

# --- прогон синка как при старте (должен НЕ реанимировать хлам) ---
sys.path.insert(0, "/home/container/app")
import relay_standalone as RS
added, fixed, archived = RS._sync_products_from_tasks(quiet=True)
print(f"sync прогнан: added={added} fixed={fixed}")
con = sqlite3.connect("/home/container/troika.db")
pub = con.execute("SELECT COUNT(*) FROM products WHERE status='published'").fetchone()[0]
p41 = con.execute("SELECT COUNT(*) FROM products WHERE status='published' AND id BETWEEN 100 AND 140").fetchone()[0]
x140 = con.execute("SELECT COUNT(*) FROM products WHERE status='published' AND id>140").fetchone()[0]
print(f"после sync: published={pub} (пивот {p41}, хлам {x140})")
assert x140 == 0, "sync снова реанимирует хлам!"
print("SYNC-ФИКС РАБОТАЕТ")
