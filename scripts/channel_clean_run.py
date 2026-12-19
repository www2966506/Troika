#!/usr/bin/env python3
"""Чистка канала @poleznye_gaidy (выполняется В КОНТЕЙНЕРЕ).

1. Удаляет 58 постов фабричного хлама (relay_work/channel_cleanup.json).
2. Через публичную веб-версию канала собирает id всех видимых постов,
   удаляет всё, что не входит в keep-набор: пивот-41 (tg_message_id из БД)
   + закреп-витрина (пост с «МАГАЗИН» в тексте).
"""
import json
import re
import sys
import time
import urllib.parse
import urllib.request

sys.path.insert(0, '/home/container/app')
import db  # noqa: E402

BOT = db.get_setting('tg_bot_token') or db.CONFIG['defaults']['tg_bot_token']
CHAT = db.get_setting('tg_channel') or '@poleznye_gaidy'
API = f'https://api.telegram.org/bot{BOT}'


def tg(method, **params):
    data = urllib.parse.urlencode(params).encode()
    for attempt in (1, 2, 3):
        try:
            r = json.load(urllib.request.urlopen(
                urllib.request.Request(f'{API}/{method}', data=data), timeout=30))
            if r.get('ok'):
                return r
            if r.get('error_code') == 429:
                time.sleep(int(r['parameters'].get('retry_after', 5)))
        except Exception as e:  # noqa: BLE001
            if attempt == 3:
                print('  !!', method, str(e)[:80])
    return None


def delete(msg_id, label):
    r = tg('deleteMessage', chat_id=CHAT, message_id=msg_id)
    print(('  удалён' if r else '  не удалён'), label, msg_id)
    return bool(r)


# 1. фабричный хлам
cleanup = json.load(open('/home/container/relay_work/channel_cleanup.json'))
done = 0
for item in cleanup:
    if delete(item['msg'], f"№{item['id']} хлам"):
        done += 1
    time.sleep(0.15)
print('фабричных удалено:', done, '/', len(cleanup))

# 2. keep-набор из БД
c = db._get_conn()
keep = {r[0] for r in c.execute(
    "select tg_message_id from products where id between 100 and 140 "
    "and tg_message_id is not null")}
print('keep из БД (пивот):', len(keep))

# 3. вся веб-версия канала: собрать id и тексты
seen = {}
before = None
for page in range(30):
    url = f'https://t.me/s/{CHAT.lstrip("@")}' + (f'?before={before}' if before else '')
    html = urllib.request.urlopen(url, timeout=30).read().decode('utf-8', 'replace')
    found = re.findall(r'data-post="[^"]*/(\d+)".*?<div class="tgme_widget_message_text[^"]*"[^>]*>(.*?)</div>',
                       html, re.S)
    if not found:
        break
    new = 0
    for mid, text in found:
        mid = int(mid)
        if mid not in seen:
            seen[mid] = re.sub(r'<[^>]+>', '', text)[:70]
            new += 1
    ids_sorted = sorted(int(m) for m, _ in found)
    if len(ids_sorted) < 2:
        break
    before = min(ids_sorted) - 1
    if new == 0:
        break
    time.sleep(0.3)
print('видимых постов собрано:', len(seen))

# закреп: пост с «МАГАЗИН» в тексте
pin = [mid for mid, t in seen.items() if 'МАГАЗИН' in t.upper()]
for mid in pin:
    keep.add(mid)
print('закреп сохранён:', pin)

# 4. удаляем всё чужое
deleted = kept = 0
for mid in sorted(seen):
    if mid in keep:
        kept += 1
        continue
    if delete(mid, 'пост'):
        deleted += 1
    time.sleep(0.15)
print(f'ИТОГ: удалено {deleted}, оставлено {kept} (пивот+закреп)')
