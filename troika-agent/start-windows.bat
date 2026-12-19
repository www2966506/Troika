@echo off
chcp 65001 >nul
title ТРОЙКА - автономный агент
echo Устанавливаю зависимости (один раз)...
pip install -r requirements.txt
echo Запускаю агента...
python run.py
pause
