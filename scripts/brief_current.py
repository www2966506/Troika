# -*- coding: utf-8 -*-
"""Читаем карточку /dir/ 28279: текущее краткое описание + полный текст для сверки."""
import re, urllib.request, html, json

URL = "https://x99999.ru/dir/tovary_i_uslugi/internet_magaziny/magazin_poleznykh_gajdov_trojka/191-1-0-28279"

req = urllib.request.Request(URL, headers={
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36",
    "Accept-Language": "ru-RU,ru;q=0.9",
})
page = urllib.request.urlopen(req, timeout=30).read().decode("utf-8", "ignore")

# --- мета-теги ---
def meta(pattern):
    m = re.search(pattern, page, re.I | re.S)
    return html.unescape(m.group(1)).strip() if m else ""

md = meta(r'<meta\s+name="description"\s+content="([^"]*)"')
og = meta(r'<meta\s+property="og:description"\s+content="([^"]*)"')
print("=== meta description (len %d) ===" % len(md))
print(md)
print()
print("=== og:description (len %d) ===" % len(og))
print(og)
print()

# --- JSON-LD ---
for m in re.finditer(r'<script[^>]*application/ld\+json[^>]*>(.*?)</script>', page, re.S):
    try:
        data = json.loads(m.group(1))
        desc = data.get("description", "")
        if desc:
            print("=== JSON-LD description (len %d) ===" % len(desc))
            print(desc[:400])
            print()
    except Exception:
        pass

# --- вытаскиваем сам BRIEF из meta (отрезаем префикс "... в каталоге сайтов Красноярска и России. ") ---
brief = re.sub(r'^.*?в каталоге сайтов Красноярска и России\.\s*', '', md)
print("=== ТЕКУЩИЙ BRIEF (len %d, без пробелов %d) ===" % (len(brief), len(brief.replace(" ", ""))))
print(brief)
print()

# --- полный текст страницы статьи (для проверки на дубли) ---
art = re.search(r'<article[^>]*>(.*?)</article>', page, re.S)
body = art.group(1) if art else page
# убираем скрипты/стили
body = re.sub(r'<(script|style)[^>]*>.*?</\1>', ' ', body, flags=re.S)
plain = re.sub(r'<[^>]+>', ' ', body)
plain = html.unescape(plain)
plain = re.sub(r'\s+', ' ', plain).strip()
with open('/home/z/my-project/scripts/card_fulltext.txt', 'w', encoding='utf-8') as f:
    f.write(plain)
print("=== Полный текст статьи сохранён (len %d), первые 600 симв. ===" % len(plain))
print(plain[:600])
