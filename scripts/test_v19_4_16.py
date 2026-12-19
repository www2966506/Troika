# -*- coding: utf-8 -*-
"""Тесты v19.4.16: правка uAPI с каноническими полями (категория!), без VK-причины."""
import os
import sys

APP = "/tmp/v19416/app"
sys.path.insert(0, APP)

ok, fail = [], []


def check(name, cond):
    (ok if cond else fail).append(name)
    print(("✅" if cond else "❌"), name)


import py_compile  # noqa: E402
py_compile.compile(os.path.join(APP, "relay_standalone.py"), doraise=True)
check("компиляция", True)

import relay_standalone as rs  # noqa: E402

rs.WORK = "/tmp/v19416_work"
os.makedirs(os.path.join(rs.WORK, "img"), exist_ok=True)
os.makedirs(os.path.join(rs.WORK, "img_pool"), exist_ok=True)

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
     "board_message": "Устали от вечных домашних заданий? 290 ₽",
     "price": 290, "buy_link": "https://t.me/www5xxx_mk_75_bot?start=buy_82",
     "cat": "family"}

# фиктивная обложка, чтобы files собрались
import PIL.Image as I  # noqa: E402
cov = os.path.join(rs.WORK, "img", "cover_82.png")
I.new("RGB", (900, 640), (30, 40, 60)).save(cov)

captured = {}


def fake_call(meth, path, data=None, files=None):
    captured["meth"], captured["path"] = meth, path
    captured["data"] = dict(data or {})
    captured["files"] = list((files or {}).keys())
    return 200, {"ok": "ok"}, "{}"


rs._uapi_call = fake_call
rs._get_form = lambda s, section: FORM

# ---------- 1) board: category вместо ocat ----------
r = rs._uapi_update("board", {"ok": 1, "id": 777, "url": "/board/x/777",
                              "num": 82}, P)
check("правка вернула ok", r.get("ok") is True)
d = captured["data"]
check("category=1 передан", d.get("category") == "1")
check("ocat НЕ передан", "ocat" not in d)
check("id сохранён", d.get("id") == 777)
check("title из карточки", d.get("title") == P["title"])
check("message со витриной и ботом",
      "x99999.ru/load" in d.get("message", "") and "start=buy_82" in d.get("message", ""))
check("html-флаги", d.get("message_type") == "html" and d.get("html_message") == "1")
check("фото-слоты собраны", len(captured["files"]) >= 1)
check("без captcha-полей", not any(k in d for k in ("code", "skey", "captcha")))

# ---------- 2) dir: site = витрина ----------
r = rs._uapi_update("dir", {"ok": 1, "id": 55, "url": "/dir/x/55", "num": 82}, P)
d = captured["data"]
check("dir: site = витрина", d.get("site") == "https://x99999.ru/load/")
check("dir: url = витрина", d.get("url") == "https://x99999.ru/load/")
check("dir: category=1", d.get("category") == "1")

# ---------- 3) load: llink = buy ----------
r = rs._uapi_update("load", {"ok": 1, "id": 66, "url": "/load/x/66", "num": 82}, P)
check("load: llink = buy-ссылка",
      captured["data"].get("llink") == "https://t.me/www5xxx_mk_75_bot?start=buy_82")

# ---------- 4) без ID — отказ без сети ----------
r = rs._uapi_update("board", {"ok": 1, "url": "/board/x/1", "num": 82}, P)
check("нет ID → вежливый отказ", r.get("ok") is False and "ID" in r.get("err", ""))

# ---------- 5) FIXLINKS: причина «нет VK-ссылки» исчезла ----------
import json  # noqa: E402
_sent = []
rs._send = lambda txt: _sent.append(str(txt))


class _FakeResp:
    text = "<html>страница без vk-ссылок</html>"
    status_code = 200


class _FakeReq:
    Session = object  # не используется: _get_form замокан
    @staticmethod
    def get(*a, **k):
        return _FakeResp()


rs.requests = _FakeReq()
rs._get_form = lambda s, section: FORM
json.dump({"products": [dict(P)]}, open(os.path.join(rs.WORK, "tasks.json"), "w"))
json.dump({"board": {"82": {"ok": 1, "id": 777, "url": "/board/82-x/777", "num": 82}},
           "load": {}, "dir": {}},
          open(os.path.join(rs.WORK, "results.json"), "w"))
rs._fixlinks(False)
rep_txt = "\n".join(_sent)
check("причина «нет VK-ссылки» больше не появляется", "нет VK-ссылки" not in rep_txt)
check("причина 19.4.16 присутствует", "19.4.16" in rep_txt)

# ---------- 6) регрессия: карта полей и тексты (ядро 4.15) ----------
data = rs._map_fields("board", FORM, P)
check("регрессия: message с витриной", "x99999.ru/load" in data.get("message", ""))
check("регрессия: категория цифровая", rs._pick_ocat(FORM, "board") == "1")
check("версия v19.4.16",
      "v19.4.16" in open(os.path.join(APP, "relay_standalone.py"),
                         encoding="utf-8").read())

print()
print(f"ИТОГО: {len(ok)} OK, {len(fail)} FAIL")
if fail:
    print("ПРОВАЛЫ:", fail)
    sys.exit(1)
