#!/usr/bin/env python3
"""Пересборка витрины v2 — умная (выполняется В КОНТЕЙНЕРЕ).

1. Ждёт доступность x99999.ru (после бана IP/троттлинга).
2. Находит рабочий формат DELETE на одной записи.
3. Зачищает board/load/dir.
4. Публикует 41 план через shop_ai.uapi_publish_all (патченный дедуп/категории).
5. Проверяет результат.
"""
import json
import re
import sys
import time

sys.path.insert(0, '/home/container/app')
import shop_ai as S  # noqa: E402
import urllib.request  # noqa: E402

WORK = '/home/container/relay_work'
LOG = WORK + '/site_rebuild2.log'
out = open(LOG, 'w', encoding='utf-8')


def log(m):
    out.write(time.strftime('%H:%M:%S ') + str(m)[:220] + '\n')
    out.flush()


# 1. ожидание доступности сайта
up = False
for attempt in range(12):
    try:
        r = urllib.request.urlopen('https://x99999.ru/', timeout=10)
        log(f'сайт доступен (HTTP {r.status})')
        up = True
        break
    except Exception as e:  # noqa: BLE001
        log(f'сайт недоступен ({str(e)[:60]}), ждём 10 мин…')
        time.sleep(600)
if not up:
    log('сайт так и не открылся за 2 часа — выход')
    out.close()
    sys.exit(1)

tok = S._uapi_tok(WORK)
MOD_KEY = {'board': 'ads', 'load': 'loads', 'dir': 'sites'}


def uapi(meth, path, fields=None, timeout=25):
    return S._uapi_req(S.BASE, tok, meth, path, fields)


def collect(mod):
    ents, page = [], 1
    while page <= 30:
        r = uapi('GET', f'/{mod}', {'page': str(page)})
        if not isinstance(r, dict):
            break
        lst = r.get(MOD_KEY[mod]) or []
        ents.extend(lst)
        pages = int(r.get('pages') or 1)
        if page >= pages or not lst:
            break
        page += 1
        time.sleep(1)
    return ents


def entry_id(e):
    url = e.get('entry_url') or ''
    m = re.search(r'-(\d+)$', url)
    return m.group(1) if m else (e.get('id') or e.get('uid'))


# 2. ищем рабочий формат DELETE на первой попавшейся записи load
probe_eid = None
for mod in ('load', 'board', 'dir'):
    ents = collect(mod)
    if ents:
        probe_eid = (mod, entry_id(ents[0]))
        break
if not probe_eid:
    log('на сайте нет ни одной записи — зачистка не нужна')
else:
    mod, eid = probe_eid
    fmts = [
        ('DELETE', f'/{mod}/{eid}', None),
        ('DELETE', '/{mod}'.replace('{mod}', mod), {'id': eid}),
        ('POST', f'/{mod}/delete', {'id': eid}),
        ('POST', f'/{mod}', {'id': eid, 'a': 'delete'}),
    ]
    good = None
    for meth, path, fields in fmts:
        try:
            r = uapi(meth, path, fields)
            err = r.get('error') if isinstance(r, dict) else None
            log(f'проба {meth} {path} -> {"OK" if not err else str(err)[:60]}')
            if not err:
                good = (meth, path, fields)
                break
        except Exception as e:  # noqa: BLE001
            log(f'проба {meth} {path} -> EXC {repr(e)[:60]}')
        time.sleep(2)
    if not good:
        log('!! ни один формат DELETE не сработал — зачистка невозможна, выход')
        out.close()
        sys.exit(2)
    meth, path, fields = good
    log(f'рабочий формат: {meth} {path} fields={fields}')

    # 3. зачистка всех трёх модулей рабочим форматом
    gone = 0
    for m2 in ('board', 'load', 'dir'):
        ents = collect(m2)
        log(f'[{m2}] к удалению {len(ents)}')
        for e in ents:
            eid2 = entry_id(e)
            p2 = path if '{' not in path else path
            if fields and 'id' in (fields or {}):
                f2 = dict(fields)
                f2['id'] = eid2
            else:
                f2 = fields
            try:
                r = uapi(meth, f'/{m2}/{eid2}' if fields is None else f'/{m2}', f2)
                err = r.get('error') if isinstance(r, dict) else None
                if not err:
                    gone += 1
                else:
                    log(f'  [{m2}] {eid2}: {str(err)[:60]}')
            except Exception as e:  # noqa: BLE001
                log(f'  [{m2}] {eid2}: EXC {repr(e)[:50]}')
            time.sleep(2)
        log(f'[{m2}] удалено суммарно {gone}')
    log(f'ВСЕГО удалено: {gone}')

# 4. публикация 41 плана (патченный дедуп + категории)
log('=== ПУБЛИКАЦИЯ 41 ПЛАНА ===')
try:
    res = S.uapi_publish_all(WORK)
    log(str(res)[:600])
except Exception as e:  # noqa: BLE001
    log(f'ОШИБКА публикации: {repr(e)[:200]}')

# 5. проверка
log('=== ПРОВЕРКА ===')
for mod in ('board', 'load', 'dir'):
    ents = collect(mod)
    log(f'{mod}: {len(ents)} записей | примеры: ' +
        '; '.join(str(e.get('title', ''))[:35] for e in ents[:2]))
log('ГОТОВО')
out.close()
