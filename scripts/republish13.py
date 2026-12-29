# -*- coding: utf-8 -*-
"""ТРОЙКА v19.6.3: переопубликация постов канала, чьи сообщения были удалены.
Ставит товарам статус approved (сброс tg_message_id) и прогоняет publisher.publish.
Запуск в контейнере: python3 republish13.py  (список IDS правится под задачу)"""
import sys, time
sys.path.insert(0, '/home/container/app')
import db
import publisher

IDS = [244, 255, 266, 273, 287, 297, 304, 313, 317, 322, 323, 327, 333]
ok = fail = 0
for pid in IDS:
    p = db.product_by_id(pid)
    if not p:
        print(pid, 'нет в БД', flush=True)
        continue
    db.update_product(pid, status='approved', tg_message_id='')
    try:
        if publisher.publish(p):
            ok += 1
            print(pid, 'OK', flush=True)
        else:
            fail += 1
            print(pid, 'FAIL (см. журнал)', flush=True)
    except Exception as e:
        fail += 1
        print(pid, 'ERR', str(e)[:120], flush=True)
    time.sleep(3.5)
print(f'REPUBLISH-DONE ok={ok} fail={fail}', flush=True)
