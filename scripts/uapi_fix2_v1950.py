# -*- coding: utf-8 -*-
"""v19.5.0 fix2 (агент 18.12):
1) Чинит структуру PRODUCTS_UAPI (лишние внешние скобки от pformat).
2) Удаляет 18 старых записей с сайта x99999.ru (ID из публичных страниц).
Лог: relay_work/uapi_fix2.log
"""
import sys, os, ast, re, time, urllib.request

sys.path.insert(0, '/home/container/app')
WORK = '/home/container/relay_work'
LOG = WORK + '/uapi_fix2.log'


def log(m):
    with open(LOG, 'a', encoding='utf-8') as f:
        f.write(time.strftime('%H:%M:%S') + ' ' + str(m)[:300] + '\n')


def fix_list_structure():
    src = open('/home/container/app/shop_ai.py', encoding='utf-8').read()
    i = src.index('PRODUCTS_UAPI = [')
    marker = ']\n]\n'
    j = src.index(marker, i)
    inner = src[src.index("[{'num': 100,", i): j + 1]
    lst = ast.literal_eval(inner)
    assert isinstance(lst, list) and len(lst) == 41, f'ожидали 41, вышло {len(lst)}'
    assert lst[0]['num'] == 100 and lst[-1]['num'] == 140, 'не те номера'
    src = src[:i] + 'PRODUCTS_UAPI = ' + repr(lst) + '\n' + src[j + len(marker):]
    open('/home/container/app/shop_ai.py', 'w', encoding='utf-8').write(src)
    log(f'structure fixed: 41 товаров, {lst[0]["num"]}..{lst[-1]["num"]}')
    import shop_ai
    importlib_reload = __import__('importlib').reload(shop_ai)
    assert len(importlib_reload.PRODUCTS_UAPI) == 41
    log('import shop_ai OK, первый num='
        + str(importlib_reload.PRODUCTS_UAPI[0]['num']))


def entry_ids(page, module):
    html = urllib.request.urlopen(urllib.request.Request(
        page, headers={'User-Agent': 'Mozilla/5.0'}), timeout=30).read().decode('utf-8', 'ignore')
    open('/tmp/' + module + '.html', 'w').write(html)
    ids = set()
    for m in re.finditer(r'/' + module + r'/[a-z0-9_/]*/(\d+-\d+-\d+-(\d+))"', html):
        ids.add(int(m.group(2)))
    return ids


def delete_old():
    import shop_ai as S
    tok = S._uapi_tok(WORK)
    for mod in ('board', 'dir', 'load'):
        try:
            ids = entry_ids('https://x99999.ru/' + mod + '/', mod)
        except Exception as e:  # noqa: BLE001
            log(f'{mod}: страница недоступна {repr(e)[:100]}')
            continue
        log(f'{mod}: на странице найдено записей: {len(ids)} -> {sorted(ids)[:12]}')
        for eid in sorted(ids):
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
            log(f'  [{mod}] id={eid} -> {done}')
            time.sleep(1)


if __name__ == '__main__':
    ph = sys.argv[1] if len(sys.argv) > 1 else 'all'
    if ph in ('all', 'fix'):
        fix_list_structure()
    if ph in ('all', 'delete'):
        delete_old()
