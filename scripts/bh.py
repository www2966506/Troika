#!/usr/bin/env python3
"""Помощник управления деплойментом Тройки через bot-hosting API.
Использование:
  python3 bh.py shell "команда"      — выполнить команду в контейнере
  python3 bh.py power restart        — рестарт деплоймента
  python3 bh.py logs [N]             — последние N строк логов
"""
import json, sys, urllib.request

BASE = 'https://bot-hosting.net/api/v1'
ID = '0de521b3-cf2a-4b20-af34-ac902d1ca655'
KEY = json.load(open('/home/z/my-project/scripts/.bot_hosting_key.json'))['api_key']


def call(method, path, body=None):
    req = urllib.request.Request(
        f'{BASE}/deployments/{ID}/{path}', method=method,
        data=json.dumps(body).encode() if body is not None else None,
        headers={'Authorization': 'Bearer ' + KEY,
                 'Content-Type': 'application/json'})
    try:
        r = json.load(urllib.request.urlopen(req, timeout=120))
    except urllib.error.HTTPError as e:
        print('HTTP', e.code, e.read().decode()[:300])
        sys.exit(1)
    return r


def main():
    cmd = sys.argv[1]
    if cmd == 'shell':
        r = call('POST', 'shell', {'command': sys.argv[2]})
        print(r.get('output', ''))
        if r.get('exitCode'):
            print(f'[exit {r["exitCode"]}]')
        sys.exit(r.get('exitCode') or 0)
    elif cmd == 'power':
        print(json.dumps(call('POST', 'power', {'action': sys.argv[2]}),
                         ensure_ascii=False))
    elif cmd == 'logs':
        n = sys.argv[2] if len(sys.argv) > 2 else '60'
        r = call('GET', f'logs?size={n}')
        print('\n'.join(r.get('lines', [])))
    else:
        print(__doc__)
        sys.exit(2)


if __name__ == '__main__':
    main()
