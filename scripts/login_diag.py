#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Диагностика логина в uCoz-панель."""
import requests, re

BASE = "https://x99999.ru"
UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/126.0",
      "Accept-Language": "ru-RU,ru;q=0.9"}

s = requests.Session()
s.headers.update(UA)

# Страница входа в панель
r0 = s.get(BASE + "/panel/", timeout=25)
print("GET /panel/:", r0.status_code, len(r0.text))
m = re.findall(r"<form[^>]*>", r0.text)
print("ФОРМЫ:", m[:3])
# input-поля формы входа
for im in re.finditer(r'<input[^>]*>', r0.text):
    tag = im.group(0)
    if any(k in tag for k in ("user", "pass", "captcha", "hidden", "name=", "code")):
        print("   ", tag[:160])

r1 = s.post(BASE + "/panel/sub/", data={"user": "z6857392", "password": "UcQ18KHn6a",
                                        "a": "dologin", "ss": 1}, timeout=25, allow_redirects=False)
print("\nPOST /panel/sub/:", r1.status_code)
loc = r1.headers.get("Location", "")
print("REDIRECT:", loc[:150])
body = re.sub(r"<[^>]+>", " ", r1.text)
body = re.sub(r"\s+", " ", body).strip()
print("ОТВЕТ:", body[:400])
# ищем капчу
if "captcha" in r1.text.lower() or "Капча" in r1.text or "капч" in r1.text.lower():
    print("!! В ОТВЕТЕ УПОМИНАЕТСЯ КАПЧА")
    for im in re.finditer(r'.{100}aptcha.{200}', r1.text):
        print("   ...", im.group(0).replace("\n", " ")[:300])
