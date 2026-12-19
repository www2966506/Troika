# -*- coding: utf-8 -*-
"""Проверка fix_old_posts() в publisher.py на подставной базе и фейковом Telegram.
Ничего не отправляет по сети: db и requests подменяются до импорта модуля."""
import importlib.util
import sys
import types

# --- подставные модули ---
fake_log = []
fake_settings = {"tg_channel": "@chan", "tg_bot_token": "TEST", "posts_link_fix_done": "",
                 "pay_sbp_phone": "+7 953 ***-**-05", "pay_receiver_name": "Костя",
                 "pay_card_number": "", "pay_card_bank": "", "pay_card_holder": ""}

class FakeDB(types.ModuleType):
    def get_setting(self, key, default=""):
        return fake_settings.get(key, default)
    def set_setting(self, key, value):
        fake_settings[key] = value
    def flag(self, key):
        return False
    def log(self, who, msg, level="info"):
        fake_log.append((who, level, msg))
    def products(self, status=None, pid=None):
        if status != "published":
            return []
        return [
            {"id": 40, "tg_message_id": 101, "tg_post": "🛍 <b>Промпты для ИИ</b>",
             "description": "тест", "price_rub": 690.0},
            {"id": 39, "tg_message_id": 102, "tg_post": "🛍 <b>Меню на неделю</b>",
             "description": "тест", "price_rub": 490.0},
            {"id": 38, "tg_message_id": 103, "tg_post": "🛍 <b>Семейный бюджет</b>",
             "description": "тест", "price_rub": 390.0},
            {"id": 37, "tg_message_id": None, "tg_post": "🛍 <b>Без метки</b>",
             "description": "тест", "price_rub": 290.0},
        ]

fake_db = FakeDB("db")
fake_req = types.ModuleType("requests")  # не используется в тестируемых путях
fake_req.post = lambda *a, **k: (_ for _ in ()).throw(AssertionError("сетевой вызов!"))
sys.modules["db"] = fake_db
sys.modules["requests"] = fake_req

# --- импорт проверяемого модуля ---
spec = importlib.util.spec_from_file_location(
    "publisher", "/home/z/my-project/download/publisher.py")
publisher = importlib.util.module_from_spec(spec)
spec.loader.exec_module(publisher)

# --- подмена сети и ожидания ---
publisher._BOT_USERNAME = "www5xxx_mk_bot"
publisher.time = types.SimpleNamespace(sleep=lambda s: None)  # без пауз

tg_calls = []
def fake_tg(method, **kwargs):
    tg_calls.append((method, kwargs))
    if method == "editMessageText" and kwargs["message_id"] == 102:
        raise RuntimeError("Bad Request: message is not modified")
    if method == "editMessageText" and kwargs["message_id"] == 103:
        raise RuntimeError("Bad Request: message to edit not found")
    return {"ok": True}
publisher._tg = fake_tg

# --- проверки ---
n = publisher.fix_old_posts()
assert n == 2, f"ожидали ok=2 (101 успешно + 102 'not modified'), получили {n}"
edits = [k for m, k in tg_calls if m == "editMessageText"]
assert len(edits) == 3, f"editMessageText вызван {len(edits)} раз, ожидали 3 (по одному на пост с меткой)"
assert all(k["chat_id"] == "@chan" for k in edits), "chat_id не из настройки канала"
assert all(k["parse_mode"] == "HTML" for k in edits), "parse_mode потерялся"
e101 = next(k for k in edits if k["message_id"] == 101)
assert "👉 Получить файл: https://t.me/www5xxx_mk_bot?start=buy_40" in e101["text"], \
    "полной ссылки buy_40 нет в тексте"
assert "💰 <b>Цена: 690 ₽</b>" in e101["text"], "цена не вошла в текст"
assert "СБП" in e101["text"] and "+7 953 ***-**-05" in e101["text"], "реквизиты не вошли"
assert fake_settings.get("posts_link_fix_done") == "1", "отметка о выполнении не поставлена"

n2 = publisher.fix_old_posts()
assert n2 == 0, "второй запуск должен быть холостым (отметка стоит)"

assert any("не удалось обновить" in m and "№38" in m for _, _, m in fake_log), \
    "об ошибке поста №38 не написали в журнал"
assert any("ОБНОВЛЕНИЕ ПОСТОВ ЗАВЕРШЕНО" in m for _, _, m in fake_log), "нет итоговой записи"

# publish() не сломался: текст поста собирается той же функцией
p = {"id": 40, "tg_post": "", "description": "описание", "price_rub": 690.0,
     "title": "Промпты для ИИ"}
t = publisher.build_post_text(p)
assert "🛍 <b>" in t and "buy_40" in t, "build_post_text потерял заголовок или ссылку"

print("PASS: fix_old_posts — 3 вызова editMessageText, ok=2, fail=1 (№38), пропуск №37 (без метки)")
print("PASS: отметка posts_link_fix_done ставится, повторный запуск холостой")
print("PASS: текст поста — цена, реквизиты СБП и полная ссылка на месте")
print("PASS: журнал получил и ошибку по №38, и итоговую сводку")
print("Всего записей в журнале:", len(fake_log))
