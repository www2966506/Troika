#!/usr/bin/env python3
"""Поиск эндпоинта продления деплоймента bot-hosting."""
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
                return r.status, raw[:300]
    except urllib.error.HTTPError as e:
        try:
            data = e.read().decode()
            try:
                return e.code, json.loads(data)
            except Exception:
                return e.code, data[:200]
        except Exception:
            return e.code, '(no body)'


print('=== GET /deployments (список, ищем expiry/prolong) ===')
s, r = call('GET', '/deployments')
print(s, json.dumps(r, ensure_ascii=False)[:1500])

print('=== Попытки продления (POST) ===')
for name, body in (
    ('prolong', {}),
    ('renew', {}),
    ('extend', {}),
    ('prolong', {'days': 4}),
):
    s, r = call('POST', f'/deployments/{ID}/{name}', body)
    print(f'POST /deployments/{{id}}/{name} {body} -> {s} {str(r)[:300]}')

print('=== Кредиты/награды аккаунта ===')
for p in ('/account/credits', '/account/rewards', '/account/billing', '/account/subscription'):
    s, r = call('GET', p)
    print(p, '->', s, str(r)[:300])
