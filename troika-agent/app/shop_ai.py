# -*- coding: utf-8 -*-
"""
ТРОЙКА · v19.4.4 · shop_ai.py — магазинный ИИ-слой релея.

Что умеет:
1. ВИТРИНА канала «ГОТОВЫЙ СТАРТ» (пост-навигация по разделам) — wall.post в клуб и канал.
2. ИИ-консультант по VK Bots Long Poll (личка сообщества) — отвечает о товарах, даёт ссылки на покупку.
3. ИИ-консультант по второму Telegram-боту (x99999_mk_ai_75_bot) — тот же мозг.
4. UIAPI — публикация продуктов на сайт x99999.ru (board/load/dir) через uAPI с фото и дедупом.

Команды релея: #relay VITRINA · #relay SHOPAI · #relay SHOPSTOP · #relay UIAPI
"""
import json
import os
import random
import re
import threading
import time
import urllib.parse
import urllib.request

VK_API = "https://api.vk.com/method/"
VK_V = "5.199"
CLUB_ID = 243065024          # клуб «ГОТОВЫЙ СТАРТ» (Тройка)
CHANNEL_ID = 243145473       # VK-канал «ГОТОВЫЙ СТАРТ» (новинки)
BASE = "https://x99999.ru"
UAPI_DEFAULT_TOKEN = "LIVE-КЛЮЧ-СКРЫТ"  # MCP/Аббат

_stop = {"vk": False, "tg2": False}
_threads_started = {"vk": False, "tg2": False}

# ---------- каталог (честные данные из tasks.json / digiseller) ----------
# v19.4.12: CATALOG ниже — только запасной фолбэк. Живой каталог читаем из
# relay_work/tasks.json (там ВСЕ товары Фабрики: старые и новинки), раскладываем
# по папкам-категориям. Витрина, разделы и консультант показывают всё.
CATALOG = [
    {"num": 100, "price": 550, "cat": "online", "title": "Как зарабатывать деньги в интернете: AI-контент-менеджер для локального бизнеса. Пошаговый план для новичка"},
    {"num": 101, "price": 550, "cat": "online", "title": "Бизнес с нуля без вложений: Продавец цифровых шаблонов Notion и Canva — практическое руководство 2026"},
    {"num": 102, "price": 550, "cat": "online", "title": "Дополнительный доход каждый месяц: Нишевый микро-блог и партнёрские программы. Готовый бизнес-план"},
    {"num": 103, "price": 550, "cat": "online", "title": "Подработка или основной доход: Виртуальный ассистент с AI-инструментами — бизнес-план с расчётами"},
    {"num": 104, "price": 550, "cat": "online", "title": "Идеи для бизнеса 2026: Онлайн-репетитор по AI-инструментам — готовый план запуска за 14 дней"},
    {"num": 105, "price": 550, "cat": "online", "title": "Работа на дому: Продавец цифровых продуктов: гайды и чек-листы — бизнес-план: вложения, доход, риски"},
    {"num": 106, "price": 550, "cat": "online", "title": "Пассивный доход и не только: SMM «под ключ» для микробизнеса. Готовый бизнес-план для старта"},
    {"num": 107, "price": 550, "cat": "online", "title": "Малый бизнес с минимальными вложениями: Print-on-Demand дизайнер без склада — план запуска"},
    {"num": 108, "price": 550, "cat": "online", "title": "Как заработать первые деньги в 2026: Локальный куратор впечатлений. Бизнес-план для новичков"},
    {"num": 109, "price": 550, "cat": "online", "title": "Как заработать деньги без вложений в 2026: Аудио-контент: подкасты и голосовые гайды — готовый бизнес-план"},
    {"num": 110, "price": 550, "cat": "online", "title": "Как зарабатывать деньги в интернете: Тестировщик и оптимизатор сайтов. Пошаговый план для новичка"},
    {"num": 111, "price": 550, "cat": "online", "title": "Бизнес с нуля без вложений: Нишевые Telegram-каналы с монетизацией — практическое руководство 2026"},
    {"num": 112, "price": 550, "cat": "online", "title": "Дополнительный доход каждый месяц: Эксперт по цифровой гигиене. Готовый бизнес-план"},
    {"num": 113, "price": 550, "cat": "online", "title": "Подработка или основной доход: Продавец готовых промптов для AI — бизнес-план с расчётами"},
    {"num": 114, "price": 550, "cat": "online", "title": "Идеи для бизнеса 2026: Виртуальный стилист и консультант по образу — готовый план запуска за 14 дней"},
    {"num": 115, "price": 550, "cat": "online", "title": "Работа на дому: Микро-курсы на бесплатных платформах — бизнес-план: вложения, доход, риски"},
    {"num": 116, "price": 550, "cat": "online", "title": "Пассивный доход и не только: Локальный «решатель задач» через соцсети. Готовый бизнес-план для старта"},
    {"num": 117, "price": 550, "cat": "online", "title": "Малый бизнес с минимальными вложениями: UGC-контент для брендов — план запуска"},
    {"num": 118, "price": 550, "cat": "online", "title": "Как заработать первые деньги в 2026: Платные нишевые сообщества. Бизнес-план для новичков"},
    {"num": 119, "price": 550, "cat": "online", "title": "Как заработать деньги без вложений в 2026: Цифровой «второй мозг» как услуга — готовый бизнес-план"},
    {"num": 120, "price": 800, "cat": "production", "title": "Как зарабатывать деньги в интернете: Домашняя микрозелень «под заказ». Пошаговый план для новичка"},
    {"num": 121, "price": 800, "cat": "services", "title": "Бизнес с нуля без вложений: Выездной мастер: смартфоны для пожилых — практическое руководство 2026"},
    {"num": 122, "price": 800, "cat": "online", "title": "Дополнительный доход каждый месяц: Кастомные Telegram-стикерпаки. Готовый бизнес-план"},
    {"num": 123, "price": 800, "cat": "production", "title": "Подработка или основной доход: Мини-производство свечей — бизнес-план с расчётами"},
    {"num": 124, "price": 800, "cat": "services", "title": "Идеи для бизнеса 2026: Сервис «Подарок под ключ» — готовый план запуска за 14 дней"},
    {"num": 125, "price": 800, "cat": "online", "title": "Работа на дому: Звуковые пакеты: ASMR, фокус, сон — бизнес-план: вложения, доход, риски"},
    {"num": 126, "price": 800, "cat": "services", "title": "Пассивный доход и не только: Выездная мини-фотосессия «1 час — 15 фото». Готовый бизнес-план для старта"},
    {"num": 127, "price": 800, "cat": "services", "title": "Малый бизнес с минимальными вложениями: Ремонт и кастомизация наушников — план запуска"},
    {"num": 128, "price": 800, "cat": "online", "title": "Как заработать первые деньги в 2026: Онлайн-куратор гардероба «сезонная капсула». Бизнес-план для новичков"},
    {"num": 129, "price": 800, "cat": "production", "title": "Как заработать деньги без вложений в 2026: Домашняя грибная мини-ферма — готовый бизнес-план"},
    {"num": 130, "price": 800, "cat": "online", "title": "Как зарабатывать деньги в интернете: AR-фильтры и маски для соцсетей. Пошаговый план для новичка"},
    {"num": 131, "price": 800, "cat": "services", "title": "Бизнес с нуля без вложений: Сервис «Цифровой порядок для родителей» — практическое руководство 2026"},
    {"num": 132, "price": 800, "cat": "production", "title": "Дополнительный доход каждый месяц: Термонаклейки и принты на заказ. Готовый бизнес-план"},
    {"num": 133, "price": 800, "cat": "online", "title": "Подработка или основной доход: Куратор «тихих» мест города — бизнес-план с расчётами"},
    {"num": 134, "price": 800, "cat": "production", "title": "Идеи для бизнеса 2026: Наборы для рукоделия (craft kits) — готовый план запуска за 14 дней"},
    {"num": 135, "price": 800, "cat": "online", "title": "Работа на дому: Ассистент по выбору гаджетов — бизнес-план: вложения, доход, риски"},
    {"num": 136, "price": 800, "cat": "services", "title": "Пассивный доход и не только: Мини-сервис «Чистый воздух». Готовый бизнес-план для старта"},
    {"num": 137, "price": 800, "cat": "online", "title": "Малый бизнес с минимальными вложениями: Нишевые плейлисты и mood-boards — план запуска"},
    {"num": 138, "price": 800, "cat": "services", "title": "Как заработать первые деньги в 2026: Выездной мастер: сборка мебели и ремонт. Бизнес-план для новичков"},
    {"num": 139, "price": 800, "cat": "production", "title": "Как заработать деньги без вложений в 2026: Эко-мешочки и многоразовая упаковка — готовый бизнес-план"},
    {"num": 140, "price": 2800, "cat": "mega", "title": "Мега-пакет: все 40 бизнес-планов ГОТОВЫЙ СТАРТ одним файлом"},
]
CAT_META = [
    ("online",     "💻 ЗАРАБОТОК В ИНТЕРНЕТЕ"),
    ("services",   "🛠 ЗАРАБОТОК В ГОРОДЕ"),
    ("production", "🏭 ПРОИЗВОДСТВО ДОМА"),
    ("mega",       "⭐ МЕГА-ПАКЕТ"),
]
CONSULTANT_BOT = "t.me/x99999_mk_ai_75_bot"
BUY_BOT = "https://t.me/www5xxx_mk_75_bot?start="

# v19.5.1: ключи под линейку «ГОТОВЫЙ СТАРТ» (фолбэк-классификация для новых
# фабричных планов; у пивот-товаров 100-140 категория уже в tasks.json)
CAT_KEYS = {
    "online": ("интернет", "онлайн", "нейросет", "промпт", "smm", "блог",
               "телеграм", "маркетплейс", "фриланс", "сайт", "видео", "цифров",
               "notion", "canva", "print", "дизайн", "asmr", "куратор",
               "ai-инструмент", "фильтр", "гаджет", "партнёрск"),
    "services": ("сервис", "услуг", "выездной", "мастер", "ремонт", "клининг",
                 "фотосесс", "подарок", "город", "клиент", "курьер",
                 "чистый въезд", "порядк"),
    "production": ("производств", "домашн", "цех", "печать", "наклейк", "мешк",
                   "craft", "рукодел", "смарт", "термо", "микро", "свеч",
                   "мыло", "аром"),
    "mega": ("мега", "пакет", "все 40"),
}

# «ИИ» считается только отдельным словом: подстрока «ии » ловила хвосты
# слов «прокрастинации», «энергии» и относила их к «Промптам и нейросетям»
AI_WORD = re.compile(r"(?<![а-яёa-z])ии(?![а-яёa-z])")


def _ai_word(t):
    return bool(AI_WORD.search(t))


def _tasks_path():
    here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    return os.path.join(here, "relay_work", "tasks.json")


_catalog_cache = {"mtime": None, "items": []}


def _classify_cat(title, brief=""):
    t = (str(title or "") + " " + str(brief or "")).lower()
    best, hits = "other", 0
    for key, words in CAT_KEYS.items():
        n = sum(1 for w in words if w in t)
        if key == "ai" and _ai_word(t):
            n += 1
        if n > hits:
            best, hits = key, n
    return best


