# -*- coding: utf-8 -*-
"""v19.5.0 fix4 (агент 18.12): РЕКОНСИЛИЯ витрины x99999.ru.
Для каждого модуля (board, dir, load):
  1) честный скан листинга (без дублей, без ссылок пагинации, все страницы);
  2) сопоставление записей с товарами 100-140: записи сортируются по id,
     i-я запись получает товар 100+i (редактирование PUT + фото);
  3) лишние записи (сверх 41) прячутся: pending=1 + title «…»;
  4) недостающие товары добавляются (POST + фото).
Проверка — серверная правда (uAPI), кеш листинга догоняет сам.
Лог: relay_work/uapi_fix4.log
"""
import sys, os, json, sqlite3, time, re, urllib.request

sys.path.insert(0, '/home/container/app')
WORK = '/home/container/relay_work'
LOG = WORK + '/uapi_fix4.log'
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
    """Все ID записей модуля: скан страниц, без дублей и пагинации."""
    ids = []
    for page in range(1, 8):
        url = f'{B}/{module}/' if page == 1 else f'{B}/{module}/0-0-0-0-{page}'
        try:
            h = urllib.request.urlopen(urllib.request.Request(
                url, headers={'User-Agent': 'Mozilla/5.0'}),
                timeout=30).read().decode('utf-8', 'ignore')
        except Exception:  # noqa: BLE001
            break
        found = False
        for m in re.finditer(r'/' + module + r'/[a-z0-9_/.-]*?(\d+-\d+-\d+-(\d+))["\'<]',
                             h):
            full, eid = m.group(1), int(m.group(2))
            if full.startswith('0-0-0-0-'):
                continue  # ссылка пагинации
            found = True
            if eid not in ids:
                ids.append(eid)
        if not found:
            break
        time.sleep(0.5)
    return sorted(ids)


def put_edit(S, tok, mod, eid, p):
    fields = {'id': str(eid), 'category': CAT[mod], 'title': p['title'],
              'description': p['short'],
              'message': S._h(p['num'], p['price'], p['title'], p['short'],
                              '#бизнес-план #готовый-старт #заработок #своё-дело'),
              'message_type': 'html', 'includehtml_msg': 'yes',
              'pending': '0', 'end2br_msg': 'no'}
    return S._uapi_req(B, tok, 'PUT', f'/{mod}', fields,
                       file_field=FF[mod], file_path=p['photo']
                       if os.path.isfile(p['photo']) else None)


def post_add(S, tok, mod, p):
    fields = {'category': CAT[mod], 'title': p['title'],
              'description': p['short'],
              'message': S._h(p['num'], p['price'], p['title'], p['short'],
                              '#бизнес-план #готовый-старт #заработок #своё-дело'),
              'message_type': 'html', 'includehtml_msg': 'yes',
              'pending': '0', 'end2br_msg': 'no'}
    return S._uapi_req(B, tok, 'POST', f'/{mod}', fields,
                       file_field=FF[mod], file_path=p['photo']
                       if os.path.isfile(p['photo']) else None)


def main(mods=('board', 'dir', 'load')):
    import shop_ai as S
    tok = S._uapi_tok(WORK)
    cat = catalog()
    log(f'каталог: {len(cat)} товаров')
    stats = {'edit': 0, 'add': 0, 'hide': 0, 'err': 0}
    for mod in mods:
        ids = site_ids(mod)
        log(f'{mod}: записей на сайте {len(ids)}: {ids[:45]}')
        pids = list(range(100, 141))
        # сопоставление: i-я запись -> товар 100+i
        for i, eid in enumerate(ids):
            if i >= len(pids):
                break  # остальные — скрыть ниже
            p = cat[pids[i]]
            try:
                r = put_edit(S, tok, mod, eid, p)
                err = r.get('error') if isinstance(r, dict) else 'no-dict'
                if err:
                    log(f'[{mod}] edit {eid}<-{pids[i]} ОШИБКА {str(err)[:90]}')
                    stats['err'] += 1
                else:
                    stats['edit'] += 1
            except Exception as e:  # noqa: BLE001
                log(f'[{mod}] edit {eid}<-{pids[i]} EXC {repr(e)[:90]}')
                stats['err'] += 1
            time.sleep(1.2)
        # лишние записи — скрыть
        for eid in ids[len(pids):]:
            try:
                r = S._uapi_req(B, tok, 'PUT', f'/{mod}',
                                {'id': str(eid), 'pending': '1',
                                 'title': '— архив —', 'description': ''})
                err = r.get('error') if isinstance(r, dict) else 'no-dict'
                if err:
                    log(f'[{mod}] hide {eid} ОШИБКА {str(err)[:90]}')
                    stats['err'] += 1
                else:
                    stats['hide'] += 1
            except Exception as e:  # noqa: BLE001
                log(f'[{mod}] hide {eid} EXC {repr(e)[:90]}')
                stats['err'] += 1
            time.sleep(1.0)
        # недостающие товары — добавить
        for pid in pids[len(ids):]:
            p = cat[pid]
            try:
                r = post_add(S, tok, mod, p)
                err = r.get('error') if isinstance(r, dict) else 'no-dict'
                if err:
                    log(f'[{mod}] add {pid} ОШИБКА {str(err)[:90]}')
                    stats['err'] += 1
                else:
                    stats['add'] += 1
            except Exception as e:  # noqa: BLE001
                log(f'[{mod}] add {pid} EXC {repr(e)[:90]}')
                stats['err'] += 1
            time.sleep(1.2)
        log(f'{mod}: после — edits/hides/adds: {stats}')
    log(f'=== ИТОГО: {stats} ===')
    open(WORK + '/uapi_fix4.done', 'w').write(str(stats))


if __name__ == '__main__':
    mods = tuple(sys.argv[1].split(',')) if len(sys.argv) > 1 else ('board', 'dir', 'load')
    main(mods)
