# -*- coding: utf-8 -*-
"""Тесты v19.4.14: PDF v2 + защита от повторной выдачи файла + динамика BOT_SHOP."""
import io
import json
import os
import re
import shutil
import sys
import tempfile

APP = "/tmp/v19414/app"
sys.path.insert(0, APP)

ok, fail = [], []


def check(name, cond):
    (ok if cond else fail).append(name)
    print(("✅" if cond else "❌"), name)


# ---------- 0) компиляция всех модулей ----------
import py_compile  # noqa: E402
bad = []
for f in os.listdir(APP):
    if f.endswith(".py"):
        try:
            py_compile.compile(os.path.join(APP, f), doraise=True)
        except Exception as e:
            bad.append((f, str(e)[:120]))
check("компиляция app/*.py", not bad)
if bad:
    print(bad)
py_compile.compile("/tmp/v19414/run.py", doraise=True)
check("компиляция run.py", True)

# ---------- 1) PDF v2: базовые гарантии ----------
import pdf as pdfmod  # noqa: E402

from test_pdf_v2 import PRODUCT  # noqa: E402  (тот же товар-двойник)
out = "/tmp/test_guide_v2b.pdf"
pdfmod.build(PRODUCT, out)
raw = open(out, "rb").read()
uris = sorted(set(u.decode("latin-1") for u in re.findall(rb"/URI\s*\(([^)]+)\)", raw)))
check("PDF: 3 кликабельные ссылки", len(uris) == 3)
check("PDF: у всех ссылок есть схема https", all(u.startswith("https://") for u in uris))

from pypdf import PdfReader  # noqa: E402
rd = PdfReader(out)
texts = [(p.extract_text() or "") for p in rd.pages]
all_t = "\n".join(texts)
check("PDF: страниц <= 6 (плотно, было 10)", len(rd.pages) <= 6)
check("PDF: пустых страниц нет", all(len(t.strip()) > 150 for t in texts))
check("PDF: markdown-звёзды вычищены", all_t.count("**") == 0)
check("PDF: без саморекламы buy_82", "buy_82" not in all_t and "Получить:" not in all_t)
check("PDF: инструкция на странице маршрута",
      "Как пользоваться гайдом" in texts[1] and "Ваш маршрут" in texts[1])
check("PDF: ссылки-карточки на странице маршрута", "нажимаются" in texts[1])

# ---------- 2) PNG-иконки/персонажи вошли в файл ----------
imgs = re.findall(rb"/Subtype\s*/Image", raw)
check("PDF: изображения вшиты (фото+иконки+лица)", len(imgs) >= 5)

# ---------- 3) бот: без автодублей файла ----------
import tgbot  # noqa: E402
import db as dbmod  # noqa: E402

tmpw = tempfile.mkdtemp()
dbmod.BASE_DIR = tmpw          # своя копия БД
if hasattr(dbmod, "DB_PATH"):
    dbmod.DB_PATH = os.path.join(tmpw, "troika.db")
dbmod.init_db()
sent = []
tgbot._send = lambda cid, text, kb=None: sent.append((cid, text, kb))
tgbot.publisher = type("P", (), {"send_document_to": staticmethod(
    lambda cid, fp, caption="": sent.append(("FILE", cid, caption)))})()
tgbot._answer_callback = lambda cid: None


def _fake_acc(sale):
    class A:
        @staticmethod
        def try_deliver(s):
            sent.append(("TRY", s["payment_id"]))
            dbmod.update_sale_by_payment(s["payment_id"], delivered_at=dbmod.now())
            return True

        @staticmethod
        def _ensure_fresh_pdf(p):
            return ""
    return A


import accountant  # noqa: E402
# подменим accountant внутри tgbot на фейк (deliver без реального Telegram)
class FakeAcc:
    @staticmethod
    def try_deliver(s):
        sent.append(("TRY", s["payment_id"]))
        dbmod.update_sale_by_payment(s["payment_id"], delivered_at=dbmod.now())
        return True

    @staticmethod
    def _ensure_fresh_pdf(p):
        return ""