def _catalog():
    """v19.4.12: живой каталог из relay_work/tasks.json + классификация по папкам.
    Кэш по mtime: пересобирается только когда файл изменился (после MAKE)."""
    path = _tasks_path()
    try:
        mt = os.stat(path).st_mtime
    except OSError:
        mt = None
    if mt is not None and _catalog_cache["mtime"] == mt and _catalog_cache["items"]:
        return _catalog_cache["items"]
    items = []
    try:
        raw = json.load(open(path, encoding="utf-8"))
        ps = raw.get("products") if isinstance(raw, dict) else raw
        for p in (ps or []):
            num = str(p.get("num") or p.get("id") or "").strip()
            title = str(p.get("title") or "").strip()
            if not num.isdigit() or not title:
                continue
            try:
                price = int(p.get("price") or p.get("price_rub") or 390)
            except Exception:
                price = 390
            items.append({"num": int(num), "price": price, "title": title[:120],
                          "cat": _classify_cat(title, p.get("brief") or p.get("load_desc") or ""),
                          "buy_link": BUY_BOT + f"buy_{num}"})
    except Exception:
        pass
    if not items:
        items = [dict(p, buy_link=buy_link(p["num"])) for p in CATALOG]
    items.sort(key=lambda x: x["num"])
    _catalog_cache["mtime"], _catalog_cache["items"] = mt, items
    return items


def _folders(items=None):
    """Папки в порядке CAT_META; непопавшие — «📚 РАЗНОЕ» в конце."""
    items = items if items is not None else _catalog()
    out = []
    for key, head in CAT_META:
        its = [p for p in items if p["cat"] == key]
        if its:
            out.append((key, head, its))
    rest = [p for p in items if p["cat"] == "other"]
    if rest:
        out.append(("other", "📚 РАЗНОЕ", rest))
    return out

def buy_link(num):
    return f"https://t.me/www5xxx_mk_75_bot?start=buy_{num}"

def vitrina_text(channel_mode=False):
    """v19.4.12: витрина из ЖИВОГО каталога — ВСЕ товары, разложенные по
    папкам-категориям (как в боте). Каждый раздел — ЖИВАЯ ссылка на
    консультанта (deep link vit_<key>): нажал — бот прислал раздел со
    ссылками «Купить». Обновляется сама после каждой партии Фабрики."""
    items = _catalog()
    out = ["🏪 ВИТРИНА МАГАЗИНА «ГОТОВЫЙ СТАРТ» 🏪",
           f"📚 Товаров в каталоге: {len(items)} — разложены по папкам:",
           "👇 НАЖМИ на строку раздела — бот пришлёт его со ссылками «Купить»:",
           ""]
    for key, head, its in _folders(items):
        out.append(head)
        out.append(f"➡️ {CONSULTANT_BOT}?start=vit_{key}")
        for p in its[:10]:
            out.append(f"  ▫️ {p['title']} — {p['price']} ₽")
        if len(its) > 10:
            out.append(f"  …и ещё {len(its) - 10} — жми ссылку раздела")
        out.append("")
    out.append(f"🛒 Купить любой из {len(items)} товаров за 2 минуты: "
               "бот покупок @www5xxx_mk_75_bot")
    out.append("💬 Спросить ИИ-консультанта о товарах: @x99999_mk_ai_75_bot")
    out.append("🌐 Каталог и описания: x99999.ru/load/")
    out.append("📢 Новинки — в этом канале (подключай уведомления 🔔)")
    return "\n".join(out)

CAT_NAMES = dict(CAT_META)

def section_reply(key):
    """v19.4.12: раздел из ЖИВОГО каталога — все товары папки со ссылками."""
    items = [p for p in _catalog() if p["cat"] == key]
    if not items:
        return "Привет! Я консультант магазина «ГОТОВЫЙ СТАРТ» 🏪\n" + vitrina_text()
    lines = [CAT_NAMES.get(key, "📚 РАЗНОЕ"), ""]
    for p in items[:25]:
        lines.append(f"▫️ №{p['num']} {p['title']} — {p['price']} ₽")
        lines.append(f"   🛒 Купить: {p['buy_link']}")
    if len(items) > 25:
        lines.append(f"…и ещё {len(items) - 25} — полный каталог: " + BASE + "/load/")
    lines.append("")
    lines.append("🌐 Полный каталог: " + BASE + "/load/")
    lines.append("Другие разделы — напишите слово «витрина».")
    return "\n".join(lines)

def _route(txt):
    """Единая маршрутизация входящих: /start vit_* и vit_* → раздел, остальное — ИИ."""
    low = (txt or "").strip().lower()
    if low.startswith("/start"):
        parts = low.split(None, 1)
        low = parts[1].strip() if len(parts) > 1 else ""
    if low.startswith("vit_"):
        return section_reply(low[4:])
    return ai_reply(txt)

# ---------- VK API ----------
def vk_call(method, tok, **params):
    params.update(access_token=tok, v=VK_V)
    data = urllib.parse.urlencode(params).encode()
    req = urllib.request.Request(VK_API + method, data=data)
    with urllib.request.urlopen(req, timeout=20) as r:
        return json.load(r)

def post_vitrina(tok, send_fn=None, include_channel=True):
    msg = vitrina_text()
    rep = []
    r1 = vk_call("wall.post", tok, owner_id=-CLUB_ID, from_group=1, message=msg)
    rep.append("клуб: " + ("✅ post_id=" + str(r1["response"]["post_id"]) if "response" in r1
                            else "❌ " + str(r1.get("error", {}).get("error_msg", r1))[:120]))
    if include_channel:
        r2 = vk_call("wall.post", tok, owner_id=-CHANNEL_ID, from_group=1, message=msg)
        rep.append("канал: " + ("✅ post_id=" + str(r2["response"]["post_id"]) if "response" in r2
                                else "❌ " + str(r2.get("error", {}).get("error_msg", r2))[:120]))
    if send_fn:
        send_fn("#relay> 🏪 ВИТРИНА: " + " · ".join(rep) +
                "\nЗакрепить вручную: ▸ пост → ⋯ → «Закрепить» (API-ключ сообщества закреп запрещает).")
    return rep

# ---------- ИИ-ответ консультанта ----------
def _llm_reply(text):
    try:
        import llm as L  # модуль хостинга (bot-hosting base app)
        if not L.available():
            return None
        sys_p = ("Ты — дружелюбный консультант магазина готовых бизнес-планов «ГОТОВЫЙ СТАРТ». "
                 "Отвечай кратко и по делу на русском. Товары: " +
                 "; ".join(f"№{p['num']} «{p['title']}» {p['price']}₽"
                           for p in _catalog()[:40]) +
                 ". Покупка: https://t.me/www5xxx_mk_75_bot?start=buy_<номер> · Каталог: x99999.ru. "
                 "Реклама только собственных товаров, без выдуманных фактов.")
        out = L.chat_json([{"role": "system", "content": sys_p},
                           {"role": "user", "content": text}])
        if isinstance(out, dict) and out.get("text"):
            return str(out["text"])[:1500]
        if isinstance(out, str):
            return out[:1500]
    except Exception:
        return None
    return None

def ai_reply(text):
    """Правило-фолбэк: по ключевым словам раздел витрины; иначе вся витрина."""
    llm = _llm_reply(text)
    if llm:
        return llm
    t = (text or "").lower()
    keys = CAT_KEYS  # v19.4.12: все 9 папок, единый словарь с классификатором
    hits = [k for k, ws in keys.items()
            if any(w in t for w in ws) or (k == "ai" and _ai_word(t))]
    if hits:
        # v19.4.12: подбор из ЖИВОГО каталога, а не из статических 9 товаров
        sel = [p for p in _catalog() if p["cat"] in hits]
        lines = ["Вот что есть по вашему запросу в «Тройке»: "]
        for p in sel:
            lines.append(f"▫️ №{p['num']} {p['title']} — {p['price']} ₽")
            lines.append(f"   🛒 {buy_link(p['num'])}")
        lines.append("\n🌐 Полный каталог: " + BASE)
        return "\n".join(lines)
    return "Привет! Я консультант магазина «ГОТОВЫЙ СТАРТ» 🏪\n" + vitrina_text()

# ---------- VK Bots Long Poll ----------
def vk_longpoll_loop(tok, send_fn=None):
    _threads_started["vk"] = True
    log = (lambda m: send_fn(m)) if send_fn else (lambda m: None)
    try:
        g = vk_call("groups.getLongPollServer", tok, group_id=CLUB_ID, lp_version=3)
        if g.get("error"):
            log("#relay> ⚠️ SHOPAI VK: " + str(g["error"].get("error_msg"))[:120])
            return
        srv, key, ts = g["response"]["server"], g["response"]["key"], g["response"]["ts"]
        log("#relay> 💬 SHOPAI VK-консультант запущен (личка клуба)")
        while not _stop["vk"]:
            try:
                u = f"{srv}?act=a_check&key={key}&ts={ts}&wait=25"
                with urllib.request.urlopen(u, timeout=35) as r:
                    j = json.load(r)
                if "failed" in j:
                    if j["failed"] in (2, 3):
                        g = vk_call("groups.getLongPollServer", tok, group_id=CLUB_ID, lp_version=3)
                        srv, key = g["response"]["server"], g["response"]["key"]
                    ts = j.get("ts", ts)
                    continue
                ts = j.get("ts", ts)
                for up in j.get("updates", []):
                    if up.get("type") != "message_new":
                        continue
                    m = (up.get("object") or {}).get("message") or up.get("object") or {}
                    if m.get("out") or (m.get("from_id", 0) or 0) < 0:
                        continue
                    ans = _route(m.get("text", ""))
                    vk_call("messages.send", tok, peer_id=m.get("peer_id"),
                            message=ans[:3900], random_id=random.randint(1, 10 ** 9))
                    time.sleep(1)
            except Exception:
                time.sleep(5)
    except Exception as e:
        log("#relay> ⚠️ SHOPAI VK остановлен: " + str(e)[:140])

# ---------- второй Telegram-бот (x99999_mk_ai_75_bot) ----------
def tg2_loop(token2, send_fn=None):
    _threads_started["tg2"] = True
    log = (lambda m: send_fn(m)) if send_fn else (lambda m: None)
    off = 0
    log("#relay> 💬 SHOPAI TG-консультант запущен (@x99999_mk_ai_75_bot)")
    while not _stop["tg2"]:
        try:
            u = (f"https://api.telegram.org/bot{token2}/getUpdates?timeout=25&offset={off}")
            with urllib.request.urlopen(u, timeout=35) as r:
                j = json.load(r)
            for upd in (j.get("result") or []):
                off = max(off, upd["update_id"] + 1)
                msg = upd.get("message") or upd.get("edited_message") or {}
                chat = msg.get("chat") or {}
                txt = msg.get("text", "")
                if not chat or not txt:
                    continue
                ans = _route(txt)
                p = urllib.parse.urlencode({"chat_id": chat["id"], "text": ans[:3900]}).encode()
                urllib.request.urlopen(urllib.request.Request(
                    f"https://api.telegram.org/bot{token2}/sendMessage", data=p), timeout=20)
                time.sleep(1)
        except Exception:
            time.sleep(5)

