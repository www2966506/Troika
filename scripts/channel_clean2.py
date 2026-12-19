#!/usr/bin/env python3
"""Чистка канала v2 — опознание пивот-постов по ссылкам buy_100..140 в тексте.

Правило: пост остаётся, если в его тексте есть ?start=buy_N, N в [100..140],
или это закреп («МАГАЗИН» в тексте). Всё остальное — хлам/старые гайды — удаляем.
Посты старше 48 ч бот удалить не может — их собираем в список для юзера.
"""
import json
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request

sys.path.insert(0, '/home/container/app')
import db  # noqa: E402

BOT = db.get_setting('tg_bot_token') or db.CONFIG['defaults']['tg_bot_token']
CHAT = db.get_setting('tg_channel') or '@poleznye_gaidy'
API = f'https://api.telegram.org/bot{BOT}'
LOG = open('/home/container/relay_work/channel_clean2.log', 'w', encoding='utf-8')


def out(m):
    LOG.write(m + '\n')
    LOG.flush()


def tg_delete(msg_id):
    data = urllib.parse.urlencode({'chat_id': CHAT, 'message_id': msg_id}).encode()
    for _ in range(3):
        try:
            r = json.load(urllib.request.urlopen(
                urllib.request.Request(f'{API}/deleteMessage', data=data), timeout=30))
            return r.get('ok'), r.get('description', '')
        except urllib.error.HTTPError as e:
            try:
                d = json.loads(e.read().decode())
                desc = d.get('description', '')
            except Exception:  # noqa: BLE001
                desc = str(e)
            if 'Too Many Requests' in desc:
                time.sleep(5)
                continue
            return False, desc
        except Exception as e:  # noqa: BLE001
            desc = str(e)[:80]
            time.sleep(2)
    return False, 'timeout'


def fetch_posts():
    """Собрать id+текст+дату всех постов из веб-версии канала."""
    posts, before = {}, None
    for page in range(40):
        url = f'https://t.me/s/{CHAT.lstrip("@")}' + (f'?before={before}' if before else '')
        html = urllib.request.urlopen(url, timeout=30).read().decode('utf-8', 'replace')
        chunks = html.split('data-post="poleznye_gaidy/')[1:]
        ids = []
        for ch in chunks:
            try:
                mid = int(ch.split('"', 1)[0])
            except ValueError:
                continue
            m = re.search(r'tgme_widget_message_text[^"]*"[^>]*>(.*?)</div>', ch, re.S)
            text = re.sub(r'<[^>]+>', ' ', m.group(1)) if m else ''
            dm = re.search(r'datetime="([^"]+)"', ch)
            if mid not in posts:
                posts[mid] = {'text': text, 'dt': dm.group(1) if dm else '?'}
                ids.append(mid)
        if len(ids) < 2:
            break
        before = min(ids) - 1
        time.sleep(0.4)
    return posts


posts = fetch_posts()
out(f'постов собрано из веб-версии: {len(posts)}')

keep, delete = [], []
for mid, info in sorted(posts.items()):
    nums = {int(n) for n in re.findall(r'start=buy_(\d+)', info['text'])}
    if 'МАГАЗИН' in info['text'].upper() or (nums & set(range(100, 141))):
        keep.append(mid)
    else:
        delete.append((mid, info, 'не пивот'))

out(f'keep: {len(keep)} | на удаление: {len(delete)}')
out(f'keep-ids: {sorted(keep)}')

deleted = kept_alive = manual = 0
manual_list = []
for mid, info, why in delete:
    ok, desc = tg_delete(mid)
    if ok:
        deleted += 1
    elif '48 hours' in desc or 'delete for everyone' in desc.lower():
        manual_list.append((mid, info['dt'], info['text'][:50]))
        manual += 1
    elif 'not found' in desc or "can't be deleted" in desc:
        manual_list.append((mid, info['dt'], info['text'][:50]))
        manual += 1
    else:
        out(f'  ?? {mid} [{why}]: {desc[:80]}')
    time.sleep(1.0)

out(f'ИТОГ: удалено {deleted}, не смог (старше 48 ч): {manual}')
if manual_list:
    json.dump([{'msg': m, 'dt': d, 'text': t} for m, d, t in manual_list],
              open('/home/container/relay_work/manual_delete.json', 'w',
                   encoding='utf-8'), ensure_ascii=False, indent=1)
out('список ручного удаления: relay_work/manual_delete.json')
LOG.close()
