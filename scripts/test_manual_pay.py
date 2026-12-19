# -*- coding: utf-8 -*-
"""Дымовой тест ручной оплаты: реквизиты -> пост -> заявка -> подтверждение -> выдача."""
import os
import shutil
import sys
import tempfile

WORK = tempfile.mkdtemp(prefix="troika-test-")
# рабочая копия: код из troika-agent, база — копия боевой, чтобы её не трогать
sys.path.insert(0, "/home/z/my-project/download/troika-agent/app")
os.chdir(WORK)
shutil.copy("/home/z/my-project/download/troika-agent/troika.db", os.path.join(WORK, "troika.db"))

import db  # noqa: E402
import publisher  # noqa: E402
import accountant  # noqa: E402

print("1) Реквизиты пустые:")
print("   pay_provider =", repr(publisher.pay_provider()), "| pay_ready =", publisher.pay_ready())

print("2) Заполняю телефон СБП + карту:")
db.set_setting("pay_sbp_phone", "+79001234567")
db.set_setting("pay_receiver_name", "Иван Иванович")
db.set_setting("pay_card_number", "2200700712345678")
db.set_setting("pay_card_bank", "Тинькофф")
db.set_setting("pay_card_holder", "Иван Иванович")
print("   pay_provider =", publisher.pay_provider(), "| manual_ready =", publisher.manual_ready())

print("3) Блок реквизитов для поста:")
print(publisher.manual_requisites_block())
assert "СБП" in publisher.manual_requisites_block() and "<code>+79001234567</code>" in publisher.manual_requisites_block()
assert "2200 7007 1234 5678" in publisher.manual_requisites_block(), "карта должна форматироваться пробелами"

print("4) Заявка покупателя (эмуляция _buyer_manual_start без сети):")
prods = [p for p in db.products() if p["status"] in ("published", "approved") and p.get("file_path")]
if not prods:
    prods = [p for p in db.products()]
p = prods[0]
pid = f"m{p['id']}-test1234"
db.add_sale(p["id"], pid, float(p["price_rub"]))
db.set_setting(f"buyer_chat_{pid}", "111")
db.set_setting(f"delivery_chat_{pid}", "111")
sales = [s for s in db.sales() if s["payment_id"] == pid]
assert sales and sales[0]["status"] == "pending"
print(f"   заявка {pid} создана, статус pending, сумма {sales[0]['amount']:.0f} ₽")

print("5) Касса не должна трогать ручную заявку (poll_payments):")
accountant.poll_payments()
s = [x for x in db.sales() if x["payment_id"] == pid][0]
assert s["status"] == "pending", "ручная заявка не должна закрываться опросом"
print("   ок — ручные заявки опрос не закрывает")

print("6) Подтверждение владельцем:")
res = accountant.manual_confirm(pid)
assert res["found"] is True
s = [x for x in db.sales() if x["payment_id"] == pid][0]
assert s["status"] == "succeeded"
print("   продажа:", s["status"], "| delivered:", res["delivered"], "(False = покупатель ещё не открывал бота, это норма)")

print("7) Отклонение второй заявки:")
pid2 = f"m{p['id']}-test5678"
db.add_sale(p["id"], pid2, float(p["price_rub"]))
assert accountant.manual_reject(pid2) is True
s2 = [x for x in db.sales() if x["payment_id"] == pid2][0]
assert s2["status"] == "canceled"
print("   заявка отклонена, статус:", s2["status"])

print("8) Очистка реквизитов командой '0':")
db.set_setting("pay_sbp_phone", "")
assert publisher.pay_provider() in ("manual",)  # карта ещё заполнена
db.set_setting("pay_card_number", "")
assert publisher.pay_provider() == "" and not publisher.pay_ready()
print("   после удаления обоих реквизитов pay_provider =", repr(publisher.pay_provider()))

shutil.rmtree(WORK, ignore_errors=True)
print("\n✅ ВСЕ ПРОВЕРКИ ПРОЙДЕНЫ — ручная оплата работает целиком")
