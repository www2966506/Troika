# -*- coding: utf-8 -*-
"""Реестр площадок «Тройки» (мастер-скан 11.12.2026) → xlsx."""
import json
import sys
import os

XLSX_SKILL_DIR = "/home/z/my-project/skills/xlsx"
for sub in [XLSX_SKILL_DIR, os.path.join(XLSX_SKILL_DIR, "templates")]:
    if sub not in sys.path:
        sys.path.insert(0, sub)
from base import *  # noqa: F401,F403 — дизайн-токены и фабрики стилей
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill

rows = json.load(open("/home/z/my-project/download/доски-скан-1112.json", encoding="utf-8"))
JUNK = {"expertology.ru", "export.ebay.com", "support.google.com", "help.youla.ru",
        "ilyapronin.ru", "vk.ru", "lpgenerator.ru", "ppc.world", "unisender.com",
        "awita.ucoz.ru", "vse-doski.narod.ru",
        "xn--h1alffa9f.xn--80abbembcyvesfij3at4loa4ff.xn--p1ai"}
STATUS_ORDER = {"ready": 0, "needs_reg": 1, "captcha": 2, "no_form": 3, "new": 4, "dead": 5}
STATUS_HR = {
    "ready": "✅ ГОТОВА — автоматом",
    "needs_reg": "🔑 Нужна регистрация",
    "captcha": "⚠️ Капча (вручную)",
    "no_form": "🛠 Нужен адаптер",
    "new": "🔍 Проверить с хостинга",
    "dead": "💀 Мертва/блокирует",
}
ACTION = {
    "ready": "РАЗМЕЩАТЬ по лимитам (MASTER ON)",
    "needs_reg": "Костя регистрирует аккаунт → потом автоматом",
    "captcha": "только вручную из браузера",
    "no_form": "работает адаптер под шаблон — в очередь",
    "new": "проверить с хостинга командой #relay ADDSITE <url>",
    "dead": "в работу не брать",
}
recs = [r for r in rows if r["host"] not in JUNK]
recs.sort(key=lambda r: STATUS_ORDER.get(r["status"], 9))

wb = Workbook()
ws = wb.active
ws.title = "Реестр площадок"
headers = ["№", "Площадка", "Страница подачи", "Статус", "Работникам", "Примечание (скан 11.12)"]
last_col = len(headers) + 1
setup_sheet(ws, title="«ТРОЙКА» · Мастер-список досок объявлений · 11.12.2026", last_col=last_col)
for col, h in enumerate(headers, 2):
    ws.cell(row=4, column=col, value=h)
style_header_row(ws, row_num=4, col_start=2, col_end=last_col)

accent = {"ready": ACCENT_POSITIVE, "needs_reg": ACCENT_WARNING,
          "captcha": ACCENT_WARNING, "new": PRIMARY, "no_form": NEUTRAL_600,
          "dead": ACCENT_NEGATIVE}
r0 = 5
for i, r in enumerate(recs):
    n = r0 + i
    vals = [i + 1, r["host"], r.get("add_url") or "-", STATUS_HR.get(r["status"], r["status"]),
            ACTION.get(r["status"], ""), (r.get("note") or "")[:110]]
    for col, v in enumerate(vals, 2):
        ws.cell(row=n, column=col, value=v)
    style_data_row(ws, row_num=n, col_start=2, col_end=last_col, row_index=i)
    sc = ws.cell(row=n, column=5)
    sc.font = Font(name=FONT_NAME, size=11, color=accent.get(r["status"], NEUTRAL_900),
                   bold=HEADER_BOLD)

total_row = r0 + len(recs)
ws.cell(row=total_row, column=2, value="Итого площадок в реестре")
ws.cell(row=total_row, column=3, value=len(recs))
by = {}
for r in recs:
    by[r["status"]] = by.get(r["status"], 0) + 1
ws.cell(row=total_row, column=5,
        value="готовы: %d · регистрация: %d · капча: %d · адаптер: %d · проверить: %d"
              % (by.get("ready", 0), by.get("needs_reg", 0), by.get("captcha", 0),
                 by.get("no_form", 0), by.get("new", 0)))
style_total_row(ws, row_num=total_row, col_start=2, col_end=last_col)

note = total_row + 2
ws.cell(row=note, column=2,
        value="Источники: запросы «подать/разместить объявление бесплатно и без регистрации» "
              "(поиск 11.12) + список юзера; каждая площадка проверена живым запросом. "
              "Режим MASTER ON вшит в релей v19.4.8: работники размещают строго по этому списку; "
              "новые доски — #relay ADDSITE <url>, разрешение своей — #relay ALLOW <домен>, "
              "строгий режим снять — #relay MASTER OFF.")
ws.cell(row=note, column=2).font = font_caption()
ws.merge_cells(start_row=note, start_column=2, end_row=note, end_column=last_col)
ws.row_dimensions[note].height = 40
ws.column_dimensions["C"].width = 20
ws.column_dimensions["D"].width = 34
ws.column_dimensions["E"].width = 24
ws.column_dimensions["F"].width = 36
ws.column_dimensions["G"].width = 46
ws.freeze_panes = "C5"
auto_fit_columns(ws, min_width=8, max_width=46, header_row=4, data_start_row=5)
ws.sheet_view.showGridLines = False
wb.properties.creator = "Z.ai"
OUT = "/home/z/my-project/download/ТРОЙКА-мастер-список-досок.xlsx"
wb.save(OUT)
print("OK:", OUT, "| строк данных:", len(recs))
