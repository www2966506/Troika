# -*- coding: utf-8 -*-
"""ТРОЙКА · Автономный агент цифровых продаж.
Запуск:  python run.py   →  панель откроется на http://127.0.0.1:8080
"""
import os
import sys
import threading
import time
import webbrowser

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "app"))


def main():
    import db
    db.init_db()
    db.log("Система", "Агент «Тройка» запущен. Конвейер активен.")

    import scheduler
    import tgbot
    import server  # noqa: F401

    scheduler.start()
    tgbot.start()

    try:
        import relay_standalone
        relay_standalone.start()
    except Exception as _e:  # релей не мешает боту
        print('Релей не запущен:', _e)

    import uvicorn
    # Хостинг-платформы (bot-hosting.net и др.) задают порт переменной SERVER_PORT;
    # локально работают прежние значения из config.json
    host = os.environ.get("TROIKA_HOST") or ("0.0.0.0" if os.environ.get("SERVER_PORT") else db.CONFIG.get("host", "127.0.0.1"))
    port = int(os.environ.get("SERVER_PORT") or os.environ.get("TROIKA_PORT") or db.CONFIG.get("port", 8080))
    url = f"http://{host}:{port}"

    print()
    print("=" * 62)
    print("  Т Р О Й К А  ·  автономный агент цифровых продаж")
    print("=" * 62)
    print(f"  Панель управления : {url}")
    print(f"  Режим             : {'ПЕСОЧНИЦА (демо, без ключей)' if db.flag('mock_mode') else 'боевой'}")
    print(f"  База данных       : {db.DB_PATH}")
    print("-" * 62)
    print("  Дальше агент всё делает сам. Ваш шаг один: Настройки → ключи.")
    print("  Закрыть программу: Ctrl+C")
    print("=" * 62)
    print()

    if not os.environ.get("SERVER_PORT"):  # на сервере браузер не открываем
        threading.Timer(1.5, lambda: webbrowser.open(url)).start()
    try:
        uvicorn.run(server.app, host=host, port=port, log_level="warning")
    except KeyboardInterrupt:
        db.log("Система", "Остановка по Ctrl+C.")


if __name__ == "__main__":
    try:
        main()
    except ImportError as e:
        print("Не хватает зависимостей. Выполните:  pip install -r requirements.txt")
        print(f"Детали: {e}")
        sys.exit(1)
