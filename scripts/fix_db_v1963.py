# -*- coding: utf-8 -*-
"""v19.6.3 ФАЗА 1: правка БД канала «ГОТОВЫЙ СТАРТ».
1) 14 товаров с ценами вне линейки (290/390/490/790/990) -> 550/800 по классификатору.
2) №127-140: чужие бытовые тексты (subtitle/description/tg_post) -> пересборка из заголовка.
3) Все опубликованные: мёртвые ссылки t.me/www5xxx_mk_bot -> живой www5xxx_mk_75_bot;
   хвосты «Получение через Telegram-бот: ...» выкусываются;
   упоминания старой цены в текстах заменяются новой.
Запуск: cd /home/container && python3 /tmp/fix_db_v1963.py
"""
import json
import re
import sys
import time

sys.path.insert(0, "/home/container/app")
import db  # noqa: E402

REP = []


def log(msg):
    print(msg, flush=True)
    REP.append(msg)


# ---------- 1. распознавание «ядра» названия ----------
PREFIXES = [
    "Как зарабатывать деньги в интернете:", "Как заработать первые деньги в 2026:",
    "Как заработать деньги без вложений в 2026:", "Бизнес с нуля без вложений:",
    "Дополнительный доход каждый месяц:", "Подработка или основной доход:",
    "Идеи для бизнеса 2026:", "Пассивный доход и не только:",
    "Малый бизнес с минимальными вложениями:", "Работа на дому:",
    "Бизнес-план:",
]
SUFFIXES = [
    "— план запуска", "— бизнес-план: вложения, доход, риски", "— готовый бизнес-план",
    ". Пошаговый план для новичка", ". Бизнес-план для новичков",
    ". Готовый бизнес-план для старта", ". Готовый бизнес-план",
    " — практическое руководство 2026", ". Готовый план запуска за 14 дней",
    " — бизнес-план с расчётами", "— план запуска",
]


def core_name(title):
    t = str(title or "").strip()
    for p in PREFIXES:
        if t.startswith(p):
            t = t[len(p):].strip()
            break
    for s in SUFFIXES:
        if s in t:
            t = t.replace(s, "").strip()
    return t.strip(" —-").strip()


def bp_texts(title, price, is_mega=False):
    """(subtitle, description, tg_post) в стиле корректных пивотов №100-126."""
    if is_mega:
        sub = "Все планы «ГОТОВЫЙ СТАРТ» одним файлом: каталог идей 2026 с расчётами"
        desc = (f"Мега-пакет «ГОТОВЫЙ СТАРТ»: все бизнес-планы проекта одним файлом "
                f"за {price} ₽ — десятки проверенных ниш, вложения, пошаговые планы запуска, "
                f"доход и риски по каждому.")
        tg = (f"🛍 <b>{title}</b>\n\n"
              f"Хотите сразу десятки готовых идей с расчётами? Мега-пакет «ГОТОВЫЙ СТАРТ» — "
              f"все бизнес-планы проекта одним файлом за {price} ₽: по каждому — вложения, "
              f"пошаговый план запуска, доход и риски.\n\n"
              "✅ Десятки ниш в одном файле;\n"
              "✅ Экономия в разы против покупки по одному;\n"
              "✅ Подходит новичкам — открывайте и применяйте.\n\n"
              "📌 Формат: цифровой товар (файл для скачивания)\n"
              "⚡ Выдача: автоматически сразу после оплаты")
        return sub, desc, tg
    core = core_name(title)
    sub = f"Готовый бизнес-план «{core}»: от вложений до первого дохода"
    desc = (f"{core}: готовый бизнес-план за {price} ₽ — вложения, пошаговый план "
            f"запуска, доход и риски.")
    tg = (f"🛍 <b>{title}</b>\n\n"
          f"Ищете, как заработать деньги в интернете без опыта и стартового бюджета? "
          f"{core}: готовый бизнес-план за {price} ₽ — вложения, пошаговый план "
          f"запуска, доход и риски.\n\n"
          "✅ Только практика, без воды;\n"
          "✅ Формат «под ключ» — открывай и применяй;\n"
          "✅ Подходит новичкам — шаги по порядку.\n\n"
          "📌 Формат: цифровой товар (файл для скачивания)\n"
          "⚡ Выдача: автоматически сразу после оплаты")
    return sub, desc, tg


