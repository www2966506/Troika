#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Проверка страниц x99999.ru: живые ссылки, SEO-тексты, мусор."""
import subprocess, re, sys, html

UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36"
HDR = "ru-RU,ru;q=0.9"

PAGES = [
    ("КАТАЛОГ /dir/", "https://x99999.ru/dir/"),
    ("КАРТОЧКА /dir/", "https://x99999.ru/dir/tovary_i_uslugi/internet_magaziny/magazin_poleznykh_gajdov_trojka/191-1-0-28279"),
    ("ВИТРИНА /load/", "https://x99999.ru/load/prodazha/magazin_cifrovykh_tovarov_trojka_pdf_gajdy_chek_listy_planery/3-1-0-263"),
]

def fetch(url):
    r = subprocess.run(
        ["curl", "-sL", "-A", UA, "-H", f"Accept-Language: {HDR}", "--max-time", "60", url],
        capture_output=True, text=True, timeout=90)
    return r.stdout or ""

def clean(h):
    t = re.sub(r"<script.*?</script>", " ", h, flags=re.S | re.I)
    t = re.sub(r"<style.*?</style>", " ", t, flags=re.S | re.I)
    t = re.sub(r"<[^>]+>", " ", t)
    return html.unescape(re.sub(r"\s+", " ", t))

def all_links(h):
    # собираем все <a href=...>
    out = []
    for m in re.finditer(r'<a\s[^>]*href=["\']([^"\']+)["\'][^>]*>(.*?)</a>', h, flags=re.S | re.I):
        href, txt = m.group(1), re.sub(r"<[^>]+>", "", m.group(2))
        out.append((href.strip(), html.unescape(re.sub(r"\s+", " ", txt)).strip()))
    return out

BAD = ["Кошач", "Т-Банк", "Тинькофф", "[url", "[b]", "buy_12", "TODO", "undefined"]

for name, url in PAGES:
    print("=" * 100)
    print(name)
    print(url)
    print("=" * 100)
    h = fetch(url)
    if len(h) < 500:
        print(f"  !! СТРАНИЦА ПОЧТИ ПУСТА ({len(h)} байт) — не загрузилась?")
        continue
    # title
    tm = re.search(r"<title>(.*?)</title>", h, re.S | re.I)
    print(f"  TITLE: {html.unescape(tm.group(1)).strip()[:160] if tm else '—'}")
    # h1/h2/h3
    for tag in ("h1", "h2", "h3"):
        tags = [html.unescape(re.sub(r"<[^>]+>", "", x)).strip()
                for x in re.findall(rf"<{tag}[^>]*>(.*?)</{tag}>", h, re.S | re.I)]
        tags = [x for x in tags if x][:8]
        print(f"  {tag.upper()}: " + (" | ".join(t[:110] for t in tags) if tags else "—"))
    # кликабельные ссылки на бота
    links = all_links(h)
    bot_links = [(href, txt) for href, txt in links if "t.me/www5xxx_mk_75_bot" in href]
    print(f"  КЛИКАБЕЛЬНЫХ ССЫЛОК НА БОТА: {len(bot_links)}")
    for href, txt in bot_links[:6]:
        print(f"    -> {href}   [{txt[:60]}]")
    # сырые (некликабельные) t.me-ссылки в тексте
    text = clean(h)
    raw = re.findall(r"t\.me/www5xxx_mk_75_bot\?start=buy_\d+", text)
    live_hrefs = {href.split("start=")[-1] for href, _ in bot_links}
    raw_only = sorted({r for r in raw if r.split("buy_")[-1] not in str(live_hrefs)})
    print(f"  СЫРЫХ УПОМИНАНИЙ t.me в тексте: {len(set(raw))}, из них НЕ-кликабельных: {len(raw_only)}")
    if raw_only:
        print(f"    -> {raw_only[:10]}")
    # ссылки на VK и канал
    vk = [(href, txt) for href, txt in links if "vk.ru" in href or "vk.com" in href]
    chan = [(href, txt) for href, txt in links if "t.me/poleznye_gaidy" in href]
    print(f"  ССЫЛКИ НА VK: {len(vk)}  (первые: {[h_[:50] for h_, _ in vk[:3]]})")
    print(f"  ССЫЛКИ НА КАНАЛ @poleznye_gaidy: {len(chan)}  (первые: {[h_[:50] for h_, _ in chan[:3]]})")
    # мусор / старые слова
    found_bad = [b for b in BAD if b.lower() in h.lower()]
    print(f"  МУСОР/СТАРОЕ: {found_bad if found_bad else 'нет — чисто'}")
    # BB-коды
    if re.search(r"\[url=|\[b\]|\[i\]", h):
        print("  !! ОСТАЛИСЬ BB-КОДЫ В ВИДЕ ТЕКСТА")
    # цена
    prices = sorted(set(re.findall(r"\b(290|390|490|990)\s?(?:₽|руб)", text)))
    print(f"  ЦЕНЫ В ТЕКСТЕ: {prices if prices else '—'}")
    # длина текста
    print(f"  ОБЪЁМ ТЕКСТА: ~{len(text)} символов")
    print()
