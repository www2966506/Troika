#!/usr/bin/env python3
"""Фото главной страницы x99999.ru по эталону (бэкап шаблонов) от 01.11.2026.
Собирает локальную копию si1 (шаблон главной из бэкапа ucoz_1793504876.zip) +
my.css + картинки, подставляет $CONTENT$ из живой страницы (статичная часть
шаблона байт-в-байт совпадает с 01.11), рендерит десктоп и мобилу."""
import json, re, sys

SRC = "/tmp/etolon"
OUT_DESKTOP = "/home/z/my-project/download/x99999_glavnaya_2026-11-01_desktop.png"
OUT_MOBILE = "/home/z/my-project/download/x99999_glavnaya_2026-11-01_mobile.png"

si1 = open(f"{SRC}/si1.html", encoding="utf-8").read()
block = open(f"{SRC}/content_block.html", encoding="utf-8").read()

# --- сравнение текста живой страницы с кроулом от 07.11 (до SEO-правок) ---
try:
    crawl = json.load(open(
        "/home/z/my-project/tool-results/read_1794122726118_b5f9a8c37717.txt",
        encoding="utf-8"))
    crawl_text = crawl["pages"]["https://x99999.ru/"].get("text", "")
except Exception as e:
    crawl_text = None
    print("кроул-отчёт недоступен:", e)

live = open(f"{SRC}/live_home.html", encoding="utf-8").read()
live_text = re.sub(r"<[^>]+>", " ", live)
live_text = " ".join(live_text.split())
if crawl_text:
    ct = " ".join(re.sub(r"<[^>]+>", " ", crawl_text).split())
    same = ct == live_text
    print("Текст живой главной == кроул от 07.11 (до SEO):", same)
    if not same:
        print("  len crawl:", len(ct), " len live:", len(live_text))
        # найдём первый различающийся фрагмент
        for i, (a, b) in enumerate(zip(ct, live_text)):
            if a != b:
                print("  первое отличие на позиции", i)
                print("  crawl:", ct[max(0, i-60):i+120].replace("\n", " "))
                print("  live :", live_text[max(0, i-60):i+120].replace("\n", " "))
                break

# --- сборка index.html ---
html = si1
html = html.replace("$ADMIN_BAR$", "")
html = html.replace("$POWERED_BY$", "")
html = html.replace("$CONTENT$", block)
html = html.replace('href="/_st/my.css"', 'href="my.css"')
for name in ["obrabotka_ot_klopov", "obrabotka_ot_tarakanov",
             "travit_klopov_v_kvartire_krasnojarsk",
             "unichtozhenie_klopov_krasnojarsk",
             "unichtozhenie_tarakanov_krasnojarsk"]:
    html = html.replace(f'src="https://x99999.ru/{name}.png"', f'src="{name}.png"')
# убрать сетевые/служебные ссылки, чтобы рендер был полностью локальным
html = re.sub(r'<link rel="(apple-touch-icon|icon|manifest)"[^>]*>\s*', "", html)
html = re.sub(r'<script src="/\.s/t/1271/ui\.js"[^>]*></script>\s*', "", html)
html = re.sub(r'<script async src="https://www\.googletagmanager[^>]*></script>\s*', "", html)
html = re.sub(r'<script>\s*window\.dataLayer.*?</script>\s*', "", html, flags=re.S)
# абсолютные ссылки на страницы сайта оставляем как есть (не кликаем)
open(f"{SRC}/index.html", "w", encoding="utf-8").write(html)
print("index.html собран:", len(html), "символов")

# какие ресурсы просит my.css
css = open(f"{SRC}/my.css", encoding="utf-8").read()
urls = re.findall(r'url\(([^)]+)\)', css)
print("url() в my.css:", urls[:10] if urls else "нет")

# --- рендер ---
from playwright.sync_api import sync_playwright

with sync_playwright() as p:
    browser = p.chromium.launch(args=["--no-sandbox", "--force-device-scale-factor=1"])
    for label, (w, h), out in [
            ("desktop", (1440, 900), OUT_DESKTOP),
            ("mobile", (390, 844), OUT_MOBILE)]:
        page = browser.new_page(viewport={"width": w, "height": h})
        page.goto("file://" + f"{SRC}/index.html", wait_until="load")
        page.wait_for_timeout(1200)
        page.screenshot(path=out, full_page=True)
        print(f"{label}: сохранено {out}")
        page.close()
    browser.close()
print("ГОТОВО")
