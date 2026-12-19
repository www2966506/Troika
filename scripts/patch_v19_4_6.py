# -*- coding: utf-8 -*-
"""v19.4.6: ЧИНЮ «ПУЛЬТ НЕ ЗАГРУЗИЛСЯ».

Причина найдена: на bot-hosting проект запускает СТАРЫЙ run.py, который
стартует старый пульт app/tgbot.py (long-poll 25 с). Новый relay_standalone.py
из zip v19.4.x никто не запускал — он просто лежал в app/. Два опроса делили
одного бота, /start перехватывал старый пульт (текст без кнопок).

Решение в zip «ВСЁ-В-ОДНОМ» v19.4.6:
  1) run.py/main.py — новый запуск: панель + конвейер + РЕЛЕЙ (пульт в личке).
  2) app/tgbot.py — больше САМ не опрашивает Telegram (start() = no-op),
     но вся доставка товаров/оплата/настройки сохранены и вызываются мостом.
  3) app/relay_standalone.py — v19.4.6: релей — ЕДИНСТВЕННЫЙ читатель Telegram:
     покупки (buy_/pay_, кнопки «Я оплатил») передаёт старому боту мостом,
     команды пульта (кнопки/слова/#relay) — себе, /status /setphone /run… —
     старому боту. getUpdates явно задаёт allowed_updates.
"""
import os
import shutil
import py_compile

DEP = "/home/z/my-project/scripts/site_ads/deployed"
V45 = "/tmp/v1945check/app"
BUILD = "/tmp/v1946"
APP = os.path.join(BUILD, "app")

shutil.rmtree(BUILD, ignore_errors=True)
os.makedirs(APP, exist_ok=True)

# --- база: релей v19.4.5 + магазинные модули deployed ---
shutil.copy(os.path.join(V45, "relay_standalone.py"), os.path.join(APP, "relay_standalone.py"))
shutil.copy(os.path.join(V45, "shop_ai.py"), os.path.join(APP, "shop_ai.py"))
for f in ("__init__.py", "db.py", "server.py", "scheduler.py", "accountant.py",
          "factory.py", "manager.py", "publisher.py", "scout.py", "llm.py",
          "mockdata.py", "pdf.py", "tgbot.py"):
    src = os.path.join(DEP, "app", f)
    if os.path.exists(src):
        shutil.copy(src, os.path.join(APP, f))

# ================= ПАТЧ 1: relay_standalone.py → v19.4.6 =================
p = os.path.join(APP, "relay_standalone.py")
s = open(p, encoding="utf-8").read()


def rep(old, new, tag):
    global s
    assert old in s, "НЕ НАЙДЕН анкор: " + tag
    assert s.count(old) == 1, "анкор неуникален: " + tag
    s = s.replace(old, new)
    print("patch relay:", tag, "OK")


rep("# ---------------- v19.4.5: ПУЛЬТ (личка бота-пульта) ----------------",
    "# ---------------- v19.4.6: ПУЛЬТ (личка бота-пульта) ----------------",
    "заголовок секции")

