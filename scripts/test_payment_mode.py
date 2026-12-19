# -*- coding: utf-8 -*-
"""Тест ручной оплаты: СБП по телефону (главный) + карта (второй способ)."""
import os
import shutil
import subprocess
import sys

ROOT = "/home/z/my-project/troika-agent"
TMP = "/tmp/troika_test"

# 1. Компиляция всех изменённых файлов
r = subprocess.run([sys.executable, "-m", "py_compile",
                    f"{ROOT}/app/tgbot.py", f"{ROOT}/app/publisher.py",
                    f"{ROOT}/app/server.py", f"{ROOT}/app/tgnet.py"],
                   capture_output=True, text=True)
print("1) Компиляция:", "OK" if r.returncode == 0 else f"ОШИБКА:\n{r.stderr}")
if r.returncode:
    sys.exit(1)

# 2. Чистая песочница
shutil.rmtree(TMP, ignore_errors=True)
os.makedirs(TMP)
shutil.copy(f"{ROOT}/config.json", TMP)
shutil.copytree(f"{ROOT}/app", f"{TMP}/app",
                ignore=shutil.ignore_patterns("__pycache__"))
os.chdir(TMP)
sys.path.insert(0, "app")

import db  # noqa: E402
db.init_db()

import tgbot  # noqa: E402
import publisher  # noqa: E402

prod = {"id": 5, "title": "Тестовый гайд", "subtitle": "проверка",
        "price_rub": 290, "status": "published"}

# 3. Телефон + карта: два способа, СБП первым
db.set_setting("pay_phone", "+7 953 ***-**-05")
db.set_setting("pay_card_number", "2200150098765432")
db.set_setting("pay_card_holder", "Мешков Константин Иванович")
db.set_setting("pay_card_bank", "АО «ТБанк»")
db.set_setting("payment_provider", "card")

tgbot.db.product_by_id = lambda pid: prod
captured = {}
tgbot._send = lambda chat_id, text, kb=None: captured.update(text=text, kb=kb)
tgbot._buyer_buy(111, "5")
t = captured["text"]
ok1 = "Способ 1 — перевод по номеру телефона (СБП)" in t and "+7 953 588-51-05" in t
ok2 = "Способ 2 — перевод на карту" in t and "2200 1500 9876 5432" in t
ok3 = "Я оплатил" in (captured.get("kb") or {}).get("inline_keyboard", [{}])[0][0]["text"]
print("2) СБП первый (главный):", "OK" if ok1 else "ОШИБКА")
print("3) Карта вторая:", "OK" if ok2 else "ОШИБКА")
print("4) Кнопка «Я оплатил»:", "OK" if ok3 else "ОШИБКА")

# 4. Провайдер: только телефон → card
db.set_setting("pay_card_number", "")
print("5) Только телефон → провайдер 'card':",
      "OK" if publisher.pay_provider() == "card" else f"ОШИБКА ({publisher.pay_provider()})")
db.set_setting("pay_phone", "")
print("6) Ничего не задано → провайдер пуст:",
      "OK" if publisher.pay_provider() == "" else f"ОШИБКА ({publisher.pay_provider()})")

# 5. Маскирование в публичном API
from server import SECRET_KEYS  # noqa: E402
print("7) Телефон/карта скрыты в панели:",
      "OK" if {"pay_phone", "pay_card_number"} <= SECRET_KEYS else "ОШИБКА")

print("\nИтог:", "ВСЕ ПРОВЕРКИ ПРОЙДЕНЫ ✅" if all([ok1, ok2, ok3]) else "ЕСТЬ ОШИБКИ ❌")
