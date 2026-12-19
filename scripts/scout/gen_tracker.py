# -*- coding: utf-8 -*-
"""Трекер размещений «Тройки» на внешних площадках: 3 листа (Площадки / Размещения / Сводка)."""
import json
import sys

XLSX_SKILL_DIR = "/home/z/my-project/skills/xlsx"
for sub in [XLSX_SKILL_DIR, XLSX_SKILL_DIR + "/templates"]:
    if sub not in sys.path:
        sys.path.insert(0, sub)

from base import (FONT_NAME, HEADER_BOLD, PRIMARY, NEUTRAL_600, NEUTRAL_900,
                  font_caption, font_body,
                  setup_sheet, style_header_row, style_data_row, style_total_row,
                  auto_fit_columns)
from openpyxl import Workbook
from openpyxl.styles import Font, Alignment
from openpyxl.utils import get_column_letter

OUT = "/home/z/my-project/download/Трекер_размещений_Тройки.xlsx"
PACK = json.load(open("/home/z/my-project/scripts/site_ads/pack.json", encoding="utf-8"))
PRODUCTS = {p["num"]: p for p in PACK}

BOARDS = ["Доски.ру", "Флагма", "КупиПродай", "Юла"]
PLAN_DATE = {"Доски.ру": "23.11.2026", "Флагма": "23.11.2026",
             "КупиПродай": "25.11.2026", "Юла": "25.11.2026"}
STATUS_DEFAULT = "не начато"

wb = Workbook()

# ── Лист 1: Площадки (реестр) ──
ws = wb.active
ws.title = "Площадки"
headers1 = ["№", "Площадка", "Адрес", "Эшелон", "Ссылки на бота", "Приоритет",
            "Статус", "Логин", "Пароль", "Дата регистрации", "Заметки"]
last1 = len(headers1) + 1
setup_sheet(ws, title="Реестр внешних площадок — «Тройка» (разведка 20.11.2026)", last_col=last1)
for col, h in enumerate(headers1, 2):
    ws.cell(row=4, column=col, value=h)
style_header_row(ws, row_num=4, col_start=2, col_end=last1)

registry = [
    [1, "Авито", "avito.ru", "Доски", "запрещены", "средний", "не начато", "", "", "", "Продажа цифровых товаров только через оплату площадки; ручная витрина на 3–5 товаров"],
    [2, "Юла", "youla.ru", "Доски", "ограничены", "высокий", "не начато", "", "", "", "Вариант Б текста; ник Telegram в профиле"],
    [3, "Доски.ру", "doski.ru", "Доски", "разрешены", "высокий", "не начато", "", "", "", "Вариант А; 20 объявлений с фото"],
    [4, "Флагма", "flagma.ru", "Доски", "разрешены", "высокий", "не начато", "", "", "", "Вариант А; перепроверить правила раздела"],
    [5, "КупиПродай", "kupiprodai.ru", "Доски", "разрешены", "высокий", "не начато", "", "", "", "Вариант А"],
    [6, "МойМаркет.РФ", "moimarket.rf", "Доски", "разрешены", "средний", "не начато", "", "", "", "Вариант А; вторая волна"],
    [7, "Terdo", "terdo.ru", "Доски", "разрешены", "средний", "не начато", "", "", "", "Вторая волна"],
    [8, "Farpost", "farpost.ru", "Доски", "разрешены", "средний", "не начато", "", "", "", "Сибирь/ДВ — близко к Красноярску"],
    [9, "Gde.ru", "gde.ru", "Доски", "проверить", "низкий", "не начато", "", "", "", "Резерв"],
    [10, "dorus.ru", "dorus.ru", "Доски", "проверить", "низкий", "не начато", "", "", "", "Резерв"],
    [11, "Plati.Market (Digiseller)", "plati.market", "Маркетплейсы", "на площадке", "высокий", "аккаунт есть", "есть (Digiseller)", "", "", "Добавить товары №33–52 после снятия паузы 21.11"],
    [12, "GGSEL", "ggsel.com", "Маркетплейсы", "на площадке", "средний", "не начато", "", "", "", "Витрина цифровых товаров"],
    [13, "Dealaro", "dealaro.com", "Маркетплейсы", "на площадке", "средний", "не начато", "", "", "", "Новая площадка 2026"],
    [14, "Boosty", "boosty.to", "Маркетплейсы", "на площадке", "высокий", "не начато", "", "", "", "Витрина гайдов + разовые покупки"],
    [15, "TGStat", "tgstat.ru", "Каталоги ТГ", "канал в каталоге", "высокий", "не начато", "", "", "", "Добавить канал продаж в категорию «Полезные материалы»"],
    [16, "Telemetr", "telemetr.me/catalog", "Каталоги ТГ", "канал в каталоге", "высокий", "не начато", "", "", "", "Добавление канала бесплатно"],
    [17, "VK-барахолки", "vk.com", "Соцсети", "правила групп", "средний", "не начато", "", "", "", "Отбирать группы по темам гайдов"],
    [18, "MAX", "max.ru", "Соцсети", "канал есть", "средний", "частично", "", "", "", "Канал ведётся; нужна публичная ссылка для описаний"],
]
for i, row in enumerate(registry):
    rn = 5 + i
    for c, v in enumerate(row, 2):
        ws.cell(row=rn, column=c, value=v)
    style_data_row(ws, row_num=rn, col_start=2, col_end=last1, row_index=i)
