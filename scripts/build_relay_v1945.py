# -*- coding: utf-8 -*-
"""Сборка relay_v19_4_5 «ВСЁ-В-ОДНОМ»: пульт в личке бота + живая витрина."""
import os, shutil, zipfile

SRC = "/tmp/v1945"
GP = "/home/z/my-project/ГЛОБАЛЬНЫЕ-ПЛАНЫ"
PHOTOS = "/home/z/my-project/download/ТРОЙКА-фото-товаров"
OUT = "/home/z/my-project/download/relay_v19_4_5_ВСЁ-В-ОДНОМ.zip"
BUILD = "/tmp/relayfull45"

shutil.rmtree(BUILD, ignore_errors=True)
os.makedirs(os.path.join(BUILD, "app"), exist_ok=True)
os.makedirs(os.path.join(BUILD, "relay_work", "photos"), exist_ok=True)

for f in ("relay_standalone.py", "shop_ai.py"):
    shutil.copy(os.path.join(SRC, "app", f), os.path.join(BUILD, "app", f))

def one_line(path):
    return open(path, encoding="utf-8").read().strip().splitlines()[0].strip()

open(os.path.join(BUILD, "relay_work", "vk_token"), "w", encoding="utf-8").write(
    one_line(os.path.join(GP, "vk_key_club_3_0812.txt")))
open(os.path.join(BUILD, "relay_work", "tg_token2"), "w", encoding="utf-8").write(
    one_line(os.path.join(GP, "tg_token2_x99999_mk_ai_75_bot.txt")))
open(os.path.join(BUILD, "relay_work", "uapi_keys.json"), "w", encoding="utf-8").write(
    one_line(os.path.join(GP, "uapi_vk_keys_0812.txt")).splitlines()[-1].split()[-1].lstrip(":") and
    '{"token": "%s"}' % [l for l in open(os.path.join(GP, "uapi_vk_keys_0812.txt"), encoding="utf-8")
                         if "MCP" in l][0].strip().split()[-1].lstrip(":"))

n = 0
for f in sorted(os.listdir(PHOTOS)):
    if f.startswith("prod_") and f.endswith(".png"):
        shutil.copy(os.path.join(PHOTOS, f), os.path.join(BUILD, "relay_work", "photos", f))
        n += 1
print("фото:", n)

open(os.path.join(BUILD, "ИНСТРУКЦИЯ-УСТАНОВКА.txt"), "w", encoding="utf-8").write("""ТРОЙКА · РЕЛЕЙ v19.4.5 «ВСЁ-В-ОДНОМ» (10.12.2026)
====================================================
В архиве: код релея + ИИ-консультанты + ключи + фото продуктов.

НОВОЕ В v19.4.5:
1. ПУЛЬТ — все команды работают ПРЯМО В ЛИЧКЕ БОТА-ПУЛЬТА (@www5xxx_mk_75_bot).
   Открой чат бота → /start → внизу появятся кнопки-клавиатура:
   📊 ОТЧЁТ · ⚙️ СОСТОЯНИЕ · 🖥 САЙТ · 📌 ПЛОЩАДКИ · 🌐 РЕСУРСЫ ·
   🛍 ТОВАРЫ · 📣 VK · 🛰 СКАУТ · 💬 КОНСУЛЬТАНТЫ · 🏪 ВИТРИНА ·
   🚀 АВТОПИЛОТ · ❓ КОМАНДЫ · ⏹ СТОП
   Можно и словами: «ОТЧЁТ», «/report», «статус» — и полный формат «#relay REPORT».
   Пульт закрепляется за первым, кто нажал /start. Ответы приходят в личку.
   Покупателей бото не пугаем: их сообщения (buy_…) пульт не трогает.
2. ИСПРАВЛЕНА ВИТРИНА: ссылки разделов указывали на несуществующего бота
   t.me/x99999_mk_bot («Нет аккаунта с таким именем пользователя»).
   Теперь все ссылки ведут на консультанта t.me/x99999_mk_ai_75_bot?start=vit_*.
3. Описание и имя бота-консультанта обновлены через Bot API (живые ссылки,
   имя «ТРОЙКА · ИИ-консультант»); у бота-пульта установлено меню команд /report…
4. В VK-клубе опубликован свежий пост-витрина (id=56) с живыми ссылками:
   старый пост 54 удалить, пост 56 закрепить.
5. Команда #relay REPORT (полный отчёт: где прошло/не прошло, что молчит,
   ресурсы Скаута) — на месте, доступна и кнопкой пульта.

УСТАНОВКА (3 действия):
1. bot-hosting → Файлы → загрузите zip в КОРЕНЬ приложения (там, где папка app).
2. Распакуйте архив (с заменой файлов).
3. Перезапустите приложение.

ПРОВЕРКА (1 минута):
  1) Открой личку @www5xxx_mk_75_bot → напиши /start → жми «📊 ОТЧЁТ».
  2) Открой @x99999_mk_ai_75_bot → напиши /start vit_money → придёт раздел
     «Финансы» со ссылками «Купить» (значит витрина живая).
  3) В VK закрепи пост 56.

Ключи уже внутри: relay_work/vk_token · tg_token2 · uapi_keys.json · photos/
ПРИМЕЧАНИЕ: постинг в VK-КАНАЛ требует ключ из канала (#relay VKSET), витрина
в клуб публикуется без него.
""")

with zipfile.ZipFile(OUT, "w", zipfile.ZIP_DEFLATED) as z:
    for root, _, files in os.walk(BUILD):
        for f in sorted(files):
            p = os.path.join(root, f)
            z.write(p, os.path.relpath(p, BUILD))
print("OK:", OUT, round(os.path.getsize(OUT) / 1024 / 1024, 1), "МБ")
