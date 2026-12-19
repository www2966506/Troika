#!/usr/bin/env python3
"""Доставить скрипт в контейнер bot-hosting (base64 — без проблем с кавычками) и выполнить.

Использование: python3 push_fix_pay.py <имя-файла> [--no-run]
"""
import base64
import json
import sys
import urllib.request

BASE = 'https://bot-hosting.net/api/v1'
ID = '0de521b3-cf2a-4b20-af34-ac902d1ca655'
KEY = json.load(open('/home/z/my-project/scripts/.bot_hosting_key.json'))['api_key']
SRC = sys.argv[1] if len(sys.argv) > 1 else '/home/z/my-project/scripts/fix_pay_requisites.py'
RUN = '--no-run' not in sys.argv
REMOTE = '/home/container/' + SRC.rsplit('/', 1)[-1]


def shell(command):
    req = urllib.request.Request(
        f'{BASE}/deployments/{ID}/shell', method='POST',
        data=json.dumps({'command': command}).encode(),
        headers={'Authorization': 'Bearer ' + KEY,
                 'Content-Type': 'application/json'})
    r = json.load(urllib.request.urlopen(req, timeout=120))
    print(r.get('output', ''))
    if r.get('exitCode'):
        print(f'[exit {r["exitCode"]}]')
    return r.get('exitCode') or 0


b64 = base64.b64encode(open(SRC, 'rb').read()).decode()
chunks = [b64[i:i + 3500] for i in range(0, len(b64), 3500)]  # лимит API: 4000 симв/команда
cmd = f"echo -n '' > {REMOTE}.b64"
shell(cmd)
for i, ch in enumerate(chunks):
    rc = shell(f"printf '%s' '{ch}' >> {REMOTE}.b64")
    if rc:
        raise SystemExit(f'кусок {i + 1} не долетел')
rc = shell(f"base64 -d {REMOTE}.b64 > {REMOTE} && rm {REMOTE}.b64 && "
           f"python3 -m py_compile {REMOTE} && echo 'скрипт доставлен, синтаксис ОК'")
if rc:
    raise SystemExit('доставка сломалась')
if RUN:
    raise SystemExit(shell(f'python3 {REMOTE}'))
