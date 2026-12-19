# -*- coding: utf-8 -*-
"""Разбор попапов doski.ru: рубрики (do=7), типы (do=9), регион; тест предзаполнения."""
import sys, re

sys.path.insert(0, "/home/z/my-project/scripts/site_ads")
import relay_standalone as R

s = R._req_session()
UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/120"}

r = R._get("https://www.doski.ru/post.php", s, timeout=30)
h = r.text
mid = re.search(r"do=7&id=(\d+)", h).group(1)
print("GET post.php:", r.status_code, "| id сессии:", mid)

# попап региона: какой do?
i = h.find("Регион")
mreg = re.search(r"Snd\([\"\']?post\.php\?do=(\d+)", h[i:i+400])
print("регион-попап: do =", mreg.group(1) if mreg else "?")

# 1) рубрики
r7 = R._get(f"https://www.doski.ru/post.php?do=7&id={mid}", s, timeout=30)
h7 = r7.text
print("\nGET do=7:", r7.status_code, "| длина:", len(h7))
# рубрики: ссылки/onclick с cat=NN и названием
items = re.findall(r"(?:cat=|cat:)?(?:[\"\']?)?(\d{1,3})[\"\']?[^<>]{0,40}>([^<>]{3,60})<", h7)
seen = []
for cid, nm in items:
    nm = " ".join(nm.split())
    if nm and (cid, nm) not in seen and re.search(r"[А-Яа-я]", nm):
        seen.append((cid, nm))
print("рубрик найдено:", len(seen))
for cid, nm in seen[:40]:
    print(f"  cat={cid:>3} {nm}")