rep('''def _proc_private(msg):
    """Команда из лички бота-пульта: закрепление, клавиатура, запуск."""
    chat = msg.get("chat") or {}
    chat_id = chat.get("id")
    txt = (msg.get("text") or "").strip()
    if not chat_id or not txt:
        return
    low = txt.lower()
    if low.startswith("buy_") or low.startswith("/start buy"):
        return                      # это покупатель магазина — не мешаем
    admin = _pult_admin()
    if admin and admin != int(chat_id):
        return                      # пишут не с пульта
    c = _pult_cmd(txt)
    if not c:
        return                      # незнакомый текст — молчим
    if c == "@start":
        if _pult_claim(chat_id) or admin == int(chat_id):
            _PULT_CHAT["id"] = int(chat_id)
            _pult_send(chat_id,
                       "🎛 ПУЛЬТ «ТРОЙКА» готов. Жми кнопку внизу — или пиши слово "
                       "(ОТЧЁТ, СТАТУС, САЙТ…). Полный формат тоже работает: "
                       "#relay REPORT, #relay STATE, #relay HELP.")
        return
    if not _pult_claim(chat_id):
        return
    _PULT_CHAT["id"] = int(chat_id)   # ответы команды идут в личку пульта
    full = "#relay " + (c[1] if isinstance(c, tuple) else c)
    try:
        _handle(full)
    except Exception as e:
        _send("#relay> ошибка команды: " + str(e)[:160])''',

    '''def _bridge_private(msg):
    """v19.4.6: мост на старый бот-магазин (оплата/выдача файлов, /setphone…)."""
    try:
        import tgbot
    except Exception:
        return False
    try:
        chat = msg.get("chat") or {}
        chat_id = chat.get("id")
        if not chat_id:
            return False
        tgbot._handle_private(int(chat_id), (msg.get("text") or "").strip())
        return True
    except Exception:
        return False


def _bridge_callback(cq):
    """v19.4.6: кнопки старого магазина («Я оплатил», «Подтвердить ✓») — старому боту."""
    try:
        import tgbot
    except Exception:
        return
    try:
        msg = cq.get("message") or {}
        chat_id = (msg.get("chat") or {}).get("id")
        tgbot._answer_callback(cq.get("id", ""))
        if chat_id:
            tgbot._handle_callback(int(chat_id), msg.get("message_id"),
                                   cq.get("data", ""), cq.get("from") or {})
    except Exception:
        pass


def _proc_private(msg):
    """Команда из лички (v19.4.6): покупки — старому боту-магазину (мост),
    команды пульта — релею, незнакомое (/status, /setphone…) — старому боту.
    Релей теперь ЕДИНСТВЕННЫЙ читатель Telegram: старый пульт больше не
    перехватывает /start (гонку двух опросов убрали)."""
    chat = msg.get("chat") or {}
    chat_id = chat.get("id")
    txt = (msg.get("text") or "").strip()
    if not chat_id or not txt:
        return
    low = txt.lower()
    if low.startswith("buy_") or low.startswith("/start buy") or low.startswith("/start pay"):
        _bridge_private(msg)        # покупатель магазина — старому боту доставки
        return
    admin = _pult_admin()
    alien = bool(admin) and admin != int(chat_id)
    c = None if alien else _pult_cmd(txt)
    if c in ("@start", "@pult"):
        if _pult_claim(chat_id):
            _PULT_CHAT["id"] = int(chat_id)
            try:                    # владелец старого пульта = владелец нового
                d = _db()
                if d and not d.get_setting("admin_chat_id"):
                    d.set_setting("admin_chat_id", str(chat_id))
            except Exception:
                pass
            _pult_send(chat_id,
                       "🎛 ПУЛЬТ «ТРОЙКА» v19.4.6 готов. Жми кнопку внизу — или пиши слово "
                       "(ОТЧЁТ, СТАТУС, САЙТ…). Полный формат: "
                       "#relay REPORT, #relay STATE, #relay HELP.")
        return
    if c:
        if not _pult_claim(chat_id):
            return
        _PULT_CHAT["id"] = int(chat_id)   # ответы команды идут в личку пульта
        full = "#relay " + (c[1] if isinstance(c, tuple) else c)
        try:
            _handle(full)
        except Exception as e:
            _send("#relay> ошибка команды: " + str(e)[:160])
        return
    if not alien:
        _bridge_private(msg)        # /status, /setphone, /run… — старому боту''',
    "мост + новый _proc_private")

rep('''        for u in ups:
            cp = u.get("channel_post") or u.get("edited_channel_post") or {}''',
    '''        for u in ups:
            cq = u.get("callback_query")
            if cq:                  # v19.4.6: кнопки магазина — старому боту
                _bridge_callback(cq)
                continue
            cp = u.get("channel_post") or u.get("edited_channel_post") or {}''',
    "маршрут callback_query")

rep('''        params = {"timeout": 0}''',
    '''        params = {"timeout": 0,
                  "allowed_updates": json.dumps(
                      ["message", "edited_message", "channel_post",
                       "edited_channel_post", "callback_query"])}''',
    "allowed_updates в getUpdates")

open(p, "w", encoding="utf-8").write(s)

# ================= ПАТЧ 2: tgbot.py — опрос выключен, мост принят =================
p = os.path.join(APP, "tgbot.py")
s = open(p, encoding="utf-8").read()


