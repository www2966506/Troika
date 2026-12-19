# -*- coding: utf-8 -*-
"""ПИВОТ · Фаза 4: xlsx-пакет объявлений для досок (41 шт) + файл соответствия фото."""
from openpyxl import Workbook
from openpyxl.styles import Font, Alignment, PatternFill
import json

cards = json.load(open("/home/z/my-project/scripts/pivot_tasks.json", encoding="utf-8"))["products"]
OUT = "/home/z/my-project/download/ГОТОВЫЙ-СТАРТ-объявления-доски.xlsx"

wb = Workbook()
ws = wb.active
ws.title = "Объявления"
head = ["№ товара", "Заголовок объявления (SEO)", "Фото для объявления",
        "Цена ₽", "Ссылка «Купить»", "Полный текст объявления"]
ws.append(head)
for c, f in zip(head, "ABCDEF"):
    ws.cell(row=1, column="ABCDEF".index(f) + 1).font = Font(bold=True, color="FFFFFF")
    ws.cell(row=1, column="ABCDEF".index(f) + 1).fill = PatternFill("solid", fgColor="0D1926")
for card in cards:
    ws.append([
        card["num"],
        card["board_title"],
        f"start_{card['num']}.jpg",
        card["price"],
        card["buy_link"],
        card["board_message"],
    ])
widths = [8, 52, 18, 8, 44, 110]
for i, w in enumerate(widths, 1):
    ws.column_dimensions["ABCDEF"[i - 1]].width = w
for row in ws.iter_rows(min_row=2):
    for cell in row:
        cell.alignment = Alignment(vertical="top", wrap_text=True)

# второй лист: чек-лист качества публикации
ws2 = wb.create_sheet("Чек-лист публикации")
rules = [
    "1. Название объявления — БЕЗ изменений (SEO-заголовок под запрос «как заработать деньги…»)",
    "2. Фото — УНИКАЛЬНОЕ для каждого объявления (файл из колонки «Фото»), не переиспользовать",
    "3. Текст — из колонки «Полный текст», менять только 1-2 первых предложения своими словами",
    "4. Живая ссылка на бота покупки — обязательна в тексте (проверить после публикации)",
    "5. Ссылка/упоминание витрины x99999.ru/load — обязательна",
    "6. Одна доска = пауза 3-5 минут между объявлениями, 3-6 объявлений в день на доску",
    "7. Не постить одинаковый заголовок на одну доску дважды (все 41 заголовка уникальны)",
    "8. Категория на доске: «Цифровые товары / Бизнес / Услуги» — ближайшая к смыслу",
    "9. После публикации: скрин в таблицу трекера (Трекер_размещений_Тройки.xlsx)",
    "10. Бан объявления → НЕ перезаливать тот же текст, заменить заголовок и 30% текста",
]
for r in rules:
    ws2.append([r])
ws2.column_dimensions["A"].width = 120
for row in ws2.iter_rows():
    row[0].alignment = Alignment(vertical="top", wrap_text=True)

wb.save(OUT)
print("OK →", OUT)

# сводка
print("объявлений:", len(cards), "| уникальных заголовков:",
      len({c["board_title"] for c in cards}))
