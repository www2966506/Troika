# -*- coding: utf-8 -*-
"""v19.5.0 load (агент 18.12): раздел «Каталог файлов» на x99999.ru.
uCoz load требует изображение; через uAPI файлы не грузятся, поэтому
ss = URL фото с публичного домена релея (/img/prod_<pid>.png).
Ссылку на сам файл НЕ публикуем (выдача — только через бота, монетизация).
Лог: relay_work/load_fix.log
"""
import sys, os, time

sys.path.insert(0, '/home/container/app')
WORK = '/home/container/relay_work'
LOG = WORK + '/load_fix.log'
B = 'https://x99999.ru'
IMG = 'https://helvjl59hq.apps.bot-hosting.cloud/img/prod_{}.png'


def log(m):
    with open(LOG, 'a', encoding='utf-8') as f:
        f.write(time.strftime('%H:%M:%S') + ' ' + str(m)[:250] + '\n')


def catalog():
    import sqlite3
    con = sqlite3.connect('/home/container/troika.db')
    out = {}
    for pid, title, sub, desc, price in con.execute(
            'select id,title,subtitle,description,price_rub from products '
            'where id between 100 and 140 order by id'):
        short = (desc or sub or '').replace('\r', ' ').replace('\n', ' ').strip()
        if len(short) > 220:
            short = short[:217].rstrip() + '…'
        out[pid] = {'num': pid, 'price': int(price), 'title': title.strip(),
                    'short': short, 'photo': f'{WORK}/photos/prod_{pid}.png'}
    return out


def main():
    import shop_ai as S
    tok = S._uapi_tok(WORK)
    cat = catalog()
    # инвентаризация: что уже есть в load (известный диапазон + чтение)
    have = {}
    for eid in range(1, 900):
        try:
            r = S._uapi_req(B, tok, 'PUT', '/load', {'id': str(eid)})
            if isinstance(r, dict) and r.get('title') is not None \
                    and r.get('error') is None:
                have[eid] = str(r.get('title'))[:60]
        except Exception:  # noqa: BLE001
            pass
        time.sleep(0.3)
    log(f'load: найдено существующих записей {len(have)}: {sorted(have)[:45]}')
    ids = sorted(have)
    pids = list(range(100, 141))
    ok = err = 0
    # перезапись существующих
    for i, eid in enumerate(ids):
        if i >= len(pids):
            break
        pid = pids[i]
        p = cat[pid]
        fields = {'id': str(eid), 'category': '8', 'title': p['title'],
                  'description': p['short'], 'ss': IMG.format(pid),
                  'message': S._h(pid, p['price'], p['title'], p['short'],
                                  '#бизнес-план #готовый-старт #заработок #своё-дело'),
                  'message_type': 'html', 'includehtml_msg': 'yes',
                  'pending': '0', 'end2br_msg': 'no'}
        try:
            r = S._uapi_req(B, tok, 'PUT', '/load', fields,
                            file_field='screenshot', file_path=p['photo']
                            if os.path.isfile(p['photo']) else None)
            e = r.get('error') if isinstance(r, dict) else 'no-dict'
            if e:
                log(f'edit {eid}<-{pid} ОШИБКА {str(e)[:90]}')
                err += 1
            else:
                ok += 1
                log(f'edit {eid} <- товар {pid} OK')
        except Exception as ex:  # noqa: BLE001
            log(f'edit {eid}<-{pid} EXC {repr(ex)[:90]}')
            err += 1
        time.sleep(1.2)
    for eid in ids[len(pids):]:
        try:
            S._uapi_req(B, tok, 'PUT', '/load', {'id': str(eid), 'pending': '1',
                                                 'title': '— архив —'})
            log(f'hide {eid} OK')
        except Exception as ex:  # noqa: BLE001
            log(f'hide {eid} EXC {repr(ex)[:80]}')
        time.sleep(1.0)
    # добавление недостающих
    for pid in pids[len(ids):]:
        p = cat[pid]
        fields = {'category': '8', 'title': p['title'],
                  'description': p['short'], 'ss': IMG.format(pid),
                  'message': S._h(pid, p['price'], p['title'], p['short'],
                                  '#бизнес-план #готовый-старт #заработок #своё-дело'),
                  'message_type': 'html', 'includehtml_msg': 'yes',
                  'pending': '0', 'end2br_msg': 'no'}
        try:
            r = S._uapi_req(B, tok, 'POST', '/load', fields,
                            file_field='screenshot', file_path=p['photo']
                            if os.path.isfile(p['photo']) else None)
            e = r.get('error') if isinstance(r, dict) else 'no-dict'
            if e:
                log(f'add {pid} ОШИБКА {str(e)[:90]}')
                err += 1
            else:
                ok += 1
                log(f'add товар {pid} OK')
        except Exception as ex:  # noqa: BLE001
            log(f'add {pid} EXC {repr(ex)[:90]}')
            err += 1
        time.sleep(1.2)
    log(f'=== ИТОГО load: ok={ok} err={err} ===')
    open(WORK + '/load_fix.done', 'w').write(f'ok={ok} err={err}')


if __name__ == '__main__':
    main()
