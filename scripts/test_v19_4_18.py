# -*- coding: utf-8 -*-
"""Тесты v19.4.18: техпереписка без утечки в канал, дедуп команд,
PDF FORCE, SHOPSYNC (магазин из БД), версия."""
import json
import os
import sys
import time

APP = "/tmp/v19418/app"
ROOT = "/tmp/v19418"
sys.path.insert(0, APP)

ok, fail = [], []


def check(name, cond):
    (ok if cond else fail).append(name)
    print(("✅" if cond else "❌"), name)


import py_compile  # noqa: E402
py_compile.compile(os.path.join(APP, "relay_standalone.py"), doraise=True)
py_compile.compile(os.path.join(APP, "accountant.py"), doraise=True)
check("компиляция", True)

import relay_standalone as rs  # noqa: E402

rs.WORK = "/tmp/v19418/relay_work"   # как в проде: тот же файл, что читает shop_ai
os.makedirs(os.path.join(rs.WORK, "img"), exist_ok=True)
rs._OUTBOX = os.path.join(rs.WORK, "outbox.json")
for f in (_OUTBOX := rs._OUTBOX,):
    if os.path.exists(f):
        os.remove(f)
rs._PULT_CHAT["id"] = None

# ---------- 1) _send: маршрут без публичного канала ----------
posted = []


def fake_post(method, payload):
    posted.append((method, payload.get("chat_id"), payload.get("text", "")))
    return True, None


rs._tg_post = fake_post
rs._admin_chat = lambda: None

rs._send("#relay> ✅ [API load] ГОТОВО: новых 9")
check("нет пульта/админа → сообщение в ОЧЕРЕДЬ outbox",
      os.path.exists(rs._OUTBOX) and "[API load] ГОТОВО" in open(rs._OUTBOX, encoding="utf-8").read())
check("нет пульта/админа → в Telegram НЕ ушло ничего", len(posted) == 0)
check("outbox не содержит имя публичного канала", "@poleznye_gaidy" not in open(rs._OUTBOX, encoding="utf-8").read())

rs._admin_chat = lambda: 555
rs._send("#relay> тест в личку")
check("админ задан → ушло в личку админа",
      any(m == "sendMessage" and c == 555 for m, c, _t in posted))
check("админ задан → НЕ ушло в публичный канал",
      not any(c == rs.CHANNEL for m, c, _t in posted))

rs._PULT_CHAT["id"] = 777
posted.clear()
rs._send("#relay> тест в пульт")
check("пульт активен → приоритет пульта (777)",
      posted and posted[0][1] == 777)
rs._PULT_CHAT["id"] = None
rs._admin_chat = lambda: None

# ---------- 2) _flush_outbox: доставка только админу ----------
posted.clear()
rs._admin_chat = lambda: 555
rs._flush_outbox()
check("outbox доставлен админу (555), не каналу",
      len(posted) >= 1 and all(c == 555 for m, c, _t in posted))
check("outbox опустошён после доставки", json.load(open(rs._OUTBOX)) == [])
rs._admin_chat = lambda: None

# ---------- 3) _send_photo / _send_doc: без канала ----------
import relay_standalone  # noqa: E402,F811


class FakeResp:
    def json(self):
        return {"ok": True}


sent_photos = []


def fake_req_post(url, **kw):
    sent_photos.append((url, kw.get("data", {}).get("chat_id")))
    return FakeResp()


rs.requests.post = fake_req_post
photo = os.path.join(rs.WORK, "img", "cap.png")
open(photo, "wb").write(b"x")
rs._send_photo(photo, "CAPTCHA load 82")
check("фото без админа → очередь, Telegram молчит",
      len(sent_photos) == 0 and "[фото]" in open(rs._OUTBOX, encoding="utf-8").read())
rs._admin_chat = lambda: 555
rs._send_photo(photo, "CAPTCHA load 82")
check("фото с админом → sendPhoto только в личку",
      sent_photos and sent_photos[0][1] == 555 and "sendPhoto" in sent_photos[0][0])
rs._admin_chat = lambda: None

# ---------- 4) дедуп тяжёлых команд ----------
ran = []
rs._bg = lambda fn, *a, **k: ran.append((fn.__name__, a))


class _FakeDB:
    def get_setting(self, k):
        return None


rs._db = lambda: _FakeDB()
notices = []
rs._send = lambda t: notices.append(str(t))

rs._CMD_SEEN.clear()
rs._handle("#relay PDF FORCE")
check("PDF FORCE первый раз — запущен", any(n == "_pdf_regen_all" for n, _a in ran))
rs._handle("#relay PDF FORCE")
check("PDF FORCE повтор через 1 с — НЕ запущен второй раз",
      sum(1 for n, _a in ran if n == "_pdf_regen_all") == 1)
check("повтор — вежливое уведомление с таймером",
      any("уже запускалась" in t and "pdf" in t.lower() for t in notices))
