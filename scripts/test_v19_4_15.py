# -*- coding: utf-8 -*-
"""Тесты v19.4.15: ссылки в объявлениях, уникальные обложки, dir URL, FIXLINKS, категории."""
import os
import sys

APP = "/tmp/v19414/app"
sys.path.insert(0, APP)
os.environ.setdefault("TROIKA_WORK", "/tmp/v19415_work")

ok, fail = [], []


def check(name, cond):
    (ok if cond else fail).append(name)
    print(("✅" if cond else "❌"), name)


import py_compile  # noqa: E402
py_compile.compile(os.path.join(APP, "relay_standalone.py"), doraise=True)
check("компиляция relay_standalone", True)

import relay_standalone as rs  # noqa: E402

# ---------- 1) текст board всегда со ссылками ----------
FORM_BOARD = """
<form action="/board/" method="post">
<input type="hidden" name="ssid" value="x">
<input type="text" name="title" value="">
<textarea name="message"></textarea>
<input type="text" name="brief" value="">
<input type="text" name="name" value="">
<input type="text" name="email" value="">
<input type="text" name="phone" value="">
<input type="radio" name="ocat" value="1"> Цифровые товары
<input type="radio" name="ocat" value="2"> Хозяйственные товары
<input type="file" name="photo">
</form>"""
P = {"num": 82, "title": "Планер на месяц: Режим и привычки школьника",
     "brief": "Планер для организации дня школьника.",
     "board_message": "Устали от вечных домашних заданий? Наш планер поможет. 290 ₽",
     "price": 290, "buy_link": "https://t.me/www5xxx_mk_75_bot?start=buy_82",
     "cat": "family"}
data = rs._map_fields("board", FORM_BOARD, P)
msg = data.get("message", "")
check("board: текст с витриной x99999.ru/load/", "https://x99999.ru/load/" in msg)
check("board: текст с ботом и buy_82", "start=buy_82" in msg)
check("board: текст с каналом и телефоном",
      "t.me/poleznye_gaidy" in msg and "+7 953 588-51-05" in msg)
check("board: краткое описание осталось кратким", "x99999.ru/load" not in data.get("brief", ""))

# ---------- 2) dir: URL витрины + текст со ссылками ----------
FORM_DIR = """
<form action="/dir/" method="post">
<input type="hidden" name="ssid" value="x">
<input type="text" name="title" value="">
<textarea name="message"></textarea>
<input type="text" name="description" value="">
<input type="text" name="site" value="">
<input type="radio" name="ocat" value="4"> Интернет
<input type="radio" name="ocat" value="7"> Хозяйственные товары
</form>"""
data = rs._map_fields("dir", FORM_DIR, P)
check("dir: поле site = витрина", data.get("site") == "https://x99999.ru/load/")
check("dir: описание с витриной", "x99999.ru/load" in data.get("description", ""))
check("dir: сообщение с ботом", "start=buy_82" in data.get("message", ""))

# канонический udata для dir (в _post_one_api) — имитируем кусок кода
src_api = open(os.path.join(APP, "relay_standalone.py"), encoding="utf-8").read()
check("dir: канонический udata получает site/url витрины",
      'udata["site"] = _VITRINA' in src_api and 'udata.setdefault("url", _VITRINA)' in src_api)

# ---------- 3) load: текст с витриной ----------
data = rs._map_fields("load", FORM_BOARD, P)
check("load: сообщение с витриной и ботом",
      "x99999.ru/load" in data.get("message", "") and "start=buy_82" in data.get("message", ""))

# ---------- 4) уникальные обложки ----------
rs.WORK = "/tmp/v19415_work"
os.makedirs("/tmp/v19415_work/img_pool", exist_ok=True)
import shutil  # noqa: E402
for f in os.listdir("/tmp/v19414/relay_work/img_pool"):
    shutil.copy(os.path.join("/tmp/v19414/relay_work/img_pool", f),
                os.path.join("/tmp/v19415_work/img_pool", f))
c1 = rs._cover_png(82, P)
p2 = {"num": 36, "title": "Бюджет на месяц: пошаговый план без стресса",
      "brief": "Как распределить доход и откладывать.", "price": 590, "cat": "money"}
c2 = rs._cover_png(36, p2)
check("обложка №82 создана", c1 and os.path.exists(c1) and os.path.getsize(c1) > 5000)
check("обложка №36 создана", c2 and os.path.exists(c2) and os.path.getsize(c2) > 5000)
from PIL import Image  # noqa: E402
i1, i2 = Image.open(c1), Image.open(c2)
check("обложки разные (пиксели)", list(i1.getdata())[5000] != list(i2.getdata())[5000]
      or i1.tobytes() != i2.tobytes())
check("повторный вызов — из кэша", rs._cover_png(82, P) == c1)
ip = rs._img_path(82, P)
check("_img_path отдаёт уникальную обложку", ip == c1)
ip2 = rs._img_path(36, p2)
check("_img_path для другого товара — другая обложка", ip2 == c2 and ip2 != ip)

# ---------- 5) категория: цифровая, не хозяйственная ----------
val = rs._pick_ocat(FORM_BOARD, "board")
check("категория: выбрана «Цифровые товары» (1), не «Хозяйственные» (2)", val == "1")

# ---------- 6) FIXLINKS больше не падает (NameError починен) ----------
rs.WORK = "/tmp/v19415_work"
os.makedirs("/tmp/v19415_work", exist_ok=True)
import json  # noqa: E402
_sent_fx = []
rs._send = lambda txt: _sent_fx.append(str(txt))  # перехват сообщений пульта
json.dump({"board": {}, "load": {}, "dir": {}},
          open("/tmp/v19415_work/results.json", "w"))
try:
    rs._fixlinks(False)
    check("FIXLINKS на пустых результатах не падает (NameError убит)",
          any("FIXLINKS" in s for s in _sent_fx))
except NameError as e:
    check(f"FIXLINKS NameError: {e}", False)

# FIXLINKS на записи с URL и без repaired_415 → предлагает правку
json.dump({"products": [{"num": 82, "title": "Планер на месяц",
                         "buy_link": "https://t.me/www5xxx_mk_75_bot?start=buy_82",
                         "brief": "Планер", "price": 290}]},
          open("/tmp/v19415_work/tasks.json", "w"))
json.dump({"board": {"82": {"ok": 1, "id": 777, "url": "/board/82-tekst/777"}},
           "load": {}, "dir": {}},
          open("/tmp/v19415_work/results.json", "w"))


class _FakeResp:
    text = "<html>x99999.ru/load vk.ru/club243065024</html>"
    status_code = 200


class _FakeReq:
    @staticmethod
    def get(*a, **k):
        return _FakeResp()


rs.requests = _FakeReq()  # без сети
_sent_fx.clear()
rs._fixlinks(False)
check("FIXLINKS видит причину «ссылки витрины+обложка»",
      any("19.4.15" in s for s in _sent_fx))

# ---------- 7) версия ----------
check("релей v19.4.15", "v19.4.15" in src_api)
runpy = open("/tmp/v19414/run.py", encoding="utf-8").read()
check("run.py v19.4.15", "v19.4.15" in runpy)

print()
print(f"ИТОГО: {len(ok)} OK, {len(fail)} FAIL")
if fail:
    print("ПРОВАЛЫ:", fail)
    sys.exit(1)
