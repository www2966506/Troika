#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""v19.3 — сборка поверх v19.2:
- честные отчёты VKPAGE: ошибка удаления черновика-24 больше не «проглатывается»
  (wall.delete/всё кроме wall.post недоступны ключу сообщества — VK error 27/15);
- НОВАЯ КОМАНДА #relay VKSEED <a-b>: пометить диапазон продуктов как уже
  опубликованные на стене VK (дедуп vk_results.json) — чтобы VKRUN/VKDAILY
  не перезаливали 37 ноябрьских постов;
- PONG показывает v19.3.
"""
import os, zipfile, py_compile

SRC = "/home/z/my-project/scripts/v17_build/relay_standalone.py"
ZIP = "/home/z/my-project/download/relay_v19_3.zip"
INSTR = """v19.3 (поверх v19.2) — «VKSEED + честные отчёты VKPAGE»:

НОВОЕ:
- #relay VKSEED 33-94 — пометить продукты 33-94 как уже опубликованные на
  стене VK (ноябрьские посты). Дедупликация VKRUN/VKDAILY теперь корректна:
  не будет повторных постов. Контроль: #relay VKSTATUS.
- VKPAGE: если удаление черновика-24 не удалось — в отчёте видно почему
  (раньше писало «удалён» даже при ошибке).
- PONG показывает v19.3.

ВАЖНО (ключ сообщества, проверено 05.12): доступен ТОЛЬКО wall.post
(новые посты). wall.get/edit/delete, фото, Маркет, закреп, обсуждения,
ссылки — VK запрещает (ошибки 27/15). Обложку/аватар/альбом ставим руками
в UI VK; Маркет ждёт токен пользователя (самозанятость).

УСТАНОВКА: панель bot-hosting.net → проект troika → файлы → заменить
app/relay_standalone.py содержимым архива → Рестарт → #relay PING
(должен ответить v19.3).

ПОСЛЕ УСТАНОВКИ:
1) #relay VKSEED 33-94   (пометить ноябрьские посты)
2) #relay VKSTATUS       (проверка: на стене 37+)
3) #relay RUN            (допубликовать 2 новых товара в канал/сайт;
                          MAKE сделал их, но «в канал вышло 0»)
4) #relay DUMP           (свежие файлы агенту)
"""

src = open(SRC, encoding="utf-8").read()
py_compile.compile(SRC, doraise=True)

with zipfile.ZipFile(ZIP, "w", zipfile.ZIP_DEFLATED) as zf:
    zf.write(SRC, "app/relay_standalone.py")
    zf.writestr("ИНСТРУКЦИЯ-v19.3.txt", INSTR)
print(f"v19.3 собран: {os.path.getsize(ZIP)} байт → {ZIP}")
