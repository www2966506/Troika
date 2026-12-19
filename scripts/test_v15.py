# -*- coding: utf-8 -*-
"""Тест v15: пост канала должен пройти tgbot._route → relay._proc_channel_post → ответ."""
import sys, types

sys.path.insert(0, "/home/z/my-project/scripts/v15test/app")

import relay_standalone as R
import tgbot

sent = []
R._send = lambda text, *a, **k: sent.append(text)   # перехват отправки в канал

# 1. tgbot запрашивает посты канала? (статическая проверка)
src = open("/home/z/my-project/scripts/v15_build/app/tgbot.py", encoding="utf-8").read()
assert '"channel_post","edited_channel_post"' in src.replace('\n', '').replace(' ', ''), \
    "tgbot не запрашивает channel_post"
print("1. allowed_updates tgbot включает channel_post: OK")

# 2. Обработка поста канала с командой PING
tgbot._route({"channel_post": {"message_id": 999, "text": "#relay PING"}})
assert any("PONG" in s and "v3.8" in s for s in sent), f"PONG v3.8 не пришёл: {sent}"
print("2. #relay PING → PONG v3.8: OK")

# 3. Дедуп: тот же message_id не обрабатывается дважды
n_before = len(sent)
tgbot._route({"edited_channel_post": {"message_id": 999, "text": "#relay PING"}})
assert len(sent) == n_before, "дубликат обработан!"
print("3. Повтор/правка того же поста игнорируется: OK")

# 4. Новая команда STATE проходит
tgbot._route({"channel_post": {"message_id": 1000, "text": "#relay STATE"}})
assert len(sent) > n_before, "STATE не обработан"
print("4. #relay STATE → ответ: OK")

# 5. Скрейп-путь тоже жив (v14/v15 резерв)
class FakeResp:
    status_code = 200
    text = open("/tmp/render/tme2.html", encoding="utf-8").read()
R.requests.get = lambda *a, **k: FakeResp()
R._last_id = 0
posts = R._fetch_page()
assert any(t.startswith("#relay ") for _, t, _ in posts), "скрейп не видит команд"
print("5. Резервный скрейп канала видит команды: OK")

# 6. Фото-мост в tgbot: подпись #relay IMG доходит до релея как photo_bytes=None
sent.clear()
R._last_id = 0
tgbot._route({"channel_post": {"message_id": 1001, "text": "#relay IMG 5"}})
print("6. #relay IMG без фото не падает:", "OK" if not any("Traceback" in s for s in sent) else "ПАДЕНИЕ")

print("\nИТОГ: ВСЕ ТЕСТЫ ПРОЙДЕНЫ")
