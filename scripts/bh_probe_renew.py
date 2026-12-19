#!/usr/bin/env python3
"""Пробник API bot-hosting: статус деплоя, аккаунт/баланс, поиск эндпоинта продления."""
import json, urllib.request, urllib.error

BASE = 'https://bot-hosting.net/api/v1'
ID = '0de521b3-cf2a-4b20-af34-ac902d1ca655'
KEY = json.load(open('/home/z/my-project/scripts/.bot_hosting_key.json'))['api_key']


def call(method, path, body=None):
    req = urllib.request.Request(
        f'{BASE}{path}', method=method,
        data=json.dumps(body).encode() if body is not None else None,
        headers={'Authorization': 'Bearer ' + KEY, 'Content-Type': 'application/json'})
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            raw = r.read().decode()
            try:
                return r.status, json.loads(raw)
            except Exception:
                return r.status, raw[:200]
    except urllib.error.HTTPError as e:
        try:
            return e.code, json.loads(e.read().decode())
        except Exception:
            return e.code, '(non-json)'


print('=== 1. Deployment info ===')
s, r = call('GET', f'/deployments/{ID}')
print(s, json.dumps(r, ensure_ascii=False)[:1200])

print('=== 2. Deployment stats/uptime ===')
for p in (f'/deployments/{ID}/stats', f'/deployments/{ID}/info'):
    s, r = call('GET', p)
    print(p, '->', s, str(r)[:400])

print('=== 3. Account ===')
for p in ('/account', '/me', '/user', '/profile'):
    s, r = call('GET', p)
    print(p, '->', s, str(r)[:400])
