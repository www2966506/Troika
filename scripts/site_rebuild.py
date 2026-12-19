#!/usr/bin/env python3
"""Полная пересборка витрины сайта x99999.ru (выполняется В КОНТЕЙНЕРЕ).

1. Зачистка: все записи board (ads), load (loads), dir (sites) — с пагинацией.
2. Пересборка: shop_ai.uapi_publish_all(WORK) — 41 план «ГОТОВЫЙ СТАРТ»
   с фото и категориями.
3. Проверка: подсчёт записей после публикации.
"""
import re
import sys
import time

sys.path.insert(0, '/home/container/app')
WORK = '/home/container/relay_work'
LOG = WORK + '/site_rebuild.log'
out = open(LOG, 'w', encoding='utf-8')


def log(m):
    out.write(time.strftime('%H:%M:%S ') + str(m)[:200] + '\n')
    out.flush()


import shop_ai as S  # noqa: E402

tok = S._uapi_tok(WORK)
MOD_KEY = {'board': 'ads', 'load': 'loads', 'dir': 'sites'}


def collect(mod):
    ents, page = [], 1
    while page <= 30:
        r = S._uapi_req(S.BASE, tok, 'GET', f'/{mod}', {'page': str(page)})
        if not isinstance(r, dict):
            break
        lst = r.get(MOD_KEY[mod]) or []
        ents.extend(lst)
        pages = int(r.get('pages') or 1)
        if page >= pages or not lst:
            break
        page += 1
        time.sleep(0.3)
    return ents


def entry_id(e):
    url = e.get('entry_url') or ''
    m = re.search(r'-(\d+)$', url)
    return m.group(1) if m else (e.get('id') or e.get('uid'))


total_gone = 0
for mod in ('board', 'load', 'dir'):
    ents = collect(mod)
    log(f'{mod}: к удалению {len(ents)} записей')
    for e in ents:
        eid = entry_id(e)
        title = str(e.get('title', ''))[:40]
        done = 'ноль методов сработал'
        for meth, path, fields in (
                ('DELETE', f'/{mod}/{eid}', None),
                ('POST', f'/{mod}/delete', {'id': str(eid)}),
                ('POST', f'/{mod}', {'id': str(eid), 'method': 'delete'})):
            try:
                r = S._uapi_req(S.BASE, tok, meth, path, fields)
                err = r.get('error') if isinstance(r, dict) else None
                if not err:
                    done = f'{meth} ok'
                    break
                done = f'{meth}: {str(err)[:40]}'
            except Exception as ex:  # noqa: BLE001
                done = f'{meth}: {repr(ex)[:40]}'
        log(f'  [{mod}] {eid} "{title}" -> {done}')
        total_gone += 1
        time.sleep(0.5)
log(f'ВСЕГО удалено: {total_gone}')

log('=== ПУБЛИКАЦИЯ 41 ПЛАНА ===')
try:
    res = S.uapi_publish_all(WORK)
    log(f'результат uapi_publish_all: {str(res)[:400]}')
except Exception as ex:  # noqa: BLE001
    log(f'ОШИБКА публикации: {repr(ex)[:200]}')

log('=== ПРОВЕРКА ===')
for mod in ('board', 'load', 'dir'):
    ents = collect(mod)
    log(f'{mod}: на сайте {len(ents)} записей')
    for e in ents[:2]:
        log(f'  пример: id {entry_id(e)} | {str(e.get("title",""))[:40]}')
log('ГОТОВО')
out.close()