# ---------- UIAPI: публикация на сайт ----------
_UAPI_ADD = ["/{m}", "/{m}/add", "/{m}/entry", "/{m}/new", "/{m}/create"]

def _uapi_tok(workdir):
    try:
        j = json.load(open(os.path.join(workdir, "uapi_keys.json"), encoding="utf-8"))
        t = str(j.get("token") or "").strip()
        if t:
            return t
    except Exception:
        pass
    return UAPI_DEFAULT_TOKEN

def _uapi_req(base, tok, meth, path, fields=None, file_field=None, file_path=None):
    url = base.rstrip("/") + "/uapi" + path
    hdr = {"Authorization": "Bearer " + tok, "Accept": "application/json"}
    b = "----" + random.random().__class__.__name__ + str(random.randint(10 ** 9, 10 ** 12))
    parts = []
    for k, v in (fields or {}).items():
        parts.append(f"--{b}\r\nContent-Disposition: form-data; name=\"{k}\"\r\n\r\n{v}\r\n".encode())
    if file_field and file_path and os.path.isfile(file_path):
        mt = {"png": "image/png"}.get(file_path.rsplit(".", 1)[-1].lower(), "application/octet-stream")
        parts.append(f"--{b}\r\nContent-Disposition: form-data; name=\"{file_field}\"; "
                     f"filename=\"{os.path.basename(file_path)}\"\r\nContent-Type: {mt}\r\n\r\n".encode()
                     + open(file_path, "rb").read() + b"\r\n")
    data = b"".join(parts) + f"--{b}--\r\n".encode()
    hdr["Content-Type"] = "multipart/form-data; boundary=" + b
    req = urllib.request.Request(url, data=data, headers=hdr, method=meth)
    with urllib.request.urlopen(req, timeout=60) as r:
        body = r.read().decode("utf-8", "ignore")
    try:
        return json.loads(body)
    except Exception:
        return {"raw": body[:200]}

def uapi_publish_all(workdir, send_fn=None, only=None):
    """Публикация продуктов №33–41 на сайт через uAPI: board → load → dir.
    Фото: workdir/photos/prod_<N>.png или workdir/prod_<N>.png (если нет — текстом).
    Дедуп: GET /{m} — пропускает уже опубликованные названия."""
    tok = _uapi_tok(workdir)
    rep, ok_cnt = [], 0
    for mod in ("board", "load", "dir"):
        try:
            cats = _uapi_req(BASE, tok, "GET", f"/{mod}/category")
            items = cats if isinstance(cats, list) else cats.get("entries") or cats.get("categories") or []
            cat_ids = [(int(c["id"]), str(c.get("name", ""))) for c in items if isinstance(c, dict) and "id" in c]
            hints = {"board": ("бизнес", "план", "цифров", "товар", "интернет", "прода"),
                     "load": ("план", "бизнес", "гайд", "файл", "книг", "программ"),
                     "dir": ("бизнес", "товар", "интернет")}[mod]
            bad = ("юридич", "аудит", "частн", "клюпов", "бану", "страшн")
            good = [(cid, nm) for cid, nm in cat_ids
                    if not any(b in nm.lower() for b in bad)]
            cat = next((cid for cid, nm in good if any(h in nm.lower() for h in hints)),
                       good[0][0] if good else (cat_ids[0][0] if cat_ids else 1))
            existing = set()
            try:
                ents = _uapi_req(BASE, tok, "GET", f"/{mod}")
                keymap = {"board": "ads", "load": "loads", "dir": "sites"}
                lst = ents.get(keymap.get(mod, "entries")) or [] if isinstance(ents, dict) else ents
                # пагинация: подмешать остальные страницы
                pages = int(ents.get("pages") or 1) if isinstance(ents, dict) else 1
                for pg in range(2, min(pages, 30) + 1):
                    more = _uapi_req(BASE, tok, "GET", f"/{mod}", {"page": str(pg)})
                    lst += more.get(keymap.get(mod, "entries")) or []
                existing = {str(e.get("title", "")).strip().lower() for e in lst if isinstance(e, dict)}
            except Exception:
                pass
            rep.append(f"[{mod}] категория {cat}, на сайте {len(existing)} записей")
        except Exception as e:
            cat = 1
            existing = set()
            rep.append(f"[{mod}] категория недоступна ({str(e)[:80]}), category=1")
        for p in PRODUCTS_UAPI:
            if only and p["num"] != only:
                continue
            if p["title"].strip().lower() in existing:
                continue
            photo = None
            for cand in (os.path.join(workdir, "photos", f"prod_{p['num']}.png"),
                         os.path.join(workdir, f"prod_{p['num']}.png")):
                if os.path.isfile(cand):
                    photo = cand
                    break
            fields = {"title": p["title"], "category": str(cat),
                      "description": p["short"], "message": p["html"],
                      "message_type": "html", "includehtml_msg": 1, "pending": 0}
            ff = {"board": "cover", "load": "screenshot", "dir": "screenshot"}[mod]
            try:
                j = _uapi_req(BASE, tok, "POST", f"/{mod}", fields,
                              file_field=ff, file_path=photo)
                err = j.get("error") if isinstance(j, dict) else None
                if err:
                    rep.append(f"№{p['num']}[{mod}] ❌ {str(err)[:110]}")
                else:
                    ok_cnt += 1
                    rep.append(f"№{p['num']}[{mod}] ✅{' +фото' if photo else ' (без фото)'}")
            except Exception as e:
                rep.append(f"№{p['num']}[{mod}] FAIL {str(e)[:110]}")
            time.sleep(2)
        time.sleep(1)
    rep.append(f"ГОТОВО: новых записей {ok_cnt}")
    if send_fn:
        for chunk in "\n".join(rep).split("\n"):
            pass
        send_fn("#relay> 🌐 UIAPI:\n" + "\n".join(rep[:12]))
    return rep

# данные для публикации (33–41: SEO-название / краткое / HTML с иконками)
def _h(num, price, title, short, tags):
    return (f"<h3>🎯 {title}</h3><p>{short}</p>"
            f"<p>✅ Только практика, без воды;<br>✅ Формат «под ключ» — открывай и применяй;<br>"
            f"✅ Подходит новичкам — шаги по порядку.</p>"
            f"<p>📌 Формат: цифровой товар (файл для скачивания)<br>"
            f"⚡ Выдача: автоматически сразу после оплаты<br>💰 Цена: {price} ₽</p>"
            f"<p>🔗 Каталог «ГОТОВЫЙ СТАРТ»: <a href=\"{BASE}\">x99999.ru</a> · "
            f"🛒 Купить: <a href=\"{buy_link(num)}\">бот @www5xxx_mk_75_bot</a></p><p>{tags}</p>")

