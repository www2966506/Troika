#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Открываю форму редактирования dir-материала 28279: какие поля есть и что в них."""
import sys
sys.path.insert(0, "/home/z/my-project/scripts")
import re
from ucoz import login, get_soup

s, ok = login()
print("LOGIN:", "OK" if ok else "FAIL")
if not ok:
    sys.exit(1)

# 1) Список записей каталога сайтов -> найти ссылку на редактирование 28279
soup, r = get_soup(s, "/panel/?a=entries;m=dir")
edit_link = None
for a in soup.find_all("a", href=True):
    href = a["href"]
    if "28279" in href and ("a=e" in href or "edit" in href.lower()):
        edit_link = href
        break
if not edit_link:
    # возможно список с постраничкой — попробуем прямую форму
    candidates = [
        "/panel/?a=e;m=dir;t=1&id=28279",
        "/panel/?a=e;m=dir;t=2&id=28279",
        "/panel/?a=e;m=dir&id=28279",
    ]
    print("Ссылку в списке не нашёл, пробую прямые адреса:", candidates)
    edit_link = candidates[0]
print("EDIT LINK:", edit_link)

soup, r = get_soup(s, edit_link if edit_link.startswith("/") else "/" + edit_link)
print("СТРАНИЦА ФОРМЫ:", soup.title.get_text(strip=True) if soup.title else "?")

# 2) Все поля формы
form = soup.find("form")
if form:
    print("FORM ACTION:", form.get("action"))
    for inp in form.find_all(["input", "textarea", "select"]):
        name = inp.get("name") or "(no name)"
        typ = inp.get("type", inp.name)
        if typ in ("submit", "hidden", "checkbox", "radio"):
            val = (inp.get("value") or "")[:60]
            print(f"  [{typ}] {name} = {val}")
        elif inp.name == "textarea":
            val = inp.get_text() or ""
            print(f"  [textarea] {name}: {len(val)} символов")
            print("    >>>", val[:300].replace("\n", " | "))
        elif typ == "select":
            sel = [o.get_text(strip=True) for o in inp.find_all("option", selected=True)]
            print(f"  [select] {name}: selected={sel[:5]}")
        else:
            val = (inp.get("value") or "")
            print(f"  [{typ}] {name}: {len(val)} символов -> {val[:200]}")
else:
    print("ФОРМУ НЕ НАШЁЛ — печатаю первые ссылки панели с 28279")
    for a in soup.find_all("a", href=True):
        if "28279" in a["href"]:
            print("  ", a["href"], "|", a.get_text(strip=True)[:50])
