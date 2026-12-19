#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Смоук-тест v19: новые хелперы, контакты в текстах, тренды, dedupe-логика."""
import os, sys, time

sys.path.insert(0, "/home/z/my-project/scripts/v17_build")
os.chdir("/home/z/my-project/scripts/v17_build")

import relay_standalone as R

ok = True


def check(name, cond, extra=""):
    global ok
    print(("✅" if cond else "❌"), name, extra)
    ok = ok and cond


# 1. контакты
cl = R._contacts_line()
cp = R._contacts_plain()
check("contacts HTML", "7+7 953 ***-**-05" in cl and "x99999@ya.ru" in cl, cl[:80])
check("contacts plain", "7+7 953 ***-**-05" in cp and "x99999@ya.ru" in cp, cp[:80])

# 2. даты
check("parse_ts", R._parse_ts(time.strftime("%d.%m.%Y %H:%M")) > time.time() - 120)
age0 = R._days_ago(time.strftime("%d.%m.%Y"))
check("days_ago today", 0 <= age0 < 1, f"age={age0:.3f}")
check("days_ago bad", R._days_ago("") == 999.0)

# 3. контакты в тексте для досок
fake = {"num": 999, "title": "Тестовый гайд", "price": 390,
        "brief": "Краткий хук для проверки.", "board_message": "Тело объявления.",
        "buy_link": "https://t.me/x99999_mk_bot?start=buy_999"}
pack = R._factory_text("example-doska.ru", fake, True)
check("board text contacts", "Контакты:" in pack["body"] and "7+7 953 ***-**-05" in pack["body"])
check("board title tpl", "Тестовый гайд" in pack["title"])

# 4. HTML-объявление (через _task_message)
msg = R._task_message(999, 390, "Хук тест", "Описание тестовое.", ["Раздел 1", "Раздел 2"])
check("html ad contacts", "Контакты:" in msg and "7+7 953 ***-**-05" in msg)

# 5. дедуп-логика _days_ago в размещениях
pl = {"date": time.strftime("%d.%m.%Y"), "ok": True, "tries": 0}
check("fresh ad -> skip", pl.get("ok") and R._days_ago(pl["date"]) <= 5)
pl_old = {"date": "20.11.2026", "ok": True, "tries": 0}
check("old ad -> repost", R._days_ago(pl_old["date"]) > 5)

# 6. тренды: реальный запрос Google Trends RSS
tr = R._trends_fetch()
check("trends fetch", len(tr) > 0, f"получено {len(tr)}: " + "; ".join(tr[:3]))

# 7. кулдаун-фильтр целей ADV (без сети)
sites = {"a.ru": {"status": "ready", "score": 5},
         "b.ru": {"status": "ready", "score": 9,
                  "cool_until": time.strftime("%d.%m.%Y %H:%M",
                                              time.localtime(time.time() + 3600))}}
now0 = time.time()
cooling = [d for d, st in sites.items()
           if st.get("cool_until") and R._parse_ts(st["cool_until"]) > now0
           and st.get("status") in ("ready", "needs_reg")]
targets = [d for d, st in sites.items()
           if st.get("status") in ("ready", "needs_reg")
           and not (st.get("cool_until") and R._parse_ts(st["cool_until"]) > now0)]
check("cooldown filter", cooling == ["b.ru"] and targets == ["a.ru"])

print()
print("ИТОГ:", "ВСЕ ТЕСТЫ ПРОЙДЕНЫ ✅" if ok else "ЕСТЬ ОШИБКИ ❌")
sys.exit(0 if ok else 1)
