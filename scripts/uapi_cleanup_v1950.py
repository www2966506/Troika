# -*- coding: utf-8 -*-
"""v19.5.0 fix (агент 18.12): очистка старых записей на сайте + перегенерация
PRODUCTS_UAPI под новый каталог «ГОТОВЫЙ СТАРТ» (id 100-140).
1) DELETE всех записей board/load/dir на x99999.ru через uAPI.
2) Замена захардкоженного PRODUCTS_UAPI (№33-41, старые гайды) на 41 новый план.
Лог: relay_work/uapi_cleanup.log
"""
import sys, os, json, sqlite3, time, pprint

sys.path.insert(0, '/home/container/app')
WORK = '/home/container/relay_work'
LOG = WORK + '/uapi_cleanup.log'


def log(m):
    with open(LOG, 'a', encoding='utf-8') as f:
        f.write(time.strftime('%H:%M:%S') + ' ' + str(m)[:300] + '\n')


def cleanup():
    import shop_ai as S
    tok = S._uapi_tok(WORK)
    log(f'BASE={S.BASE}')
    for mod in ('board', 'dir', 'load'):
        try:
            ents = S._uapi_req(S.BASE, tok, 'GET', f'/{mod}')
            lst = ents if isinstance(ents, list) else ents.get('entries') or []
            log(f'{mod}: на сайте {len(lst)} записей')
            for e in lst:
                if not isinstance(e, dict):
                    continue
                eid = e.get('id') or e.get('entry_id') or e.get('uid')
                title = str(e.get('title', ''))[:45]
                done = None
                for meth, path, fields in (
                        ('DELETE', f'/{mod}/{eid}', None),
                        ('POST', f'/{mod}/delete', {'id': str(eid)}),
                        ('POST', f'/{mod}', {'id': str(eid), 'method': 'delete'})):
                    try:
                        r = S._uapi_req(S.BASE, tok, meth, path, fields)
                        err = r.get('error') if isinstance(r, dict) else None
                        if not err:
                            done = f'{meth} {path} OK'
                            break
                        done = f'{meth} {path}: {str(err)[:60]}'
                    except Exception as ex:  # noqa: BLE001
                        done = f'{meth}: {str(ex)[:60]}'
                log(f'  [{mod}] {eid} "{title}" -> {done}')
                time.sleep(1)
        except Exception as ex:  # noqa: BLE001
            log(f'{mod}: GET ошибка {repr(ex)[:150]}')


def patch_products_uapi():
    import shop_ai as S
    con = sqlite3.connect('/home/container/troika.db')
    rows = con.execute('select id, title, subtitle, description, price_rub '
                       'from products where id between 100 and 140 '
                       'order by id').fetchall()
    assert len(rows) == 41, f'ожидали 41 товар, получили {len(rows)}'
    newlist = []
    for pid, title, sub, desc, price in rows:
        short = (desc or sub or '').strip().replace('\r', ' ').replace('\n', ' ')
        if len(short) > 220:
            short = short[:217].rstrip() + '…'
        tags = '#бизнес-план #готовый-старт #заработок #своё-дело'
        newlist.append({
            'num': pid, 'price': int(price), 'title': title.strip(),
            'short': short, 'html': S._h(pid, int(price), title.strip(),
                                         short, tags),
        })
    src = open('/home/container/app/shop_ai.py', encoding='utf-8').read()
    i = src.index('PRODUCTS_UAPI = [')
    j = src.index('\n]\n', i)
    block = ('PRODUCTS_UAPI = [\n# v19.5.0-fix (агент 18.12): каталог сгенерирован '
             'из БД (товары 100-140)\n'
             + pprint.pformat(newlist, width=96, sort_dicts=False)
             + '\n]\n')
    open('/home/container/app/shop_ai.py', 'w', encoding='utf-8').write(
        src[:i] + block + src[j + 3:])
    log(f'PRODUCTS_UAPI заменён: {len(newlist)} товаров '
        f'(старый блок {j - i} симв, новый {len(block)})')


if __name__ == '__main__':
    ph = sys.argv[1] if len(sys.argv) > 1 else 'all'
    if ph in ('all', 'cleanup'):
        cleanup()
    if ph in ('all', 'patch'):
        patch_products_uapi()
