#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Генерация VK-постов по карточкам tasks.json (та же логика, что в реле v18)."""
import json, re

TSK = "/home/z/my-project/upload/tasks[1].json"
RES = "/home/z/my-project/upload/results[1].json"
OUT = "/home/z/my-project/download/vk_posts_все_37.txt"

res = json.load(open(RES, encoding="utf-8"))
tsk = json.load(open(TSK, encoding="utf-8"))
ps = sorted(tsk["products"], key=lambda p: int(p["num"]))

import sys
sys.path.insert(0, "/home/z/my-project/scripts")
from vk_tags_map import VK_TAGS_MAP

BOT_SHOP = "https://t.me/www5xxx_mk_75_bot"
MAX_NAME = "«Полезные гайды | Тройка»"
MAX_URL = "https://max.ru/join/XAKkUYvdFyb1VR7u7LEcqLEmrFtEmVt7AfUa-_izNhs"
VK_URL = "https://vk.ru/club243065024"
VK_CHANNEL_URL = "https://vk.ru/im/channels/-243145473"


TAG = re.compile(r"<[^>]+>")


def vk_plain(html):
    t = html.replace("<br>", "\n").replace("<br/>", "\n").replace("<br />", "\n")
    t = re.sub(r'<a [^>]*href="([^"]+)"[^>]*>(.*?)</a>',
               lambda m: (m.group(2).strip() + ": " + m.group(1))
               if m.group(1) not in m.group(2) else m.group(2), t, flags=re.S)
    t = t.replace("</p>", "\n").replace("&quot;", '"').replace("&amp;", "&")
    t = t.replace("&nbsp;", " ").replace("&laquo;", "«").replace("&raquo;", "»")
    t = TAG.sub("", t)
    t = re.sub(r"[ \t]+\n", "\n", t)
    t = re.sub(r"\n{3,}", "\n\n", t)
    return t.strip()


def vk_post(p):
    num = int(p["num"])
    price = int(p.get("price") or 390)
    raw_title = (p.get("title") or p.get("board_title") or "").split(" — ")[0].strip()
    if not raw_title:
        raw_title = "Гайд №" + str(num)
    head = "📗 " + raw_title + " — купить PDF-гайд за " + str(price) + " ₽ | Магазин «Тройка»"
    body = vk_plain(p.get("board_message") or p.get("load_desc") or "")
    ls = body.split("\n")
    if len(ls) >= 2 and ls[0].strip() and ls[1].strip().startswith(ls[0].strip()):
        body = "\n".join(ls[1:])
    body = "\n".join(ln for ln in body.split("\n")
                     if "poleznye_gaidy" not in ln
                     and not ln.startswith("Сайт магазина")).strip()
    if "max.ru" not in body:
        body += ("\n\n🛒 Все гайды магазина: " + BOT_SHOP +
                 "\n📢 Канал с новинками: " + MAX_NAME + " (MAX) — " + MAX_URL +
                 "\n👥 Мы во ВКонтакте: группа «Тройки» " + VK_URL +
                 " • VK-канал новинок " + VK_CHANNEL_URL)
    rdir = (res.get("dir", {}) or {}).get(str(num)) or {}
    site = "\n\n🌐 Страница гайда на сайте: " + rdir.get("url", "") if rdir.get("url") else ""
    tags = " ".join("#" + w.lstrip("#") for w in VK_TAGS_MAP.get(num, "").split())
    if tags:
        tags = "\n\n" + tags + " #тройка #гайды #полезныематериалы"
    return (head + "\n\n" + body + site + tags).strip()


out, lens = [], []
for p in ps:
    t = vk_post(p)
    lens.append(len(t))
    out.append("─" * 70)
    out.append("ПРОДУКТ №" + str(p["num"]) + " · фото: " + str(p.get("image")) +
               " · длина поста: " + str(len(t)) + " симв.")
    out.append("─" * 70)
    out.append(t)
    out.append("")
open(OUT, "w", encoding="utf-8").write("\n".join(out))
print("постов:", len(ps), "| длина: min", min(lens), "max", max(lens),
      "| файл:", OUT)
# самопроверки
bad = [p["num"] for p in ps if "t.me/www5xxx_mk_75_bot?start=buy_" + str(p["num"]) not in vk_post(p)]
print("постов без deep-ссылки бота:", bad if bad else "нет")
bad2 = [p["num"] for p in ps if "max.ru/join" not in vk_post(p)]
print("постов без MAX-ссылки:", bad2 if bad2 else "нет")
bad3 = [p["num"] for p in ps if "Страница гайда на сайте" not in vk_post(p)]
print("постов без ссылки на сайт:", bad3 if bad3 else "нет")
