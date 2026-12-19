# -*- coding: utf-8 -*-
"""v19.5.0 fix (агент 18.12): пересборка 41 PDF новых товаров «ГОТОВЫЙ СТАРТ»
из вшитого контента (content_json) с правильными обложками prod_<id>.png.
Причина: _match_existing_pdf привязал новые товары к чужим старым PDF-гайдам.
Идемпотентен: правильный PDF (>50КБ) не пересобирается. Лог: relay_work/pdf_fix.log
"""
import sys, os, json, sqlite3, time

sys.path.insert(0, '/home/container/app')
DB = '/home/container/troika.db'
LOG = '/home/container/relay_work/pdf_fix.log'


def log(m):
    with open(LOG, 'a', encoding='utf-8') as f:
        f.write(time.strftime('%H:%M:%S') + ' ' + m + '\n')


def main():
    import pdf as pdfmod
    con = sqlite3.connect(DB)
    ids = [r[0] for r in con.execute(
        'select id from products where id between 100 and 140 order by id')]
    log(f'=== старт пересборки, товаров: {len(ids)} ===')
    ok = fail = 0
    for pid in ids:
        row = con.execute('select title, subtitle, content_json from products '
                          'where id=?', (pid,)).fetchone()
        if not row:
            log(f'{pid}: нет в БД')
            fail += 1
            continue
        title, subtitle, cj = row
        try:
            content = json.loads(cj or '[]')
            if not content:
                log(f'{pid}: ПУСТОЙ content_json — пропуск')
                fail += 1
                continue
            out = f'products/prod_{pid}.pdf'
            path = '/home/container/' + out
            if os.path.exists(path) and os.path.getsize(path) > 50000:
                log(f'{pid}: правильный PDF уже есть ({os.path.getsize(path)}B) — скип')
            else:
                product = {'id': pid, 'title': title,
                           'subtitle': subtitle or '', 'content': content}
                pdfmod.build(product, path)
                log(f'{pid}: собран {out} ({os.path.getsize(path)}B)')
            con.execute('update products set file_path=? where id=?', (out, pid))
            con.commit()
            ok += 1
        except Exception as e:  # noqa: BLE001
            log(f'{pid}: ОШИБКА {repr(e)[:200]}')
            fail += 1
    log(f'=== ИТОГО: ok={ok} fail={fail} ===')
    with open('/home/container/relay_work/pdf_fix.done', 'w') as f:
        f.write(f'ok={ok} fail={fail}')


if __name__ == '__main__':
    main()
