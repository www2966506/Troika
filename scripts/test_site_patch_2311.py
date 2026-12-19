# -*- coding: utf-8 -*-
"""Проверка v2.1 SITE-логики релея: парсер add-формы uCoz, категории, фото,
пропуск уже размещённого (идемпотентность RUN), site_auth.json."""
import json
import os
import sys
import tempfile

sys.path.insert(0, "/home/z/my-project/scripts/site_ads/relay_pkg/app")
import relay_standalone as R  # noqa: E402

ok = 0
fails = []


def check(name, cond):
    global ok
    if cond:
        ok += 1
        print("OK  ", name)
    else:
        fails.append(name)
        print("FAIL", name)


# --- синтетическая add-форма uCoz (структура как у x99999.ru) ---
FORM = """<html><form action="/load/">
<input type="hidden" name="skey" value="1234567">
<input type="hidden" name="ssid" value="abc99">
<input type="radio" name="ocat" value="2"> Услуги<br>
<input type="radio" name="ocat" value="3"> Продажа цифровых товаров<br>
<input type="text" name="title" value="">
<textarea name="message"></textarea>
<input type="text" name="brief" value="">
<input type="text" name="link" value="">
<input type="file" name="file1">
<input type="submit" value="Добавить"></form></html>"""

FORM_SERV = FORM.replace("Продажа цифровых товаров", "Услуги прочие")  # без «прода»

P = {"num": 33, "price": 490, "buy_link": "https://t.me/www5xxx_mk_75_bot?start=buy_33",
     "title": "Т33", "load_title": "LT33", "dir_title": "DT33",
     "brief": "Б33", "board_message": "BM33", "load_desc": "LD33", "dir_desc": "DD33",
     "image": "gaid_33.jpg"}

# 1. категории
check("load → «Продажа» (3)", R._pick_ocat(FORM, "load") == "3")
check("board → «товар» (3)", R._pick_ocat(FORM, "board") == "3")
check("dir fallback → первая (2)", R._pick_ocat(FORM_SERV, "dir") == "2")
check("load без совпадения → первая", R._pick_ocat(FORM_SERV, "load") == "2")

# 2. file-инпуты
check("file1 найден", R._file_inputs(FORM) == ["file1"])
check("нет file → пусто", R._file_inputs(FORM.replace('type="file"', 'type="text"')) == [])

# 3. заполнение полей
data = R._map_fields("load", FORM, P)
check("load: скрытые сохранены", data.get("skey") == "1234567" and data.get("ssid") == "abc99")
check("load: title=load_title", data.get("title") == "LT33")
check("load: message=load_desc", data.get("message") == "LD33")
check("load: link=buy_link", data.get("link") == "https://t.me/www5xxx_mk_75_bot?start=buy_33")
db = R._map_fields("board", FORM, P)
check("board: message=board_message", db.get("message") == "BM33" and db.get("other1") == "Красноярск")
dd = R._map_fields("dir", FORM, P)
check("dir: title=dir_title", dd.get("title") == "DT33" and dd.get("message") == "DD33")

# 4. site_auth.json перекрывает дефолт
tmp = tempfile.mkdtemp()
R.WORK = tmp
json.dump([{"user": "AAA", "pwd": "BBB"}], open(os.path.join(tmp, "site_auth.json"), "w"))
al = R._site_auth_list()
check("site_auth.json читается", al == [{"user": "AAA", "pwd": "BBB"}])
os.remove(os.path.join(tmp, "site_auth.json"))
check("дефолт: 4 варианта входа", len(R._site_auth_list()) == 4
      and R._site_auth_list()[0]["user"] == "z6857392"
      and any(c["user"] == "TFT999@ya.ru" for c in R._site_auth_list()))

# 5. идемпотентность RUN: _site_pending учитывает только не-размещённое
json.dump({"products": [dict(P, num=n) for n in (33, 34, 35)]},
          open(os.path.join(tmp, "tasks.json"), "w", encoding="utf-8"))
json.dump({"board": {"33": {"ok": True, "url": "https://x99999.ru/board/x"}}},
          open(os.path.join(tmp, "results.json"), "w", encoding="utf-8"))
pend = R._site_pending()
check("pending: board только 34,35", pend[:2] == [34, 35] and 33 not in pend[:2])
check("pending: всего 8 из 9", len(pend) == 8)
check("site_counts 1/9", R._site_counts() == "1/9")

# 6. полный прогон RUN офлайн: пропускает готовое, публикует остальное
sent = []
calls = []
R._send = sent.append
R._site_login = lambda: ("fake-session", True)
R.time.sleep = lambda t: None


def fake_post(s, section, p):
    calls.append((section, p["num"]))
    return {"num": p["num"], "ok": True, "url": f"https://x99999.ru/{section}/m_{p['num']}"}


R._post_one = fake_post
R._run([])
res = json.load(open(os.path.join(tmp, "results.json")))
okc = sum(1 for sec in ("board", "load", "dir") for n in (33, 34, 35)
          if (res.get(sec, {}).get(str(n)) or {}).get("ok"))
check("после RUN: 9/9 в results.json", okc == 9)
check("запусков _post_one: 8 (33/board пропущен)", len(calls) == 8)
check("33 не публиковался повторно", ("board", 33) not in calls)
check("сообщение о старте RUN есть", any("RUN начат" in s for s in sent))
check("итоговое сообщение есть", any("RUN завершён" in s for s in sent))
check("pending после RUN пуст", R._site_pending() == [])

# 7. SITESTATUS-сообщение собирается без ошибок
nums, res2 = R._site_nums(), R._site_results()
check("site_nums из tasks.json", nums == [33, 34, 35])

print(f"\nИтог: {ok} OK, {len(fails)} FAIL {fails if fails else ''}")
sys.exit(1 if fails else 0)
