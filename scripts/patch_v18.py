#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""v18: вставка VK-блока, исправление SYNC ALL (баг v17.9), команды vkset/vkrun/..."""
import os, zipfile, py_compile

SRC = "/home/z/my-project/scripts/v17_build/relay_standalone.py"
ZIP = "/home/z/my-project/download/relay_v18.zip"
BLOCK = "/home/z/my-project/scripts/vk_block.py"

src = open(SRC, encoding="utf-8").read()
block = open(BLOCK, encoding="utf-8").read()

reps = []

# R1: VK-блок перед _db()
reps.append((
'''def _db():
    """БД бота (troika.db) — доступна, т.к. релей живёт в одном процессе с агентом."""''',
block + '''def _db():
    """БД бота (troika.db) — доступна, т.к. релей живёт в одном процессе с агентом."""'''))

# R2: SYNC ALL фикс (rest содержит слово "sync") + VK-команды
reps.append((
'''    elif cmd == "sync":
        threading.Thread(target=_bg,
                         args=(_cmd_sync, rest.strip().lower() == "all"),
                         daemon=True).start()''',
'''    elif cmd == "sync":
        threading.Thread(target=_bg,
                         args=(_cmd_sync,
                               rest[len("sync"):].strip().lower() == "all"),
                         daemon=True).start()
    elif cmd == "vkset":
        _cmd_vkset(rest[len("vkset"):].strip())
    elif cmd == "vkrun":
        p = rest[len("vkrun"):].split()
        a = int(p[0]) if p and p[0].isdigit() else None
        b = int(p[1]) if len(p) > 1 and p[1].isdigit() else None
        threading.Thread(target=_bg, args=(_cmd_vkrun, a, b),
                         daemon=True).start()
    elif cmd == "vkstop":
        _VK_STOP["flag"] = True
        _send("#relay> ⏹ VKRUN: остановка после текущего поста…")
    elif cmd == "vkstatus":
        threading.Thread(target=_bg, args=(_cmd_vkstatus,),
                         daemon=True).start()
    elif cmd == "vkpreview":
        p = rest[len("vkpreview"):].split()
        if p and p[0].isdigit():
            _vk_preview(int(p[0]))
        else:
            _send("#relay> формат: #relay VKPREVIEW <номер>")'''))

for i, (old, new) in enumerate(reps):
    n = src.count(old)
    if n != 1:
        raise SystemExit(f"замена {i+1}: найдено {n} вхождений (нужно 1) — стоп")
    src = src.replace(old, new)

open(SRC, "w", encoding="utf-8").write(src)
py_compile.compile(SRC, doraise=True)
print("v18: патчи применены, синтаксис OK")

INSTR = '''v18 — VK-публикация всех продуктов на стену группы

1) Загрузить relay_v18.zip на bot-hosting.net (проект troika).
2) Получить VK-токен (scope: wall,photos,groups,offline):
   - если старый VPS жив: cat /root/troika-agent/vk_token
   - или открой в браузере (под своим VK):
     https://oauth.vk.com/authorize?client_id=2274003&display=page&redirect_uri=https%3A%2F%2Foauth.vk.com%2Fblank.html&scope=wall%2Cphotos%2Cgroups%2Coffline&response_type=token&v=5.199
     нажми «Разрешить» и скопируй access_token из адресной строки.
3) #relay VKSET <токен одной строкой>
4) #relay VKPREVIEW 75      - посмотреть, как выглядит пост
5) #relay VKRUN             - публикация всех продуктов (пауза 65 c,
   прогресс каждые 5 постов; остановка: #relay VKSTOP)
   Можно диапазоном: #relay VKRUN 75 94
6) #relay VKSTATUS          - сколько опубликовано, ошибки
Результаты: vk_results.json (в DUMP). Пост = SEO-заголовок + текст
объявления + ссылка на сайт + хэштеги + фото обложки.

Дополнительно в v18: исправлен #relay SYNC ALL (в 17.9 не срабатывал).
'''
if os.path.exists(ZIP):
    os.remove(ZIP)
with zipfile.ZipFile(ZIP, "w", zipfile.ZIP_DEFLATED) as z:
    z.write(SRC, "app/relay_standalone.py")
    z.writestr("ИНСТРУКЦИЯ-v18.txt", INSTR)
print("zip:", ZIP, os.path.getsize(ZIP), "байт")
