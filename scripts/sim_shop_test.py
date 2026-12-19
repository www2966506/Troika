# -*- coding: utf-8 -*-
"""Симуляция воронки покупателя магазина «ГОТОВЫЙ СТАРТ» без реальной отправки.
Перехватываем requests.post/get и смотрим, что бот ОТПРАВИЛ БЫ клиенту.
Запуск: cd /home/container && python3 sim_shop_test.py"""
import sys, time, json

sys.path.insert(0, "/home/container")
sys.path.insert(0, "/home/container/app")

ADMIN = 7109499454          # владелец (пульт)
BUYER = 555000111           # «клиент с улицы»

CAP = []                    # все исходящие payloads


class FakeResp:
    def json(self):
        return {"ok": True, "result": {"message_id": 1, "username": "x"}}

    def raise_for_status(self):
        pass


def fake_post(url, json=None, timeout=None, **kw):
    CAP.append({"url": url, "payload": json})
    return FakeResp()


def fake_get(url, params=None, timeout=None, **kw):
    return FakeResp()


import requests  # noqa: E402
requests.post = fake_post
requests.get = fake_get

import tgbot  # noqa: E402  (как его импортирует мост в relay_standalone)
from app import relay_standalone as rs  # noqa: E402


def step(title, chat_id, text):
    CAP.clear()
    rs._proc_private({"chat": {"id": chat_id, "type": "private"},
                      "text": text, "date": int(time.time())})
    print(f"\n===== {title} (chat {chat_id}, текст {text!r}) =====")
    if not CAP:
        print("  ⛔ БОТ МОЛЧАЛ — ни одного сообщения не отправлено")
        return
    for c in CAP:
        p = c.get("payload") or {}
        txt = (p.get("text") or p.get("caption") or "<без текста>")
        kb = p.get("reply_markup") or {}
        kbdesc = ""
        if kb.get("inline_keyboard"):
            kbdesc = " + inline:[" + ", ".join(
                b.get("text", "") for row in kb["inline_keyboard"] for b in row) + "]"
        elif kb.get("keyboard"):
            kbdesc = " + клавиатура:[" + " | ".join(
                b.get("text", "") for row in kb["keyboard"] for b in row) + "]"
        print(f"  → {txt[:170]}{kbdesc}")


print("Админ в БД:", rs._pult_admin())

step("1. КЛИЕНТ жмёт /start (витрина магазина)", BUYER, "/start")
step("2. КЛИЕНТ открывает папку «В ИНТЕРНЕТЕ»", BUYER, "💻 В ИНТЕРНЕТЕ")
step("3. КЛИЕНТ — «КАК КУПИТЬ»", BUYER, "💳 КАК КУПИТЬ")
step("4. КЛИЕНТ пришёл по ссылке /start buy_ (глубокая ссылка)", BUYER, "/start buy_101")
step("5. АДМИН шлёт «СТАТУС» (пульт не тронут?)", ADMIN, "СТАТУС")
step("6. КЛИЕНТ пишет незнакомое слово", BUYER, "здравствуйте, есть план для пекарни?")
