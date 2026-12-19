# -*- coding: utf-8 -*-
"""Тесты v19.4.17: живые ссылки (<a href>), <br>, перезапуск правки (repaired_417)."""
import os
import sys

APP = "/tmp/v19417/app"
sys.path.insert(0, APP)

ok, fail = [], []


def check(name, cond):
    (ok if cond else fail).append(name)
    print(("✅" if cond else "❌"), name)


import py_compile  # noqa: E402
py_compile.compile(os.path.join(APP, "relay_standalone.py"), doraise=True)
check("компиляция", True)

import relay_standalone as rs  # noqa: E402

rs.WORK = "/tmp/v19417_work"
os.makedirs(os.path.join(rs.WORK, "img"), exist_ok=True)
os.makedirs(os.path.join(rs.WORK, "img_pool"), exist_ok=True)

# ---------- 1) _htmlize ----------
t = "Все гайды: https://x99999.ru/load/\nБот: https://t.me/www5xxx_mk_75_bot?start=buy_82"
h = rs._htmlize(t)
check("URL → <a href>", '<a href="https://x99999.ru/load/">https://x99999.ru/load/</a>' in h)
check("второй URL тоже обёрнут", 'href="https://t.me/www5xxx_mk_75_bot?start=buy_82"' in h)
check("\\n → <br>", "<br>" in h)
h2 = rs._htmlize('уже ссылка: <a href="https://x99999.ru/load/">https://x99999.ru/load/</a>')
check("уже обёрнутый URL не дублируется", h2.count("<a ") == 1 and 'href="https://x99999.ru/load/">https://' in h2)
check("None/пусто безопасно", rs._htmlize("") == "" and rs._htmlize(None) == "")

# ---------- 2) _map_fields: message с живыми ссылками ----------
FORM = """
<form action="/board/" method="post">
<input type="hidden" name="ssid" value="x">
<input type="text" name="title" value="">
<textarea name="message"></textarea>
<input type="text" name="brief" value="">
<input type="radio" name="ocat" value="1"> Цифровые товары
<input type="radio" name="ocat" value="2"> Хозяйственные товары
<input type="file" name="photo">
</form>"""
P = {"num": 82, "title": "Планер на месяц: Режим и привычки школьника",
     "brief": "Планер для организации дня школьника.",
     "board_message": "Устали от рутины? 290 ₽",
     "price": 290, "buy_link": "https://t.me/www5xxx_mk_75_bot?start=buy_82",
     "cat": "family"}
data = rs._map_fields("board", FORM, P)
msg = data.get("message", "")
check("board: витрина — КЛИКАБЕЛЬНАЯ", '<a href="https://x99999.ru/load/">' in msg)
check("board: бот с buy_82 — КЛИКАБЕЛЬНЫЙ", '<a href="https://t.me/www5xxx_mk_75_bot?start=buy_82">' in msg)
check("board: канал кликабельный", '<a href="https://t.me/poleznye_gaidy">' in msg)
check("board: есть <br>", "<br>" in msg)
check("board: голых URL не осталось", 'адрес ' not in msg and
      bool(__import__("re").search(r'(?<!href=")(?<!">)(https?://)', msg)) is False)

# dir: и сообщение, и краткое — с живыми ссылками
FORM_DIR = FORM.replace('action="/board/"', 'action="/dir/"') + \
    '<input type="text" name="description" value="">' + \
    '<input type="text" name="site" value="">'
data = rs._map_fields("dir", FORM_DIR, P)
check("dir: message с <a>", '<a href="https://x99999.ru/load/">' in data.get("message", ""))
check("dir: description с <a>", '<a href="https://x99999.ru/load/">' in data.get("description", ""))
check("dir: site = витрина", data.get("site") == "https://x99999.ru/load/")

# load: message с <a>
data = rs._map_fields("load", FORM, P)
check("load: message с <a> и <br>",
      '<a href="https://x99999.ru/load/">' in data.get("message", "") and "<br>" in data.get("message", ""))

# ---------- 3) перезапуск правки: материал с repaired_415=1 снова требует правки ----------
import json  # noqa: E402
_sent = []
rs._send = lambda txt: _sent.append(str(txt))


class _FakeResp:
    text = "<html>страница</html>"
    status_code = 200


class _FakeSess:
    headers = {}


class _FakeReq:
    Session = lambda *a, **k: _FakeSess()  # noqa: E731

    @staticmethod
    def get(*a, **k):
        return _FakeResp()


rs.requests = _FakeReq()
rs._get_form = lambda s, section: FORM

json.dump({"products": [dict(P)]}, open(os.path.join(rs.WORK, "tasks.json"), "w"))
json.dump({"board": {"82": {"ok": 1, "id": 777, "url": "/board/82-x/777", "num": 82,
                            "repaired_415": 1}},
           "load": {}, "dir": {}},
          open(os.path.join(rs.WORK, "results.json"), "w"))
rs._fixlinks(False)
rep_txt = "\n".join(_sent)
check("правленый в 4.16 материал ТРЕБУЕТ правки снова (перепометка 19.4.17)",
      "19.4.17" in rep_txt)
check("в отчёте нет мусорной «нет VK-ссылки»", "нет VK-ссылки" not in rep_txt)

# GO: update отправляет htmlize-текст
captured = {}


def fake_call(meth, path, data=None, files=None):
    captured["data"] = dict(data or {})
    captured["files"] = list((files or {}).keys())
    return 200, {"ok": "ok"}, "{}"


rs._uapi_call = fake_call
import PIL.Image as I  # noqa: E402
I.new("RGB", (900, 640), (30, 40, 60)).save(os.path.join(rs.WORK, "img", "cover_82.png"))
rs._fixlinks(True)
d = captured.get("data", {})
check("GO: message в правке — ЖИВЫЕ ссылки", '<a href="https://x99999.ru/load/">' in d.get("message", ""))
check("GO: category передан", d.get("category") == "1" and "ocat" not in d)
check("GO: фото в правке", len(captured.get("files", [])) >= 1)

# ---------- 4) регрессия и версия ----------
check("категория цифровая (регрессия)", rs._pick_ocat(FORM, "board") == "1")
check("версия v19.4.17",
      "v19.4.17" in open(os.path.join(APP, "relay_standalone.py"), encoding="utf-8").read())

print()
print(f"ИТОГО: {len(ok)} OK, {len(fail)} FAIL")
if fail:
    print("ПРОВАЛЫ:", fail)
    sys.exit(1)
