#!/usr/bin/env python3
"""v19.5.1: бамп версии в run.py и приветствии пульта; контейнерный смок-тест."""
import re, sys

BASE = "/home/container"

# --- run.py: v19.5.0 -> v19.5.1 (все упоминания, с бэкапом) ---
src = open(f"{BASE}/run.py", encoding="utf-8").read()
if "v19.5.1" not in src:
    try:
        bak = open(f"{BASE}/run.py.bak-v1950", "w", encoding="utf-8")
        bak.write(src)
        bak.close()
    except Exception:
        pass
    n = src.count("v19.5.0")
    src = src.replace("v19.5.0", "v19.5.1")
    open(f"{BASE}/run.py", "w", encoding="utf-8").write(src)
    print(f"run.py: заменено v19.5.0->v19.5.1 ({n} мест)")
else:
    print("run.py: уже v19.5.1")

# --- relay_standalone.py: приветствие пульта ---
p = f"{BASE}/app/relay_standalone.py"
src = open(p, encoding="utf-8").read()
old_greet = "\u041f\u0423\u041b\u042c\u0422 \u00ab\u0422\u0420\u041e\u0419\u041a\u0410\u00bb v19.5.0 \u0433\u043e\u0442\u043e\u0432"
new_greet = "\u041f\u0423\u041b\u042c\u0422 \u00ab\u0413\u041e\u0422\u041e\u0412\u042b\u0419 \u0421\u0422\u0410\u0420\u0422\u00bb v19.5.1 \u0433\u043e\u0442\u043e\u0432"
if old_greet in src:
    open(p + ".bak-v1950", "w", encoding="utf-8").write(src)
    src = src.replace(old_greet, new_greet)
    open(p, "w", encoding="utf-8").write(src)
    print("relay_standalone: приветствие пульта -> «ГОТОВЫЙ СТАРТ» v19.5.1")
elif new_greet in src:
    print("relay_standalone: приветствие уже обновлено")
else:
    print("relay_standalone: приветствие НЕ НАЙДЕНО (проверить вручную)")

import py_compile
for f in (f"{BASE}/run.py", p, f"{BASE}/app/tgbot.py", f"{BASE}/app/shop_ai.py"):
    py_compile.compile(f, doraise=True)
    print("COMPILE OK:", f)

# --- смок: живой каталог + пульт-магазин на реальной БД (только чтение) ---
sys.path.insert(0, f"{BASE}/app")
import tgbot as T
items = T._shop_catalog()
from collections import Counter
cats = Counter(i["cat"] for i in items)
print("каталог:", len(items), dict(cats))
assert len(items) == 41, "ожидалось 41"
assert cats["online"] == 27 and cats["services"] == 7 and cats["production"] == 6 and cats["mega"] == 1
txt = T._shop_welcome_text()
assert "ГОТОВЫЙ СТАРТ" in txt and "41 план" in txt
print("welcome OK ({} симв.)".format(len(txt)))
kb_page = T._shop_folder_page("online", 0, chat_id=111)
print("папка online отрисовалась (send заглушён не был — проверили без исключений)")
import shop_ai as S
folds = S._folders()
print("shop_ai папки:", [(k, len(its)) for k, _, its in folds])
vt = S.vitrina_text()
assert "ГОТОВЫЙ СТАРТ" in vt and "ЗАРАБОТОК В ИНТЕРНЕТЕ" in vt
print("vitrina OK")
print("SMOKE-IN-CONTAINER v19.5.1 OK")
