#!/usr/bin/env bash
# ТРОЙКА · запуск на macOS / Linux
cd "$(dirname "$0")"
echo "Устанавливаю зависимости (один раз)..."
pip3 install -r requirements.txt
echo "Запускаю агента..."
python3 run.py
