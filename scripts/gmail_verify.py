#!/usr/bin/env python3
"""Проверка доступа к Gmail: профиль + последние письма входящих."""
import json, urllib.request

TOK = json.load(open('/home/z/my-project/download/google_oauth_tokens.json'))
AT = TOK['access_token']


def api(path):
    req = urllib.request.Request(
        'https://gmail.googleapis.com/gmail/v1/users/me' + path,
        headers={'Authorization': 'Bearer ' + AT})
    return json.load(urllib.request.urlopen(req, timeout=30))


p = api('/profile')
print('ящик:', p.get('emailAddress'), '| писем всего:', p.get('messagesTotal'),
      '| во входящих:', p.get('threadsTotal'))
print()
lst = api('/messages?maxResults=6&labelIds=INBOX')
for m in lst.get('messages', []):
    msg = api('/messages/' + m['id'] + '?format=metadata&metadataHeaders=From'
              '&metadataHeaders=Subject&metadataHeaders=Date')
    hdr = {h['name']: h['value'] for h in msg.get('payload', {}).get('headers', [])}
    print('·', hdr.get('Date', '')[:22], '|', hdr.get('From', '')[:45], '|',
          hdr.get('Subject', '')[:60])
