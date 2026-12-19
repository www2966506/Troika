# -*- coding: utf-8 -*-
"""Ищем в /dir/ карточку про тараканов."""
import re, urllib.request, html

UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36",
      "Accept-Language": "ru-RU,ru;q=0.9"}

def get(url):
    return urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=30).read().decode("utf-8", "ignore")

# 1) главная каталога
page = get("https://x99999.ru/dir/")
links = re.findall(r'href="(https?://x99999\.ru/dir/[^"]+)"[^>]*>([^<]{4,120})<', page)
seen = set()
print("=== Ссылки на материалы каталога (стр. 1) ===")
for u, t in links:
    if u in seen or re.search(r'1-0-\d+$', u) is None:  # ссылки на материалы имеют вид .../N-1-0-ID
        continue
    seen.add(u)
    t = html.unescape(t).strip()
    if 'таракан' in t.lower() or 'обработ' in t.lower() or 'клоп' in t.lower() or 'дезинсекц' in t.lower():
        print(" *", t, "->", u)
    else:
        print("  ", t[:70], "->", u)
