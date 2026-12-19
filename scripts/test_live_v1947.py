# -*- coding: utf-8 -*-
"""ЖИВЫЙ ТЕСТ v19.4.7 с реальным токеном пульт-бота.
1) старт релея (guard-цикл), 2) свежие команды от владельца → ответы в Telegram,
3) цикл разбирает бэклог (просроченное молча), 4) проверка pending и журнала."""
import os
import sys
import time

os.chdir("/tmp/v1947run")
sys.path.insert(0, "/tmp/v1947/app")

import db
db.init_db()

import relay_standalone as R

R._site_autostart = lambda: None   # тест только пульта — консультантов не трогаем
R._shop_autostart = lambda: None

USER = 7109499454                  # чат владельца пульта (из бэклога)

print("== старт релея ==", flush=True)
R.start()

time.sleep(2)


def fresh(text):
    R._proc_private({"chat": {"id": USER, "type": "private"},
                     "text": text, "date": int(time.time())})


print("== симулирую /start (свежая) — в чат уйдёт клавиатура v19.4.7 ==", flush=True)
fresh("/start")
time.sleep(2)

print("== симулирую СОСТОЯНИЕ (свежая, быстрая) уйдёт в чат ==", flush=True)
t0 = time.time()
fresh("СОСТОЯНИЕ")
print(f"== СОСТОЯНИЕ обработано за {time.time()-t0:.1f} с ==", flush=True)

time.sleep(2)
print("== симулирую /help ==", flush=True)
fresh("/help")

print("== цикл 150 с: разбирает бэклог (25 шт, просроченные молча) ==", flush=True)
time.sleep(120)

print("== состояние после теста ==", flush=True)
print("offset:", open("/tmp/v1947run/relay_work/upd_offset.txt").read().strip()
      if os.path.exists("/tmp/v1947run/relay_work/upd_offset.txt") else "нет файла")
print("loop_log:", open("/tmp/v1947run/relay_work/loop_log.txt").read()[:500]
      if os.path.exists("/tmp/v1947run/relay_work/loop_log.txt") else "нет падений ✓")
print("poll_errs:", R._auto.get("poll_errs"))
print("beat fires: раз", "да" if R._auto.get("beat", 0) > 0 else "пока нет (<15 мин)")
print("== ТЕСТ ЗАВЕРШЁН ==", flush=True)
