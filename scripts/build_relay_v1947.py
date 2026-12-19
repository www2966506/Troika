# -*- coding: utf-8 -*-
"""Сборка relay_v19_4_7 «ВСЁ-В-ОДНОМ»: пульт реально опрашивает Telegram.
Ключевые фиксы: _poll_updates теперь вызывается; global _last_id; неубиваемый
цикл; панель в отдельном потоке; пульс 15 мин; перезапуск = пульт включён."""
import os
import shutil
import zipfile

BUILD = "/tmp/v1947"
GP = "/home/z/my-project/ГЛОБАЛЬНЫЕ-ПЛАНЫ"
PHOTOS = "/home/z/my-project/download/ТРОЙКА-фото-товаров"
OUT = "/home/z/my-project/download/relay_v19_4_7_ВСЁ-В-ОДНОМ.zip"
WORK = os.path.join(BUILD, "relay_work")

# чистим артефакты живых тестов и компиляции
for junk in ("pult_admin.json", "outbox.json", "upd_offset.txt", "loop_log.txt"):
    p = os.path.join(WORK, junk)
    if os.path.exists(p):
        os.remove(p)
for root, dirs, _ in os.walk(BUILD):
    for d in list(dirs):
        if d == "__pycache__":
            shutil.rmtree(os.path.join(root, d), ignore_errors=True)
            dirs.remove(d)


def one_line(path):
    return open(path, encoding="utf-8").read().strip().splitlines()[0].strip()


open(os.path.join(WORK, "vk_token"), "w", encoding="utf-8").write(
    one_line(os.path.join(GP, "vk_key_club_3_0812.txt")))
open(os.path.join(WORK, "tg_token2"), "w", encoding="utf-8").write(
    one_line(os.path.join(GP, "tg_token2_x99999_mk_ai_75_bot.txt")))
open(os.path.join(WORK, "uapi_keys.json"), "w", encoding="utf-8").write(
    '{"token": "%s"}' % [l for l in open(os.path.join(GP, "uapi_vk_keys_0812.txt"), encoding="utf-8")
                         if "MCP" in l][0].strip().split()[-1].lstrip(":"))

n = 0
for f in sorted(os.listdir(PHOTOS)):
    if f.startswith("prod_") and f.endswith(".png"):
        shutil.copy(os.path.join(PHOTOS, f), os.path.join(WORK, "photos", f))
        n += 1
print("фото:", n)

open(os.path.join(BUILD, "ИНСТРУКЦИЯ-УСТАНОВКА.txt"), "w", encoding="utf-8").write(
"""ТРОЙКА · РЕЛЕЙ v19.4.7 «ВСЁ-В-ОДНОМ» (10.12.2026)
====================================================
Полный комплект: запуск + релей + магазин + ключи + фото.
Установка: залить zip в КОРЕНЬ приложения → распаковать с заменой → перезапуск.

ГЛАВНЫЙ ФИКС v19.4.7 (почему команды молчали):
  Функция опроса Telegram (getUpdates) была в коде, но НИКОГДА не вызывалась —
  пульт физически не видел команды (25 шт. зависло на сервере Telegram).
  Плюс цикл опроса падал от ошибки _last_id на каждом витке.
  Теперь: опрос реально работает (проверено живым тестом), цикл починен.

ЧТО ЕЩЁ СДЕЛАНО:
1. Неубиваемый цикл: любой сбой пишется в relay_work/loop_log.txt, пульт
   продолжает работать.
2. Панель (сайт-панель) в отдельном потоке: её падение больше не глушит релей.
3. Пульс «#relay> 💡 пульт жив · v19.4.7» — каждые 15 минут в личку.
   Пульс пропал = перезапустите приложение.
4. При старте релея в личку приходит «🎛 РЕЛЕЙ v19.4.7 запущен · пульт активен».
5. Перезапуск приложения = пульт всегда включён (off-флаг сбрасывается).
6. Команды, накопившиеся за простой (>20 мин), не спамят отчётами;
   покупки (buy_/pay_) и кнопки оплаты обрабатываются всегда.

ПУЛЬТ В ЛИЧКЕ @www5xxx_mk_75_bot:
  /start → клавиатура (признак версии: в ответе написано v19.4.7):
  📊 ОТЧЁТ · ⚙️ СОСТОЯНИЕ · 🖥 САЙТ · 📌 ПЛОЩАДКИ · 🌐 РЕСУРСЫ ·
  🛍 ТОВАРЫ · 📣 VK · 🛰 СКАУТ · 💬 КОНСУЛЬТАНТЫ · 🏪 ВИТРИНА ·
  🚀 АВТОПИЛОТ · ❓ КОМАНДЫ · ⏹ СТОП
  Покупки и оплата (/setphone /setholder /setcard /setbank /pay,
  /status /run /pause /resume /products) работают как раньше — через мост.

ПРОВЕРКА (2 минуты):
  1) /start в личке → кнопки + «v19.4.7» в тексте.
  2) Кнопка «⚙️ СОСТОЯНИЕ» → ответ за секунды.
  3) Кнопка «📊 ОТЧЁТ» → полный отчёт (VK, сайт, площадки, ресурсы).
     ОТЧЁТ считается ~2-3 минуты — это живые проверки сайта, дождитесь.
  4) Пульс «пульт жив» приходит каждые 15 минут.
""")

with zipfile.ZipFile(OUT, "w", zipfile.ZIP_DEFLATED) as z:
    for root, _, files in os.walk(BUILD):
        for f in sorted(files):
            p = os.path.join(root, f)
            z.write(p, os.path.relpath(p, BUILD))
print("OK:", OUT, round(os.path.getsize(OUT) / 1024 / 1024, 1), "МБ")
