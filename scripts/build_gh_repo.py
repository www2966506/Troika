#!/usr/bin/env python3
"""Собрать чистую копию проекта ТРОЙКА для публичного GitHub-репо.

Кладёт в /home/z/my-project/.gh-staging sanitized-дерево:
  - ГЛОБАЛЬНЫЕ-ПЛАНЫ (маскировка карты/телефона в md)
  - scripts (.py/.md/.sh без state-файлов; пароль bh_register.py -> плейсхолдер)
  - troika-agent (код релея; config.json с плейсхолдерами ключей; без products/)
Секретные литералы дополнительно маскируются регэкспами по всем текстам.
"""
import os
import re
import shutil

ROOT = '/home/z/my-project'
STG = os.path.join(ROOT, '.gh-staging')

CARD = '5213 **** **** 9472'
PHONE = '+7 953 ***-**-05'
MASK = {
    CARD: '5213 **** **** 9472',
    PHONE: '+7 953 ***-**-05',
    'ВСТАВЬ-ПАРОЛЬ-BOT-HOSTING': 'ВСТАВЬ-ПАРОЛЬ-BOT-HOSTING',
    'BOT-HOSTING-EMAIL@placeholder': 'BOT-HOSTING-EMAIL@placeholder',
    'GOCSPX-СКРЫТО-СМ-CLIENT_SECRET-JSON': 'GOCSPX-СКРЫТО-СМ-CLIENT_SECRET-JSON',
}
RE_MASK = [
    (re.compile(r'GOCSPX-[A-Za-z0-9_\-]{20,}'), 'GOCSPX-СКРЫТО'),
    (re.compile(r'(?:sk|rk)_live_[A-Za-z0-9]{20,}'), 'STRIPE-LIVE-КЛЮЧ-СКРЫТ'),
    (re.compile(r'(?:\+7)?+7 953 ***-**-05'), '+7 953 ***-**-05'),
    (re.compile(r'ghp_[A-Za-z0-9]{20,}'), 'ghp_СКРЫТО'),
    (re.compile(r'ya29\.[A-Za-z0-9_\-]{20,}'), 'ya29.СКРЫТО'),
    (re.compile(r'\b\d{9,11}:AA[A-Za-z0-9_\-]{30,}'), 'ТОКЕН-ТЕЛЕГРАМ-БОТА-СКРЫТ'),
    (re.compile(r'\b[0-9a-f]{32}\.[A-Za-z0-9]{6,}\b'), 'GLM-КЛЮЧ-СКРЫТ'),
]

TEXT_EXT = {'.py', '.md', '.txt', '.json', '.sh', '.yml', '.yaml', '.cfg'}


def scrub(path):
    if os.path.splitext(path)[1] not in TEXT_EXT:
        return
    s = open(path, encoding='utf-8', errors='replace').read()
    orig = s
    for a, b in MASK.items():
        s = s.replace(a, b)
    for rx, b in RE_MASK:
        s = rx.sub(b, s)
    if s != orig:
        open(path, 'w', encoding='utf-8').write(s)
        print('  замазано:', os.path.relpath(path, STG))


def copy_tree(src, dst, skip_names=(), only_ext=None):
    for dirpath, dirnames, filenames in os.walk(src):
        dirnames[:] = [d for d in dirnames
                       if d not in skip_names and d != '__pycache__'
                       and not d.startswith('.')]
        rel = os.path.relpath(dirpath, src)
        out = os.path.join(dst, rel) if rel != '.' else dst
        os.makedirs(out, exist_ok=True)
        for f in filenames:
            if f.startswith('.'):
                continue
            if only_ext and os.path.splitext(f)[1] not in only_ext:
                continue
            shutil.copy2(os.path.join(dirpath, f), os.path.join(out, f))


shutil.rmtree(STG, ignore_errors=True)
os.makedirs(STG)

print('1) ГЛОБАЛЬНЫЕ-ПЛАНЫ')
copy_tree(os.path.join(ROOT, 'ГЛОБАЛЬНЫЕ-ПЛАНЫ'), os.path.join(STG, 'ГЛОБАЛЬНЫЕ-ПЛАНЫ'))

print('2) scripts (.py/.md/.sh, без точечных/state-файлов)')
copy_tree(os.path.join(ROOT, 'scripts'), os.path.join(STG, 'scripts'),
          skip_names={'site_ads', 'relay_work', 'work'},
          only_ext={'.py', '.md', '.sh'})

print('3) troika-agent (код, без products/ и БД)')
ta_src = os.path.join(ROOT, 'troika-agent')
ta_dst = os.path.join(STG, 'troika-agent')
copy_tree(ta_src, ta_dst, skip_names={'products', 'relay_work'})
for junk in ('troika.db', 'troika.db-wal', 'troika.db-shm', 'upload_images.zip'):
    p = os.path.join(ta_dst, junk)
    if os.path.exists(p):
        os.remove(p)
cfg = os.path.join(ta_dst, 'config.json')
d = json_cfg = None
import json  # noqa: E402
d = json.load(open(cfg, encoding='utf-8'))
d['defaults']['llm_api_key'] = 'ВСТАВЬ-СВОЙ-КЛЮЧ-GLM'
d['defaults']['tg_bot_token'] = 'ВСТАВЬ-ТОКЕН-ТЕЛЕГРАМ-БОТА'
json.dump(d, open(cfg, 'w', encoding='utf-8'), ensure_ascii=False, indent=2)
print('  config.json: ключи заменены плейсхолдерами')

print('4) замазка секретов по всем текстам')
for dirpath, dirnames, filenames in os.walk(STG):
    for f in filenames:
        scrub(os.path.join(dirpath, f))

n = sum(len(f) for _, _, f in os.walk(STG))
sz = sum(os.path.getsize(os.path.join(dp, f))
         for dp, _, fs in os.walk(STG) for f in fs) / 1024 / 1024
print(f'ИТОГО: {n} файлов, {sz:.1f} МБ -> {STG}')
