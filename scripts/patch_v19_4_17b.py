# -*- coding: utf-8 -*-
"""Патч v19.4.17b: добивка — _htmlize на setf(message/description) в _map_fields
(первый прогон не совпал по якорю из-за уже заменённого номера версии в комментарии)."""
P = "/tmp/v19417/app/relay_standalone.py"
src = open(P, encoding="utf-8").read()
log = []

PAIRS = [
    ('        setf("message", msg_b)',
     '        setf("message", _htmlize(msg_b))      # v19.4.17: живые ссылки'),
    ('        setf("message", msg_l)',
     '        setf("message", _htmlize(msg_l))      # v19.4.17: живые ссылки'),
    ('        setf("message", msg_d)',
     '        setf("message", _htmlize(msg_d))      # v19.4.17: живые ссылки'),
    ('        setf("description", p.get("brief", "") + lb)  # и краткое в списке — с витриной',
     '        # и краткое в списке — с витриной и живыми ссылками\n'
     '        setf("description", _htmlize(p.get("brief", "") + lb))'),
]
for old, new in PAIRS:
    c = src.count(old)
    if c == 1:
        src = src.replace(old, new, 1)
        log.append(f"✅ {old.strip()[:44]}…")
    else:
        log.append(f"❌ count={c}: {old.strip()[:44]}…")

open(P, "w", encoding="utf-8").write(src)
print("|".join(log))
