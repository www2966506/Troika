# -*- coding: utf-8 -*-
"""Карточка про тараканов: текущий brief + полный текст материала."""
import re, urllib.request, html, json

UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36",
      "Accept-Language": "ru-RU,ru;q=0.9"}

def get(url):
    return urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=30).read().decode("utf-8", "ignore")

def meta(page, pattern):
    m = re.search(pattern, page, re.I | re.S)
    return html.unescape(m.group(1)).strip() if m else ""

URL = "https://x99999.ru/news/obrabotka_ot_tarakanov_krasnojarsk/2026-09-11-81"
card = get(URL)
open("scripts/tarakan_card.html", "w", encoding="utf-8").write(card)

print("=== СТРАНИЦА МАТЕРИАЛА ===")
print("title:", meta(card, r"<title>(.*?)</title>"))
md = meta(card, r'<meta\s+name="description"\s+content="([^"]*)"')
og = meta(card, r'<meta\s+property="og:description"\s+content="([^"]*)"')
print("\n--- meta description (len %d) ---\n%s" % (len(md), md))
print("\n--- og:description (len %d) ---\n%s" % (len(og), og))
for m in re.finditer(r'<script[^>]*application/ld\+json[^>]*>(.*?)</script>', card, re.S):
    try:
        d = json.loads(m.group(1))
        if d.get("description"):
            print("\n--- JSON-LD description (len %d) ---\n%s" % (len(d["description"]), d["description"][:300]))
    except Exception:
        pass

# текст материала на странице новости
art = re.search(r'(<td[^>]*class="eText[^>]*>|<div[^>]*class="eText[^>]*>)(.*?)</(?:td|div)>', card, re.S)
body = art.group(2) if art else card
body = re.sub(r"<(script|style)[^>]*>.*?</\1>", " ", body, flags=re.S)
plain = html.unescape(re.sub(r"<[^>]+>", " ", body))
plain = re.sub(r"\s+", " ", plain).strip()
open("scripts/tarakan_fulltext.txt", "w", encoding="utf-8").write(plain)
print("\n--- Полный текст материала (len %d) ---\n%s" % (len(plain), plain[:1500]))

# как выглядит анонс на главной
print("\n\n=== ГЛАВНАЯ (блок новости) ===")
main = open("scripts/main_page.html", encoding="utf-8").read()
i = main.find("obrabotka_ot_tarakanov")
chunk = main[max(0, i - 1500): i + 800]
m = re.search(r'class="eMessage[^"]*"[^>]*>(.*?)</div>', chunk, re.S)
if m:
    txt = html.unescape(re.sub(r"<[^>]+>", " ", m.group(1)))
    print("--- eMessage на главной (len %d) ---\n%s" % (len(re.sub(r'\s+',' ',txt).strip()), re.sub(r"\s+", " ", txt).strip()))
