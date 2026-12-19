#!/usr/bin/env python3
"""Фикс реквизитов оплаты Тройки на bot-hosting (выполняется В КОНТЕЙНЕРЕ).

1. pay-ключи в defaults config.json — get_setting вернёт их, даже если
   кто-то снова затрёт строки в БД settings.
2. Дублирующая вставка в settings.
3. Проверка через боевой код: db.get_setting + publisher.pay_ready().
"""
import json
import shutil
import sqlite3
import sys

PAY = {
    'pay_sbp_phone': '+7 953 ***-**-05',
    'pay_receiver_name': 'Мешков Константин',
    'pay_card_number': '5213 **** **** 9472',
    'pay_card_bank': 'Тинькофф',
}

BASE = '/home/container'
CFG = BASE + '/config.json'

# 1. defaults в config.json (с бэкапом)
shutil.copy(CFG, CFG + '.bak-payfix')
conf = json.load(open(CFG, encoding='utf-8'))
defs = conf.setdefault('defaults', {})
changed = [k for k, v in PAY.items() if defs.get(k) != v]
defs.update(PAY)
json.dump(conf, open(CFG, 'w', encoding='utf-8'), ensure_ascii=False, indent=2)
print('config.json defaults обновлены:', changed or 'без изменений')

# 2. строки в БД
c = sqlite3.connect(BASE + '/troika.db')
for k, v in PAY.items():
    c.execute("INSERT INTO settings (key, value) VALUES (?,?) "
              "ON CONFLICT(key) DO UPDATE SET value=excluded.value", (k, v))
c.commit()
print('settings в БД:', c.execute(
    "select count(*) from settings where key like '%pay%'").fetchone()[0], 'строк')
c.close()

# 3. проверка боевым кодом приложения
sys.path.insert(0, BASE + '/app')
import db  # noqa: E402
print('get_setting pay_sbp_phone ->', repr(db.get_setting('pay_sbp_phone')))
print('get_setting pay_card_number ->', repr(db.get_setting('pay_card_number')[-4:].rjust(len(db.get_setting('pay_card_number')), '•')))
import publisher  # noqa: E402
print('publisher.pay_ready() ->', publisher.pay_ready())