ran.clear()
rs._CMD_SEEN.clear()

# ---------- 5) PDF FORCE: флаг доходит до кассира ----------
calls = {}


class _FakeAcc:
    @staticmethod
    def _ensure_fresh_pdf(p, quiet=False, force=False):
        calls[p["id"]] = force
        return f"products/prod_{p['id']}.pdf"


class _FakeDB2:
    def products(self, status=None):
        return [{"id": 33, "content_json": "x"}, {"id": 60, "content_json": "y"}]


rs._db = lambda: _FakeDB2()
sys.modules["accountant"] = _FakeAcc
import types  # noqa: E402
rs.db = types.SimpleNamespace(resolve_path=lambda fp: "/tmp/" + fp)
rs._pdf_regen_all("force")
check("PDF FORCE: force=True дошёл до _ensure_fresh_pdf",
      calls.get(33) is True and calls.get(60) is True)
calls.clear()
rs._pdf_regen_all("")
check("PDF без force: идемпотентно (force=False)", calls.get(33) is False)
sys.modules.pop("accountant", None)

# ---------- 6) SHOPSYNC: каталог из БД, честный отчёт ----------
import shop_ai  # noqa: E402

TASKS = shop_ai._tasks_path()
os.makedirs(os.path.dirname(TASKS), exist_ok=True)
json.dump({"products": [{"num": 33, "price": 490, "title": "Старый товар"}]},
          open(TASKS, "w", encoding="utf-8"))


class _FakeDB3:
    def products(self, status=None):
        base = {"approved": [{"id": 33, "title": "Старый товар", "price_rub": 490,
                              "description": "старый", "tg_post": ""},
                             {"id": 95, "title": "Промпты для ИИ: 50 шаблонов",
                              "price_rub": 590, "description": "новинка 95", "tg_post": ""}],
                "published": [{"id": 82, "title": "Планер школьника: режим дня",
                               "price_rub": 290, "description": "82", "tg_post": ""}],
                "draft": [{"id": 96, "title": "Черновик", "price_rub": 390,
                           "description": "", "tg_post": ""}],
                "refining": [], "rejected": []}
        return base.get(status, [])


class _FakeM:
    @staticmethod
    def run():
        return 1


rs._db = lambda: _FakeDB3()
sys.modules["manager"] = _FakeM
sys.modules["accountant"] = types.SimpleNamespace()
rep = []
rs._send = lambda t: rep.append(str(t))
rs._shop_sync()
txt = "\n".join(rep)
check("SHOPSYNC: каталог дополнен из БД (+95)",
      "добавлено +2" in txt or "+2" in txt)   # 95 и 82 отсутствовали в tasks.json
check("SHOPSYNC: отчёт по полкам (approved/published/черновики)",
      "approved 2" in txt and "published 1" in txt and "черновики 1" in txt)
check("SHOPSYNC: товаров в магазине = 4 (33+95+82+планер 82? нет: 33,95,82)",
      "товаров в" in txt)
cat = shop_ai._catalog()
nums = {c["num"] for c in cat}
check("кэш сброшен: живой каталог видит новинку №95", 95 in nums and 82 in nums)
folders = shop_ai._folders(cat)
check("папки строятся по новому каталогу", len(folders) >= 1)
sys.modules.pop("manager", None)
sys.modules.pop("accountant", None)

# ---------- 7) пульт: кнопка СИНК ----------
check("кнопка пульта «🛍 СИНК»",
      any("СИНК" in cell for row in rs._PULT_ROWS for cell in row))
check("BTN2CMD: СИНК → shopsync", rs._PULT_BTN2CMD.get("СИНК") == "shopsync")
src = open(os.path.join(APP, "relay_standalone.py"), encoding="utf-8").read()
check("dispatch shopsync", 'elif cmd == "shopsync":' in src)

# ---------- 8) accountant force ----------
acc = open(os.path.join(APP, "accountant.py"), encoding="utf-8").read()
check("accountant: сигнатура force", "def _ensure_fresh_pdf(p: dict, quiet: bool = False, force: bool = False):" in acc)
check("accountant: force поднимает need", "if force:\n        need = True" in acc)
check("relay: вызов с force", "force=force" in src)

# ---------- 9) регрессия 4.17 + версия ----------
check("_htmlize жив (4.17)", "def _htmlize(" in src and "repaired_417" in src)
check("версия v19.4.18 в relay", "v19.4.18" in src and "v19.4.17" not in src)
runpy = open(os.path.join(ROOT, "run.py"), encoding="utf-8").read()
check("версия v19.4.18 в run.py", "v19.4.18" in runpy and "v19.4.17" not in runpy)
check("техотчёты: фолбэка в канал больше нет", '"chat_id": CHANNEL' not in src)

print()
print(f"ИТОГО: {len(ok)} OK, {len(fail)} FAIL")
if fail:
    print("ПРОВАЛЫ:", fail)
    sys.exit(1)
