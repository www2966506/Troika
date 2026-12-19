#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Генерация фотоконтента для VK-сообщества «Полезные гайды» (club243065024).
Обложка + аватар + 6 lifestyle-фото с людьми + фото для продуктов 75-94."""
import json, os, subprocess, sys, time

OUT = "/home/z/my-project/scripts/vkimg"
os.makedirs(OUT, exist_ok=True)
LOG = open(os.path.join(OUT, "gen.log"), "w", encoding="utf-8")

PHOTO = ("photorealistic photo, natural warm daylight, candid lifestyle "
         "photography, shallow depth of field, realistic Russian people, "
         "high quality, detailed, cozy home interior")

JOBS = [
    # (имя, размер, промпт)
    ("cover", "1024x512",
     "Wide warm lifestyle banner: happy young family at kitchen table looking "
     "at tablet with printed guides and checklists, bright modern kitchen, " + PHOTO +
     ", wide composition with copy space on the left, no text"),
    ("avatar", "1024x1024",
     "Friendly smiling young woman with dark hair holding a tablet showing "
     "colorful documents and checklists, soft studio light, clean light "
     "background, professional portrait, " + PHOTO + ", no text"),
    ("album1", "1152x864",
     "Mother and daughter at kitchen table planning weekly menu in notebook "
     "with tablet nearby, " + PHOTO + ", no text"),
    ("album2", "1152x864",
     "Family with two children sitting in car with road map and printed "
     "travel checklist, ready for road trip, " + PHOTO + ", no text"),
    ("album3", "1152x864",
     "Teenage student at desk doing homework with planner notebook, focused "
     "and calm, evening lamp light, " + PHOTO + ", no text"),
    ("album4", "1152x864",
     "Young man at home office desk with laptop and notebook, using AI "
     "assistant on screen, thoughtful expression, " + PHOTO + ", no text"),
    ("album5", "1152x864",
     "Middle-aged couple at table with papers, calculator and coffee, "
     "planning family budget together, " + PHOTO + ", no text"),
    ("album6", "1152x864",
     "Young woman with smartphone reading e-book on sofa with cup of tea, "
     "cozy evening, " + PHOTO + ", no text"),
]

# Фото для продуктов 75-94: промпт по ключевым словам названия
STYLE_HINTS = [
    (("бюджет", "финанс", "накоплен", "эконом"), "neat desk with notebook, "
     "calculator, budget spreadsheet on laptop and banknotes, family finance"),
    (("новый год", "праздник", "подарк"), "festive winter table with gifts, "
     "garland lights, planning list for new year celebration"),
    (("маршрут", "путешеств", "авто", "дорога", "поездк"), "car interior with "
     "road map, printed route checklist and camera, road trip preparation"),
    (("школьник", "урок", "учеб", "домашн"), "school desk with textbooks, "
     "planner notebook and pencil case, study planning"),
    (("нейросет", "промпт", "чат", "телеграм", "gpt", "ии", "ai"), "laptop "
     "with chat interface on screen, notebook with printed prompt templates"),
    (("меню", "рецепт", "кухн", "готов"), "kitchen table with recipe printout, "
     "fresh vegetables and menu plan notebook"),
    (("маркетплейс", "продаж", "бизнес", "деньги"), "small business desk with "
     "cardboard boxes, price tags and sales chart on laptop"),
    (("уборк", "чистот", "порядок"), "bright clean living room with cleaning "
     "checklist on clipboard and supplies"),
    (("английск", "язык", "разговорник"), "desk with english textbooks, "
     "phrasebook and headphones, language learning"),
    (("собеседован", "карьер", "резюме"), "job interview desk with resume "
     "printout, notebook and confident posture"),
    (("налог", "вычет", "документ"), "home desk with tax documents folder, "
     "laptop and organized paperwork"),
    (("сад", "дача", "огород"), "garden table with seedling pots, garden "
     "plan notebook and tools"),
    (("здоров", "спорт", "заряд"), "morning home workout corner with yoga "
     "mat, water bottle and health tracker notebook"),
    (("детск", "ребен", "празд", "игр"), "children room with birthday "
     "decorations and party planning checklist"),
]

def prompt_for(title):
    t = title.lower()
    for keys, hint in STYLE_HINTS:
        if any(k in t for k in keys):
            return hint + ", " + PHOTO + ", no text, square composition"
    return "clean desk with printed guide, tablet and coffee, " + PHOTO + ", no text"

def run(name, size, prompt):
    fp = os.path.join(OUT, name + ".png")
    if os.path.exists(fp) and os.path.getsize(fp) > 20000:
        LOG.write("SKIP %s\n" % name); LOG.flush(); return True
    for a in range(2):
        r = subprocess.run(["z-ai", "image", "-p", prompt, "-o", fp, "-s", size],
                           capture_output=True, text=True, timeout=300)
        ok = os.path.exists(fp) and os.path.getsize(fp) > 20000
        LOG.write("%s attempt%d ok=%s %s\n" % (name, a, ok, (r.stderr or r.stdout)[-120:] if not ok else ""))
        LOG.flush()
        if ok: return True
        time.sleep(3)
    return False

# Продукты 75-94 из tasks.json
t = json.load(open("/home/z/my-project/upload/tasks[1].json", encoding="utf-8"))
for p in sorted(t["products"], key=lambda x: int(x["num"])):
    n = int(p["num"])
    if n >= 53:
        JOBS.append(("prod_%d" % n, "1024x1024", prompt_for(p.get("title") or "")))

fails = []
for name, size, prompt in JOBS:
    if not run(name, size, prompt):
        fails.append(name)
LOG.write("DONE fails=%s\n" % fails); LOG.close()
print("DONE, fails:", fails)
