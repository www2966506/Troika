#!/usr/bin/env python3
"""Тянет файл из контейнера bot-hosting по кускам (лимит shell ~2.7КБ raw за вызов).
Использование: python3 pull_file.py /home/container/app/shop_ai.py /path/dst.py"""
import base64, sys, os, time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bh  # reuse call()


def call_retry(cmd, tries=6):
    for t in range(tries):
        try:
            return bh.call('POST', 'shell', {'command': cmd})
        except SystemExit:
            time.sleep(6)
            continue
    raise RuntimeError('rate limited too long: ' + cmd[:80])


def main():
    SRC, DST = sys.argv[1], sys.argv[2]
    r = call_retry(f'stat -c "%s" {SRC}')
    size = int(r['output'].strip())
    CHUNK = 2400
    n = (size + CHUNK - 1) // CHUNK
    print(f'{SRC}: {size} bytes, {n} chunks')
    os.makedirs(os.path.dirname(DST), exist_ok=True)
    buf = bytearray()
    for i in range(n):
        off = i * CHUNK
        cmd = f'dd if={SRC} bs=1 skip={off} count={CHUNK} 2>/dev/null | base64 -w0'
        r = call_retry(cmd)
        b64 = r['output'].strip()
        if r.get('exitCode'):
            print('chunk', i, 'exit', r.get('exitCode')); sys.exit(1)
        buf += base64.b64decode(b64)
        time.sleep(1.1)
        if (i + 1) % 20 == 0:
            print(f'  {i+1}/{n}', flush=True)
    assert len(buf) == size, f'size mismatch {len(buf)} != {size}'
    open(DST, 'wb').write(buf)
    print('SAVED', DST, len(buf), 'bytes')


if __name__ == '__main__':
    main()
