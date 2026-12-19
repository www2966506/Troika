#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Смотрю сырой HTML карточки /dir/: как выглядит 'Перейти на сайт' и что в поле описания."""
import subprocess, re, html

UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36"

def fetch(url):
    r = subprocess.run(["curl", "-sL", "-A", UA, "-H", "Accept-Language: ru-RU,ru;q=0.9",
                        "--max-time", "60", url], capture_output=True, text=True, timeout=90)
    return r.stdout or ""

url = "https://x99999.ru/dir/tovary_i_uslugi/internet_magaziny/magazin_poleznykh_gajdov_trojka/191-1-0-28279"
h = fetch(url)

# 1) Контекст вокруг 'Перейти на сайт'
print("### 'Перейти на сайт' — сырой HTML ###")
for m in re.finditer(r".{250}Перейти на сайт.{150}", h, re.S):
    print(m.group(0))
    print("-" * 80)

# 2) Контекст вокруг описания (найдём 'PDF-гайды')
print("\n### Описание — сырой HTML ###")
for m in re.finditer(r".{200}от семейного бюджета до нейросетей.{400}", h, re.S):
    print(m.group(0))
    print("-" * 80)

# 3) Все onclick / away / redirect ссылки
print("\n### РЕДИРЕКТЫ (away, go, target) ###")
for x in sorted(set(re.findall(r'(?:href|action)=["\']([^"\']*(?:away|go|redirect|out)[^"\']*)["\']', h, re.I))):
    print("   " + x[:150])

# 4) Есть ли скрытые поля с текстом (например текст в value= или display:none)
print("\n### СКРЫТЫЕ/ВАЛУЕ-ТЕКСТЫ С 'Тройка' ИЛИ t.me ###")
for m in re.finditer(r'.{120}(?:t\.me/www5xxx|buy_\d).{120}', h, re.S):
    print("   ..." + m.group(0).replace("\n", " ") + "...")