# ---------- 2. основной проход ----------
d = db
pub = d.products(status="published")
log(f"опубликовано в БД: {len(pub)}")

# 2a. линки и хвосты — для ВСЕХ опубликованных
fixed_links = fixed_tail = 0
for p in pub:
    upd = {}
    for field in ("description", "tg_post", "subtitle"):
        v = p.get(field) or ""
        v2 = v.replace("t.me/www5xxx_mk_bot?", "t.me/www5xxx_mk_75_bot?")
        v2 = v2.replace("t.me/www5xxx_mk_bot/", "t.me/www5xxx_mk_75_bot/")
        if v2 != v:
            upd[field] = v2
            fixed_links += 1
        v3 = re.sub(r"\s*Получение через Telegram-бот:.*?(?:после оплаты\.|автоматически\.)",
                    "", upd.get(field, v2), flags=re.S).strip()
        if v3 != (upd.get(field, v2)):
            upd[field] = v3
            fixed_tail += 1
    if upd:
        d.update_product(p["id"], **upd)
log(f"мёртвых ссылок исправлено: {fixed_links}; хвостов «Получение через...» выкушено: {fixed_tail}")

# 2b. линейка цен
try:
    import shop_ai
except Exception:
    shop_ai = None

OLD_TOKENS = (290, 390, 490, 790, 990)
repriced = []
for p in d.products(status="published"):
    price = int(p.get("price_rub") or 0)
    if price in (550, 800, 2800):
        continue
    t = (p.get("title") or "") + " " + (p.get("description") or "")
    cat = shop_ai._classify_cat(t) if shop_ai else "other"
    new_price = 800 if cat in ("services", "production") else 550
    if p["id"] == 140:
        new_price = 2800
    d.update_product(p["id"], price_rub=new_price)
    repriced.append((p["id"], price, new_price, p["title"][:55]))
log(f"репрайсинг (линейка 550/800, мега 2800): {len(repriced)}")
for x in repriced:
    log(f"  №{x[0]}: {x[1]} -> {x[2]} | {x[3]}")

# 2c. №127-140: пересборка текстов из заголовка (контент PDF - фаза 4 отдельно)
rebuilt = []
for p in d.products(status="published"):
    if not (127 <= p["id"] <= 140):
        continue
    price = int(p.get("price_rub") or 550)
    sub, desc, tg = bp_texts(p["title"], price, is_mega=(p["id"] == 140))
    d.update_product(p["id"], subtitle=sub, description=desc, tg_post=tg)
    rebuilt.append(p["id"])
log(f"тексты пересобраны из заголовков (№127-140): {len(rebuilt)}")

# 2d. старые цены в текстах -> новые (для репрайснутых)
for pid, old, new, _t in repriced:
    p = d.product_by_id(pid)
    upd = {}
    for field in ("description", "tg_post"):
        v = p.get(field) or ""
        v2 = re.sub(r"(?<![\d\s])\b" + str(old) + r"\s*₽", f"{new} ₽", v)
        if v2 != v:
            upd[field] = v2
    if upd:
        d.update_product(pid, **upd)
log("старые цены в текстах заменены на новые")

# 2e. контроль: несостыковок больше нет
bad_price = bad_link = 0
for p in d.products(status="published"):
    price = int(p.get("price_rub") or 0)
    if price not in (550, 800, 2800):
        bad_price += 1
        log(f"  !! цена вне линейки: №{p['id']} = {price}")
    blob = ((p.get("description") or "") + (p.get("tg_post") or "")).lower()
    if "www5xxx_mk_bot?" in blob or "t.me/www5xxx_mk_bot" in blob:
        bad_link += 1
        log(f"  !! мёртвая ссылка осталась: №{p['id']}")
log(f"КОНТРОЛЬ: цен вне линейки {bad_price}, мёртвых ссылок {bad_link}")

with open("/home/container/relay_work/v1963_dbfix_report.json", "w", encoding="utf-8") as f:
    json.dump({"repriced": repriced, "rebuilt": rebuilt,
               "links": fixed_links, "tails": fixed_tail,
               "bad_price": bad_price, "bad_link": bad_link},
              f, ensure_ascii=False, indent=1)
d.log("Публикатор", "v19.6.3 фаза 1: цены по линейке 550/800, тексты №127-140 пересобраны, "
                    "мёртвые ссылки исправлены. Посты канала обновит фаза 3.")
print("PHASE1-DONE")
