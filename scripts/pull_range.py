#!/usr/bin/env python3
"""Тянет диапазон строк файла из контейнера: pull_range.py SRC START END DST"""
import base64, sys, os, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from pull_file import call_retry

SRC, START, END, DST = sys.argv[1], int(sys.argv[2]), int(sys.argv[3]), sys.argv[4]
cmd = f"sed -n '{START},{END}p' {SRC} | base64 -w0"
r = call_retry(cmd)
if r.get('exitCode'):
    print('exit', r['exitCode']); sys.exit(1)
# большой вывод режется лимитом — тянем поддиапазонами по 60 строк если нужно
try:
    data = base64.b64decode(r['output'].strip())
except Exception:
    print('output truncated, pulling in subranges'); data = bytearray()
    s = START
    while s <= END:
        e = min(s + 59, END)
        rr = call_retry(f"sed -n '{s},{e}p' {SRC} | base64 -w0")
        data += base64.b64decode(rr['output'].strip())
        s = e + 1
        time.sleep(1.0)
os.makedirs(os.path.dirname(DST), exist_ok=True)
open(DST, 'wb').write(data)
print('SAVED', DST, len(data), 'bytes')
