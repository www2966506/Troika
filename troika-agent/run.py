# -*- coding: utf-8 -*-
"""ТРОЙКА · v19.5.3 «ВСЁ-В-ОДНОМ» — единственный правильный запуск.

ОДИН процесс: панель (uvicorn, отдельный поток) + конвейер (scheduler) +
РЕЛЕЙ v19.5.3 (мгновенный пульт; витрина↔БД всегда совпадают; заливка контента).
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
    db.log("Система", "Запуск v19.5.3: SYNC витрины, самолечение покупок, заливка контента.")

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

    try:                      # v19.5.3: бот-магазин на старом адресе
        relay_standalone._start_shop_bot()
    except Exception as e:
        print("shop bot off:", e)

    import uvicorn
    host = os.environ.get("TROIKA_HOST") or (
        "0.0.0.0" if os.environ.get("SERVER_PORT") else db.CONFIG.get("host", "127.0.0.1"))
    port = int(os.environ.get("SERVER_PORT") or os.environ.get("TROIKA_PORT")
               or db.CONFIG.get("port", 8080))
    print()
    print("=" * 62)
    print("  Т Р О Й К А  ·  v19.5.3 «ВСЁ-В-ОДНОМ»")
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
