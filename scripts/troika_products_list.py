# Компактный список продуктов «Тройки» из troika.db
import sqlite3, json

con = sqlite3.connect('/home/z/my-project/download/troika-agent/troika.db')
cur = con.cursor()

cols = [d[1] for d in cur.execute('PRAGMA table_info(products)').fetchall()]
print('COLS:', cols)
print('=' * 80)

rows = cur.execute(
    "SELECT id, title, subtitle, description, price_rub, status, quality_score, "
    "file_path, payment_link, published_at FROM products ORDER BY id"
).fetchall()

for r in rows:
    pid, title, subtitle, descr, price, status, q, fpath, plink, pub = r
    print(f'--- id={pid} | price={price} руб. | status={status} | quality={q}')
    print(f'TITLE: {title}')
    if subtitle:
        print(f'SUBTITLE: {subtitle}')
    if descr:
        d = descr if isinstance(descr, str) else str(descr)
        print(f'DESCR({len(d)} зн.): {d[:600]}')
    print(f'FILE: {fpath} | PAYLINK: {plink} | PUBLISHED: {pub}')
    print('-' * 80)

print('Всего продуктов:', len(rows))

# ещё посмотрим, что лежит в папке products
import os
pdir = '/home/z/my-project/download/troika-agent/products'
print('\nФАЙЛЫ В products/:')
for f in sorted(os.listdir(pdir)):
    print(' ', f)
