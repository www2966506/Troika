# -*- coding: utf-8 -*-
"""Сборка troika-tgbot-v16.zip: tgbot.py из v15 + 2 микро-патча отображения.
Патч 1: /products — 20 последних товаров вместо 8 (нужны № гайдов для фото).
Патч 2: /report — 40 последних строк журнала вместо 14.
"""
import zipfile, py_compile, os

SRC_ZIP = '/home/z/my-project/download/troika-relay-v15.zip'
OUT_ZIP = '/home/z/my-project/download/troika-tgbot-v16.zip'
TMP = '/tmp/v15x/tgbot_patched.py'

src = zipfile.ZipFile(SRC_ZIP).read('app/tgbot.py').decode('utf-8')

a_old, a_new = 'for p in db.products()[:8]:', 'for p in db.products()[:20]:'
b_old, b_new = 'for j in db.journal(14)[::-1]:', 'for j in db.journal(40)[::-1]:'
assert a_old in src and b_old in src, 'ожидааемые строки не найдены'
src2 = src.replace(a_old, a_new).replace(b_old, b_new)

open(TMP, 'w', encoding='utf-8').write(src2)
py_compile.compile(TMP, doraise=True)
print('patch OK, bytes:', len(src), '->', len(src2))

instr = """ИНСТРУКЦИЯ · АПДЕЙТ ПУЛЬТА v16 (troika-tgbot-v16.zip)
=========================================================
Это крошечное обновление показывает больше товаров в личном пульте.

ЧТО ДЕЛАТЬ (2 минуты)
1. Панель bot-hosting.net → проект troika → вкладка «Файлы» → папка app.
2. В архиве ОДИН файл: app/tgbot.py — загрузи его в папку app (с заменой).
3. Нажми «Перезапустить».

ПРОВЕРКА
1. Открой личный чат с ботом @www5xxx_mk_bot.
2. Отправь команду:  /products
3. Придёт список «Витрина» — теперь до 20 товаров, у каждого виден номер (№…).
4. Скопируй этот список ТЕКСТОМ и пришли мне в чат — по нему я привяжу фото
   к номерам товаров.

ВАЖНО: /products и /report просто показывают больше строк, больше ничего
не меняется. Продажи, оплата и витрина работают как раньше.
"""
with zipfile.ZipFile(OUT_ZIP, 'w', zipfile.ZIP_DEFLATED) as z:
    z.write(TMP, 'app/tgbot.py')
    z.writestr('ИНСТРУКЦИЯ-v16.txt', instr)
print('zip:', OUT_ZIP, os.path.getsize(OUT_ZIP), 'bytes')
print('содержимое:', zipfile.ZipFile(OUT_ZIP).namelist())
