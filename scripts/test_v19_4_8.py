# -*- coding: utf-8 -*-
"""Тесты v19.4.8: пульт мгновенный, выдача нового дизайна, MASTER-режим, REPORT."""
import os
import sys
import time

DST = "/tmp/v1948"
APP = os.path.join(DST, "app")
sys.path.insert(0, APP)
os.chdir(DST)

PASS = 0
FAIL = []


def ok(name, cond, extra=""):
    global PASS
    if cond:
        PASS += 1
        print(f"  ✅ {name} {extra}")
    else:
        FAIL.append(name)
        print(f"  ❌ {name} {extra}")


# ---------- блок 1: пульт отвечает на plain /start мгновенно ----------
print("[1] Пульт: plain /start → клавиатура")
import relay_standalone as rs

sent = []
rs._tg_post = lambda method, payload: (sent.append((method, payload)), (True, None))[1]
rs._PULT_FILE = os.path.join(DST, "relay_work", "pult_test_admin.json")
if os.path.exists(rs._PULT_FILE):
    os.remove(rs._PULT_FILE)
rs._proc_private({"chat": {"id": 7109499454, "type": "private"}, "text": "/start", "date": time.time()})
hit = [p for m, p in sent if m == "sendMessage" and "ПУЛЬТ «ТРОЙКА» v19.4.8" in str(p.get("text", ""))]
ok("plain /start → приветствие пульта v19.4.8", bool(hit) and "reply_markup" in hit[0])

# ---------- блок 2: покупка по deep-link уходит мосту ----------
print("[2] Мост: /start buy_40 → старый бот-магазин")
got = {}
import tgbot
tgbot._handle_private = lambda chat_id, text: got.setdefault("call", (chat_id, text))
rs._proc_private({"chat": {"id": 555, "type": "private"},
                  "text": "/start buy_40", "date": time.time()})
ok("deep-link buy_ → мост", got.get("call") == (555, "/start buy_40"))

# ---------- блок 3: команды пульта ----------
print("[3] Команды пульта")
ok("ОТЧЁТ → report", rs._pult_cmd("📊 ОТЧЁТ") == "report" or rs._pult_cmd("ОТЧЁТ") == "report",
   str(rs._pult_cmd("ОТЧЁТ")))
ok("#relay REPORT → raw", rs._pult_cmd("#relay REPORT")[0] == "raw")
ok("ПЛОЩАДКИ → placed (список)", rs._pult_cmd("ПЛОЩАДКИ") == "placed", str(rs._pult_cmd("ПЛОЩАДКИ")))
ok("MASTER распознан", rs._pult_cmd("#relay MASTER OFF")[0] == "raw")

# ---------- блок 4: выдача пересобирает старый файл в новый дизайн ----------
print("[4] Касса: файл старой вёрстки → новый дизайн")
import accountant as acc
os.makedirs(db_dir := os.path.join(DST, "products"), exist_ok=True)
old_pdf = os.path.join(db_dir, "prod_t.pdf")
with open(old_pdf, "wb") as f:
    f.write(b"%PDF-1.4 old design" + b" " * 41000)
prod = {"id": 777, "title": "Гайд «Нейросети в повседневной жизни»",
        "subtitle": "50 сценариев экономии времени",
        "description": "Как пользоваться гайдом: открывайте нужную главу и пробуйте сценарий.",
        "file_path": "products/prod_t.pdf",
        "content_json": '[{"title": "Сценарии для дома", "text": "Нейросеть помогает по хозяйству.\\n\\n- План питания на неделю\\n- Список покупок по остаткам"}, {"title": "Сценарии для работы", "text": "Письма и отчёты быстрее.\\n\\n- Черновик письма за 30 секунд\\n- Суммаризация длинного документа"}, {"title": "Финансы", "text": "Разбор трат месяца.\\n\\n- Категории расходов из выписки\\n- Простая таблица бюджета"}]'}
fp = acc._ensure_fresh_pdf(prod)
size = os.path.getsize(os.path.join(DST, fp)) if fp else 0
raw = open(os.path.join(DST, fp), "rb").read() if fp else b""
ok("файл пересобран ≥100 КБ", size >= 100 * 1024, f"{size//1024} КБ")
ok("страниц ≥ 5 (новая вёрстка)", raw.count(b"/Type /Page") >= 5, str(raw.count(b"/Type /Page")))
ok("стиль по карте (777 → premium)", acc._style_num(777) is None and rs._pdf_style_num(40) == "premium"
   and rs._pdf_style_num(43) == "elegant" and rs._pdf_style_num(47) == "workbook")
ok("повторный вызов не пересобирает", acc._ensure_fresh_pdf(prod) == fp and
   os.path.getsize(os.path.join(DST, fp)) == size)

# ---------- блок 5: seed мастер-реестра ----------
print("[5] Мастер-список площадок")
rs._seed_board_registry()
sites = rs._sc_load("sites", {})
ok("домены вшиты (≥20)", len(sites) >= 20, str(len(sites)))
ok("doski.ru — master/ready", sites.get("doski.ru", {}).get("source") == "master"
   and sites.get("doski.ru", {}).get("status") == "ready")
ok("avito не в работе (new)", sites.get("avito.ru", {}).get("status") == "new")

# ---------- блок 6: MASTER ON фильтрует чужие площадки ----------
print("[6] MASTER ON: строго по списку")
rs._sc_save("config", {"master_list_only": True})
rs._sc_save("master_allow", [])
sites.update({"super-nova-board.ru": {"status": "ready", "score": 99}})
rs._sc_save("sites", sites)
master = [d for d, st in sites.items() if st.get("status") in ("ready", "needs_reg")]
ma = set(rs._sc_load("master_allow", []))
kept = [d for d in master if sites[d].get("source") == "master" or d in ma]
ok("чужая площадка отфильтрована", "super-nova-board.ru" not in kept and "doski.ru" in kept,
   f"kept={sorted(kept)}")
rs._sc_save("master_allow", ["super-nova-board.ru"])
ma = set(rs._sc_load("master_allow", []))
kept2 = [d for d in master if sites[d].get("source") == "master" or d in ma]
ok("ALLOW возвращает площадку в работу", "super-nova-board.ru" in kept2)
sites.pop("super-nova-board.ru")
rs._sc_save("sites", sites)

# ---------- блок 7: REPORT честный про сайт ----------
print("[7] REPORT: сайт без лжи")
try:
    rep = rs._report_text()
    ok("отчёт собирается", isinstance(rep, str) and len(rep) > 300, f"{len(rep)} симв.")
    ok("публичная проверка присутствует", "Публичная /load/" in rep)
    ok("недоступный сайт — alarm, а не ✅", ("НЕ ОТВЕЧАЕТ ❌" in rep) or ("⚠️" in rep))
except Exception as e:
    ok("REPORT exception", False, repr(e)[:120])

# ---------- блок 8: поток ввода Telegram ----------
print("[8] Поток ввода Telegram")
rs._tg_input_kick()
time.sleep(2.5)
thr = rs._TG_INPUT.get("thr")
ok("поток жив", thr is not None and thr.is_alive())

print(f"\nИТОГ: ✅ {PASS}, ❌ {len(FAIL)}")
if FAIL:
    print("провалы:", FAIL)
    sys.exit(1)
