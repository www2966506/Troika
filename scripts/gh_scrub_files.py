#!/usr/bin/env python3
"""Прогнать маски секретов build_gh_repo.py по указанным файлам staging."""
import re, sys

sys.path.insert(0, "/home/z/my-project/scripts")
import build_gh_repo as B  # MASK, RE_MASK, scrub, STG

files = sys.argv[1:]
for f in files:
    B.scrub(f)
    print("scrub:", f)
# контроль: не осталось ли секретных литералов
BAD = [re.compile(p) for p in (
    r'sk_live_[A-Za-z0-9]{20,}', r'rk_live_[A-Za-z0-9]{20,}',
    r'\b\d{9,11}:AA[A-Za-z0-9_\-]{30,}', r'GOCSPX-[A-Za-z0-9_\-]{20,}',
    r'ghp_[A-Za-z0-9]{20,}', r'ya29\.[A-Za-z0-9_\-]{20,}')]
bad = 0
for f in files:
    s = open(f, encoding="utf-8", errors="replace").read()
    for rx in BAD:
        for m in rx.findall(s):
            print("ОСТАЛСЯ СЕКРЕТ:", f, m[:18]); bad += 1
print("секретов осталось:", bad)
sys.exit(1 if bad else 0)
