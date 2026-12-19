#!/usr/bin/env python3
"""Спасение БД Тройки от corruption (выполняется В КОНТЕЙНЕРЕ, приложение ОСТАНОВЛЕНО).

1. Бэкап всех файлов БД.
2. wal_checkpoint(TRUNCATE) — часть «corruption» лечится чекпойнтом WAL.
3. quick_check; если битые страницы остались — построчное спасение:
   читаемые таблицы переносим в новую БД, битые пересоздаём пустыми.
4. Отчёт: integrity + счётчики строк по таблицам.
"""
import os
import shutil
import sqlite3
import sys
import time

BASE = '/home/container'
DB = BASE + '/troika.db'
STAMP = time.strftime('%Y%m%d-%H%M')

for suffix in ('', '-wal', '-shm'):
    src = DB + suffix
    if os.path.exists(src):
        shutil.copy2(src, src + '.bak-corrupt-' + STAMP)
        print('бэкап:', src + '.bak-corrupt-' + STAMP)

con = sqlite3.connect(DB)
tables = [r[0] for r in con.execute(
    "select name from sqlite_master where type='table' and name not like 'sqlite_%'")]
print('таблицы:', tables)

# шаг 2: чекпойнт WAL и повторная проверка
try:
    print('checkpoint:', con.execute('pragma wal_checkpoint(TRUNCATE)').fetchone())
except Exception as e:  # noqa: BLE001
    print('checkpoint ошибка:', e)
q = con.execute('pragma quick_check').fetchall()
bad_pages = [r[0] for r in q if r[0] != 'ok']
print('quick_check:', 'OK' if not bad_pages else f'{len(bad_pages)} проблем: {bad_pages[:3]}')

# шаг 3: если чисто — на этом всё
if not bad_pages:
    for t in tables:
        try:
            print(' ', t, con.execute(f'select count(*) from {t}').fetchone()[0])
        except Exception as e:  # noqa: BLE001
            print(' ', t, 'НЕЧИТАЕМ:', e)
    sys.exit(0)

# построчное спасение в новую БД (с ОРИГИНАЛЬНОЙ схемой и индексами)
NEW = DB + '.recovered'
if os.path.exists(NEW):
    os.remove(NEW)
dst = sqlite3.connect(NEW)
saved, lost = {}, {}
schema = con.execute(
    "select name, sql from sqlite_master where sql is not null "
    "and name not like 'sqlite_%'").fetchall()
for name, sql in schema:
    try:
        dst.execute(sql)
    except Exception as e:  # noqa: BLE001
        print('схема', name, 'не встала:', str(e)[:80])
for t in tables:
    cols = [r[1] for r in con.execute(f'pragma table_info({t})')]
    if not cols:
        lost[t] = 'нет схемы'
        continue
    col_list = ', '.join(f'"{c}"' for c in cols)
    n = 0
    try:
        for row in con.execute(f'select {col_list} from "{t}"'):
            dst.execute(f'insert into "{t}" values ({",".join("?" * len(cols))})', row)
            n += 1
    except Exception as e:  # noqa: BLE001
        lost[t] = f'строк спасено {n}, дальше битое: {str(e)[:60]}'
    saved[t] = n
dst.commit()
print('спасено:', saved)
print('потери:', lost)
con.close()
dst.close()

# замена файла
shutil.move(DB, DB + '.dead-' + STAMP)
shutil.move(NEW, DB)
print('новая БД установлена. ПРОВЕРКА:')
c2 = sqlite3.connect(DB)
print('quick_check:', c2.execute('pragma quick_check').fetchone()[0])
for t in tables:
    try:
        print(' ', t, c2.execute(f'select count(*) from "{t}"').fetchone()[0])
    except Exception as e:  # noqa: BLE001
        print(' ', t, 'ошибка:', e)
