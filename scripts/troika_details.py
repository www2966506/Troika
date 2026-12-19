# Детали продуктов 6 и 7: состав content_json + tg_post
import sqlite3, json

con = sqlite3.connect('/home/z/my-project/download/troika-agent/troika.db')
cur = con.cursor()

for pid in (5, 6, 7):
    row = cur.execute(
        "SELECT title, price_rub, content_json, tg_post FROM products WHERE id=?", (pid,)
    ).fetchone()
    title, price, cjson, tgpost = row
    print('=' * 90)
    print(f'id={pid} | {price} руб. | {title}')
    print('=' * 90)
    try:
        data = json.loads(cjson)
        print(f'СЕКЦИЙ: {len(data)}')
        for i, sec in enumerate(data, 1):
            t = sec.get('title', '')
            txt = sec.get('text', '')
            print(f'\n[{i}] {t}  (знаков: {len(txt)})')
            print(txt[:700].replace('\n', ' | '))
            if len(txt) > 700:
                print('   ...')
    except Exception as e:
        print('content_json ERR:', e)
    print('\n--- TG POST ---')
    print((tgpost or '(нет)')[:1500])
    print()
