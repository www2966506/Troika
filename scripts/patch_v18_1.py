#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""v18.1: SEO-теги из карты, чистка старого TG-блока в карточках 33-52, добор ссылок."""
import os, zipfile, py_compile

SRC = "/home/z/my-project/scripts/v17_build/relay_standalone.py"
ZIP = "/home/z/my-project/download/relay_v18.zip"
TMAP = "/home/z/my-project/scripts/vk_tags_map.py"

src = open(SRC, encoding="utf-8").read()
vmap = open(TMAP, encoding="utf-8").read()

reps = []

# R1: карта тегов + новые _vk_tags/_vk_post_text
old_fn = '''_VK_STOPW = {"и", "в", "на", "с", "по", "для", "от", "за", "как", "что",
             "без", "до", "у", "о", "об", "все", "всё", "или", "при"}


def _vk_tags(title):
    base = title.split(" — ")[0].strip()
    words = [w.strip(".,!?:;«»()\\"'").lower()
             for w in re.split(r"\\s+", base)]
    tags = []
    for w in words:
        if len(w) >= 4 and w not in _VK_STOPW and w not in tags:
            tags.append(w)
    return " ".join("#" + t for t in tags[:3])


def _vk_post_text(p, site_url):
    """Пост продукта для VK: стандарт проекта + SEO-заголовок, сайт, хэштеги."""
    price = int(p.get("price") or 390)
    raw_title = (p.get("board_title") or p.get("title") or "").split(" — ")[0].strip()
    head = ("📗 " + raw_title + " — купить PDF-гайд за " + str(price) +
            " ₽ | Магазин «Тройка»")
    body = _vk_plain(p.get("board_message") or p.get("load_desc") or "")
    site = ""
    if site_url:
        site = "\\n\\n🌐 Страница гайда на сайте: " + site_url
    tags = _vk_tags(p.get("title") or raw_title)
    if tags:
        tags = "\\n\\n" + tags + " #тройка #гайды #полезныематериалы"
    return (head + "\\n\\n" + body + site + tags).strip()'''

new_fn = vmap.rstrip() + '''


def _vk_tags(num):
    t = VK_TAGS_MAP.get(int(num), "")
    return " ".join("#" + w for w in t.split())


def _vk_post_text(p, site_url):
    """Пост продукта для VK: SEO-заголовок + текст карточки + сайт + теги."""
    num = int(p.get("num") or 0)
    price = int(p.get("price") or 390)
    raw_title = (p.get("title") or p.get("board_title") or "").split(" — ")[0].strip()
    if not raw_title:
        raw_title = "Гайд №" + str(num)
    head = ("📗 " + raw_title + " — купить PDF-гайд за " + str(price) +
            " ₽ | Магазин «Тройка»")
    body = _vk_plain(p.get("board_message") or p.get("load_desc") or "")
    body = "\\n".join(ln for ln in body.split("\\n")
                     if "poleznye_gaidy" not in ln
                     and not ln.startswith("Сайт магазина")).strip()
    if "max.ru" not in body:
        body += ("\\n\\n🛒 Все гайды магазина: " + BOT_SHOP +
                 "\\n📢 Канал с новинками: " + MAX_NAME + " (MAX) — " +
                 _max_url() +
                 "\\n👥 Мы во ВКонтакте: группа «Тройки» " + VK_URL +
                 " • VK-канал новинок " + VK_CHANNEL_URL)
    site = ""
    if site_url:
        site = "\\n\\n🌐 Страница гайда на сайте: " + site_url
    tags = _vk_tags(num)
    if tags:
        tags = "\\n\\n" + tags + " #тройка #гайды #полезныематериалы"
    return (head + "\\n\\n" + body + site + tags).strip()'''

reps.append((old_fn, new_fn))

for i, (old, new) in enumerate(reps):
    n = src.count(old)
    if n != 1:
        raise SystemExit(f"замена {i+1}: найдено {n} вхождений (нужно 1) — стоп")
    src = src.replace(old, new)

open(SRC, "w", encoding="utf-8").write(src)
py_compile.compile(SRC, doraise=True)
print("v18.1: патчи применены, синтаксис OK")

INSTR_ADD = '''v18.1 (замена v18) — правки:
- SEO-хэштеги заданы вручную по каждому продукту (без шумных автотегов).
- Карточки 33-52: старый блок ссылок (мертвый TG-канал) заменяется
  на актуальный: магазин-бот, MAX-канал, VK-группа и VK-канал.
- Если карточка без MAX-ссылки — блок ссылок добавляется автоматически.
Команды те же: VKSET -> VKPREVIEW -> VKRUN -> VKSTATUS.
'''
with zipfile.ZipFile(ZIP, "w", zipfile.ZIP_DEFLATED) as z:
    z.write(SRC, "app/relay_standalone.py")
    z.writestr("ИНСТРУКЦИЯ-v18.txt",
               INSTR_ADD + "\nКоманды v18 без изменений (см. ниже).\n")
print("zip:", ZIP, os.path.getsize(ZIP), "байт")
