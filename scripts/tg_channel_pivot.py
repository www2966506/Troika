#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""ПИВОТ · Прямое управление TG-каналом @poleznye_gaidy через Bot API.
1) setTitle/setDescription (бренд «ГОТОВЫЙ СТАРТ»)
2) закреп-витрина (её message_id = верхний)
3) удаление ВСЕХ старых постов ниже (защита от флуда, стоп по серии not-found)
4) посты-анонсы линий + мега-пакет.
"""
import json
import time
import urllib.parse
import urllib.request

TOK = json.load(open("/tmp/v418/config.json"))["defaults"]["tg_bot_token"]
CH = "@poleznye_gaidy"
API = f"https://api.telegram.org/bot{TOK}/"


def call(method, **params):
    for attempt in (1, 2):
        data = urllib.parse.urlencode(params).encode()
        req = urllib.request.Request(API + method, data=data)
        try:
            with urllib.request.urlopen(req, timeout=30) as r:
                res = json.loads(r.read().decode())
            return res
        except urllib.error.HTTPError as e:
            body = e.read().decode()[:200]
            print(f"!! {method}: HTTP {e.code} {body}")
            if attempt == 1 and e.code == 429:
                time.sleep(3)
                continue
            return {"ok": False, "description": body}


def send(text, pin=False):
    res = call("sendMessage", chat_id=CH, text=text[:4000],
              disable_web_page_preview="true")
    mid = res.get("result", {}).get("message_id")
    if mid and pin:
        call("pinChatMessage", chat_id=CH, message_id=mid,
             disable_notification="true")
    return mid


cards = json.load(open("/tmp/v418/relay_work/tasks.json", encoding="utf-8"))["products"]
BOT = "@www5xxx_mk_75_bot"
VITR = "https://x99999.ru/load/"
TG = "https://t.me/poleznye_gaidy"

print("=== 1. ПЕРЕИМЕНОВАНИЕ/ОПИСАНИЕ ===")
call("setChatTitle", chat_id=CH, title="ГОТОВЫЙ СТАРТ | Готовые бизнес-планы")
call("setChatDescription", chat_id=CH, description=(
    "Готовые бизнес-планы 2026: как заработать деньги без вложений и с малыми "
    "вложениями. 40 планов — заработок в интернете, услуги в городе, производство "
    "дома. Вложения, пошаговый запуск, доход, риски.\n"
    "🛒 Купить: https://t.me/www5xxx_mk_75_bot · Каталог: https://x99999.ru/load/"))
chat2 = call("getChat", chat_id=CH)["result"]
print("НОВЫЙ title:", chat2.get("title"))
assert "ГОТОВЫЙ СТАРТ" in chat2.get("title", ""), "переименование не прошло"

print("=== 2. ЗАКРЕП-ВИТРИНА ===")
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
        lines.append(f"  ▫️ {c['short']} — {c['price']} ₽ → "
                     f"https://t.me/www5xxx_mk_75_bot?start=buy_{c['num']}")
    if len(its) > 6:
        lines.append(f"  …и ещё {len(its) - 6} — полный каталог: {VITR}")
lines += ["", f"🛒 Купить любой план за 2 минуты: {BOT}",
          f"🌐 Каталог и описания: {VITR}",
          "📢 Новинки — в этом канале (включай уведомления 🔔)"]
pin_id = send("\n".join(lines), pin=True)
print("закреп отправлен, message_id:", pin_id)
assert pin_id, "закреп не отправился"

print("=== 3. ЗАЧИСТКА СТАРЫХ ПОСТОВ ===")
deleted, misses, checked = 0, 0, 0
mid = pin_id - 1
while mid > 0 and misses < 60:
    r = call("deleteMessage", chat_id=CH, message_id=mid)
    checked += 1
    if r.get("ok"):
        deleted += 1
        misses = 0
    else:
        misses += 1
    if deleted % 20 == 0 and deleted:
        time.sleep(1.2)
    mid -= 1
print(f"проверено {checked} id, удалено {deleted}, стоп по серии промахов {misses}")

print("=== 4. ПОСТЫ ЛИНИЙ ===")
a_cnt = len([c for c in cards if c["num"] < 120])
b_cnt = len([c for c in cards if 120 <= c["num"] < 140])
posts = [
    f"🎉 МЫ ПЕРЕЗАПУСТИЛИСЬ!\n\n«Полезные гайды» стали «ГОТОВЫЙ СТАРТ» — магазином "
    f"готовых бизнес-планов. В 2026 люди ищут не «материалы», а ответ на вопрос: "
    f"КАК ЗАРАБОТАТЬ ДЕНЬГИ.\n\nУ нас 40 готовых планов:\n"
    f"• 💻 Заработок в интернете без вложений — {a_cnt} планов\n"
    f"• 🛠🏭 Заработок в городе и производство дома — {b_cnt} планов\n"
    f"• 💎 Мега-пакет: все 40 планов одним файлом — 2800 ₽\n\n"
    f"В каждом: вложения, пошаговый запуск, доход, риски, чек-лист старта на 14 дней.\n"
    f"Цена от 550 ₽.\n\n🛒 Каталог: {VITR}\n🛒 Купить в боте: {BOT}",
    f"💻 КАК ЗАРАБАТЫВАТЬ ДЕНЬГИ В ИНТЕРНЕТЕ БЕЗ ВЛОЖЕНИЙ?\n\n{a_cnt} готовых "
    f"бизнес-планов: AI-контент-менеджер, продавец шаблонов Notion, Telegram-каналы, "
    f"промпты для нейросетей, UGC для брендов, платные сообщества и другие модели 2026.\n\n"
    f"Каждый план: вложения (от 0 ₽), пошаговый запуск, доход, риски, чек-лист старта "
    f"на 14 дней. Цена: 550 ₽.\n\n🛒 Каталог линии: {VITR}",
    f"🛠 БИЗНЕС В СВОЁМ ГОРОДЕ С ВЛОЖЕНИЯМИ 5–10 ТЫСЯЧ РУБЛЕЙ\n\n{b_cnt} готовых "
    f"планов: микрозелень под заказ, свечи ручной работы, выездная фотосессия, сборка "
    f"мебели, ремонт наушников, грибная ферма дома и другие.\n\nКаждый план: что купить "
    f"на старт, пошаговый запуск, доход, риски, чек-лист старта на 14 дней. Цена: 800 ₽.\n\n"
    f"🛒 Каталог линии: {VITR}",
    "💎 ВСЕ 40 БИЗНЕС-ПЛАНОВ ОДНИМ ФАЙЛОМ — 2800 ₽\n\nВместо 27 000 ₽ при покупке "
    "по отдельности. Обе линии заработка: интернет без вложений + город с вложениями "
    "5–10К.\n\nИдеально, чтобы выбрать СВОЮ идею, сравнив вложения и доход по всем "
    "направлениям. Формат PDF — читается с телефона и компьютера.\n\n"
    "🛒 Купить: https://t.me/www5xxx_mk_75_bot?start=buy_140",
]
for p in posts:
    mid_ = send(p)
    print("пост отправлен:", mid_, "|", p.splitlines()[0][:44])
    time.sleep(2)

print("=== ГОТОВО: канал переименован, старое вычищено, 5 постов ===")
