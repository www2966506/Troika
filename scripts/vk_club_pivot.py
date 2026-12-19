#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""ПИВОТ · VK club243065024: название/описание/статус/закреп через VK API.

Ключ сообщества (07.12, wall.post проверен). Что недоступно с ключом сообщества —
groups.getSettings — берём значения из задачи. Имя меняем groups.edit? — нет,
это тоже админ-метод; пробуем, логируем ошибки, при fail — в инструкцию юзеру.
wall.post с from_group=1 работает — публикуем закреп-витрину + 4 поста.
"""
import json
import time
import urllib.parse
import urllib.request
import urllib.error

KEY = open("/home/z/my-project/ГЛОБАЛЬНЫЕ-ПЛАНЫ/vk_api_key_club243065024.txt",
           encoding="utf-8").read().splitlines()[3].strip()
GID = 243065024
API = "https://api.vk.com/method/"


def call(method, **params):
    params.update(v=5.199, access_token=KEY)
    data = urllib.parse.urlencode(params).encode()
    req = urllib.request.Request(API + method, data=data)
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            res = json.loads(r.read().decode())
    except urllib.error.HTTPError as e:
        return {"error": f"HTTP {e.code}: {e.read().decode()[:150]}"}
    return res


print("=== 1. ПРОВЕРКА КЛЮЧА ===")
r = call("wall.get", owner_id=-GID, count=1)
if "error" in r:
    print("!! ключ/сеть:", str(r)[:160])
else:
    print("wall.get OK, постов:", r["response"]["count"])

cards = json.load(open("/tmp/v418/relay_work/tasks.json", encoding="utf-8"))["products"]
BOT = "https://t.me/www5xxx_mk_75_bot"
VITR = "https://x99999.ru/load/"

print("=== 2. ЗАКРЕП-ВИТРИНА (wall.post from_group) ===")
FOLDERS = [
    ("online", "💻 ЗАРАБОТОК В ИНТЕРНЕТЕ (без вложений)"),
    ("services", "🛠 ЗАРАБОТОК В ГОРОДЕ (услуги)"),
    ("production", "🏭 ПРОИЗВОДСТВО ДОМА"),
    ("mega", "💎 МЕГА-ПАКЕТ"),
]
lines = ["🏪 МАГАЗИН ГОТОВЫХ БИЗНЕС-ПЛАНОВ «ГОТОВЫЙ СТАРТ» 🏪", "",
         f"📚 Планов в каталоге: {len(cards)} — по 3 линиям заработка:",
         "👇 ЖМИ на ссылку товара — бот откроет покупку:"]
for key, head in FOLDERS:
    its = [c for c in cards if c.get("cat") == key]
    if not its:
        continue
    lines.append("")
    lines.append(head)
    for c in its[:6]:
        lines.append(f"  ▫️ {c['short']} — {c['price']} ₽ → {BOT}?start=buy_{c['num']}")
    if len(its) > 6:
        lines.append(f"  …и ещё {len(its) - 6} — полный каталог: {VITR}")
lines += ["", f"🛒 Купить любой план за 2 минуты: {BOT}",
          f"🌐 Каталог и описания: {VITR}",
          "📢 Новинки — в нашем Telegram-канале: https://t.me/poleznye_gaidy"]
msg = "\n".join(lines)

r = call("wall.post", owner_id=-GID, from_group=1, message=msg)
if "response" in r:
    pid = r["response"]["post_id"]
    print("закреп-пост отправлен, post_id:", pid)
    rp = call("wall.pin", owner_id=-GID, post_id=pid)
    print("wall.pin:", "OK" if "response" in rp else str(rp)[:120])
else:
    print("!! wall.post:", str(r)[:200])

print("=== 3. ПОСТЫ ЛИНИЙ ===")
a_cnt = len([c for c in cards if c["num"] < 120])
b_cnt = len([c for c in cards if 120 <= c["num"] < 140])
posts = [
    ("🎉 МЫ ПЕРЕЗАПУСТИЛИСЬ!\n\n«Полезные гайды» стали «ГОТОВЫЙ СТАРТ» — магазином готовых "
     "бизнес-планов. В 2026 люди ищут не «материалы», а ответ: КАК ЗАРАБОТАТЬ ДЕНЬГИ.\n\n"
     f"У нас 40 готовых планов:\n• 💻 Заработок в интернете без вложений — {a_cnt} планов\n"
     f"• 🛠🏭 Заработок в городе и производство дома — {b_cnt} планов\n"
     "• 💎 Мега-пакет: все 40 планов одним файлом — 2800 ₽\n\n"
     "В каждом: вложения, пошаговый запуск, доход, риски, чек-лист старта на 14 дней. "
     f"Цена от 550 ₽.\n\n🛒 Каталог: {VITR}"),
    (f"💻 КАК ЗАРАБАТЫВАТЬ ДЕНЬГИ В ИНТЕРНЕТЕ БЕЗ ВЛОЖЕНИЙ?\n\n{a_cnt} готовых бизнес-планов: "
     "AI-контент-менеджер, продавец шаблонов Notion, Telegram-каналы, промпты для нейросетей, "
     "UGC для брендов, платные сообщества и другие модели 2026.\n\nКаждый план: вложения "
     "(от 0 ₽), пошаговый запуск, доход, риски, чек-лист старта на 14 дней. Цена: 550 ₽.\n\n"
     f"🛒 Каталог линии: {VITR}"),
    (f"🛠 БИЗНЕС В СВОЁМ ГОРОДЕ С ВЛОЖЕНИЯМИ 5–10 ТЫСЯЧ РУБЛЕЙ\n\n{b_cnt} готовых планов: "
     "микрозелень под заказ, свечи ручной работы, выездная фотосессия, сборка мебели, ремонт "
     "наушников, грибная ферма дома и другие.\n\nКаждый план: что купить на старт, пошаговый "
     "запуск, доход, риски, чек-лист старта на 14 дней. Цена: 800 ₽.\n\n"
     f"🛒 Каталог линии: {VITR}"),
    ("💎 ВСЕ 40 БИЗНЕС-ПЛАНОВ ОДНИМ ФАЙЛОМ — 2800 ₽\n\nВместо 27 000 ₽ при покупке по "
     "отдельности. Обе линии заработка: интернет без вложений + город с вложениями 5–10К.\n\n"
     "Идеально, чтобы выбрать СВОЮ идею, сравнив вложения и доход по всем направлениям. "
     "Формат PDF — читается с телефона и компьютера.\n\n"
     f"🛒 Купить: {BOT}?start=buy_140"),
]
for msg in posts:
    r = call("wall.post", owner_id=-GID, from_group=1, message=msg)
    print("пост:", "OK" if "response" in r else str(r)[:130], "|", msg.splitlines()[0][:48])
    time.sleep(2)

print("=== 4. НАЗВАНИЕ/ОПИСАНИЕ (groups.edit — попробуем) ===")
r = call("groups.edit", group_id=GID, title="ГОТОВЫЙ СТАРТ — бизнес-планы | Тройка",
         description="Магазин готовых бизнес-планов: 40 проверенных идей заработка 2026. "
                     f"Купить: {BOT} · Каталог: {VITR}")
print("groups.edit:", "OK (название и описание обновлены)" if "response" in r
      else f"НЕДОСТУПНО с ключом сообщества: {str(r)[:130]}")