PRODUCTS_UAPI = [{'num': 100, 'price': 550, 'title': 'Как зарабатывать деньги в интернете: AI-контент-менеджер для локального бизнеса. Пошаговый план для новичка', 'short': 'Ищете, как зарабатывать деньги в интернете без опыта и стартового бюджета? AI-контент-менеджер для локального бизнеса: готовый бизнес-план за 550 ₽ — вложения, пошаговый план запуска, доход и риски. Получение через Te…', 'html': '<h3>🎯 Как зарабатывать деньги в интернете: AI-контент-менеджер для локального бизнеса. Пошаговый план для новичка</h3><p>Ищете, как зарабатывать деньги в интернете без опыта и стартового бюджета? AI-контент-менеджер для локального бизнеса: готовый бизнес-план за 550 ₽ — вложения, пошаговый план запуска, доход и риски. Получение через Te…</p><p>✅ Только практика, без воды;<br>✅ Формат «под ключ» — открывай и применяй;<br>✅ Подходит новичкам — шаги по порядку.</p><p>📌 Формат: цифровой товар (файл для скачивания)<br>⚡ Выдача: автоматически сразу после оплаты<br>💰 Цена: 550 ₽</p><p>🔗 Каталог «ГОТОВЫЙ СТАРТ»: <a href="https://x99999.ru">x99999.ru</a> · 🛒 Купить: <a href="https://t.me/www5xxx_mk_75_bot?start=buy_100">бот @www5xxx_mk_75_bot</a></p><p>#бизнес-план #готовый-старт #заработок #своё-дело</p>'}, {'num': 101, 'price': 550, 'title': 'Бизнес с нуля без вложений: Продавец цифровых шаблонов Notion и Canva — практическое руководство 2026', 'short': 'Мечтаете о дополнительном доходе, но боитесь вложить деньги и потерять их? Продавец цифровых шаблонов Notion и Canva: готовый бизнес-план за 550 ₽ — вложения, пошаговый план запуска, доход и риски. Получение через Tel…', 'html': '<h3>🎯 Бизнес с нуля без вложений: Продавец цифровых шаблонов Notion и Canva — практическое руководство 2026</h3><p>Мечтаете о дополнительном доходе, но боитесь вложить деньги и потерять их? Продавец цифровых шаблонов Notion и Canva: готовый бизнес-план за 550 ₽ — вложения, пошаговый план запуска, доход и риски. Получение через Tel…</p><p>✅ Только практика, без воды;<br>✅ Формат «под ключ» — открывай и применяй;<br>✅ Подходит новичкам — шаги по порядку.</p><p>📌 Формат: цифровой товар (файл для скачивания)<br>⚡ Выдача: автоматически сразу после оплаты<br>💰 Цена: 550 ₽</p><p>🔗 Каталог «ГОТОВЫЙ СТАРТ»: <a href="https://x99999.ru">x99999.ru</a> · 🛒 Купить: <a href="https://t.me/www5xxx_mk_75_bot?start=buy_101">бот @www5xxx_mk_75_bot</a></p><p>#бизнес-план #готовый-старт #заработок #своё-дело</p>'}, {'num': 102, 'price': 550, 'title': 'Дополнительный доход каждый месяц: Нишевый микро-блог и партнёрские программы. Готовый бизнес-план', 'short': 'Ищете идею для бизнеса с нуля, которая реально работает в 2026 году? Нишевый микро-блог и партнёрские программы: готовый бизнес-план за 550 ₽ — вложения, пошаговый план запуска, доход и риски. Получение через Telegram…', 'html': '<h3>🎯 Дополнительный доход каждый месяц: Нишевый микро-блог и партнёрские программы. Готовый бизнес-план</h3><p>Ищете идею для бизнеса с нуля, которая реально работает в 2026 году? Нишевый микро-блог и партнёрские программы: готовый бизнес-план за 550 ₽ — вложения, пошаговый план запуска, доход и риски. Получение через Telegram…</p><p>✅ Только практика, без воды;<br>✅ Формат «под ключ» — открывай и применяй;<br>✅ Подходит новичкам — шаги по порядку.</p><p>📌 Формат: цифровой товар (файл для скачивания)<br>⚡ Выдача: автоматически сразу после оплаты<br>💰 Цена: 550 ₽</p><p>🔗 Каталог «ГОТОВЫЙ СТАРТ»: <a href="https://x99999.ru">x99999.ru</a> · 🛒 Купить: <a href="https://t.me/www5xxx_mk_75_bot?start=buy_102">бот @www5xxx_mk_75_bot</a></p><p>#бизнес-план #готовый-старт #заработок #своё-дело</p>'}, {'num': 103, 'price': 550, 'title': 'Подработка или основной доход: Виртуальный ассистент с AI-инструментами — бизнес-план с расчётами', 'short': 'Нужна подработка с понятным планом, а не список «20 идей без деталей»? Виртуальный ассистент с AI-инструментами: готовый бизнес-план за 550 ₽ — вложения, пошаговый план запуска, доход и риски. Получение через Telegram…', 'html': '<h3>🎯 Подработка или основной доход: Виртуальный ассистент с AI-инструментами — бизнес-план с расчётами</h3><p>Нужна подработка с понятным планом, а не список «20 идей без деталей»? Виртуальный ассистент с AI-инструментами: готовый бизнес-план за 550 ₽ — вложения, пошаговый план запуска, доход и риски. Получение через Telegram…</p><p>✅ Только практика, без воды;<br>✅ Формат «под ключ» — открывай и применяй;<br>✅ Подходит новичкам — шаги по порядку.</p><p>📌 Формат: цифровой товар (файл для скачивания)<br>⚡ Выдача: автоматически сразу после оплаты<br>💰 Цена: 550 ₽</p><p>🔗 Каталог «ГОТОВЫЙ СТАРТ»: <a href="https://x99999.ru">x99999.ru</a> · 🛒 Купить: <a href="https://t.me/www5xxx_mk_75_bot?start=buy_103">бот @www5xxx_mk_75_bot</a></p><p>#бизнес-план #готовый-старт #заработок #своё-дело</p>'}, {'num': 104, 'price': 550, 'title': 'Идеи для бизнеса 2026: Онлайн-репетитор по AI-инструментам — готовый план запуска за 14 дней', 'short': 'Хотите своё дело, но не понимаете, сколько денег нужно на старт и когда окупится? Онлайн-репетитор по AI-инструментам: готовый бизнес-план за 550 ₽ — вложения, пошаговый план запуска, доход и риски. Получение через Te…', 'html': '<h3>🎯 Идеи для бизнеса 2026: Онлайн-репетитор по AI-инструментам — готовый план запуска за 14 дней</h3><p>Хотите своё дело, но не понимаете, сколько денег нужно на старт и когда окупится? Онлайн-репетитор по AI-инструментам: готовый бизнес-план за 550 ₽ — вложения, пошаговый план запуска, доход и риски. Получение через Te…</p><p>✅ Только практика, без воды;<br>✅ Формат «под ключ» — открывай и применяй;<br>✅ Подходит новичкам — шаги по порядку.</p><p>📌 Формат: цифровой товар (файл для скачивания)<br>⚡ Выдача: автоматически сразу после оплаты<br>💰 Цена: 550 ₽</p><p>🔗 Каталог «ГОТОВЫЙ СТАРТ»: <a href="https://x99999.ru">x99999.ru</a> · 🛒 Купить: <a href="https://t.me/www5xxx_mk_75_bot?start=buy_104">бот @www5xxx_mk_75_bot</a></p><p>#бизнес-план #готовый-старт #заработок #своё-дело</p>'}, {'num': 105, 'price': 550, 'title': 'Работа на дому: Продавец цифровых продуктов: гайды и чек-листы — бизнес-план: вложения, доход, риски', 'short': 'Хотите понять, как заработать деньги без вложений, но не знаете, с чего начать? Продавец цифровых продуктов: гайды и чек-листы: готовый бизнес-план за 550 ₽ — вложения, пошаговый план запуска, доход и риски. Получение…', 'html': '<h3>🎯 Работа на дому: Продавец цифровых продуктов: гайды и чек-листы — бизнес-план: вложения, доход, риски</h3><p>Хотите понять, как заработать деньги без вложений, но не знаете, с чего начать? Продавец цифровых продуктов: гайды и чек-листы: готовый бизнес-план за 550 ₽ — вложения, пошаговый план запуска, доход и риски. Получение…</p><p>✅ Только практика, без воды;<br>✅ Формат «под ключ» — открывай и применяй;<br>✅ Подходит новичкам — шаги по порядку.</p><p>📌 Формат: цифровой товар (файл для скачивания)<br>⚡ Выдача: автоматически сразу после оплаты<br>💰 Цена: 550 ₽</p><p>🔗 Каталог «ГОТОВЫЙ СТАРТ»: <a href="https://x99999.ru">x99999.ru</a> · 🛒 Купить: <a href="https://t.me/www5xxx_mk_75_bot?start=buy_105">бот @www5xxx_mk_75_bot</a></p><p>#бизнес-план #готовый-старт #заработок #своё-дело</p>'}, {'num': 106, 'price': 550, 'title': 'Пассивный доход и не только: SMM «под ключ» для микробизнеса. Готовый бизнес-план для старта', 'short': 'Ищете, как зарабатывать деньги в интернете без опыта и стартового бюджета? SMM «под ключ» для микробизнеса: готовый бизнес-план за 550 ₽ — вложения, пошаговый план запуска, доход и риски. Получение через Telegram-бот:…', 'html': '<h3>🎯 Пассивный доход и не только: SMM «под ключ» для микробизнеса. Готовый бизнес-план для старта</h3><p>Ищете, как зарабатывать деньги в интернете без опыта и стартового бюджета? SMM «под ключ» для микробизнеса: готовый бизнес-план за 550 ₽ — вложения, пошаговый план запуска, доход и риски. Получение через Telegram-бот:…</p><p>✅ Только практика, без воды;<br>✅ Формат «под ключ» — открывай и применяй;<br>✅ Подходит новичкам — шаги по порядку.</p><p>📌 Формат: цифровой товар (файл для скачивания)<br>⚡ Выдача: автоматически сразу после оплаты<br>💰 Цена: 550 ₽</p><p>🔗 Каталог «ГОТОВЫЙ СТАРТ»: <a href="https://x99999.ru">x99999.ru</a> · 🛒 Купить: <a href="https://t.me/www5xxx_mk_75_bot?start=buy_106">бот @www5xxx_mk_75_bot</a></p><p>#бизнес-план #готовый-старт #заработок #своё-дело</p>'}, {'num': 107, 'price': 550, 'title': 'Малый бизнес с минимальными вложениями: Print-on-Demand дизайнер без склада — план запуска', 'short': 'Мечтаете о дополнительном доходе, но боитесь вложить деньги и потерять их? Print-on-Demand дизайнер без склада: готовый бизнес-план за 550 ₽ — вложения, пошаговый план запуска, доход и риски. Получение через Telegram-…', 'html': '<h3>🎯 Малый бизнес с минимальными вложениями: Print-on-Demand дизайнер без склада — план запуска</h3><p>Мечтаете о дополнительном доходе, но боитесь вложить деньги и потерять их? Print-on-Demand дизайнер без склада: готовый бизнес-план за 550 ₽ — вложения, пошаговый план запуска, доход и риски. Получение через Telegram-…</p><p>✅ Только практика, без воды;<br>✅ Формат «под ключ» — открывай и применяй;<br>✅ Подходит новичкам — шаги по порядку.</p><p>📌 Формат: цифровой товар (файл для скачивания)<br>⚡ Выдача: автоматически сразу после оплаты<br>💰 Цена: 550 ₽</p><p>🔗 Каталог «ГОТОВЫЙ СТАРТ»: <a href="https://x99999.ru">x99999.ru</a> · 🛒 Купить: <a href="https://t.me/www5xxx_mk_75_bot?start=buy_107">бот @www5xxx_mk_75_bot</a></p><p>#бизнес-план #готовый-старт #заработок #своё-дело</p>'}, {'num': 108, 'price': 550, 'title': 'Как заработать первые деньги в 2026: Локальный куратор впечатлений. Бизнес-план для новичков', 'short': 'Ищете идею для бизнеса с нуля, которая реально работает в 2026 году? Локальный куратор впечатлений: готовый бизнес-план за 550 ₽ — вложения, пошаговый план запуска, доход и риски. Получение через Telegram-бот: https:/…', 'html': '<h3>🎯 Как заработать первые деньги в 2026: Локальный куратор впечатлений. Бизнес-план для новичков</h3><p>Ищете идею для бизнеса с нуля, которая реально работает в 2026 году? Локальный куратор впечатлений: готовый бизнес-план за 550 ₽ — вложения, пошаговый план запуска, доход и риски. Получение через Telegram-бот: https:/…</p><p>✅ Только практика, без воды;<br>✅ Формат «под ключ» — открывай и применяй;<br>✅ Подходит новичкам — шаги по порядку.</p><p>📌 Формат: цифровой товар (файл для скачивания)<br>⚡ Выдача: автоматически сразу после оплаты<br>💰 Цена: 550 ₽</p><p>🔗 Каталог «ГОТОВЫЙ СТАРТ»: <a href="https://x99999.ru">x99999.ru</a> · 🛒 Купить: <a href="https://t.me/www5xxx_mk_75_bot?start=buy_108">бот @www5xxx_mk_75_bot</a></p><p>#бизнес-план #готовый-старт #заработок #своё-дело</p>'}, {'num': 109, 'price': 550, 'title': 'Как заработать деньги без вложений в 2026: Аудио-контент: подкасты и голосовые гайды — готовый бизнес-план', 'short': 'Нужна подработка с понятным планом, а не список «20 идей без деталей»? Аудио-контент: подкасты и голосовые гайды: готовый бизнес-план за 550 ₽ — вложения, пошаговый план запуска, доход и риски. Получение через Telegra…', 'html': '<h3>🎯 Как заработать деньги без вложений в 2026: Аудио-контент: подкасты и голосовые гайды — готовый бизнес-план</h3><p>Нужна подработка с понятным планом, а не список «20 идей без деталей»? Аудио-контент: подкасты и голосовые гайды: готовый бизнес-план за 550 ₽ — вложения, пошаговый план запуска, доход и риски. Получение через Telegra…</p><p>✅ Только практика, без воды;<br>✅ Формат «под ключ» — открывай и применяй;<br>✅ Подходит новичкам — шаги по порядку.</p><p>📌 Формат: цифровой товар (файл для скачивания)<br>⚡ Выдача: автоматически сразу после оплаты<br>💰 Цена: 550 ₽</p><p>🔗 Каталог «ГОТОВЫЙ СТАРТ»: <a href="https://x99999.ru">x99999.ru</a> · 🛒 Купить: <a href="https://t.me/www5xxx_mk_75_bot?start=buy_109">бот @www5xxx_mk_75_bot</a></p><p>#бизнес-план #готовый-старт #заработок #своё-дело</p>'}, {'num': 110, 'price': 550, 'title': 'Как зарабатывать деньги в интернете: Тестировщик и оптимизатор сайтов. Пошаговый план для новичка', 'short': 'Хотите своё дело, но не понимаете, сколько денег нужно на старт и когда окупится? Тестировщик и оптимизатор сайтов: готовый бизнес-план за 550 ₽ — вложения, пошаговый план запуска, доход и риски. Получение через Teleg…', 'html': '<h3>🎯 Как зарабатывать деньги в интернете: Тестировщик и оптимизатор сайтов. Пошаговый план для новичка</h3><p>Хотите своё дело, но не понимаете, сколько денег нужно на старт и когда окупится? Тестировщик и оптимизатор сайтов: готовый бизнес-план за 550 ₽ — вложения, пошаговый план запуска, доход и риски. Получение через Teleg…</p><p>✅ Только практика, без воды;<br>✅ Формат «под ключ» — открывай и применяй;<br>✅ Подходит новичкам — шаги по порядку.</p><p>📌 Формат: цифровой товар (файл для скачивания)<br>⚡ Выдача: автоматически сразу после оплаты<br>💰 Цена: 550 ₽</p><p>🔗 Каталог «ГОТОВЫЙ СТАРТ»: <a href="https://x99999.ru">x99999.ru</a> · 🛒 Купить: <a href="https://t.me/www5xxx_mk_75_bot?start=buy_110">бот @www5xxx_mk_75_bot</a></p><p>#бизнес-план #готовый-старт #заработок #своё-дело</p>'}, {'num': 111, 'price': 550, 'title': 'Бизнес с нуля без вложений: Нишевые Telegram-каналы с монетизацией — практическое руководство 2026', 'short': 'Хотите понять, как заработать деньги без вложений, но не знаете, с чего начать? Нишевые Telegram-каналы с монетизацией: готовый бизнес-план за 550 ₽ — вложения, пошаговый план запуска, доход и риски. Получение через T…', 'html': '<h3>🎯 Бизнес с нуля без вложений: Нишевые Telegram-каналы с монетизацией — практическое руководство 2026</h3><p>Хотите понять, как заработать деньги без вложений, но не знаете, с чего начать? Нишевые Telegram-каналы с монетизацией: готовый бизнес-план за 550 ₽ — вложения, пошаговый план запуска, доход и риски. Получение через T…</p><p>✅ Только практика, без воды;<br>✅ Формат «под ключ» — открывай и применяй;<br>✅ Подходит новичкам — шаги по порядку.</p><p>📌 Формат: цифровой товар (файл для скачивания)<br>⚡ Выдача: автоматически сразу после оплаты<br>💰 Цена: 550 ₽</p><p>🔗 Каталог «ГОТОВЫЙ СТАРТ»: <a href="https://x99999.ru">x99999.ru</a> · 🛒 Купить: <a href="https://t.me/www5xxx_mk_75_bot?start=buy_111">бот @www5xxx_mk_75_bot</a></p><p>#бизнес-план #готовый-старт #заработок #своё-дело</p>'}, {'num': 112, 'price': 550, 'title': 'Дополнительный доход каждый месяц: Эксперт по цифровой гигиене. Готовый бизнес-план', 'short': 'Ищете, как зарабатывать деньги в интернете без опыта и стартового бюджета? Эксперт по цифровой гигиене: готовый бизнес-план за 550 ₽ — вложения, пошаговый план запуска, доход и риски. Получение через Telegram-бот: htt…', 'html': '<h3>🎯 Дополнительный доход каждый месяц: Эксперт по цифровой гигиене. Готовый бизнес-план</h3><p>Ищете, как зарабатывать деньги в интернете без опыта и стартового бюджета? Эксперт по цифровой гигиене: готовый бизнес-план за 550 ₽ — вложения, пошаговый план запуска, доход и риски. Получение через Telegram-бот: htt…</p><p>✅ Только практика, без воды;<br>✅ Формат «под ключ» — открывай и применяй;<br>✅ Подходит новичкам — шаги по порядку.</p><p>📌 Формат: цифровой товар (файл для скачивания)<br>⚡ Выдача: автоматически сразу после оплаты<br>💰 Цена: 550 ₽</p><p>🔗 Каталог «ГОТОВЫЙ СТАРТ»: <a href="https://x99999.ru">x99999.ru</a> · 🛒 Купить: <a href="https://t.me/www5xxx_mk_75_bot?start=buy_112">бот @www5xxx_mk_75_bot</a></p><p>#бизнес-план #готовый-старт #заработок #своё-дело</p>'}, {'num': 113, 'price': 550, 'title': 'Подработка или основной доход: Продавец готовых промптов для AI — бизнес-план с расчётами', 'short': 'Мечтаете о дополнительном доходе, но боитесь вложить деньги и потерять их? Продавец готовых промптов для AI: готовый бизнес-план за 550 ₽ — вложения, пошаговый план запуска, доход и риски. Получение через Telegram-бот…', 'html': '<h3>🎯 Подработка или основной доход: Продавец готовых промптов для AI — бизнес-план с расчётами</h3><p>Мечтаете о дополнительном доходе, но боитесь вложить деньги и потерять их? Продавец готовых промптов для AI: готовый бизнес-план за 550 ₽ — вложения, пошаговый план запуска, доход и риски. Получение через Telegram-бот…</p><p>✅ Только практика, без воды;<br>✅ Формат «под ключ» — открывай и применяй;<br>✅ Подходит новичкам — шаги по порядку.</p><p>📌 Формат: цифровой товар (файл для скачивания)<br>⚡ Выдача: автоматически сразу после оплаты<br>💰 Цена: 550 ₽</p><p>🔗 Каталог «ГОТОВЫЙ СТАРТ»: <a href="https://x99999.ru">x99999.ru</a> · 🛒 Купить: <a href="https://t.me/www5xxx_mk_75_bot?start=buy_113">бот @www5xxx_mk_75_bot</a></p><p>#бизнес-план #готовый-старт #заработок #своё-дело</p>'}, {'num': 114, 'price': 550, 'title': 'Идеи для бизнеса 2026: Виртуальный стилист и консультант по образу — готовый план запуска за 14 дней', 'short': 'Ищете идею для бизнеса с нуля, которая реально работает в 2026 году? Виртуальный стилист и консультант по образу: готовый бизнес-план за 550 ₽ — вложения, пошаговый план запуска, доход и риски. Получение через Telegra…', 'html': '<h3>🎯 Идеи для бизнеса 2026: Виртуальный стилист и консультант по образу — готовый план запуска за 14 дней</h3><p>Ищете идею для бизнеса с нуля, которая реально работает в 2026 году? Виртуальный стилист и консультант по образу: готовый бизнес-план за 550 ₽ — вложения, пошаговый план запуска, доход и риски. Получение через Telegra…</p><p>✅ Только практика, без воды;<br>✅ Формат «под ключ» — открывай и применяй;<br>✅ Подходит новичкам — шаги по порядку.</p><p>📌 Формат: цифровой товар (файл для скачивания)<br>⚡ Выдача: автоматически сразу после оплаты<br>💰 Цена: 550 ₽</p><p>🔗 Каталог «ГОТОВЫЙ СТАРТ»: <a href="https://x99999.ru">x99999.ru</a> · 🛒 Купить: <a href="https://t.me/www5xxx_mk_75_bot?start=buy_114">бот @www5xxx_mk_75_bot</a></p><p>#бизнес-план #готовый-старт #заработок #своё-дело</p>'}, {'num': 115, 'price': 550, 'title': 'Работа на дому: Микро-курсы на бесплатных платформах — бизнес-план: вложения, доход, риски', 'short': 'Нужна подработка с понятным планом, а не список «20 идей без деталей»? Микро-курсы на бесплатных платформах: готовый бизнес-план за 550 ₽ — вложения, пошаговый план запуска, доход и риски. Получение через Telegram-бот…', 'html': '<h3>🎯 Работа на дому: Микро-курсы на бесплатных платформах — бизнес-план: вложения, доход, риски</h3><p>Нужна подработка с понятным планом, а не список «20 идей без деталей»? Микро-курсы на бесплатных платформах: готовый бизнес-план за 550 ₽ — вложения, пошаговый план запуска, доход и риски. Получение через Telegram-бот…</p><p>✅ Только практика, без воды;<br>✅ Формат «под ключ» — открывай и применяй;<br>✅ Подходит новичкам — шаги по порядку.</p><p>📌 Формат: цифровой товар (файл для скачивания)<br>⚡ Выдача: автоматически сразу после оплаты<br>💰 Цена: 550 ₽</p><p>🔗 Каталог «ГОТОВЫЙ СТАРТ»: <a href="https://x99999.ru">x99999.ru</a> · 🛒 Купить: <a href="https://t.me/www5xxx_mk_75_bot?start=buy_115">бот @www5xxx_mk_75_bot</a></p><p>#бизнес-план #готовый-старт #заработок #своё-дело</p>'}, {'num': 116, 'price': 550, 'title': 'Пассивный доход и не только: Локальный «решатель задач» через соцсети. Готовый бизнес-план для старта', 'short': 'Хотите своё дело, но не понимаете, сколько денег нужно на старт и когда окупится? Локальный «решатель задач» через соцсети: готовый бизнес-план за 550 ₽ — вложения, пошаговый план запуска, доход и риски. Получение чер…', 'html': '<h3>🎯 Пассивный доход и не только: Локальный «решатель задач» через соцсети. Готовый бизнес-план для старта</h3><p>Хотите своё дело, но не понимаете, сколько денег нужно на старт и когда окупится? Локальный «решатель задач» через соцсети: готовый бизнес-план за 550 ₽ — вложения, пошаговый план запуска, доход и риски. Получение чер…</p><p>✅ Только практика, без воды;<br>✅ Формат «под ключ» — открывай и применяй;<br>✅ Подходит новичкам — шаги по порядку.</p><p>📌 Формат: цифровой товар (файл для скачивания)<br>⚡ Выдача: автоматически сразу после оплаты<br>💰 Цена: 550 ₽</p><p>🔗 Каталог «ГОТОВЫЙ СТАРТ»: <a href="https://x99999.ru">x99999.ru</a> · 🛒 Купить: <a href="https://t.me/www5xxx_mk_75_bot?start=buy_116">бот @www5xxx_mk_75_bot</a></p><p>#бизнес-план #готовый-старт #заработок #своё-дело</p>'}, {'num': 117, 'price': 550, 'title': 'Малый бизнес с минимальными вложениями: UGC-контент для брендов — план запуска', 'short': 'Хотите понять, как заработать деньги без вложений, но не знаете, с чего начать? UGC-контент для брендов: готовый бизнес-план за 550 ₽ — вложения, пошаговый план запуска, доход и риски. Получение через Telegram-бот: ht…', 'html': '<h3>🎯 Малый бизнес с минимальными вложениями: UGC-контент для брендов — план запуска</h3><p>Хотите понять, как заработать деньги без вложений, но не знаете, с чего начать? UGC-контент для брендов: готовый бизнес-план за 550 ₽ — вложения, пошаговый план запуска, доход и риски. Получение через Telegram-бот: ht…</p><p>✅ Только практика, без воды;<br>✅ Формат «под ключ» — открывай и применяй;<br>✅ Подходит новичкам — шаги по порядку.</p><p>📌 Формат: цифровой товар (файл для скачивания)<br>⚡ Выдача: автоматически сразу после оплаты<br>💰 Цена: 550 ₽</p><p>🔗 Каталог «ГОТОВЫЙ СТАРТ»: <a href="https://x99999.ru">x99999.ru</a> · 🛒 Купить: <a href="https://t.me/www5xxx_mk_75_bot?start=buy_117">бот @www5xxx_mk_75_bot</a></p><p>#бизнес-план #готовый-старт #заработок #своё-дело</p>'}, {'num': 118, 'price': 550, 'title': 'Как заработать первые деньги в 2026: Платные нишевые сообщества. Бизнес-план для новичков', 'short': 'Ищете, как зарабатывать деньги в интернете без опыта и стартового бюджета? Платные нишевые сообщества: готовый бизнес-план за 550 ₽ — вложения, пошаговый план запуска, доход и риски. Получение через Telegram-бот: http…', 'html': '<h3>🎯 Как заработать первые деньги в 2026: Платные нишевые сообщества. Бизнес-план для новичков</h3><p>Ищете, как зарабатывать деньги в интернете без опыта и стартового бюджета? Платные нишевые сообщества: готовый бизнес-план за 550 ₽ — вложения, пошаговый план запуска, доход и риски. Получение через Telegram-бот: http…</p><p>✅ Только практика, без воды;<br>✅ Формат «под ключ» — открывай и применяй;<br>✅ Подходит новичкам — шаги по порядку.</p><p>📌 Формат: цифровой товар (файл для скачивания)<br>⚡ Выдача: автоматически сразу после оплаты<br>💰 Цена: 550 ₽</p><p>🔗 Каталог «ГОТОВЫЙ СТАРТ»: <a href="https://x99999.ru">x99999.ru</a> · 🛒 Купить: <a href="https://t.me/www5xxx_mk_75_bot?start=buy_118">бот @www5xxx_mk_75_bot</a></p><p>#бизнес-план #готовый-старт #заработок #своё-дело</p>'}, {'num': 119, 'price': 550, 'title': 'Как заработать деньги без вложений в 2026: Цифровой «второй мозг» как услуга — готовый бизнес-план', 'short': 'Мечтаете о дополнительном доходе, но боитесь вложить деньги и потерять их? Цифровой «второй мозг» как услуга: готовый бизнес-план за 550 ₽ — вложения, пошаговый план запуска, доход и риски. Получение через Telegram-бо…', 'html': '<h3>🎯 Как заработать деньги без вложений в 2026: Цифровой «второй мозг» как услуга — готовый бизнес-план</h3><p>Мечтаете о дополнительном доходе, но боитесь вложить деньги и потерять их? Цифровой «второй мозг» как услуга: готовый бизнес-план за 550 ₽ — вложения, пошаговый план запуска, доход и риски. Получение через Telegram-бо…</p><p>✅ Только практика, без воды;<br>✅ Формат «под ключ» — открывай и применяй;<br>✅ Подходит новичкам — шаги по порядку.</p><p>📌 Формат: цифровой товар (файл для скачивания)<br>⚡ Выдача: автоматически сразу после оплаты<br>💰 Цена: 550 ₽</p><p>🔗 Каталог «ГОТОВЫЙ СТАРТ»: <a href="https://x99999.ru">x99999.ru</a> · 🛒 Купить: <a href="https://t.me/www5xxx_mk_75_bot?start=buy_119">бот @www5xxx_mk_75_bot</a></p><p>#бизнес-план #готовый-старт #заработок #своё-дело</p>'}, {'num': 120, 'price': 800, 'title': 'Как зарабатывать деньги в интернете: Домашняя микрозелень «под заказ». Пошаговый план для новичка', 'short': 'Ищете идею для бизнеса с нуля, которая реально работает в 2026 году? Домашняя микрозелень «под заказ»: готовый бизнес-план за 800 ₽ — вложения, пошаговый план запуска, доход и риски. Получение через Telegram-бот: http…', 'html': '<h3>🎯 Как зарабатывать деньги в интернете: Домашняя микрозелень «под заказ». Пошаговый план для новичка</h3><p>Ищете идею для бизнеса с нуля, которая реально работает в 2026 году? Домашняя микрозелень «под заказ»: готовый бизнес-план за 800 ₽ — вложения, пошаговый план запуска, доход и риски. Получение через Telegram-бот: http…</p><p>✅ Только практика, без воды;<br>✅ Формат «под ключ» — открывай и применяй;<br>✅ Подходит новичкам — шаги по порядку.</p><p>📌 Формат: цифровой товар (файл для скачивания)<br>⚡ Выдача: автоматически сразу после оплаты<br>💰 Цена: 800 ₽</p><p>🔗 Каталог «ГОТОВЫЙ СТАРТ»: <a href="https://x99999.ru">x99999.ru</a> · 🛒 Купить: <a href="https://t.me/www5xxx_mk_75_bot?start=buy_120">бот @www5xxx_mk_75_bot</a></p><p>#бизнес-план #готовый-старт #заработок #своё-дело</p>'}, {'num': 121, 'price': 800, 'title': 'Бизнес с нуля без вложений: Выездной мастер: смартфоны для пожилых — практическое руководство 2026', 'short': 'Нужна подработка с понятным планом, а не список «20 идей без деталей»? Выездной мастер: смартфоны для пожилых: готовый бизнес-план за 800 ₽ — вложения, пошаговый план запуска, доход и риски. Получение через Telegram-б…', 'html': '<h3>🎯 Бизнес с нуля без вложений: Выездной мастер: смартфоны для пожилых — практическое руководство 2026</h3><p>Нужна подработка с понятным планом, а не список «20 идей без деталей»? Выездной мастер: смартфоны для пожилых: готовый бизнес-план за 800 ₽ — вложения, пошаговый план запуска, доход и риски. Получение через Telegram-б…</p><p>✅ Только практика, без воды;<br>✅ Формат «под ключ» — открывай и применяй;<br>✅ Подходит новичкам — шаги по порядку.</p><p>📌 Формат: цифровой товар (файл для скачивания)<br>⚡ Выдача: автоматически сразу после оплаты<br>💰 Цена: 800 ₽</p><p>🔗 Каталог «ГОТОВЫЙ СТАРТ»: <a href="https://x99999.ru">x99999.ru</a> · 🛒 Купить: <a href="https://t.me/www5xxx_mk_75_bot?start=buy_121">бот @www5xxx_mk_75_bot</a></p><p>#бизнес-план #готовый-старт #заработок #своё-дело</p>'}, {'num': 122, 'price': 800, 'title': 'Дополнительный доход каждый месяц: Кастомные Telegram-стикерпаки. Готовый бизнес-план', 'short': 'Хотите своё дело, но не понимаете, сколько денег нужно на старт и когда окупится? Кастомные Telegram-стикерпаки: готовый бизнес-план за 800 ₽ — вложения, пошаговый план запуска, доход и риски. Получение через Telegram…', 'html': '<h3>🎯 Дополнительный доход каждый месяц: Кастомные Telegram-стикерпаки. Готовый бизнес-план</h3><p>Хотите своё дело, но не понимаете, сколько денег нужно на старт и когда окупится? Кастомные Telegram-стикерпаки: готовый бизнес-план за 800 ₽ — вложения, пошаговый план запуска, доход и риски. Получение через Telegram…</p><p>✅ Только практика, без воды;<br>✅ Формат «под ключ» — открывай и применяй;<br>✅ Подходит новичкам — шаги по порядку.</p><p>📌 Формат: цифровой товар (файл для скачивания)<br>⚡ Выдача: автоматически сразу после оплаты<br>💰 Цена: 800 ₽</p><p>🔗 Каталог «ГОТОВЫЙ СТАРТ»: <a href="https://x99999.ru">x99999.ru</a> · 🛒 Купить: <a href="https://t.me/www5xxx_mk_75_bot?start=buy_122">бот @www5xxx_mk_75_bot</a></p><p>#бизнес-план #готовый-старт #заработок #своё-дело</p>'}, {'num': 123, 'price': 800, 'title': 'Подработка или основной доход: Мини-производство свечей — бизнес-план с расчётами', 'short': 'Хотите понять, как заработать деньги без вложений, но не знаете, с чего начать? Мини-производство свечей: готовый бизнес-план за 800 ₽ — вложения, пошаговый план запуска, доход и риски. Получение через Telegram-бот: h…', 'html': '<h3>🎯 Подработка или основной доход: Мини-производство свечей — бизнес-план с расчётами</h3><p>Хотите понять, как заработать деньги без вложений, но не знаете, с чего начать? Мини-производство свечей: готовый бизнес-план за 800 ₽ — вложения, пошаговый план запуска, доход и риски. Получение через Telegram-бот: h…</p><p>✅ Только практика, без воды;<br>✅ Формат «под ключ» — открывай и применяй;<br>✅ Подходит новичкам — шаги по порядку.</p><p>📌 Формат: цифровой товар (файл для скачивания)<br>⚡ Выдача: автоматически сразу после оплаты<br>💰 Цена: 800 ₽</p><p>🔗 Каталог «ГОТОВЫЙ СТАРТ»: <a href="https://x99999.ru">x99999.ru</a> · 🛒 Купить: <a href="https://t.me/www5xxx_mk_75_bot?start=buy_123">бот @www5xxx_mk_75_bot</a></p><p>#бизнес-план #готовый-старт #заработок #своё-дело</p>'}, {'num': 124, 'price': 800, 'title': 'Идеи для бизнеса 2026: Сервис «Подарок под ключ» — готовый план запуска за 14 дней', 'short': 'Ищете, как зарабатывать деньги в интернете без опыта и стартового бюджета? Сервис «Подарок под ключ»: готовый бизнес-план за 800 ₽ — вложения, пошаговый план запуска, доход и риски. Получение через Telegram-бот: https…', 'html': '<h3>🎯 Идеи для бизнеса 2026: Сервис «Подарок под ключ» — готовый план запуска за 14 дней</h3><p>Ищете, как зарабатывать деньги в интернете без опыта и стартового бюджета? Сервис «Подарок под ключ»: готовый бизнес-план за 800 ₽ — вложения, пошаговый план запуска, доход и риски. Получение через Telegram-бот: https…</p><p>✅ Только практика, без воды;<br>✅ Формат «под ключ» — открывай и применяй;<br>✅ Подходит новичкам — шаги по порядку.</p><p>📌 Формат: цифровой товар (файл для скачивания)<br>⚡ Выдача: автоматически сразу после оплаты<br>💰 Цена: 800 ₽</p><p>🔗 Каталог «ГОТОВЫЙ СТАРТ»: <a href="https://x99999.ru">x99999.ru</a> · 🛒 Купить: <a href="https://t.me/www5xxx_mk_75_bot?start=buy_124">бот @www5xxx_mk_75_bot</a></p><p>#бизнес-план #готовый-старт #заработок #своё-дело</p>'}, {'num': 125, 'price': 800, 'title': 'Работа на дому: Звуковые пакеты: ASMR, фокус, сон — бизнес-план: вложения, доход, риски', 'short': 'Мечтаете о дополнительном доходе, но боитесь вложить деньги и потерять их? Звуковые пакеты: ASMR, фокус, сон: готовый бизнес-план за 800 ₽ — вложения, пошаговый план запуска, доход и риски. Получение через Telegram-бо…', 'html': '<h3>🎯 Работа на дому: Звуковые пакеты: ASMR, фокус, сон — бизнес-план: вложения, доход, риски</h3><p>Мечтаете о дополнительном доходе, но боитесь вложить деньги и потерять их? Звуковые пакеты: ASMR, фокус, сон: готовый бизнес-план за 800 ₽ — вложения, пошаговый план запуска, доход и риски. Получение через Telegram-бо…</p><p>✅ Только практика, без воды;<br>✅ Формат «под ключ» — открывай и применяй;<br>✅ Подходит новичкам — шаги по порядку.</p><p>📌 Формат: цифровой товар (файл для скачивания)<br>⚡ Выдача: автоматически сразу после оплаты<br>💰 Цена: 800 ₽</p><p>🔗 Каталог «ГОТОВЫЙ СТАРТ»: <a href="https://x99999.ru">x99999.ru</a> · 🛒 Купить: <a href="https://t.me/www5xxx_mk_75_bot?start=buy_125">бот @www5xxx_mk_75_bot</a></p><p>#бизнес-план #готовый-старт #заработок #своё-дело</p>'}, {'num': 126, 'price': 800, 'title': 'Пассивный доход и не только: Выездная мини-фотосессия «1 час — 15 фото». Готовый бизнес-план для старта', 'short': 'Ищете идею для бизнеса с нуля, которая реально работает в 2026 году? Выездная мини-фотосессия «1 час — 15 фото»: готовый бизнес-план за 800 ₽ — вложения, пошаговый план запуска, доход и риски. Получение через Telegram…', 'html': '<h3>🎯 Пассивный доход и не только: Выездная мини-фотосессия «1 час — 15 фото». Готовый бизнес-план для старта</h3><p>Ищете идею для бизнеса с нуля, которая реально работает в 2026 году? Выездная мини-фотосессия «1 час — 15 фото»: готовый бизнес-план за 800 ₽ — вложения, пошаговый план запуска, доход и риски. Получение через Telegram…</p><p>✅ Только практика, без воды;<br>✅ Формат «под ключ» — открывай и применяй;<br>✅ Подходит новичкам — шаги по порядку.</p><p>📌 Формат: цифровой товар (файл для скачивания)<br>⚡ Выдача: автоматически сразу после оплаты<br>💰 Цена: 800 ₽</p><p>🔗 Каталог «ГОТОВЫЙ СТАРТ»: <a href="https://x99999.ru">x99999.ru</a> · 🛒 Купить: <a href="https://t.me/www5xxx_mk_75_bot?start=buy_126">бот @www5xxx_mk_75_bot</a></p><p>#бизнес-план #готовый-старт #заработок #своё-дело</p>'}, {'num': 127, 'price': 800, 'title': 'Малый бизнес с минимальными вложениями: Ремонт и кастомизация наушников — план запуска', 'short': 'Готовый план на 30 дней, чтобы превратить вечерние ссоры в спокойные ритуалы с чек-листами и мотивацией для ребёнка.', 'html': '<h3>🎯 Малый бизнес с минимальными вложениями: Ремонт и кастомизация наушников — план запуска</h3><p>Готовый план на 30 дней, чтобы превратить вечерние ссоры в спокойные ритуалы с чек-листами и мотивацией для ребёнка.</p><p>✅ Только практика, без воды;<br>✅ Формат «под ключ» — открывай и применяй;<br>✅ Подходит новичкам — шаги по порядку.</p><p>📌 Формат: цифровой товар (файл для скачивания)<br>⚡ Выдача: автоматически сразу после оплаты<br>💰 Цена: 800 ₽</p><p>🔗 Каталог «ГОТОВЫЙ СТАРТ»: <a href="https://x99999.ru">x99999.ru</a> · 🛒 Купить: <a href="https://t.me/www5xxx_mk_75_bot?start=buy_127">бот @www5xxx_mk_75_bot</a></p><p>#бизнес-план #готовый-старт #заработок #своё-дело</p>'}, {'num': 128, 'price': 800, 'title': 'Как заработать первые деньги в 2026: Онлайн-куратор гардероба «сезонная капсула». Бизнес-план для новичков', 'short': 'Сборник проверенных промптов для ChatGPT, чтобы генерировать тексты в разы быстрее. Решаем проблему бесполезных ответов нейросети.', 'html': '<h3>🎯 Как заработать первые деньги в 2026: Онлайн-куратор гардероба «сезонная капсула». Бизнес-план для новичков</h3><p>Сборник проверенных промптов для ChatGPT, чтобы генерировать тексты в разы быстрее. Решаем проблему бесполезных ответов нейросети.</p><p>✅ Только практика, без воды;<br>✅ Формат «под ключ» — открывай и применяй;<br>✅ Подходит новичкам — шаги по порядку.</p><p>📌 Формат: цифровой товар (файл для скачивания)<br>⚡ Выдача: автоматически сразу после оплаты<br>💰 Цена: 800 ₽</p><p>🔗 Каталог «ГОТОВЫЙ СТАРТ»: <a href="https://x99999.ru">x99999.ru</a> · 🛒 Купить: <a href="https://t.me/www5xxx_mk_75_bot?start=buy_128">бот @www5xxx_mk_75_bot</a></p><p>#бизнес-план #готовый-старт #заработок #своё-дело</p>'}, {'num': 129, 'price': 800, 'title': 'Как заработать деньги без вложений в 2026: Домашняя грибная мини-ферма — готовый бизнес-план', 'short': 'Пошаговый чек-лист для легального старта самозанятости. От регистрации до первой продажи без лишних сложностей.', 'html': '<h3>🎯 Как заработать деньги без вложений в 2026: Домашняя грибная мини-ферма — готовый бизнес-план</h3><p>Пошаговый чек-лист для легального старта самозанятости. От регистрации до первой продажи без лишних сложностей.</p><p>✅ Только практика, без воды;<br>✅ Формат «под ключ» — открывай и применяй;<br>✅ Подходит новичкам — шаги по порядку.</p><p>📌 Формат: цифровой товар (файл для скачивания)<br>⚡ Выдача: автоматически сразу после оплаты<br>💰 Цена: 800 ₽</p><p>🔗 Каталог «ГОТОВЫЙ СТАРТ»: <a href="https://x99999.ru">x99999.ru</a> · 🛒 Купить: <a href="https://t.me/www5xxx_mk_75_bot?start=buy_129">бот @www5xxx_mk_75_bot</a></p><p>#бизнес-план #готовый-старт #заработок #своё-дело</p>'}, {'num': 130, 'price': 800, 'title': 'Как зарабатывать деньги в интернете: AR-фильтры и маски для соцсетей. Пошаговый план для новичка', 'short': 'Чек-лист по подготовке ребёнка к школе за 30 дней. Список покупок, развивающие игры и психологическая адаптация.', 'html': '<h3>🎯 Как зарабатывать деньги в интернете: AR-фильтры и маски для соцсетей. Пошаговый план для новичка</h3><p>Чек-лист по подготовке ребёнка к школе за 30 дней. Список покупок, развивающие игры и психологическая адаптация.</p><p>✅ Только практика, без воды;<br>✅ Формат «под ключ» — открывай и применяй;<br>✅ Подходит новичкам — шаги по порядку.</p><p>📌 Формат: цифровой товар (файл для скачивания)<br>⚡ Выдача: автоматически сразу после оплаты<br>💰 Цена: 800 ₽</p><p>🔗 Каталог «ГОТОВЫЙ СТАРТ»: <a href="https://x99999.ru">x99999.ru</a> · 🛒 Купить: <a href="https://t.me/www5xxx_mk_75_bot?start=buy_130">бот @www5xxx_mk_75_bot</a></p><p>#бизнес-план #готовый-старт #заработок #своё-дело</p>'}, {'num': 131, 'price': 800, 'title': 'Бизнес с нуля без вложений: Сервис «Цифровой порядок для родителей» — практическое руководство 2026', 'short': 'Готовые фразы и диалоги для уверенного общения за границей. Решите проблему языкового барьера перед поездкой.', 'html': '<h3>🎯 Бизнес с нуля без вложений: Сервис «Цифровой порядок для родителей» — практическое руководство 2026</h3><p>Готовые фразы и диалоги для уверенного общения за границей. Решите проблему языкового барьера перед поездкой.</p><p>✅ Только практика, без воды;<br>✅ Формат «под ключ» — открывай и применяй;<br>✅ Подходит новичкам — шаги по порядку.</p><p>📌 Формат: цифровой товар (файл для скачивания)<br>⚡ Выдача: автоматически сразу после оплаты<br>💰 Цена: 800 ₽</p><p>🔗 Каталог «ГОТОВЫЙ СТАРТ»: <a href="https://x99999.ru">x99999.ru</a> · 🛒 Купить: <a href="https://t.me/www5xxx_mk_75_bot?start=buy_131">бот @www5xxx_mk_75_bot</a></p><p>#бизнес-план #готовый-старт #заработок #своё-дело</p>'}, {'num': 132, 'price': 800, 'title': 'Дополнительный доход каждый месяц: Термонаклейки и принты на заказ. Готовый бизнес-план', 'short': 'Простые и готовые шаблоны для объявлений и переписки на Авито и Юле. Помогают новичкам сделать первые продажи без лишних сложностей.', 'html': '<h3>🎯 Дополнительный доход каждый месяц: Термонаклейки и принты на заказ. Готовый бизнес-план</h3><p>Простые и готовые шаблоны для объявлений и переписки на Авито и Юле. Помогают новичкам сделать первые продажи без лишних сложностей.</p><p>✅ Только практика, без воды;<br>✅ Формат «под ключ» — открывай и применяй;<br>✅ Подходит новичкам — шаги по порядку.</p><p>📌 Формат: цифровой товар (файл для скачивания)<br>⚡ Выдача: автоматически сразу после оплаты<br>💰 Цена: 800 ₽</p><p>🔗 Каталог «ГОТОВЫЙ СТАРТ»: <a href="https://x99999.ru">x99999.ru</a> · 🛒 Купить: <a href="https://t.me/www5xxx_mk_75_bot?start=buy_132">бот @www5xxx_mk_75_bot</a></p><p>#бизнес-план #готовый-старт #заработок #своё-дело</p>'}, {'num': 133, 'price': 800, 'title': 'Подработка или основной доход: Куратор «тихих» мест города — бизнес-план с расчётами', 'short': 'Библиотека промптов для копирайтеров и маркетологов. 50+ готовых шаблонов, чтобы быстро получать качественные тексты от нейросети.', 'html': '<h3>🎯 Подработка или основной доход: Куратор «тихих» мест города — бизнес-план с расчётами</h3><p>Библиотека промптов для копирайтеров и маркетологов. 50+ готовых шаблонов, чтобы быстро получать качественные тексты от нейросети.</p><p>✅ Только практика, без воды;<br>✅ Формат «под ключ» — открывай и применяй;<br>✅ Подходит новичкам — шаги по порядку.</p><p>📌 Формат: цифровой товар (файл для скачивания)<br>⚡ Выдача: автоматически сразу после оплаты<br>💰 Цена: 800 ₽</p><p>🔗 Каталог «ГОТОВЫЙ СТАРТ»: <a href="https://x99999.ru">x99999.ru</a> · 🛒 Купить: <a href="https://t.me/www5xxx_mk_75_bot?start=buy_133">бот @www5xxx_mk_75_bot</a></p><p>#бизнес-план #готовый-старт #заработок #своё-дело</p>'}, {'num': 134, 'price': 800, 'title': 'Идеи для бизнеса 2026: Наборы для рукоделия (craft kits) — готовый план запуска за 14 дней', 'short': 'Практическая шпаргалка для уверенного общения в путешествии по России.', 'html': '<h3>🎯 Идеи для бизнеса 2026: Наборы для рукоделия (craft kits) — готовый план запуска за 14 дней</h3><p>Практическая шпаргалка для уверенного общения в путешествии по России.</p><p>✅ Только практика, без воды;<br>✅ Формат «под ключ» — открывай и применяй;<br>✅ Подходит новичкам — шаги по порядку.</p><p>📌 Формат: цифровой товар (файл для скачивания)<br>⚡ Выдача: автоматически сразу после оплаты<br>💰 Цена: 800 ₽</p><p>🔗 Каталог «ГОТОВЫЙ СТАРТ»: <a href="https://x99999.ru">x99999.ru</a> · 🛒 Купить: <a href="https://t.me/www5xxx_mk_75_bot?start=buy_134">бот @www5xxx_mk_75_bot</a></p><p>#бизнес-план #готовый-старт #заработок #своё-дело</p>'}, {'num': 135, 'price': 800, 'title': 'Работа на дому: Ассистент по выбору гаджетов — бизнес-план: вложения, доход, риски', 'short': 'Четкий 6-месячный план подготовки к ЕГЭ с графиком, ресурсами и советами для родителей.', 'html': '<h3>🎯 Работа на дому: Ассистент по выбору гаджетов — бизнес-план: вложения, доход, риски</h3><p>Четкий 6-месячный план подготовки к ЕГЭ с графиком, ресурсами и советами для родителей.</p><p>✅ Только практика, без воды;<br>✅ Формат «под ключ» — открывай и применяй;<br>✅ Подходит новичкам — шаги по порядку.</p><p>📌 Формат: цифровой товар (файл для скачивания)<br>⚡ Выдача: автоматически сразу после оплаты<br>💰 Цена: 800 ₽</p><p>🔗 Каталог «ГОТОВЫЙ СТАРТ»: <a href="https://x99999.ru">x99999.ru</a> · 🛒 Купить: <a href="https://t.me/www5xxx_mk_75_bot?start=buy_135">бот @www5xxx_mk_75_bot</a></p><p>#бизнес-план #готовый-старт #заработок #своё-дело</p>'}, {'num': 136, 'price': 800, 'title': 'Пассивный доход и не только: Мини-сервис «Чистый воздух». Готовый бизнес-план для старта', 'short': 'Практический планер на 30 дней с 15-минутными домашними тренировками для тех, кто мечтает о движении, но не знает, с чего начать.', 'html': '<h3>🎯 Пассивный доход и не только: Мини-сервис «Чистый воздух». Готовый бизнес-план для старта</h3><p>Практический планер на 30 дней с 15-минутными домашними тренировками для тех, кто мечтает о движении, но не знает, с чего начать.</p><p>✅ Только практика, без воды;<br>✅ Формат «под ключ» — открывай и применяй;<br>✅ Подходит новичкам — шаги по порядку.</p><p>📌 Формат: цифровой товар (файл для скачивания)<br>⚡ Выдача: автоматически сразу после оплаты<br>💰 Цена: 800 ₽</p><p>🔗 Каталог «ГОТОВЫЙ СТАРТ»: <a href="https://x99999.ru">x99999.ru</a> · 🛒 Купить: <a href="https://t.me/www5xxx_mk_75_bot?start=buy_136">бот @www5xxx_mk_75_bot</a></p><p>#бизнес-план #готовый-старт #заработок #своё-дело</p>'}, {'num': 137, 'price': 800, 'title': 'Малый бизнес с минимальными вложениями: Нишевые плейлисты и mood-boards — план запуска', 'short': 'Практический гайд с 7 сбалансированными рецептами и списками покупок, чтобы разнообразить ваше питание без стресса и больших затрат.', 'html': '<h3>🎯 Малый бизнес с минимальными вложениями: Нишевые плейлисты и mood-boards — план запуска</h3><p>Практический гайд с 7 сбалансированными рецептами и списками покупок, чтобы разнообразить ваше питание без стресса и больших затрат.</p><p>✅ Только практика, без воды;<br>✅ Формат «под ключ» — открывай и применяй;<br>✅ Подходит новичкам — шаги по порядку.</p><p>📌 Формат: цифровой товар (файл для скачивания)<br>⚡ Выдача: автоматически сразу после оплаты<br>💰 Цена: 800 ₽</p><p>🔗 Каталог «ГОТОВЫЙ СТАРТ»: <a href="https://x99999.ru">x99999.ru</a> · 🛒 Купить: <a href="https://t.me/www5xxx_mk_75_bot?start=buy_137">бот @www5xxx_mk_75_bot</a></p><p>#бизнес-план #готовый-старт #заработок #своё-дело</p>'}, {'num': 138, 'price': 800, 'title': 'Как заработать первые деньги в 2026: Выездной мастер: сборка мебели и ремонт. Бизнес-план для новичков', 'short': 'Простой и понятный план домашних тренировок для начинающих на 30 дней. Включает упражнения, трекер прогресса и советы по питанию.', 'html': '<h3>🎯 Как заработать первые деньги в 2026: Выездной мастер: сборка мебели и ремонт. Бизнес-план для новичков</h3><p>Простой и понятный план домашних тренировок для начинающих на 30 дней. Включает упражнения, трекер прогресса и советы по питанию.</p><p>✅ Только практика, без воды;<br>✅ Формат «под ключ» — открывай и применяй;<br>✅ Подходит новичкам — шаги по порядку.</p><p>📌 Формат: цифровой товар (файл для скачивания)<br>⚡ Выдача: автоматически сразу после оплаты<br>💰 Цена: 800 ₽</p><p>🔗 Каталог «ГОТОВЫЙ СТАРТ»: <a href="https://x99999.ru">x99999.ru</a> · 🛒 Купить: <a href="https://t.me/www5xxx_mk_75_bot?start=buy_138">бот @www5xxx_mk_75_bot</a></p><p>#бизнес-план #готовый-старт #заработок #своё-дело</p>'}, {'num': 139, 'price': 800, 'title': 'Как заработать деньги без вложений в 2026: Эко-мешочки и многоразовая упаковка — готовый бизнес-план', 'short': 'Практическое руководство для владельцев дач в Приморье. Узнайте, как правильно подготовить участок, подобрать растения и обустроить комфортный быт.', 'html': '<h3>🎯 Как заработать деньги без вложений в 2026: Эко-мешочки и многоразовая упаковка — готовый бизнес-план</h3><p>Практическое руководство для владельцев дач в Приморье. Узнайте, как правильно подготовить участок, подобрать растения и обустроить комфортный быт.</p><p>✅ Только практика, без воды;<br>✅ Формат «под ключ» — открывай и применяй;<br>✅ Подходит новичкам — шаги по порядку.</p><p>📌 Формат: цифровой товар (файл для скачивания)<br>⚡ Выдача: автоматически сразу после оплаты<br>💰 Цена: 800 ₽</p><p>🔗 Каталог «ГОТОВЫЙ СТАРТ»: <a href="https://x99999.ru">x99999.ru</a> · 🛒 Купить: <a href="https://t.me/www5xxx_mk_75_bot?start=buy_139">бот @www5xxx_mk_75_bot</a></p><p>#бизнес-план #готовый-старт #заработок #своё-дело</p>'}, {'num': 140, 'price': 2800, 'title': 'Мега-пакет: все 40 бизнес-планов ГОТОВЫЙ СТАРТ одним файлом', 'short': 'Пошаговое руководство по подготовке дома к холодам. Узнайте, как утеплить стены, проверить трубы и создать комфортный микроклимат без лишних затрат.', 'html': '<h3>🎯 Мега-пакет: все 40 бизнес-планов ГОТОВЫЙ СТАРТ одним файлом</h3><p>Пошаговое руководство по подготовке дома к холодам. Узнайте, как утеплить стены, проверить трубы и создать комфортный микроклимат без лишних затрат.</p><p>✅ Только практика, без воды;<br>✅ Формат «под ключ» — открывай и применяй;<br>✅ Подходит новичкам — шаги по порядку.</p><p>📌 Формат: цифровой товар (файл для скачивания)<br>⚡ Выдача: автоматически сразу после оплаты<br>💰 Цена: 2800 ₽</p><p>🔗 Каталог «ГОТОВЫЙ СТАРТ»: <a href="https://x99999.ru">x99999.ru</a> · 🛒 Купить: <a href="https://t.me/www5xxx_mk_75_bot?start=buy_140">бот @www5xxx_mk_75_bot</a></p><p>#бизнес-план #готовый-старт #заработок #своё-дело</p>'}]

