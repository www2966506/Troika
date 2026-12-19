# -*- coding: utf-8 -*-
"""ТРОЙКА · локальный запуск.
Запуск: python run.py   →  релей работает + панель http://127.0.0.1:8080
Остановка: Ctrl+C в окне (или просто закрыть окно).
"""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "app"))


def main():
    import db
    db.init_db()
    db.log("Система", "Локальный запуск «Тройки»: релей активен.")

    import server  # noqa: F401 — веб-панель
    import relay_standalone
    relay_standalone.start()

    import uvicorn
    print()
    print("=" * 62)
    print("  Т Р О Й К А  ·  локальный режим")
    print("=" * 62)
    print("  Релей          : работает (команды — в Telegram-канале)")
    print("  Панель         : http://127.0.0.1:8080")
    print("  Остановка      : Ctrl+C или закрыть это окно")
    print("=" * 62)
    print()
    uvicorn.run(server.app, host="127.0.0.1", port=8080, log_level="warning")
    db.log("Система", "Локальная остановка.")


if __name__ == "__main__":
    try:
        main()
    except ImportError as e:
        print("Не хватает зависимостей. Выполните:  pip install -r requirements.txt")
        print(f"Детали: {e}")
        input("Нажмите Enter для закрытия...")
        sys.exit(1)
