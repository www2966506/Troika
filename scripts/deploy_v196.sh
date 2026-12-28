#!/usr/bin/env bash
# Деплой v19.6.0 «ПОРЯДОК» на bot-hosting + запуск этапов порядка.
set -e
cd /home/z/my-project/work/live_20261228
BH=/home/z/my-project/scripts/bh.py

echo "== 1. заливка кода =="
python3 $BH put relay_standalone.py /home/container/app/relay_standalone.py
python3 $BH put publisher.py      /home/container/app/publisher.py
python3 $BH put factory.py        /home/container/app/factory.py
python3 $BH put selfimprove.py    /home/container/app/selfimprove.py
python3 $BH put run.py            /home/container/run.py
python3 $BH put /home/z/my-project/scripts/v196_order.py /home/container/scripts/v196_order.py

echo "== 2. ключи нейросетей в relay_work (без вывода в чат) =="
python3 - <<'PYEOF'
import json, re, sys
src = open('/home/z/my-project/История/КЛЮЧИ-НЕЙРОСЕТИ-и-ДОСТУПЫ.txt', encoding='utf-8').read()
out = {}
# Gemini: строка «Gemini API (Проект Konstantin) - KEY (Название проекта projects/...»
m = re.search(r'Gemini API[^\n]*?-\s*([A-Za-z0-9_\-]{20,})', src)
if m:
    out['gemini_api_key'] = m.group(1)
    m2 = re.search(r'projects/([A-Za-z0-9_\-]+)', src)
    if m2:
        out['gemini_project'] = m2.group(1)
# z.ai workspace key: строка с workspaces/default/keys ( <KEY> )
m = re.search(r'workspaces/default/keys\s*\(\s*([A-Za-z0-9_\-\.]{20,})\s*\)', src)
if m:
    out['zai_api_key'] = m.group(1)
# почта (OAuth refresh token) — храним для будущих задач с Gmail
m = re.search(r'Почта[^\n]*?токен\s* json\s*(\{.*?\})\s*Токен бот', src, re.S)
if not m:
    m = re.search(r'(\{[^{}]*"refresh_token"[^{}]*\})', src, re.S)
if m:
    try:
        out['google_oauth'] = json.loads(m.group(1))
    except Exception:
        pass
# vk
m = re.search(r'VK\s+(\S+)', src)
if m:
    out['vk_credential'] = m.group(1)
open('/tmp/ai_keys.json', 'w', encoding='utf-8').write(json.dumps(out, ensure_ascii=False, indent=1))
print('ключей собрано:', sorted(out.keys()))
PYEOF
python3 $BH put /tmp/ai_keys.json /home/container/relay_work/ai_keys.json
python3 $BH shell "chmod 600 /home/container/relay_work/ai_keys.json && python3 -c \"
import json
j = json.load(open('/home/container/relay_work/ai_keys.json'))
import db, sys
sys.path.insert(0, '/home/container/app')
if j.get('gemini_api_key'):
    db.set_setting('gemini_api_key', j['gemini_api_key'])
if j.get('zai_api_key'):
    db.set_setting('zai_api_key', j['zai_api_key'])
db.set_setting('shop_username', 'www5xxx_mk_75_bot')
print('settings: gemini', bool(j.get('gemini_api_key')), '| zai', bool(j.get('zai_api_key')), '| shop_username ->', db.get_setting('shop_username'))
\""

echo "== 3. рестарт =="
python3 $BH power restart
sleep 45
python3 $BH shell "cd /home/container && tail -6 relay_work/loop_log.txt 2>/dev/null; python3 -c \"
import urllib.request
print('HTTP', urllib.request.urlopen('https://helvjl59hq.apps.bot-hosting.cloud/', timeout=20).getcode())
\""
echo "== DEPLOY DONE =="