def shop_start(send_fn=None, workdir=None, tg2_token=None):
    """Запуск консультантов (идемпотентно)."""
    _stop["vk"] = False
    _stop["tg2"] = False
    tok = ""
    if workdir:
        try:
            tok = open(os.path.join(workdir, "vk_token"), encoding="utf-8").read().strip()
        except Exception:
            tok = ""
    if not tg2_token and workdir:
        # v19.4.11: токен TG-консультанта берём из файла — кнопка работает без чата
        try:
            tg2_token = open(os.path.join(workdir, "tg_token2"),
                             encoding="utf-8").read().strip()
        except Exception:
            tg2_token = ""
    rep = []
    if tok and not _threads_started["vk"]:
        threading.Thread(target=vk_longpoll_loop, args=(tok, send_fn), daemon=True).start()
        rep.append("VK-консультант: ✅")
    elif _threads_started["vk"]:
        rep.append("VK-консультант: уже работает")
    else:
        rep.append("VK-консультант: нет токена (нужен #relay VKSET <ключ>)")
    if tg2_token and not _threads_started["tg2"]:
        threading.Thread(target=tg2_loop, args=(tg2_token, send_fn), daemon=True).start()
        rep.append("TG-консультант @x99999_mk_ai_75_bot: ✅")
    elif _threads_started["tg2"]:
        rep.append("TG-консультант: уже работает")
    else:
        rep.append("TG-консультант: нет токена (положи файл relay_work/tg_token2 или пришли командой #relay SHOPAI <токен>)")
    if send_fn:
        send_fn("#relay> 💬 SHOPAI: " + " · ".join(rep))
    return rep

def shop_stop():
    _stop["vk"] = _stop["tg2"] = True
    _threads_started["vk"] = _threads_started["tg2"] = False
    return "#relay> ⏹ SHOPAI: консультанты остановлены"
