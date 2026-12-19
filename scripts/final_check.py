#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Финальная проверка: карточка /dir/ и витрина /load/ после правок пользователя."""
import subprocess, re, html

UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36"
MAX_LINK = "max.ru/join/XAKkUYvdFyb1VR7u7LEcqLEmrFtEmVt7AfUa-_izNhs"

PAGES = [
    ("КАРТОЧКА /dir/ 191-1-0-28279", "https://x99999.ru/dir/tovary_i_uslugi/internet_magaziny/magazin_poleznykh_gajdov_trojka/191-1-0-28279"),
    ("ВИТРИНА /load/ 3-1-0-263", "https://x99999.ru/load/prodazha/magazin_cifrovykh_tovarov_trojka_pdf_gajdy_chek_listy_planery/3-1-0-263"),
]

def fetch(url):
    r = subprocess.run(["curl", "-sL", "-A", UA, "-H", "Accept-Language: ru-RU,ru;q=0.9",
                        "--max-time", "60", url], capture_output=True, text=True, timeout=90)
    return r.stdout or ""

def clean(h):
    t = re.sub(r"<script.*?</script>", " ", h, flags=re.S | re.I)
    t = re.sub(r"<style.*?</style>", " ", t, flags=re.S | re.I)
    t = re.sub(r"<[^>]+>", " ", t)
    return html.unescape(re.sub(r"\s+", " ", t))

PRODUCTS = {
    "buy_5": "Нейросети 50 сценариев", "buy_6": "Ревизия бюджета", "buy_7": "Планер школьника",
    "buy_9": "Нейросети для родителей", "buy_10": "Меню на неделю", "buy_11": "1000 на Авито",
    "buy_13": "Английский 100 фраз", "buy_14": "Анти-прокрастинация", "buy_15": "Месяц щенка",
    "buy_16": "Гид по хранению",
}

for name, url in PAGES:
    print("=" * 90)
    print(name)
    print("=" * 90)
    h = fetch(url)
    text = clean(h)
    # кликабельные ссылки на бота
    links = re.findall(r'href=["\']([^"\']*t\.me/www5xxx_mk_75_bot[^"\']*)["\']', h, re.I)
    bot_ids = sorted(set(re.findall(r"start=(buy_\d+)", " ".join(links))))
    print(f"  Живых ссылок на бота: {len(links)} (уникальных buy_: {len(bot_ids)})")
    missing = [k for k in PRODUCTS if k not in bot_ids]
    if missing:
        print(f"  !! ОТСУТСТВУЮТ buy_: {missing}")
    else:
        print(f"  Все 10 товаров с живыми ссылками: OK")
    # MAX-ссылка
    n_max = h.count(MAX_LINK)
    print(f"  Ссылка на MAX-канал: {'ЕСТЬ (' + str(n_max) + ' шт.)' if n_max else '!!! НЕТ'}")
    print(f"  {'  -> она кликабельна' if re.search(r'href=\"[^\"]*' + MAX_LINK, h) else '  !! MAX-ссылка не в <a href>' if n_max else ''}")
    # VK и канал TG
    print(f"  VK: {'есть' if 'vk.ru/club243065024' in h else 'нет'}   Канал TG: {'есть' if 't.me/poleznye_gaidy' in h else 'нет'}")
    # разделы
    for sec in ["Смотрите также", "Мы в мессенджере MAX", "Частые вопросы", "Каталог гайдов", "Как проходит покупка", "Кому подходят"]:
        print(f"  Раздел «{sec}»: {'+' if sec in text else '—'}")
    # цены
    prices = sorted(set(re.findall(r"\b(290|390|490|990)\s?₽", text)))
    print(f"  Цены в тексте: {prices}")
    # мусор
    bad = [b for b in ["Кошач", "Т-Банк", "Тинькофф", "buy_12", "TODO", "【"] if b.lower() in h.lower()]
    print(f"  Мусор/старое: {bad if bad else 'чисто'}")
    # объём
    print(f"  Объём текста: ~{len(text)} символов")
    print()
