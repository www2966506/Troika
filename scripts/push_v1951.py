#!/usr/bin/env python3
"""Доставить файл в контейнер bot-hosting (base64 кусками, ретраи на 429).
Использование: python3 push_v1951.py <локальный> <путь-в-контейнере> [py_compile]"""
import base64, json, sys, time, urllib.request, urllib.error

BASE = 'https://bot-hosting.net/api/v1'
ID = '0de521b3-cf2a-4b20-af34-ac902d1ca655'
KEY = json.load(open('/home/z/my-project/scripts/.bot_hosting_key.json'))['api_key']

LOCAL = sys.argv[1]
REMOTE = sys.argv[2]
COMPILE = len(sys.argv) > 3 and sys.argv[3] == 'py_compile'


def shell(command, tries=8):
    for t in range(tries):
        try:
            req = urllib.request.Request(
                f'{BASE}/deployments/{ID}/shell', method='POST',
                data=json.dumps({'command': command}).encode(),
                headers={'Authorization': 'Bearer ' + KEY,
                         'Content-Type': 'application/json'})
            r = json.load(urllib.request.urlopen(req, timeout=120))
            return r.get('output', ''), r.get('exitCode') or 0
        except urllib.error.HTTPError as e:
            if e.code == 429:
                time.sleep(5.5)
                continue
            raise
    raise RuntimeError('rate limited: ' + command[:60])


out, rc = shell(f"test -f {REMOTE} && cp {REMOTE} {REMOTE}.bak-v1950 && echo BACKUP_OK || echo NEW_FILE")
print(out.strip())

b64 = base64.b64encode(open(LOCAL, 'rb').read()).decode()
chunks = [b64[i:i + 3500] for i in range(0, len(b64), 3500)]
print(f'{LOCAL} -> {REMOTE}: {len(chunks)} chunks')
shell(f"echo -n '' > {REMOTE}.b64")
for i, ch in enumerate(chunks):
    out, rc = shell(f"printf '%s' '{ch}' >> {REMOTE}.b64")
    if rc:
        raise SystemExit(f'chunk {i+1} failed: {out[:120]}')
    time.sleep(1.0)
    if (i + 1) % 10 == 0:
        print(f'  {i+1}/{len(chunks)}', flush=True)
out, rc = shell(f"base64 -d {REMOTE}.b64 > {REMOTE} && rm {REMOTE}.b64 && wc -c {REMOTE}")
print(out.strip())
if rc:
    raise SystemExit('decode failed')
if COMPILE:
    out, rc = shell(f"python3 -m py_compile {REMOTE} && echo COMPILE_OK")
    print(out.strip())
    if rc:
        raise SystemExit('py_compile failed')
print('DELIVERED', REMOTE)
