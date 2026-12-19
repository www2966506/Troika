# -*- coding: utf-8 -*-
"""Живое расследование x99999.ru (только GET): как рендерятся сообщения
(html-режим? автоссылки?), что с кнопкой «Перейти на сайт» в каталоге."""
import re
import requests

UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"}
B = "https://x99999.ru"


def get(url):
    r = requests.get(url, timeout=30, headers=UA)
    print(f"--- GET {url} -> HTTP {r.status_code}, {len(r.text)} байт")
    return r.text


# 1) список доски: найти ссылку на запись товара 33 (SEO-товар с <a> в тексте)
h = get(B + "/board/")
cards = re.findall(r'href="(/board/\d+-[^"]+/\d+)"', h)
print("карточек доски найдено:", len(set(cards)), list(dict.fromkeys(cards))[:5])

# 2) страница записи №33 (там был <a href="x99999.ru">) — как рендерится?
if cards:
    u = B + list(dict.fromkeys(cards))[0]
    h2 = get(u)
    body = re.search(r'<td[^>]*class="mes[^"]*"[^>]*>(.*?)</td>', h2, re.S) or \
        re.search(r'<div[^>]*class="[^"]*message[^"]*"[^>]*>(.*?)</div>', h2, re.S | re.I)
    frag = (body.group(1)[:800] if body else h2[:800])
    print("ФРАГМЕНТ ТЕЛА ЗАПИСИ:")
    print(re.sub(r"\s+", " ", frag)[:600])
    print("есть <a href= в теле:", '<a href=' in frag)
    print("есть голый https:// в теле (без тега):",
          bool(re.search(r'(?<!href=")(?<!">)(https?://)', frag)))

# 3) каталог сайтов: запись и её кнопка «Перейти на сайт»
hd = get(B + "/dir/")
dcards = re.findall(r'href="(/dir/\d+-[^"]+/\d+)"', hd)
print("\nкаталог: карточек:", len(set(dcards)), list(dict.fromkeys(dcards))[:4])
if dcards:
    u = B + list(dict.fromkeys(dcards))[0]
    h3 = get(u)
    m = re.search(r'<a[^>]+href="([^"]*)"[^>]*>\s*Перейти на сайт', h3, re.I | re.S)
    print("кнопка «Перейти на сайт» href:", repr(m.group(1)) if m else "НЕ НАЙДЕНА")
    msite = re.search(r'ПЕРЕЙТИ НА САЙТ|Перейти на сайт', h3)
    print("текст кнопки присутствует:", bool(msite))
    # site-shot виджет
    ms = re.search(r'(site-shot[^"\']*)', h3)
    print("site-shot упоминание:", str(ms.group(1))[:120] if ms else "нет")

# 4) каталог файлов (load): запись — как выглядят ссылки в тексте
hl = get(B + "/load/")
lcards = re.findall(r'href="(/load/\d+-[^"]+/\d+)"', hl)
print("\nload: карточек:", len(set(lcards)), list(dict.fromkeys(lcards))[:4])
if lcards:
    u = B + list(dict.fromkeys(lcards))[0]
    h4 = get(u)
    print("в теле записи load есть <a href=:", h4.count("<a href="))
    mm = re.search(r'(Все гайды|Получить|Каталог «Тройки»)[^<]{0,120}', h4)
    print("строка с гайдами:", re.sub(r"\s+", " ", mm.group(0))[:150] if mm else "нет")