# товары + продажи (id = первичный ключ, по нему ищет product_by_id)
pid1 = dbmod.add_product({"title": "Планер", "price_rub": 390,
                          "status": "published", "file_path": "/tmp/x.pdf",
                          "description": "", "content_json": "[]"})
dbmod.add_sale(pid1, "m82-test", 390.0)
dbmod.update_sale_by_payment("m82-test", status="succeeded", delivered_at=dbmod.now())
dbmod.set_setting("buyer_chat_m82-test", "111")

sent.clear()
tgbot._buyer_manual_start(111, f"/start buy_{pid1}")
kinds = [s[0] for s in sent]
check("buy_ при уже доставленном: файл НЕ уходит", "FILE" not in kinds and "TRY" not in kinds)
check("buy_ при уже доставленном: кнопка «ещё раз»",
      any(s[2] and f"reget:m82-test" in json.dumps(s[2]) for s in sent if s[1]))

sent.clear()
tgbot._buyer_start(111, f"/start pay_{pid1}")
kinds = [s[0] for s in sent]
check("pay_ при уже доставленном: файл НЕ уходит", "FILE" not in kinds and "TRY" not in kinds)

# не доставленный (delivered_at пуст) — доставить ОДИН раз (другой товар, одна продажа)
db2 = dbmod
pid2 = db2.add_product({"title": "Гайд второй", "price_rub": 290,
                        "status": "published", "file_path": "/tmp/y.pdf",
                        "description": "", "content_json": "[]"})
db2.add_sale(pid2, "m83-test2", 290.0)
db2.update_sale_by_payment("m83-test2", status="succeeded")
db2.set_setting("buyer_chat_m83-test2", "111")

_orig_acc = accountant
class _AccStub:
    try_deliver = staticmethod(lambda s: (sent.append(("TRY", s["payment_id"])),
                                          db2.update_sale_by_payment(
                                              s["payment_id"], delivered_at=db2.now()),
                                          True)[-1])
    _ensure_fresh_pdf = staticmethod(lambda p: "")
sys.modules["accountant"] = _AccStub

sent.clear()
tgbot._buyer_manual_start(111, f"/start buy_{pid2}")
check("pay/buy не доставленный: доставлен ровно 1 раз",
      [s for s in sent if s[0] == "TRY"] and len([s for s in sent if s[0] == "TRY"]) == 1)

sent.clear()
tgbot._handle_callback(111, 0, "reget:m83-test2")
check("кнопка reget: файл прислан", any(s[0] == "TRY" for s in sent))

sent.clear()
tgbot._handle_private(999, "/start")  # не-админ ровный /start
check("ровный /start не-админа: без файла", "FILE" not in [s[0] for s in sent]
      and "TRY" not in [s[0] for s in sent])

# ---------- 4) подсказка про «Открыть с помощью» в доставке ----------
src_acc = open(os.path.join(APP, "accountant.py"), encoding="utf-8").read()
check("доставка: подсказка «Открыть с помощью»", "Открыть с помощью" in src_acc)
check("доставка: подсказка «Сохранить на устройство»", "Сохранить на устройство" in src_acc)

# ---------- 5) динамика BOT_SHOP + версия ----------
src_rel = open(os.path.join(APP, "relay_standalone.py"), encoding="utf-8").read()
check("релей: _refresh_bot_shop при старте", "_refresh_bot_shop()" in src_rel)
check("релей: версия 4.14", "v19.4.14" in src_rel)
runpy = open("/tmp/v19414/run.py", encoding="utf-8").read()
check("run.py: версия 4.14", "v19.4.14" in runpy)
check("pdf: bot_line() из релея", "getattr(rs, \"BOT_SHOP\"" in open(
    os.path.join(APP, "pdf.py"), encoding="utf-8").read())

print()
print(f"ИТОГО: {len(ok)} OK, {len(fail)} FAIL")
if fail:
    print("ПРОВАЛЫ:", fail)
    sys.exit(1)
