# -*- coding: utf-8 -*-
"""Сборка relay_v19_4_6 «ВСЁ-В-ОДНОМ»: новый пульт + мост магазина + ключи + фото."""
import os
import shutil
import zipfile

BUILD = "/tmp/v1946"
GP = "/home/z/my-project/ГЛОБАЛЬНЫЕ-ПЛАНЫ"
PHOTOS = "/home/z/my-project/download/ТРОЙКА-фото-товаров"
OUT = "/home/z/my-project/download/relay_v19_4_6_ВСЁ-В-ОДНОМ.zip"

WORK = os.path.join(BUILD, "relay_work")
os.makedirs(os.path.join(WORK, "photos"), exist_ok=True)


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
"""ТРОЙКА · РЕЛЕЙ v19.4.6 «ВСЁ-В-ОДНОМ» (10.12.2026)
====================================================
В архиве: ЗАПУСК + код релея + старый магазин + ключи + фото продуктов.
Это полный комплект: распаковал → перезапустил → работает.

ПОЧЕМУ ПУЛЬТ НЕ ЗАГРУЖАЛСЯ (диагноз v19.4.5):
  Проект на bot-hosting запускал СТАРЫЙ run.py, который включал СТАРЫЙ пульт
  (app/tgbot.py, текст без кнопок). Новый релей из прошлых zip просто лежал
  в папке app/ — его никто не запускал. Два бота делили одного Telegram-бота,
  и /start перехватывал старый пульт.

ЧТО ИСПРАВЛЕНО В v19.4.6:
1. run.py/main.py — новый запуск: панель + конвейер + РЕЛЕЙ. Теперь релей
   действительно стартует.
2. РЕЛЕЙ — ЕДИНСТВЕННЫЙ читатель Telegram. Пульт в личке
   @www5xxx_mk_75_bot: /start → клавиатура:
   📊 ОТЧЁТ · ⚙️ СОСТОЯНИЕ · 🖥 САЙТ · 📌 ПЛОЩАДКИ · 🌐 РЕСУРСЫ ·
   🛍 ТОВАРЫ · 📣 VK · 🛰 СКАУТ · 💬 КОНСУЛЬТАНТЫ · 🏪 ВИТРИНА ·
   🚀 АВТОПИЛОТ · ❓ КОМАНДЫ · ⏹ СТОП
   Признак новой версии: ответ на /start содержит «v19.4.6».
3. Старый бот-магазин не удалён, а встроен мостом: оплата и выдача файлов
   покупателям (buy_/pay_, кнопка «Я оплатил», «Подтвердить ✓») работают
   как раньше. Настройки оплаты /setphone /setholder /setcard /setbank /pay —
   на месте. /status /run /pause /resume /products — старый конвейер.
   Новый полный отчёт: кнопка «📊 ОТЧЁТ», слово «отчёт» или #relay REPORT.
4. Витрина (v19.4.5) — ссылки разделов ведут на консультанта
   t.me/x99999_mk_ai_75_bot?start=vit_* (живые).

УСТАНОВКА (3 действия):
1. bot-hosting → Файлы → загрузите zip в КОРЕНЬ приложения (там, где run.py).
2. Распакуйте архив (с заменой файлов).
3. Перезапустите приложение.

ПРОВЕРКА (1 минута):
  1) Личка @www5xxx_mk_75_bot → /start → внизу кнопки, в тексте «v19.4.6».
  2) Жмите «📊 ОТЧЁТ» — придёт полный отчёт (VK, сайт, площадки, ресурсы).
  3) @x99999_mk_ai_75_bot → /start vit_money → раздел «Финансы» с «Купить».

Ключи внутри: relay_work/vk_token · tg_token2 · uapi_keys.json · photos/
Примечание: в личке пульта теперь один хозяин — кто первый нажал /start
(как и раньше). Покупателям пульт не мешает: их buy_-сообщения идут
в старый бот доставки.
""")

# чистим артефакты тестов/компиляции — в zip они попадать не должны
for junk in (os.path.join(WORK, "pult_admin.json"), os.path.join(WORK, "outbox.json"),
             os.path.join(WORK, "upd_offset.txt")):
    if os.path.exists(junk):
        os.remove(junk)
for root, dirs, _ in os.walk(BUILD):
    for d in list(dirs):
        if d == "__pycache__":
            shutil.rmtree(os.path.join(root, d), ignore_errors=True)
            dirs.remove(d)

with zipfile.ZipFile(OUT, "w", zipfile.ZIP_DEFLATED) as z:
    for root, _, files in os.walk(BUILD):
        for f in sorted(files):
            p = os.path.join(root, f)
            z.write(p, os.path.relpath(p, BUILD))
print("OK:", OUT, round(os.path.getsize(OUT) / 1024 / 1024, 1), "МБ")
