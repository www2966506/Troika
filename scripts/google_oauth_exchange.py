#!/usr/bin/env python3
"""Обмен OAuth-кода Google на токены (access + refresh).

Аргумент: полный URL из адресной строки после «Разрешить»
(показывает ошибку localhost — это нормально) или сам код.
Секрет читается из client_secret JSON, в вывод НЕ печатается.
"""
import json, sys, os, re, urllib.parse, urllib.request

SECRET_FILE = ('/home/z/my-project/upload/'
               'client_secret_54885775470-0nea6atnpkn9dgvn6442f1doiajsp87k'
               '.apps.googleusercontent.com.json')
OUT = '/home/z/my-project/download/google_oauth_tokens.json'
REDIRECT_URI = 'http://localhost:1'


def main():
    arg = sys.argv[1].strip() if len(sys.argv) > 1 else ''
    m = re.search(r'[?&]code=([^&\s]+)', arg)
    code = urllib.parse.unquote(m.group(1)) if m else arg
    if not code:
        print('НЕТ КОДА: передай URL из адресной строки или сам код')
        sys.exit(1)
    d = json.load(open(SECRET_FILE))['installed']
    data = urllib.parse.urlencode({
        'code': code,
        'client_id': d['client_id'],
        'client_secret': d['client_secret'],
        'redirect_uri': REDIRECT_URI,
        'grant_type': 'authorization_code',
    }).encode()
    req = urllib.request.Request('https://oauth2.googleapis.com/token',
                                 data=data)
    try:
        resp = json.load(urllib.request.urlopen(req, timeout=30))
    except urllib.error.HTTPError as e:
        print('ОШИБКА ОБМЕНА:', e.read().decode()[:600])
        sys.exit(1)
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    with open(OUT, 'w') as f:
        json.dump(resp, f, indent=2)
    os.chmod(OUT, 0o600)
    print('✅ токены сохранены:', OUT)
    print('access_token: получен,', len(resp.get('access_token', '')), 'симв.')
    print('refresh_token:', 'ЕСТЬ ✅' if resp.get('refresh_token')
          else 'НЕТ — повторить разрешение с prompt=consent')
    print('scope:', resp.get('scope'))
    print('expires_in:', resp.get('expires_in'), 'сек')


if __name__ == '__main__':
    main()
