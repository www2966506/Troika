#!/usr/bin/env python3
"""Зачистка витрин Тройки (выполняется В КОНТЕЙНЕРЕ, приложение ОСТАНОВЛЕНО).

1. Глушим авто-поток: settings paused=1, daily_product_limit=0.
2. Архивируем фабричный хлам id>140 (published -> archived), посты не трогаем.
3. Готовим relay_work/channel_cleanup.json — список постов канала на удаление:
   старые гайды (id<100) + фабричный хлам (id>140). Пивот-41 остаётся.
4. Журнал: запись о спасении БД и зачистке.
"""
import json
import sqlite3
import time

DB = '/home/container/troika.db'
WORK = '/home/container/relay_work'

c = sqlite3.connect(DB)
c.row_factory = sqlite3.Row

# 1. пауза публикаций и остановка фабрики
for k, v in (('paused', '1'), ('daily_product_limit', '0')):
    c.execute("insert into settings (key, value) values (?,?) "
              "on conflict(key) do update set value=excluded.value", (k, v))
print('настройки: paused=1, daily_product_limit=0')

# 2. архивация фабричного хлама
junk = c.execute("select id, title, tg_message_id from products "
                 "where id>140 and status='published'").fetchall()
for r in junk:
    c.execute("update products set status='archived' where id=?", (r['id'],))
print('архивировано фабричных:', len(junk))

# 3. список постов канала на удаление
old = c.execute("select id, title, tg_message_id from products "
                "where id<100 and tg_message_id is not null").fetchall()
cleanup = []
for r in junk:
    if r['tg_message_id']:
        cleanup.append({'id': r['id'], 'msg': r['tg_message_id'],
                        'why': 'фабричный хлам', 'title': r['title'][:60]})
for r in old:
    cleanup.append({'id': r['id'], 'msg': r['tg_message_id'],
                    'why': 'старый гайд до пивота', 'title': r['title'][:60]})
json.dump(cleanup, open(WORK + '/channel_cleanup.json', 'w', encoding='utf-8'),
          ensure_ascii=False, indent=1)
print('постов на удаление из канала:', len(cleanup))

# контроль: кто остаётся published
left = c.execute("select count(*), min(id), max(id) from products "
                 "where status='published'").fetchone()
print('остаётся published:', dict(left))

# 4. журнал
c.execute("insert into journal (ts, agent, level, message) values (?,?,?,?)",
          (time.strftime('%Y-%m-%d %H:%M:%S'), 'Система', 'info',
           'БД восстановлена после corruption (products/sales/settings целы, журнал '
           'старый сброшен). Глушим авто-поток: paused=1, лимит фабрики 0. Архивировано '
           f'фабричных товаров id>140: {len(junk)}. Постов на удаление из канала: '
           f'{len(cleanup)}. Витрина = только пивот-41 «ГОТОВЫЙ СТАРТ».'))
c.commit()
c.close()
print('ГОТОВО')
