#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Работа с панелью uCoz x99999.ru через requests.Session."""
import sys, json, re
import requests
from bs4 import BeautifulSoup

BASE = "https://x99999.ru"
UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/126.0",
      "Accept-Language": "ru-RU,ru;q=0.9"}

def login(user="z6857392", pwd="UcQ18KHn6a"):
    s = requests.Session()
    s.headers.update(UA)
    r = s.post(BASE + "/panel/sub/", data={"user": user, "password": pwd, "a": "dologin", "ss": 1},
               timeout=25, allow_redirects=True)
    r2 = s.get(BASE + "/panel/?a=cp", timeout=25)
    ok = "Панель управления" in r2.text and len(r2.text) > 50000
    return s, ok

def get_soup(s, url, **kw):
    r = s.get(BASE + url, timeout=25, **kw)
    return BeautifulSoup(r.text, "html.parser"), r

if __name__ == "__main__":
    s, ok = login()
    print("LOGIN:", "OK" if ok else "FAIL")
    if not ok:
        sys.exit(1)
    # Список записей новостей
    soup, r = get_soup(s, "/panel/?a=entries&m=nw")
    t = soup.find("title")
    print("TITLE:", t.get_text(strip=True) if t else "?")
    # Ищем таблицу записей и ссылки редактирования
    links = []
    for a in soup.find_all("a", href=True):
        href = a["href"]
        txt = a.get_text(strip=True)
        if any(k in href for k in ("ed", "edit", "entries", "m=nw")) and txt:
            links.append((href[:80], txt[:60]))
    for h, tx in links[:40]:
        print("  ", h, "|", tx)
    json.dump({"n_links": len(links)}, open("/tmp/entries_probe.json", "w"))
