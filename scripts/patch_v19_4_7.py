# -*- coding: utf-8 -*-
"""v19.4.7: пульт «неубиваемый».

Диагноз 10.12: релей на хостинге шлёт (SHOPAI 15:00), но 25 команд пользователя
висят на сервере Telegram непринятыми (pending_update_count=25), и часовой пульс
«💡 жив» не пришёл → поток опроса _loop на хостинге умер/не запустился, а
запускающий процесс мог упасть после старта (uvicorn).

v19.4.7:
  1) _loop_guard — поток опроса невозможно убить: любой сбой ловится,
     пишется в relay_work/loop_log.txt, цикл продолжается.
  2) run.py: панель (uvicorn) в отдельном потоке — падение панели больше
     не глушит релей; главный поток живёт всегда.
  3) Пульс каждые 15 мин + сообщение «РЕЛЕЙ запущен» сразу при старте.
  4) Перезапуск = пульт включён: off-флаг гасится при старте.
  5) Просроченные команды (>20 мин в оффлайне) не спамят отчётами;
     покупки buy_/pay_ и кнопки оплаты обрабатываются всегда.
"""
import os
import shutil

SRC = "/tmp/v1946check"
DST = "/tmp/v1947"
if os.path.exists(DST):
    shutil.rmtree(DST)
shutil.copytree(SRC, DST)
APP = os.path.join(DST, "app")

p = os.path.join(APP, "relay_standalone.py")
s = open(p, encoding="utf-8").read()


def rep(old, new, tag):
    global s
    assert old in s, "НЕ НАЙДЕН анкор: " + tag
    assert s.count(old) == 1, "анкор неуникален: " + tag
    s = s.replace(old, new)
    print("patch:", tag, "OK")


# 1a) _loop → _loop_body + неубиваемая обёртка
rep('''def _loop():
    while True:
        try:
            if _enabled():''',
    '''def _loop_guard():
    """v19.4.7: опрос невозможно убить — падение пишем в loop_log и продолжаем."""
    while True:
        try:
            _loop_body()
        except BaseException as e:  # noqa: BLE001 — даже SystemExit не глушит пульт
            try:
                with open(os.path.join(WORK, "loop_log.txt"), "a", encoding="utf-8") as f:
                    f.write(time.strftime("%d.%m %H:%M:%S") + " _loop упал: "
                            + repr(e)[:300] + "\\n")
            except Exception:
                pass
        time.sleep(5)


def _loop_body():
    while True:
        try:
            if _enabled():''',
    "_loop_guard + _loop_body")

# 1b) ГЛАВНЫЙ ФИКС: _poll_updates (getUpdates) была определена, но НИКОГДА не вызывалась
rep('''            if _enabled():
                _poll_once()''',
    '''            if _enabled():
                _poll_updates()   # v19.4.7 ФИКС: официальный вход getUpdates —
                                  # до сих пор эта функция не вызывалась нигде,
                                  # поэтому пульт не видел команды (25 шт висело)
                _poll_once()''',
    "_loop_body вызывает _poll_updates")

# 1c) _poll_once_inner падал: _last_id присваивается без global → UnboundLocalError
#     каждый цикл опроса (poll_errs), команды не обрабатывались
rep('''def _poll_once_inner():
    # v15: основной вход команд — через tgbot (_relay_channel_post, опрос 1 с).''',
    '''def _poll_once_inner():
    global _last_id   # v19.4.7 ФИКС: без global здесь был UnboundLocalError каждый цикл
    # v15: основной вход команд — через tgbot (_relay_channel_post, опрос 1 с).''',
    "global _last_id в _poll_once_inner")

# 2) пульс каждые 15 минут + версия в тексте
rep('''            if time.time() - _auto.get("beat", 0.0) >= 3600:
                _auto["beat"] = time.time()
                ok, err = _tg_post("sendMessage",
                    {"chat_id": _admin_chat(), "text": "#relay> 💡 жив (v19) "
                     + time.strftime("%H:%M")''',
    '''            if time.time() - _auto.get("beat", 0.0) >= 900:   # v19.4.7: пульс 15 мин
                _auto["beat"] = time.time()
                ok, err = _tg_post("sendMessage",
                    {"chat_id": _admin_chat() or _pult_admin(),
                     "text": "#relay> 💡 пульт жив · v19.4.7 · "
                     + time.strftime("%H:%M")''',
    "пульс 15 мин + версия")

