#!/usr/bin/env python3
"""Заменяет блок CATALOG в build/shop_ai.py на 41 пивот-товар из catalog41.json."""
import json, re, sys

BUILD = "/home/z/my-project/work/build/shop_ai.py"
CAT = "/home/z/my-project/work/pull/catalog41.json"

items = json.load(open(CAT, encoding="utf-8"))
assert len(items) == 41, f"ожидали 41, получили {len(items)}"
lines = ["CATALOG = ["]
for it in items:
    t = it["t"].replace("\\", "").replace('"', "'")
    lines.append(f'    {{"num": {it["n"]}, "price": {it["pr"]}, "cat": "{it["c"]}", '
                 f'"title": "{t}"}},')
lines.append("]")
new_block = "\n".join(lines)

src = open(BUILD, encoding="utf-8").read()
m = re.search(r"CATALOG = \[.*?\n\]", src, re.S)
assert m, "блок CATALOG не найден"
# пробуем распарсить старый блок чтобы убедиться что это он
src = src[:m.start()] + new_block + src[m.end():]
open(BUILD, "w", encoding="utf-8").write(src)
print("CATALOG заменён:", len(items), "товаров")

# проверка: синтаксис обоих файлов + раскладка по папкам
import py_compile
for f in ("/home/z/my-project/work/build/shop_ai.py",
          "/home/z/my-project/work/build/tgbot.py"):
    py_compile.compile(f, doraise=True)
    print("py_compile OK:", f)
from collections import Counter
print("папки:", dict(Counter(i["c"] for i in items)))
print("цены:", sorted({i["pr"] for i in items}))
