# -*- coding: utf-8 -*-
"""Диагностика 4.10, шаг 1: распаковка присланной сборки + сверка с эталоном
+ дамп живой БД, если она внутри (скачали деплой, а не исходный zip)."""
import hashlib
import os
import shutil
import sqlite3
import sys
import zipfile

UP = "/home/z/my-project/upload/relay_v19_4_9_ВСЁ-В-ОДНОМ.zip"
REF = "/home/z/my-project/download/relay_v19_4_9_ВСЁ-В-ОДНОМ.zip"
DST = "/tmp/v1949up"

def md5(p):
    h = hashlib.md5()
    with open(p, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()

print("zip прислан:", md5(UP))
print("zip эталон :", md5(REF))
print("ОДИНАКОВЫ ЦЕЛИКОМ" if md5(UP) == md5(REF) else "ОТЛИЧАЮТСЯ — смотрим манифесты")

with zipfile.ZipFile(UP) as z:
    up = {i.filename: (i.file_size, i.CRC) for i in z.infolist()}
with zipfile.ZipFile(REF) as z:
    ref = {i.filename: (i.file_size, i.CRC) for i in z.infolist()}

only_up = sorted(set(up) - set(ref))
only_ref = sorted(set(ref) - set(up))
diff = sorted(n for n in set(up) & set(ref) if up[n] != ref[n])
print(f"\nфайлов: прислано {len(up)}, эталон {len(ref)}")
print("только в присланном:", only_up or "-")
print("только в эталоне:", only_ref or "-")
print("различаются:", diff or "-")

if os.path.exists(DST):
    shutil.rmtree(DST)
os.makedirs(DST)
with zipfile.ZipFile(UP) as z:
    z.extractall(DST)
print("\nраспаковано в", DST)

dbf = os.path.join(DST, "troika.db")
if os.path.exists(dbf):
    print("\n== troika.db ВНУТРИ (живые данные с хостинга!) ==")
    db = sqlite3.connect("file:" + dbf + "?mode=ro", uri=True)
    db.row_factory = sqlite3.Row
    try:
        n = db.execute("select count(*) from products").fetchone()[0]
        print("товаров:", n)
        for r in db.execute(
            "select id, title, price_rub, status, file_path, length(content_json) cj,"
            " delivered from products order by id"):
            print(f"  #{r['id']} | {str(r['title'])[:44]} | {r['price_rub']}₽ |"
                  f" {r['status']} | файл={bool(r['file_path'])} |"
                  f" главы={r['cj'] or 0} | выдан={r['delivered']}")
        print("продаж всего:", db.execute("select count(*) from sales").fetchone()[0])
        print("возможностей:", db.execute("select count(*) from opportunities").fetchone()[0])
    except Exception as e:
        print("ошибка чтения БД:", e)
else:
    print("\ntroika.db внутри НЕТ — прислан исходный архив (без живой БД)")

for extra in ("relay_work/tasks.json", "relay_work/tasks_seed.json"):
    p = os.path.join(DST, extra)
    print(extra, "→", os.path.exists(p) and os.path.getsize(p))
