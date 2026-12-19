# -*- coding: utf-8 -*-
"""v19.5.0 fix5 (агент 18.12): финальная реконсиляция витрины x99999.ru.
Перечисление записей — ТОЛЬКО через uAPI-чтение (PUT {id}) по известному
диапазону id (HTML-листинг показывает лишь последнюю страницу — ненадёжен).
Логика на модуль (board, dir):
  1) инвентаризация: id -> (title, pending) для всех живых записей диапазона;
  2) сортировка по id; i-я запись получает товар 100+i (PUT-правка + фото);
  3) лишние — прячутся (pending=1, титул «— архив —»);
  4) недостающие — добавляются (POST + фото).
Лог: relay_work/uapi_fix5.log
"""
import sys, os, json, sqlite3, time

sys.path.insert(0, '/home/container/app')
WORK = '/home/container/relay_work'
LOG = WORK + '/uapi_fix5.log'
B = 'https://x99999.ru'
FF = {'board': 'cover', 'load': 'screenshot', 'dir': 'screenshot'}
CAT = {'board': '12', 'load': '8', 'dir': '8'}
RANGE = {'board': range(600, 700), 'dir': range(28530, 28580)}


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


def inventory(S, tok, mod):
    """id -> короткий титул для всех живых записей в диапазоне."""
    inv = {}
    for eid in RANGE[mod]:
        try:
            r = S._uapi_req(B, tok, 'PUT', f'/{mod}', {'id': str(eid)})
            if isinstance(r, dict) and r.get('title') is not None \
                    and r.get('error') is None:
                inv[eid] = str(r.get('title'))[:60]
        except Exception:  # noqa: BLE001
            pass
        time.sleep(0.35)
    return inv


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


def main(mods=('board', 'dir')):
    import shop_ai as S
    tok = S._uapi_tok(WORK)
    cat = catalog()
    log(f'каталог: {len(cat)} товаров, модули: {mods}')
    stats = {'edit': 0, 'add': 0, 'hide': 0, 'err': 0}
    for mod in mods:
        inv = inventory(S, tok, mod)
        ids = sorted(inv)
        log(f'{mod}: живых записей {len(ids)}: {ids[:50]}')
        pids = list(range(100, 141))
        # скрыть записи-архивы и старые тайтлы: сопоставляем по порядку id
        for i, eid in enumerate(ids):
            if i >= len(pids):
                break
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
        for eid in ids[len(pids):]:
            try:
                r = S._uapi_req(B, tok, 'PUT', f'/{mod}',
                                {'id': str(eid), 'pending': '1',
                                 'title': '— архив —'})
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
        for pid in pids[len(ids):]:
            p = cat[pid]
            fields = {'category': CAT[mod], 'title': p['title'],
                      'description': p['short'],
                      'message': S._h(pid, p['price'], p['title'], p['short'],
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
                    stats['add'] += 1
            except Exception as e:  # noqa: BLE001
                log(f'[{mod}] add {pid} EXC {repr(e)[:90]}')
                stats['err'] += 1
            time.sleep(1.2)
        log(f'{mod}: после — {stats}')
    log(f'=== ИТОГО: {stats} ===')
    open(WORK + '/uapi_fix5.done', 'w').write(str(stats))


if __name__ == '__main__':
    mods = tuple(sys.argv[1].split(',')) if len(sys.argv) > 1 else ('board', 'dir')
    main(mods)
