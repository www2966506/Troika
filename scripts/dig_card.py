#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Детальная диагностика: где BB-коды, что внутри карточки /dir/."""
import subprocess, re, html

UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36"

def fetch(url):
    r = subprocess.run(["curl", "-sL", "-A", UA, "-H", "Accept-Language: ru-RU,ru;q=0.9",
                        "--max-time", "60", url], capture_output=True, text=True, timeout=90)
    return r.stdout or ""

# 1) Где именно BB-коды на каждой странице?
print("### 1. ГДЕ BB-КОДЫ ###")
urls = [
    ("DIR-CARD", "https://x99999.ru/dir/tovary_i_uslugi/internet_magaziny/magazin_poleznykh_gajdov_trojka/191-1-0-28279"),
    ("LOAD", "https://x99999.ru/load/prodazha/magazin_cifrovykh_tovarov_trojka_pdf_gajdy_chek_listy_planery/3-1-0-263"),
    ("DIR-INDEX", "https://x99999.ru/dir/"),
]
for name, url in urls:
    h = fetch(url)
    print(f"\n--- {name} ({len(h)} байт) ---")
    for m in re.finditer(r".{90}\[(?:url|b|i|size|color)[^\]]*\].{90}", h, re.I):
        print("   ..." + m.group(0).replace("\n", " ") + "...")

# 2) Полное текстовое содержимое карточки /dir/
print("\n\n### 2. ПОЛНЫЙ ТЕКСТ КАРТОЧКИ /dir/ 191-1-0-28279 ###")
h = fetch(urls[0][1])
t = re.sub(r"<script.*?</script>", " ", h, flags=re.S | re.I)
t = re.sub(r"<style.*?</style>", " ", t, flags=re.S | re.I)
# вырезаем шапку/подвал uCoz — оставляем контентную часть, если можно
body = re.search(r"<body.*?</body>", t, re.S | re.I)
txt = html.unescape(re.sub(r"<[^>]+>", " ", body.group(0) if body else t))
txt = re.sub(r"\s+", " ", txt).strip()
print(txt[:2500])

# 3) Есть ли вообще материал (id 28279) в HTML карточки — ищем признаки нашего текста
print("\n\n### 3. ПРИЗНАКИ НАШЕГО ТЕКСТА В КАРТОЧКЕ ###")
for kw in ["50 сценариев", "Нейросети в повседневной", "Ревизия семейного бюджета", "Планер школьника",
           "Меню на неделю", "Первые 1000", "Английский для путешествий", "Анти-прокрастинация",
           "Месяц спокойного щенка", "Гид по хранению", "Путеводитель по нейросетям",
           "490", "990", "290 ₽", "390 ₽", "гайд", "Тройка", "минут", "чат-бот"]:
    n = h.count(kw)
    if n:
        print(f"   '{kw}': {n} раз(а)")
    else:
        print(f"   '{kw}': НЕ НАЙДЕНО")

# 4) Все внешние ссылки на карточке
print("\n\n### 4. ВСЕ <a href> НА КАРТОЧКЕ (уникальные, внешние) ###")
hrefs = sorted(set(re.findall(r'<a\s[^>]*href=["\'](https?://[^"\']+)["\']', h, re.I)))
for x in hrefs:
    if "x99999.ru" not in x and "ucoz" not in x and "uweb" not in x:
        print("   " + x[:120])
