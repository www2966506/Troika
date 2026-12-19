#!/usr/bin/env python3
"""Обновление access-токена Google по refresh-токену (для работников).

Запуск: python3 google_oauth_refresh.py
Читает download/google_oauth_tokens.json, обновляет access_token,
печатает краткий статус (секреты не печатает).
"""
import json, os, urllib.parse, urllib.request

TOKENS = '/home/z/my-project/download/google_oauth_tokens.json'
SECRET = ('/home/z/my-project/upload/'
          'client_secret_54885775470-0nea6atnpkn9dgvn6442f1doiajsp87k'
          '.apps.googleusercontent.com.json')


def refresh():
    t = json.load(open(TOKENS))
    d = json.load(open(SECRET))['installed']
    data = urllib.parse.urlencode({
        'client_id': d['client_id'],
        'client_secret': d['client_secret'],
        'refresh_token': t['refresh_token'],
        'grant_type': 'refresh_token',
    }).encode()
    req = urllib.request.Request('https://oauth2.googleapis.com/token',
                                 data=data)
    try:
        r = json.load(urllib.request.urlopen(req, timeout=30))
    except urllib.error.HTTPError as e:
        print('ОШИБКА ОБНОВЛЕНИЯ:', e.read().decode()[:400])
        return None
    t['access_token'] = r['access_token']
    t['expires_in'] = r.get('expires_in')
    json.dump(t, open(TOKENS, 'w'), indent=2)
    os.chmod(TOKENS, 0o600)
    print('✅ access-токен обновлён, живёт', r.get('expires_in'), 'сек')
    return t['access_token']


def gmail_profile(token):
    req = urllib.request.Request(
        'https://gmail.googleapis.com/gmail/v1/users/me/profile',
        headers={'Authorization': 'Bearer ' + token})
    return json.load(urllib.request.urlopen(req, timeout=30))


if __name__ == '__main__':
    tok = refresh()
    if tok:
        try:
            p = gmail_profile(tok)
            print('✅ Gmail:', p.get('emailAddress'),
                  '| писем:', p.get('messagesTotal'),
                  '| непрочитанных:', p.get('unreadTotal'))
        except Exception as e:
            print('⚠️ Gmail-проверка не прошла:', str(e)[:200])
