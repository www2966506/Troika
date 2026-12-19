# -*- coding: utf-8 -*-
"""Сборка локального пакета «Тройка»: оригинальный проект + v12-релей +
локальный стартер (без tgbot-конфликта и без автопилота)."""
import json, os, shutil, zipfile

SRC = "/home/z/my-project/download/troika-agent"       # оригинальный проект
REL = "/home/z/my-project/scripts/site_ads/relay_pkg"  # v12 релей
BUILD = "/home/z/my-project/scripts/local_pkg_build"
OUT = "/home/z/my-project/download/troika-local.zip"

# 1) чистый build-каталог
if os.path.exists(BUILD):
    shutil.rmtree(BUILD)
shutil.copytree(SRC, BUILD,
                ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))

# 2) v12-релей вместо исходного (в нём реальный токен)
shutil.copy2(os.path.join(REL, "app", "relay_standalone.py"),
             os.path.join(BUILD, "app", "relay_standalone.py"))

# 3) локальный run.py: только БД + веб-панель + релей (без tgbot/scheduler)
run_py = '''# -*- coding: utf-8 -*-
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
'''
open(os.path.join(BUILD, "run.py"), "w", encoding="utf-8").write(run_py)

# 4) relay_work: текущие товары + реестр, last_id на текущий пост канала
rw = os.path.join(BUILD, "relay_work")
os.makedirs(rw, exist_ok=True)
shutil.copy2(os.path.join(REL, "relay_work", "results.json"),
             os.path.join(rw, "results.json"))
with open(os.path.join(rw, "last_id.json"), "w", encoding="utf-8") as f:
    json.dump({"last_id": 509}, f)

# 5) start-windows.bat
bat = '''@echo off
chcp 65001 >nul
title ТРОЙКА - релей (локальный режим)
cd /d "%~dp0"
where python >nul 2>nul
if errorlevel 1 (
  echo Python не найден! Установите его с сайта python.org,
  echo отметив галочку "Add Python to PATH" при установке.
  pause
  exit /b 1
)
echo Проверяю зависимости, первый запуск занимает около минуты...
python -m pip install -r requirements.txt --quiet --disable-pip-version-check
echo Запускаю релея...
python run.py
echo.
echo Релей остановлен.
pause
'''
open(os.path.join(BUILD, "start-windows.bat"), "w", encoding="utf-8",
     newline="\r\n").write(bat)

# 6) инструкция
instr = '''ТРОЙКА · ЛОКАЛЬНЫЙ ЗАПУСК — 3 шага (10 минут, один раз)

ВАЖНО ПЕРЕД СТАРТОМ
В панели bot-hosting.net нажмите «Стоп» у проекта (не «Перезапустить»,
именно СТОП). Два релея на одном боте конфликтуют: они будут воровать
команды друг у друга. Локальный релей заменяет хостинговый полностью.

ШАГ 1. Установить Python (если ещё нет)
1. Откройте сайт python.org → Downloads → «Download Python 3.x».
2. Запустите скачанный установщик.
3. НА ПЕРВОМ ЭКРАНЕ ПОСТАВЬТЕ ГАЛОЧКУ "Add Python to PATH" (внизу) —
   это самое важное.
4. Нажмите «Install Now» и дождитесь конца.

ШАГ 2. Распаковать пакет
1. Скачанный troika-local.zip распакуйте в папку C:\\relay
   (клик по архиву правой кнопкой → «Извлечь всё…» → путь C:\\relay).
2. Внутри должны лежать: start-windows.bat, run.py, папка app и др.

ШАГ 3. Запустить
1. Дважды кликните start-windows.bat.
2. Чёрное окно: первый раз ставит зависимости (~1 минута), потом
   показывает баннер «локальный режим» — РАБОТАЕТ. Окно не закрывайте:
   закрыли = релей выключен (открыть заново — тот же файл).
3. Через полминуты в Telegram-канале появится строка
   «#relay> 💡 жив (v3.5 …)» — это пульс локального релея.

ПРОВЕРКА И ДАЛЬШЕ
Напишите мне «готово» — я пришлю PING и проверю ответ. Затем по плану:
FORM board (проверка досок с чистого IP) → LOGINTEST → тестовое
объявление → SEEDRUN → публикации.

ПОДСКАЗКИ
- Панель управления: http://127.0.0.1:8080 (открывается в браузере,
  пока окно релея запущено) — там видно журнал и товары.
- Автопилот в локальном пакете ВЫКЛЮЧЕН: всё запускаю командами из
  Telegram, ничего само не постит. Включить автопилот можно позже
  одной командой.
- Компьютер выключили — релей встал; включили — запустили bat-файл,
  и он продолжил с того же места (товары и реестр сохраняются в пакете).
'''
open(os.path.join(BUILD, "ИНСТРУКЦИЯ-ЛОКАЛ.txt"), "w", encoding="utf-8").write(instr)

# 7) zip
if os.path.exists(OUT):
    os.remove(OUT)
with zipfile.ZipFile(OUT, "w", zipfile.ZIP_DEFLATED) as z:
    for root, dirs, files in os.walk(BUILD):
        dirs[:] = [d for d in dirs if d != "__pycache__"]
        for fn in files:
            full = os.path.join(root, fn)
            rel = os.path.relpath(full, BUILD)
            z.write(full, rel)
print("пакет:", OUT, os.path.getsize(OUT), "байт")
with zipfile.ZipFile(OUT) as z:
    names = z.namelist()
    for must in ("run.py", "start-windows.bat", "app/relay_standalone.py",
                 "app/db.py", "app/factory.py", "app/server.py",
                 "relay_work/results.json", "relay_work/last_id.json",
                 "requirements.txt", "troika.db", "ИНСТРУКЦИЯ-ЛОКАЛ.txt"):
        print(" ", must, "->", "есть" if must in names else "НЕТ!!!")
    code = z.read("app/relay_standalone.py").decode()
    print("  v12-маркеры:", "есть" if ("def _tg_post" in code and "v3.5 конвейер активен" in code) else "НЕТ!!!")
