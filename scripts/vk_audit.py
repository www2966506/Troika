# -*- coding: utf-8 -*-
"""Аудит VK-сообщества club243065024: карточка, обложка, стена, ссылки."""
import json, re, sys, requests

cands = ['/tmp/vk_token.txt', '/home/z/my-project/download/vk_api_key_club243065024.txt']
TOK = None
for p in cands:
    try:
        raw = open(p).read().strip()
        raw = raw.split('access_token=')[-1].strip()
        if raw:
            r = requests.post('https://api.vk.ru/method/groups.getById',
                              data={'group_id': '243065024', 'access_token': raw, 'v': '5.199'},
                              timeout=30).json()
            if 'response' in r:
                TOK = raw
                print('рабочий токен:', p)
                break
            else:
                print('не работает:', p, r['error'].get('error_msg', '')[:60])
    except Exception as e:
        print('ошибка чтения', p, str(e)[:80])
if not TOK:
    print('НИ ОДИН ТОКЕН НЕ РАБОТАЕТ'); sys.exit(1)
API = 'https://api.vk.ru/method/'
V = '5.199'
GROUP = -243065024
WRONG = 'x99999.ru/?ysclid'          # старая (неверная) ссылка
GOOD = 'x99999.ru/load'              # верная

def call(m, **kw):
    kw.setdefault('v', V); kw.setdefault('access_token', TOK)
    r = requests.post(API + m, data=kw, timeout=40)
    j = r.json()
    if 'error' in j:
        return {'__err': j['error'].get('error_msg', '?')}
    return j['response']

info = call('groups.getById', group_id='243065024',
            fields='members_count,description,cover,photo_max,type,status')
print('RAW info:', json.dumps(info, ensure_ascii=False)[:600])
g = info['groups'][0] if isinstance(info, dict) and 'groups' in info else info[0]
cover = g.get('cover', {})
print('=== КАРТОЧКА ===')
print('название:', g.get('name'))
print('участники:', g.get('members_count'))
print('статус:', (g.get('status') or '')[:100])
print('описание:', (g.get('description') or '')[:200])
print('обложка включена:', bool(cover), '| картинки:', len(cover.get('images', [])))
for im in cover.get('images', []):
    if im.get('width') in (1920, 1200, 400):
        print('  cover', im['width'], 'x', im['height'])

print('=== СТЕНА (последние 100) ===')
w = call('wall.get', owner_id=GROUP, count=100, extended=0)
items = w.get('items', [])
print('всего постов в выдаче:', len(items), '| всего на стене:', w.get('count'))
wrong_posts, dates = [], []
for it in items:
    txt = it.get('text', '')
    d = it.get('date')
    dates.append(d)
    has_wrong = WRONG in txt
    has_good = GOOD in txt
    att = len(it.get('attachments', []))
    first = txt.strip().splitlines()[0][:70] if txt.strip() else '(без текста)'
    flag = ''
    if has_wrong:
        flag = ' << СТАРАЯ ССЫЛКА'
        wrong_posts.append(it['id'])
    print(f"id={it['id']} {__import__('datetime').datetime.utcfromtimestamp(d):%d.%m.%y} атт={att}{flag} | {first}")
if dates:
    import datetime
    print('последний пост:', datetime.datetime.utcfromtimestamp(max(dates)).strftime('%d.%m.%Y %H:%M UTC'))
    print('первый пост :', datetime.datetime.utcfromtimestamp(min(dates)).strftime('%d.%m.%Y'))
print('постов со старой ссылкой:', wrong_posts, file=sys.stderr)
json.dump({'wrong_ids': wrong_posts, 'ids': [i['id'] for i in items]},
          open('/tmp/vk_audit.json', 'w'))
print('SAVED /tmp/vk_audit.json')
