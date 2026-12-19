# -*- coding: utf-8 -*-
"""Проверка обоих VK-сообществ: карточка + стена."""
import json, requests, datetime

TOK = open('/tmp/vk_token.txt').read().strip().split('access_token=')[-1].strip()
API = 'https://api.vk.ru/method/'
V = '5.199'

def call(m, **kw):
    kw.setdefault('v', V); kw.setdefault('access_token', TOK)
    r = requests.post(API + m, data=kw, timeout=40).json()
    return r.get('response') or r.get('error') or r

for gid in (243065024, 243145473):
    g = call('groups.getById', group_id=str(gid), fields='members_count,description,cover,status,type,city,country')
    if isinstance(g, dict) and 'groups' in g:
        x = g['groups'][0]
        print(f"--- club{gid} ---")
        print('имя:', x.get('name'), '| тип:', x.get('type'), '| участники:', x.get('members_count'))
        print('статус:', (x.get('status') or '')[:80])
        cov = x.get('cover', {}).get('images', [])
        print('обложка:', [(i['width'], i['height']) for i in cov][-1:] or 'нет')
    else:
        print(f"--- club{gid} --- ошибка:", g)
    for flt in ('owner', 'all'):
        w = call('wall.get', owner_id=-gid, count=5, filter=flt)
        if isinstance(w, dict) and 'items' in w:
            print(f"wall.get filter={flt}: всего={w.get('count')}")
            for it in w['items'][:5]:
                d = datetime.datetime.utcfromtimestamp(it['date']).strftime('%d.%m.%y')
                print('  ', it['id'], d, (it['text'].strip().splitlines() or [''])[0][:60])
        else:
            print(f"wall.get filter={flt}:", str(w)[:120])
