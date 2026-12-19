# -*- coding: utf-8 -*-
"""Полный проход: главная + новость о тараканах (теги, brief, мета)."""
import re, urllib.request, html

UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36",
      "Accept-Language": "ru-RU,ru;q=0.9"}

def get(url):
    return urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=25).read().decode("utf-8", "ignore")

CARD = "https://x99999.ru/news/obrabotka_ot_tarakanov_krasnojarsk/2026-09-11-81"

# ---------- 1. Страница новости ----------
try:
    card = get(CARD)
    open("scripts/tarakan_card.html", "w", encoding="utf-8").write(card)
    print("=== СТРАНИЦА НОВОСТИ ===")
    md = re.search(r'<meta\s+name="description"\s+content="([^"]*)"', card)
    kw = re.search(r'<meta\s+name="keywords"\s+content="([^"]*)"', card)
    ogd = re.search(r'<meta\s+property="og:description"\s+content="([^"]*)"', card)
    print("meta description:", "ПУСТО" if not md or not md.group(1).strip() else "ЕСТЬ: " + md.group(1)[:120])
    print("meta keywords:   ", "ПУСТО" if not kw or not kw.group(1).strip() else "ЕСТЬ: " + kw.group(1)[:120])
    print("og:description:  ", "ПУСТО" if not ogd or not ogd.group(1).strip() else "ЕСТЬ: " + ogd.group(1)[:120])
    m = re.search(r'Теги:\s*(.*?)</(?:div|td|p)>', card, re.S)
    tags = [t.strip() for _, t in re.findall(r'<a[^>]*href="(/search/[^"]*)"[^>]*>([^<]*)</a>', m.group(1))] if m else []
    print("Теги (%d):" % len(tags), ", ".join(tags) if tags else "не найдены")
    art = re.search(r'(<td[^>]*class="eText[^>]*>|<div[^>]*class="eText[^>]*>)(.*?)</(?:td|div)>', card, re.S)
    body = art.group(2) if art else card
    body = re.sub(r"<(script|style)[^>]*>.*?</\1>", " ", body, flags=re.S)
    plain = re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", body))).strip()
    open("scripts/tarakan_fulltext.txt", "w", encoding="utf-8").write(plain)
    marks = ["КлоповНет» — красноярская служба дезинсекции", "На частые вопросы отвечаем коротко",
             "Понять, что в доме завелись тараканы"]
    print()
    print("Новый brief в теле страницы:", ", ".join(x for x in marks if x in plain) or "НЕ НАЙДЕН")
    print("Длина полного текста статьи:", len(plain), "симв.")
except Exception as e:
    print("НОВОСТЬ: недоступна —", type(e).__name__)

# ---------- 2. Главная ----------
try:
    main = get("https://x99999.ru/")
    open("scripts/main_page.html", "w", encoding="utf-8").write(main)
    print()
    print("=== ГЛАВНАЯ ===")
    ms = re.findall(r'<div[^>]*class="eMessage"[^>]*>(.*?)</div>', main, re.S)
    for k, m in enumerate(ms[:4]):
        m2 = re.sub(r"<style.*?</style>", " ", m, flags=re.S)
        m2 = re.sub(r"@media[^{]*\{[^}]*\}", " ", m2)
        txt = re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", m2))).strip()
        # заголовок новости рядом
        print("--- анонс #%d: len %d ---" % (k + 1, len(txt)))
        print("   начало:", txt[:110])
    titles = re.findall(r'class="eTitle[^"]*"[^>]*>.*?<a[^>]*>([^<]+)</a>', main, re.S)[:4]
    print("Заголовки новостей:", [html.unescape(t).strip()[:60] for t in titles])
except Exception as e:
    print("ГЛАВНАЯ: недоступна —", type(e).__name__)
