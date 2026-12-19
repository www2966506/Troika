#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Точечная проверка: 40 страниц из sitemap + главная. Все ссылки, статусы, SEO."""
import re, json
import requests
from concurrent.futures import ThreadPoolExecutor, as_completed
from urllib.parse import urljoin
from bs4 import BeautifulSoup

S = requests.Session()
S.headers.update({"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/126.0",
                  "Accept-Language": "ru-RU,ru;q=0.9"})

urls = ["https://x99999.ru/"]
for f in ("sitemap-news", "sitemap-site"):
    urls += re.findall(r"<loc>([^<]+)</loc>", open(f"/tmp/{f}.xml").read())
print("Страниц к проверке:", len(urls))

def page(u):
    try:
        r = S.get(u, timeout=(10, 25))
    except Exception as e:
        return u, {"status": "ERR", "error": str(e)[:60]}
    d = {"status": r.status_code}
    if r.status_code == 200 and "text/html" in r.headers.get("content-type", ""):
        soup = BeautifulSoup(r.text, "html.parser")
        t = soup.find("title")
        d["title"] = t.get_text(strip=True) if t else ""
        md = soup.find("meta", attrs={"name": "description"})
        d["desc"] = (md.get("content") or "").strip() if md else ""
        mk = soup.find("meta", attrs={"name": "keywords"})
        d["kw"] = (mk.get("content") or "").strip() if mk else ""
        h1s = soup.find_all("h1")
        d["h1"] = h1s[0].get_text(strip=True) if h1s else ""
        d["n_h1"] = len(h1s)
        can = soup.find("link", rel="canonical")
        d["canonical"] = can.get("href") if can else ""
        d["text"] = soup.get_text(" ", strip=True)
        d["links"] = sorted({urljoin(r.url, a["href"]).split("#")[0]
                             for a in soup.find_all("a", href=True)
                             if a["href"].strip() and not a["href"].strip().startswith(("javascript", "#", "tel:", "mailto:"))})
        d["abat"] = ("abat.ucoz.ru" in r.text)
    return u, d

pages = {}
with ThreadPoolExecutor(max_workers=8) as ex:
    for f in as_completed([ex.submit(page, u) for u in urls]):
        u, d = f.result()
        pages[u] = d
        print(" ", d.get("status"), u.split("x99999.ru")[1][:60])

# все ссылки со страниц пользователя
all_links = set()
for u, d in pages.items():
    all_links.update(d.get("links", []))
internal = sorted(u for u in all_links if "x99999.ru" in u)
external = sorted(u for u in all_links if "x99999.ru" not in u)

def chk(u, head_only=False):
    for m in (("HEAD",) if head_only else ("HEAD", "GET")):
        try:
            r = requests.request(m, u, timeout=(8, 15), allow_redirects=True,
                                 headers={"User-Agent": S.headers["User-Agent"]}, stream=True)
            if m == "GET":
                r.close()
            return u, r.status_code
        except Exception:
            continue
    return u, "ERR"

istatus = {}
with ThreadPoolExecutor(max_workers=10) as ex:
    for f in as_completed([ex.submit(chk, u) for u in internal]):
        u, st = f.result(); istatus[u] = st
print("\n=== ВНУТРЕННИЕ ССЫЛКИ:", len(internal), "битых:", sum(1 for s in istatus.values() if s not in (200, 301, 302, 303)))
for u in internal:
    if istatus[u] not in (200, 301, 302, 303):
        src = [p for p, d in pages.items() if u in d.get("links", [])][:2]
        print("  ", istatus[u], u, "<-", src)

estatus = {}
with ThreadPoolExecutor(max_workers=12) as ex:
    for f in as_completed([ex.submit(chk, u) for u in external]):
        u, st = f.result(); estatus[u] = st
print("\n=== ВНЕШНИЕ ССЫЛКИ:", len(external), "битых:", sum(1 for s in estatus.values() if s not in (200, 301, 302, 303)))
for u in external:
    if estatus[u] not in (200, 301, 302, 303):
        src = [p for p, d in pages.items() if u in d.get("links", [])][:2]
        print("  ", estatus[u], u[:90], "<-", src)

json.dump({"pages": pages, "istatus": istatus, "estatus": estatus},
          open("/home/z/my-project/scripts/x99_final.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print("\nСохранено: x99_final.json")
