#!/usr/bin/env python3
"""Пауза между постами в цикле публикации (выполняется В КОНТЕЙНЕРЕ).

Восстановление из .bak-pace, вставка time.sleep(3.5) внутрь цикла run(),
проверка синтаксиса.
"""
import ast
import shutil

P = '/home/container/app/publisher.py'
BAK = P + '.bak-pace'

shutil.copy(BAK, P)  # чистая копия до неудачного sed
src = open(P, encoding='utf-8').read()

OLD = ("    for p in db.products(status=\"approved\"):\n"
       "        if db.flag(\"paused\"):\n"
       "            break\n"
       "        if publish(p):\n"
       "            published += 1\n")
NEW = ("    for p in db.products(status=\"approved\"):\n"
       "        if db.flag(\"paused\"):\n"
       "            break\n"
       "        if publish(p):\n"
       "            published += 1\n"
       "        time.sleep(3.5)  # вежливый темп: у Telegram лимит ~20 постов/мин на канал\n")

assert OLD in src, 'эталонный блок не найден — код изменился, патч не применяю'
src = src.replace(OLD, NEW, 1)
open(P, 'w', encoding='utf-8').write(src)
ast.parse(src)
print('патч применён, синтаксис ОК')