note_row = 5 + len(registry) + 2
ws.cell(row=note_row, column=2, value="Логин и пароль заполняются сразу после регистрации на площадке; файл хранится у владельца магазина.")
ws.cell(row=note_row, column=2).font = font_caption()
auto_fit_columns(ws, min_width=8, max_width=30, header_row=4, data_start_row=5)
ws.freeze_panes = "C5"

# ── Лист 2: Размещения (80 строк: 4 площадки × 20 товаров) ──
ws2 = wb.create_sheet("Размещения")
headers2 = ["Дата (план)", "Площадка", "Товар №", "Название товара", "Фото",
            "Метка перехода", "Ссылка на объявление", "Статус",
            "Просмотры", "Переходы", "Продажи", "Заметки"]
last2 = len(headers2) + 1
setup_sheet(ws2, title="Матрица размещений: 20 товаров × 4 стартовые площадки", last_col=last2)
for col, h in enumerate(headers2, 2):
    ws2.cell(row=4, column=col, value=h)
style_header_row(ws2, row_num=4, col_start=2, col_end=last2)

rows = []
for board in BOARDS:
    for num in sorted(PRODUCTS):
        p = PRODUCTS[num]
        rows.append([PLAN_DATE[board], board, num, p["title"], f"gaid_{num}.jpg", None, "", STATUS_DEFAULT, None, None, None, ""])
for i, row in enumerate(rows):
    rn = 5 + i
    for c, v in enumerate(row, 2):
        if v is not None:
            ws2.cell(row=rn, column=c, value=v)
    # живая формула метки из номера товара
    ws2.cell(row=rn, column=7).value = f'="buy_"&D{rn}'
    style_data_row(ws2, row_num=rn, col_start=2, col_end=last2, row_index=i)
    ws2.cell(row=rn, column=4).alignment = Alignment(horizontal="center", vertical="center")
last_data2 = 4 + len(rows)
note_row2 = last_data2 + 2
ws2.cell(row=note_row2, column=2, value="Статусы: не начато / опубликовано / отказ модерации / снято. Переходы берутся из панели «Тройки» (метка buy_N), просмотры — из кабинетов площадок.")
ws2.cell(row=note_row2, column=2).font = font_caption()
auto_fit_columns(ws2, min_width=8, max_width=34, header_row=4, data_start_row=5)
ws2.freeze_panes = "C5"

# ── Лист 3: Сводка (живые формулы) ──
ws3 = wb.create_sheet("Сводка")
headers3 = ["Показатель", "Значение", "Как считаем"]
last3 = len(headers3) + 1
setup_sheet(ws3, title="Сводка по размещениям", last_col=last3)
for col, h in enumerate(headers3, 2):
    ws3.cell(row=4, column=col, value=h)
style_header_row(ws3, row_num=4, col_start=2, col_end=last3)

rng_status = f"Размещения!I5:I{last_data2}"
rng_views = f"Размещения!J5:J{last_data2}"
rng_clicks = f"Размещения!K5:K{last_data2}"
rng_sales = f"Размещения!L5:L{last_data2}"
summary = [
    ["Строк в матрице размещений", f"=COUNTA(Размещения!D5:D{last_data2})", "все комбинации товар × площадка"],
    ["Не начато", f'=COUNTIF({rng_status},"не начато")', "по столбцу «Статус»"],
    ["Опубликовано", f'=COUNTIF({rng_status},"опубликовано")', "по столбцу «Статус»"],
    ["Отказ модерации", f'=COUNTIF({rng_status},"отказ модерации")', "по столбцу «Статус»"],
    ["Просмотров всего", f"=SUM({rng_views})", "сумма столбца «Просмотры»"],
    ["Переходов по меткам buy_N", f"=SUM({rng_clicks})", "сумма столбца «Переходы»"],
    ["Продаж", f"=SUM({rng_sales})", "сумма столбца «Продажи»"],
    ["Конверсия переход→продажа", f"=IFERROR(SUM({rng_sales})/SUM({rng_clicks}),0)", "доля переходов, ставших покупкой"],
]
for i, row in enumerate(summary):
    rn = 5 + i
    for c, v in enumerate(row, 2):
        ws3.cell(row=rn, column=c, value=v)
    style_data_row(ws3, row_num=rn, col_start=2, col_end=last3, row_index=i)
    ws3.cell(row=rn, column=3).alignment = Alignment(horizontal="right", vertical="center")
conv_cell = ws3.cell(row=5 + len(summary) - 1, column=3)
conv_cell.number_format = "0.0%"
note_row3 = 5 + len(summary) + 2
ws3.cell(row=note_row3, column=2, value="Показатели снимаются раз в неделю; решения — по динамике «неделя к неделе».")
ws3.cell(row=note_row3, column=2).font = font_caption()
auto_fit_columns(ws3, min_width=10, max_width=40, header_row=4, data_start_row=5)

wb.properties.creator = "Z.ai"
wb.save(OUT)
print("OK:", OUT)
print("листов:", wb.sheetnames)
