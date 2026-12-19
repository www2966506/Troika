# -*- coding: utf-8 -*-
"""v19.5.0 fix3 (агент 18.12): витрина x99999.ru = новый каталог «ГОТОВЫЙ СТАРТ».
uCoz uAPI не умеет DELETE → стратегия:
  board: 10 существующих записей ПЕРЕЗАПИСЫВАЮТСЯ товарами 100-109, добавляются 110-140;
  dir:   существующие (≤20) ПЕРЕЗАПИСЫВАЮТСЯ товарами 100-119, добавляются 120-140;
  load:  добавляются все 41 (требует фото — теперь они есть).
Фото: relay_work/photos/prod_<id>.png. Проверка — uAPI-чтение записи (серверная правда).
Лог: relay_work/uapi_fix3.log
"""
import sys, os, json, sqlite3, time, re, urllib.request

sys.path.insert(0, '/home/container/app')
WORK = '/home/container/relay_work'
LOG = WORK + '/uapi_fix3.log'
B = 'https://x99999.ru'
FF = {'board': 'cover', 'load': 'screenshot', 'dir': 'screenshot'}
CAT = {'board': '12', 'load': '8', 'dir': '8'}


def log(m):
    with open(LOG, 'a', encoding='utf-8') as f:
        f.write(time.strftime('%H:%M:%S') + ' ' + str(m)[:250] + '\n')


def catalog():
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


def site_ids(module):
    """ID записей модуля со всех страниц листинга (для перезаписи)."""
    import shop_ai as S
    ids, page = [], 1
    while page <= 6:
        try:
            h = urllib.request.urlopen(urllib.request.Request(
                f'{B}/{module}/', if_none_match=None) if False else
                urllib.request.Request(f'{B}/{module}/0-0-0-0-{page}',
                                       headers={'User-Agent': 'Mozilla/5.0'}),
                timeout=30).read().decode('utf-8', 'ignore')
        except Exception:  # noqa: BLE001
            break
        found = re.findall(r'/' + module + r'/[a-z0-9_/.-]*?(\d+-\d+-\d+-(\d+))["\'<]',
                           h)
        page_ids = [int(m[1]) for m in found]
        new = [i for i in page_ids if i not in ids]
        if not new:
            break
        ids += new
        page += 1
    return sorted(ids)


def main():
    import shop_ai as S
    tok = S._uapi_tok(WORK)
    cat = catalog()
    log(f'каталог: {len(cat)} товаров (100..140)')

    plan = {}
    for mod in ('board', 'dir'):
        ids = site_ids(mod)
        log(f'{mod}: существующих записей {len(ids)}: {ids[:22]}')
        plan[mod] = (ids, list(range(100, 141)))
    plan['load'] = ([], list(range(100, 141)))

    stats = {'edit_ok': 0, 'add_ok': 0, 'err': 0}
    for mod in ('board', 'dir', 'load'):
        ids, pids = plan[mod]
        pids_iter = list(pids)
        # 1) перезапись существующих записей
        for eid in ids:
            if not pids_iter:
                break
            pid = pids_iter.pop(0)
            p = cat[pid]
            fields = {'id': str(eid), 'category': CAT[mod], 'title': p['title'],
                      'description': p['short'], 'message': S._h(pid, p['price'],
                                                                 p['title'], p['short'],
                                                                 '#бизнес-план #готовый-старт #заработок #своё-дело'),
                      'message_type': 'html', 'includehtml_msg': 'yes',
                      'pending': '0', 'end2br_msg': 'no'}
            try:
                r = S._uapi_req(B, tok, 'PUT', f'/{mod}', fields,
                                file_field=FF[mod], file_path=p['photo']
                                if os.path.isfile(p['photo']) else None)
                err = r.get('error') if isinstance(r, dict) else 'no-dict'
                if err:
                    log(f'[{mod}] edit {eid}<-{pid} ОШИБКА {str(err)[:90]}')
                    stats['err'] += 1
                else:
                    stats['edit_ok'] += 1
                    log(f'[{mod}] edit {eid} <- товар {pid} OK «{p["title"][:38]}»')
            except Exception as e:  # noqa: BLE001
                log(f'[{mod}] edit {eid}<-{pid} EXC {repr(e)[:90]}')
                stats['err'] += 1
            time.sleep(1.2)
        # 2) добавление остальных
        for pid in pids_iter:
            p = cat[pid]
            fields = {'category': CAT[mod], 'title': p['title'],
                      'description': p['short'], 'message': S._h(pid, p['price'],
                                                                 p['title'], p['short'],
                                                                 '#бизнес-план #готовый-старт #заработок #своё-дело'),
                      'message_type': 'html', 'includehtml_msg': 'yes',
                      'pending': '0', 'end2br_msg': 'no'}
            try:
                r = S._uapi_req(B, tok, 'POST', f'/{mod}', fields,
                                file_field=FF[mod], file_path=p['photo']
                                if os.path.isfile(p['photo']) else None)
                err = r.get('error') if isinstance(r, dict) else 'no-dict'
                if err:
                    log(f'[{mod}] add {pid} ОШИБКА {str(err)[:90]}')
                    stats['err'] += 1
                else:
                    stats['add_ok'] += 1
                    log(f'[{mod}] add товар {pid} OK «{p["title"][:38]}»')
            except Exception as e:  # noqa: BLE001
                log(f'[{mod}] add {pid} EXC {repr(e)[:90]}')
                stats['err'] += 1
            time.sleep(1.2)
    log(f'=== ИТОГО: edits={stats["edit_ok"]} adds={stats["add_ok"]} err={stats["err"]} ===')
    open(WORK + '/uapi_fix3.done', 'w').write(str(stats))


if __name__ == '__main__':
    main()
