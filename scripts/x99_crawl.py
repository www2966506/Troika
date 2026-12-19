#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Полный обход x99999.ru v2: быстрее, многопоточная проверка внешних ссылок."""
import re, json, time
import requests
from concurrent.futures import ThreadPoolExecutor, as_completed
from urllib.parse import urljoin, urlparse
from bs4 import BeautifulSoup

BASE = "https://x99999.ru"
HOST = "x99999.ru"

S = requests.Session()
S.headers.update({
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0 Safari/537.36",
    "Accept-Language": "ru-RU,ru;q=0.9",
})

to_visit = [BASE + "/"]
seen = set()
pages = {}
link_report = {}

def norm(u):
    p = urlparse(u)
    if p.scheme not in ("http", "https"):
        return None
    u = urljoin(BASE, u).split("#")[0]
    return u

while to_visit and len(seen) < 260:
    url = to_visit.pop(0)
    if url in seen: continue
    seen.add(url)
    try:
        r = S.get(url, timeout=15, allow_redirects=True)
    except Exception as e:
        pages[url] = {"status": "ERR", "error": str(e)[:80]}
        continue
    entry = {"status": r.status_code, "final_url": r.url}
    if r.status_code == 200 and "text/html" in r.headers.get("content-type", ""):
        soup = BeautifulSoup(r.text, "html.parser")
        t = soup.find("title")
        entry["title"] = t.get_text(strip=True) if t else ""
        md = soup.find("meta", attrs={"name": "description"})
        entry["desc"] = (md.get("content", "").strip() if md and md.get("content") else "")
        h1 = soup.find("h1")
        entry["h1"] = h1.get_text(strip=True) if h1 else ""
        entry["text_len"] = len(re.sub(r"\s+", " ", soup.get_text(" ", strip=True)))
        entry["kind"] = ("news" if "/news/" in r.url else
                         "index" if "/index/" in r.url else
                         "board" if "/board/" in r.url else
                         "dir" if "/dir/" in r.url else
                         "load" if "/load/" in r.url else
                         "other")
        links = []
        for a in soup.find_all("a", href=True):
            href = a["href"].strip()
            if not href or href.startswith(("javascript", "#", "tel:", "mailto:")):
                continue
            absu = norm(urljoin(r.url, href))
            if not absu: continue
            links.append(absu)
            rec = link_report.setdefault(absu, {"internal": HOST in absu, "where": []})
            if url not in rec["where"] and len(rec["where"]) < 3:
                rec["where"].append(url)
            if HOST in absu and absu not in seen:
                to_visit.append(absu)
        entry["links"] = sorted(set(links))
    pages[url] = entry
    json.dump({"pages": pages, "link_report": link_report, "crawled": len(seen)},
              open("/home/z/my-project/scripts/x99_report.json", "w", encoding="utf-8"), ensure_ascii=False)

ext_urls = [u for u, v in link_report.items() if not v["internal"]]

def check_ext(u):
    for method in ("HEAD", "GET"):
        try:
            r = requests.request(method, u, timeout=(8, 12), allow_redirects=True,
                                 headers={"User-Agent": S.headers["User-Agent"]}, stream=True)
            if method == "GET":
                r.close()
            return u, r.status_code
        except Exception:
            continue
    return u, "ERR"

ext_status = {}
with ThreadPoolExecutor(max_workers=16) as ex:
    futs = [ex.submit(check_ext, u) for u in ext_urls]
    for f in as_completed(futs):
        u, st = f.result()
        ext_status[u] = st

json.dump({"pages": pages, "link_report": link_report, "ext_status": ext_status,
           "crawled": len(seen)},
          open("/home/z/my-project/scripts/x99_report.json", "w", encoding="utf-8"),
          ensure_ascii=False, indent=1)

print("=== ПРОЙДЕНО СТРАНИЦ:", len(seen))
bad_pages = {u: v for u, v in pages.items() if v.get("status") not in (200, 301, 302)}
print("=== СТРАНИЦЫ С ОШИБКАМИ:", len(bad_pages))
for u, v in list(bad_pages.items())[:30]:
    print("  ", v.get("status"), u, v.get("error", ""))
print("=== ВСЕГО УНИКАЛЬНЫХ ССЫЛОК:", len(link_report))
bad_links = {u: v for u, v in link_report.items()
             if (v["internal"] and u not in pages) or
                (not v["internal"] and ext_status.get(u) not in (200, 301, 302, 303))}
print("=== БИТЫЕ ССЫЛКИ:", len(bad_links))
for u, v in list(bad_links.items())[:50]:
    st = pages.get(u, {}).get("status", ext_status.get(u, "?"))
    print("  ", st, u, "<- на:", v["where"][0] if v["where"] else "?")
