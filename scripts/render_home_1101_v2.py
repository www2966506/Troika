#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Реконструкция главной x99999.ru по состоянию на 01.11.2026 (до магазина и SEO).

Каркас страницы: точный шаблон si1 из бэкапа ucoz_1793504876.zip (01.11, md5 совпадает
с текущим). Блок статей: восстановлен в до-SEO виде —
  * старые заголовки (x99_entries.json + кроул 07.11 до SEO),
  * старые тексты (meta-описания из кроула до SEO, первые 150 симв. + многоточие),
  * 2 круглые фотографии с людьми в каждой карточке (женщина-специалист +
    семья) — как у html-тега img, который владелец сохранил в кратком описании
    записи №81 (единственная сохранившаяся подсказка об исходном формате).
"""
import json, re

SRC = "/tmp/etolon"
OUT_DESKTOP = "/home/z/my-project/download/x99999_glavnaya_2026-11-01_desktop.png"
OUT_MOBILE = "/home/z/my-project/download/x99999_glavnaya_2026-11-01_mobile.png"

IMG_FAMILY = "https://x99999.ru/unichtozhenie_tarakanov_krasnojarsk.png"   # семья: м+ж+ребёнок
IMG_DOCTOR = "https://x99999.ru/unichtozhenie_klopov_krasnojarsk.png"      # женщина-специалист

# старые заголовки и тексты (кроул 07.11.2026, снят ДО SEO-правок; 150 симв. + …)
OLD = {
    "81": {"title": "Обработка от тараканов Красноярск",
           "text": ("https://Обработка от тараканов в Красноярске. Профессиональная "
                    "обработка от тараканов в квартире без выезда жильцов и животных. "
                    "Гарантия 1 год. Срочны…")},
    "80": {"title": "Обработка от клопов Красноярск",
           "text": ("https://Обработка от клопов в Красноярске. Профессиональная "
                    "обработка от клопов в квартире без выезда жильцов и животных. "
                    "Гарантия 1 год. Срочный выез…")},
    "83": {"title": "Травить тараканов Красноярск",
           "text": ("https://Травить тараканов в Красноярске профессионально. Травля "
                    "тараканов в квартире без выезда жильцов и животных. Гарантия 1 год. "
                    "Срочный выезд. Цен…")},
    "84": {"title": "Травить клопов Красноярск",
           "text": ("https://Травить клопов в Красноярске профессионально. Травля клопов "
                    "в квартире без выезда жильцов и животных. Гарантия 1 год. Срочный "
                    "выезд. Цены от 1…")},
}

# образец img-тега берём из краткого описания записи 81 (сохранился на сайте)
d81 = json.load(open(f"{SRC}/uapi_81.json", encoding="utf-8"))
n81 = d81.get("news", d81); n81 = n81[0] if isinstance(n81, list) else n81
img_html = str(n81["description"]).strip()   # <img src=".../unichtozhenie_tarakanov...png" ...>
print("образец img из desc[81]:", img_html[:160])

def img_tag(url, alt):
    """Тот же тег с другим src/alt — стиль и формат сохраняются."""
    t = re.sub(r'src="[^"]+"', f'src="{url}"', img_html, count=1)
    t = re.sub(r'alt="[^"]*"', f'alt="{alt}"', t, count=1)
    return t

def card_imgs(nid):
    fam = img_tag(IMG_FAMILY, "Обработка от тараканов")
    doc = img_tag(IMG_DOCTOR, "Обработка от клопов")
    # тараканьи темы начинаем с фото семьи, клопиные — с фото специалиста
    return fam + doc if nid in ("81", "83") else doc + fam

block = open(f"{SRC}/content_block.html", encoding="utf-8").read()

# режем блок на записи по <div id="entryIDNN">
parts = re.split(r'(?=<div id="entryID\d+">)', block)
rebuilt = []
for chunk in parts:
    m = re.match(r'<div id="entryID(\d+)">', chunk)
    if not m:
        rebuilt.append(chunk)   # шапка блока с пагинацией — без изменений
        continue
    nid = m.group(1)
    if nid in OLD:
        old = OLD[nid]
        # 1) старый заголовок
        chunk = re.sub(r'(<div class="eTitle"[^>]*><a href="[^"]*">)[^<]*(</a>)',
                       lambda mm: mm.group(1) + old["title"] + mm.group(2),
                       chunk, count=1, flags=re.S)
        # 2) краткое описание: 2 круглых фото + старый текст
        imgs = card_imgs(nid)
        chunk = re.sub(r'(<div class="eMessage"[^>]*>).*?(</div>)',
                       lambda mm: mm.group(1) + imgs + old["text"] + mm.group(2),
                       chunk, count=1, flags=re.S)
        print(f"карточка {nid}: заголовок и содержимое восстановлены")
    rebuilt.append(chunk)
block_new = "".join(rebuilt)
open(f"{SRC}/content_block_old.html", "w", encoding="utf-8").write(block_new)

# ---- сборка index.html (каркас si1 от 01.11 + восстановленный блок) ----
si1 = open(f"{SRC}/si1.html", encoding="utf-8").read()
html = si1
html = html.replace("$ADMIN_BAR$", "").replace("$POWERED_BY$", "")
html = html.replace("$CONTENT$", block_new)
html = html.replace('href="/_st/my.css"', 'href="my.css"')
for name in ["obrabotka_ot_klopov", "obrabotka_ot_tarakanov",
             "travit_klopov_v_kvartire_krasnojarsk",
             "unichtozhenie_klopov_krasnojarsk",
             "unichtozhenie_tarakanov_krasnojarsk"]:
    html = html.replace(f'src="https://x99999.ru/{name}.png"', f'src="{name}.png"')
html = re.sub(r'<link rel="(apple-touch-icon|icon|manifest)"[^>]*>\s*', "", html)
html = re.sub(r'<script src="/\.s/t/1271/ui\.js"[^>]*></script>\s*', "", html)
html = re.sub(r'<script async src="https://www\.googletagmanager[^>]*></script>\s*', "", html)
html = re.sub(r'<script>\s*window\.dataLayer.*?</script>\s*', "", html, flags=re.S)
open(f"{SRC}/index.html", "w", encoding="utf-8").write(html)
print("index.html собран:", len(html), "символов")

# ---- рендер ----
from playwright.sync_api import sync_playwright
with sync_playwright() as p:
    browser = p.chromium.launch(args=["--no-sandbox", "--force-device-scale-factor=1"])
    for label, (w, h), out in [("desktop", (1440, 900), OUT_DESKTOP),
                               ("mobile", (390, 844), OUT_MOBILE)]:
        page = browser.new_page(viewport={"width": w, "height": h})
        page.goto("file://" + f"{SRC}/index.html", wait_until="load")
        page.wait_for_timeout(1500)
        page.screenshot(path=out, full_page=True)
        print(f"{label}: {out}")
        page.close()
    browser.close()
print("ГОТОВО")
