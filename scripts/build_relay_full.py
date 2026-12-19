# -*- coding: utf-8 -*-
"""Сборка relay_v19_4_2 «ВСЁ-В-ОДНОМ»: код + ключи + фото сайта, ноль ручных действий."""
import hashlib
import os
import re
import shutil
import zipfile

SRC = "/tmp/v1942"                      # распакованный relay_v19_4_2.zip
GP = "/home/z/my-project/ГЛОБАЛЬНЫЕ-ПЛАНЫ"
PHOTOS = "/home/z/my-project/download/ТРОЙКА-фото-товаров"
OUT = "/home/z/my-project/download/relay_v19_4_4_ВСЁ-В-ОДНОМ.zip"
BUILD = "/tmp/relayfull"

shutil.rmtree(BUILD, ignore_errors=True)
os.makedirs(os.path.join(BUILD, "app"), exist_ok=True)
os.makedirs(os.path.join(BUILD, "relay_work", "photos"), exist_ok=True)

# 1) код
for f in ("relay_standalone.py", "shop_ai.py"):
    shutil.copy(os.path.join(SRC, "app", f), os.path.join(BUILD, "app", f))

# 2) ключи (без вывода содержимого)
def one_line(path):
    return open(path, encoding="utf-8").read().strip().splitlines()[0].strip()

open(os.path.join(BUILD, "relay_work", "vk_token"), "w", encoding="utf-8").write(
    one_line(os.path.join(GP, "vk_key_club_3_0812.txt")))
open(os.path.join(BUILD, "relay_work", "tg_token2"), "w", encoding="utf-8").write(
    one_line(os.path.join(GP, "tg_token2_x99999_mk_ai_75_bot.txt")))

# 3) uAPI: сравним вшитый дефолт с ключом MCP/Аббат (маскированно, через хэш)
code = open(os.path.join(SRC, "app", "shop_ai.py"), encoding="utf-8").read()
m = re.search(r'UAPI_DEFAULT_TOKEN\s*=\s*["\']([^"\']+)', code)
lines = open(os.path.join(GP, "uapi_vk_keys_0812.txt"), encoding="utf-8").read().strip().splitlines()
mcp = [l for l in lines if "MCP" in l][0].strip().split()[-1].lstrip(":")
if m:
    same = hashlib.sha256(m.group(1).encode()).hexdigest()[:8] == hashlib.sha256(mcp.encode()).hexdigest()[:8]
    print("UAPI_DEFAULT_TOKEN в коде:", "СОВПАДАЕТ с MCP/Аббат" if same else "ОТЛИЧАЕТСЯ — кладу uapi_keys.json")
    if not same:
        import json as _j
        _j.dump({"token": mcp}, open(os.path.join(BUILD, "relay_work", "uapi_keys.json"), "w"), ensure_ascii=False)
else:
    print("UAPI_DEFAULT_TOKEN не найден — кладу uapi_keys.json")
    import json as _j
    _j.dump({"token": mcp}, open(os.path.join(BUILD, "relay_work", "uapi_keys.json"), "w"), ensure_ascii=False)

# 4) фото продуктов для сайта (prod_33..41)
n = 0
for f in sorted(os.listdir(PHOTOS)):
    if f.startswith("prod_") and f.endswith(".png"):
        shutil.copy(os.path.join(PHOTOS, f), os.path.join(BUILD, "relay_work", "photos", f))
        n += 1
print("фото:", n)

# 5) инструкция
open(os.path.join(BUILD, "ИНСТРУКЦИЯ-УСТАНОВКА.txt"), "w", encoding="utf-8").write("""ТРОЙКА · РЕЛЕЙ v19.4.4 «ВСЁ-В-ОДНОМ» (10.12.2026)
====================================================
В архиве: код релея + ИИ-консультанты + ключи + фото продуктов для сайта.
НОВОЕ В v19.4.4: команда #relay REPORT — ПОЛНЫЙ отчёт в один запрос:
где публикации прошли/не прошли, что молчит (VK/сайт/консультанты),
какие ресурсы нашёл Скаут и в каком они состоянии, автопилот, лимиты.
ПЛЮС v19.4.3: разделы витрины — живые ссылки на бота-консультанта.
(Старый пост витрины не изменится — после установки пришли #relay VITRINA ещё раз.)

УСТАНОВКА (3 действия):
1. bot-hosting → Файлы → загрузите этот zip в КОРЕНЬ приложения (там, где папка app).
2. Распакуйте архив (с заменой файлов).
3. Перезапустите приложение.

ГОТОВО. Ключи уже внутри:
  relay_work/vk_token   — VK-сообщество (ключ от 08.12, консультант + постинг)
  relay_work/tg_token2  — TG-консультант @x99999_mk_bot
  relay_work/photos/    — фото товаров для публикации на сайт

ПРОВЕРКИ В ЧАТЕ БОТА:
  #relay SHOPAI    — запустить ИИ-консультантов (VK-личка + TG)
  #relay SHOPSTOP  — остановить их
  #relay VITRINA   — витрина магазина в клуб и канал (закрепить пост вручную в UI)
  #relay UIAPI     — публикация товаров 33–41 на сайт x99999.ru

ПРИМЕЧАНИЕ: постинг в КАНАЛ «Тройка» требует ключ, созданный внутри канала
(Управление каналом → Работа с API → «Стена») → файлом relay_work/vk_token_channel
или командой #relay VKSET при работе с каналом. Витрина в клуб публикуется без этого.
""")

# 6) zip
with zipfile.ZipFile(OUT, "w", zipfile.ZIP_DEFLATED) as z:
    for root, _, files in os.walk(BUILD):
        for f in sorted(files):
            p = os.path.join(root, f)
            z.write(p, os.path.relpath(p, BUILD))
print("OK:", OUT, round(os.path.getsize(OUT) / 1024 / 1024, 1), "МБ")