# 3) просроченные личные команды не спамим (покупки — всегда)
rep('''                if (pm.get("chat") or {}).get("type") == "private":
                    try:
                        _proc_private(pm)
                    except Exception:
                        pass
                continue''',
    '''                if (pm.get("chat") or {}).get("type") == "private":
                    lowp = ((pm.get("text") or "").strip().lower())
                    fresh = time.time() - (pm.get("date") or time.time()) < 1200
                    if fresh or lowp.startswith(("buy_", "/start buy", "/start pay")):
                        try:          # v19.4.7: старые команды молча, покупки всегда
                            _proc_private(pm)
                        except Exception:
                            pass
                continue''',
    "stale-skip для личных команд")

# 4) start(): off-флаг гасим, запуск через guard, мгновенное «запущен»
rep('''def start():
    _unpack_img_zip()
    _load_last_id()
    threading.Thread(target=_site_autostart, daemon=True).start()
    threading.Thread(target=_shop_autostart, daemon=True).start()
    t = threading.Thread(target=_loop, daemon=True, name="troika-relay")
    t.start()
    return t''',
    '''def start():
    _unpack_img_zip()
    _load_last_id()
    try:    # v19.4.7: перезапуск приложения = пульт включён
        if os.path.exists(os.path.join(WORK, "off")):
            os.remove(os.path.join(WORK, "off"))
    except Exception:
        pass
    threading.Thread(target=_site_autostart, daemon=True).start()
    threading.Thread(target=_shop_autostart, daemon=True).start()
    t = threading.Thread(target=_loop_guard, daemon=True, name="troika-relay")
    t.start()
    try:    # v19.4.7: мгновенное подтверждение, что релей поднялся (в личку, не в канал)
        _start_chat = _admin_chat() or _pult_admin()
        if _start_chat:
            _tg_post("sendMessage", {"chat_id": _start_chat,
                                     "text": "#relay> 🎛 РЕЛЕЙ v19.4.7 запущен · пульт активен. "
                                             "Откройте личку бота → /start → кнопки. "
                                             "Пульс «пульт жив» — каждые 15 мин."})
    except Exception:
        pass
    return t''',
    "start() v19.4.7")

# 5) версия в приветствии пульта
rep('🎛 ПУЛЬТ «ТРОЙКА» v19.4.6 готов', '🎛 ПУЛЬТ «ТРОЙКА» v19.4.7 готов',
    "приветствие v19.4.7")

open(p, "w", encoding="utf-8").write(s)

# 6) run.py: панель в потоке, главный поток вечный
open(os.path.join(DST, "run.py"), "w", encoding="utf-8").write('''# -*- coding: utf-8 -*-
"""ТРОЙКА · v19.4.7 «ВСЁ-В-ОДНОМ» — единственный правильный запуск.

ОДИН процесс: панель (uvicorn, отдельный поток) + конвейер (scheduler) +
РЕЛЕЙ v19.4.7 (неубиваемый опрос: пульт в личке бота + мост на магазин).
Падение панели больше не глушит релей: главный поток живёт всегда.
"""
import os
import sys
import threading
import time

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "app"))


def main():
    import db
    db.init_db()
    db.log("Система", "Запуск v19.4.7: панель + конвейер + релей (неубиваемый пульт).")

    import server  # noqa: F401 — веб-панель

    try:
        import scheduler
        scheduler.start()
    except Exception as e:  # noqa: BLE001
        print("scheduler off:", e)

    try:
        import tgbot
        tgbot.start()           # no-op: опрос ведёт релей, мост принимает оплату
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
    print("  Т Р О Й К А  ·  v19.4.7 «ВСЁ-В-ОДНОМ»")
    print("=" * 62)
    print(f"  Панель : http://{host}:{port} (в отдельном потоке)")
    print("  Пульт  : личка бота @www5xxx_mk_75_bot → /start → кнопки")
    print("  Пульс  : «пульт жив» каждые 15 мин; журнал relay_work/loop_log.txt")
    print("=" * 62)
    print()

    def _panel():
        try:
            uvicorn.run(server.app, host=host, port=port, log_level="warning")
        except Exception as e:  # noqa: BLE001 — панель упала, релей работает
            print("панель остановлена (релей продолжает):", repr(e)[:200])

    threading.Thread(target=_panel, daemon=True, name="troika-panel").start()
    while True:                     # главный поток живёт всегда
        time.sleep(60)


if __name__ == "__main__":
    main()
''')

# 7) компиляция всего
import py_compile
n = 0
for root, _, files in os.walk(DST):
    for f in sorted(files):
        if f.endswith(".py"):
            py_compile.compile(os.path.join(root, f), doraise=True)
            n += 1
print("компиляция OK, файлов:", n)