def rep2(old, new, tag):
    global s
    assert old in s, "НЕ НАЙДЕН анкор tgbot: " + tag
    assert s.count(old) == 1, "анкор неуникален: " + tag
    s = s.replace(old, new)
    print("patch tgbot:", tag, "OK")


rep2('''def start():
    t = threading.Thread(target=_loop, daemon=True, name="troika-tgbot")
    t.start()
    return t''',
    '''def start():
    """v19.4.6: свой опрос Telegram ВЫКЛЮЧЕН. Обновления принимает релей
    (relay_standalone) и передаёт сюда мостом — иначе два опроса делили одного
    бота и старый пульт перехватывал /start. Функция оставлена для совместимости
    вызова из run.py. Вся доставка товаров и оплата работают как раньше."""
    return None''',
    "start() → no-op")

rep2('''    else:
        _send(chat_id, "Не понял команду. Вот что умею:\\n\\n" + MENU_TEXT)''',
    '''    else:
        pass    # v19.4.6: неизвестное молчим — пульт теперь в релее (relay_standalone)''',
    "неизвестная команда — молчание")

open(p, "w", encoding="utf-8").write(s)

# ================= НОВЫЕ run.py / main.py =================
open(os.path.join(BUILD, "run.py"), "w", encoding="utf-8").write('''# -*- coding: utf-8 -*-
"""ТРОЙКА · v19.4.6 «ВСЁ-В-ОДНОМ» — единственный правильный запуск.

ОДИН процесс:
  • панель (uvicorn на SERVER_PORT хостинга),
  • конвейер (scheduler — как раньше),
  • РЕЛЕЙ v19.4.6 — единственный читатель Telegram: пульт кнопками в личке
    бота + мост на старый бот доставки (оплата/выдача файлов не тронуты).
Старый пульт tgbot.py сам Telegram больше не опрашивает (start() = no-op),
поэтому /start больше не перехватывается старым текстом без кнопок.
"""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "app"))


def main():
    import db
    db.init_db()
    db.log("Система", "Запуск v19.4.6: панель + конвейер + релей (пульт в личке бота).")

    import server  # noqa: F401 — веб-панель

    try:
        import scheduler
        scheduler.start()
    except Exception as e:  # noqa: BLE001
        print("scheduler off:", e)

    try:
        import tgbot
        tgbot.start()           # v19.4.6: no-op (совместимость)
    except Exception as e:  # noqa: BLE001
        print("tgbot bridge off:", e)

    try:
        import relay_standalone
        relay_standalone.start()
    except Exception as e:  # noqa: BLE001
        print("relay off:", e)

    import uvicorn
    host = os.environ.get("TROIKA_HOST") or (
        "0.0.0.0" if os.environ.get("SERVER_PORT") else db.CONFIG.get("host", "127.0.0.1"))
    port = int(os.environ.get("SERVER_PORT") or os.environ.get("TROIKA_PORT")
               or db.CONFIG.get("port", 8080))
    print()
    print("=" * 62)
    print("  Т Р О Й К А  ·  v19.4.6 «ВСЁ-В-ОДНОМ»")
    print("=" * 62)
    print(f"  Панель : http://{host}:{port}")
    print("  Пульт  : личка бота @www5xxx_mk_75_bot → /start → кнопки")
    print("=" * 62)
    print()
    uvicorn.run(server.app, host=host, port=port, log_level="warning")


if __name__ == "__main__":
    main()
''')
open(os.path.join(BUILD, "main.py"), "w", encoding="utf-8").write('''# -*- coding: utf-8 -*-
"""Точка входа для хостингов, которые стартуют проект с main.py."""
from run import main

if __name__ == "__main__":
    main()
''')

shutil.copy(os.path.join(DEP, "requirements.txt"), os.path.join(BUILD, "requirements.txt"))
shutil.copy(os.path.join(DEP, "config.json"), os.path.join(BUILD, "config.json"))

# ================= КОМПИЛЯЦИЯ =================
n = 0
for root, _, files in os.walk(BUILD):
    for f in sorted(files):
        if f.endswith(".py"):
            py_compile.compile(os.path.join(root, f), doraise=True)
            n += 1
print("компиляция OK, файлов:", n)
