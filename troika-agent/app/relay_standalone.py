# -*- coding: utf-8 -*-
"""ТРОЙКА · Автономный релей публикаций v2.0 — конвейер РЕКЛАМЩИКА внутри программы.

Конвейер: СКАУТ → ВЕРИФИКАТОР → ФАБРИКА → РЕКЛАМЩИК → АДМИНИСТРАТОР
  СКАУТ       — УНИВЕРСАЛЬНЫЙ: сканирует поисковики (Bing/Mojeek/Mail.ru/Яндекс/
                DDG-lite/Yahoo — перебирает, пока не наберёт кандидатов) и каталог
                досок doski.ru; берёт в работу ЛЮБЫЕ сайты, где можно публиковать
                объявления (доски, каталоги, порталы — как x99999.ru), а не только
                специализированные доски. Ведёт реестр площадок.
  ВЕРИФИКАТОР — заходит на каждый найденный сайт, ищет форму «добавить объявление»,
                определяет движок (uCoz/Osclass/WordPress/Joomla/DLE), проверяет
                разрешены ли ссылки и есть ли капча.
  ФАБРИКА     — собирает уникальный текст объявления под каждую пару «сайт×товар»
                из реальных полей tasks.json (заголовок/крючок/текст/цена/ссылка).
  РЕКЛАМЩИК   — регистрируется на площадке (если можно без подтверждения почты),
                заполняет форму объявления, прикрепляет фото gaid_NN.jpg (multipart),
                публикует и запоминает URL объявления.
  АДМИНИСТРАТОР — лимиты на день, стоп-лист, капчи выносит админу (никогда не
                обходятся), отчёты в канал, автопилот по расписанию.

Команды канала (пишутся в канал продаж, начинаются с "#relay "):
  #relay PING                 — проверка связи (ответ "#relay> PONG")
  #relay NETTEST              — доступность сайта с этого сервера
  #relay T64 <n>/<всего> <куски-base64> — приём tasks.json частями
  #relay IMG <num>            — (в подписи фото) принять фото товара №num
  #relay RUN [board|load|dir] [от] [до] — разместить товары на x99999.ru (готовое пропускается)
  #relay APISET <токен>       — v17: ключ uAPI (Сайт -> uAPI) -> публикация без входа/капч
  #relay APISTATUS            — v17: проверка API-эндпоинтов
  #relay DUMP                 — v17: выслать tasks.json/results.json в личку
  #relay VERIFY               — проверить размещённые страницы x99999.ru (как в v1)
  #relay SITESTATUS           — сколько товаров на сайте в board/load/dir
  #relay SITEPROBE            — диагностика входа на сайт (ответ в личку админа)
  (v16: вся техпереписка релея — в личку админа; канал магазина молчит)
  #relay COOKIE …            — v16.2: куки из браузера → вход без пароля
  #relay AUTH логин|пароль   — v16.2: записать пары входа (site_auth.json)
  #relay CODE <что> <код>     — ответ на капчу: <что> = board/load/dir ИЛИ dom:<домен>
  #relay STOP                 — остановить текущую задачу
  --- новые v2 ---
  #relay SCOUT                — цикл разведки: поисковики → новые площадки → проверка
  #relay TRENDS               — v19: тренды России → темы для Фабрики (MAKE подхватит)
  #relay SITES                — реестр площадок со статусами
  #relay FACTORY              — показать образцы сгенерированных текстов (3 шт.)
  #relay GOODS               — список товаров из tasks.json (номера и названия)
  #relay ADV [от] [до]        — цикл рекламщика на готовых площадках
  #relay ADVONE <домен> <№>   — пробное размещение одного товара на одной площадке
  #relay ADDSITE <url> …     — добавить доску(и) в реестр вручную и проверить (до 5)
  #relay STATE                — полный статус: площадки, аккаунты, лимиты, итоги
  #relay LIMIT <на_сайт> <всего> — лимиты публикаций в день
  #relay LIMITPRD <n>        — сколько планов в день делает автопилот фабрики
  #relay EMAIL <адрес>       — почта для регистраций (dot-alias под каждый домен)
  #relay PHONE <номер>       — телефон для полей «телефон» на досках (по умолчанию задан)
  #relay SKIP <домен>         — добавить домен в стоп-лист (никогда не трогаем)
  #relay ALLOW <домен>        — убрать из стоп-листа и вернуть в работу
  #relay AUTO ON|OFF          — автопилот: SCOUT раз в 4 ч, ADV раз в 2 ч
  #relay VKDAILY [ч] [шт]     — v19.1: VK-работник, новинки на стену VK (12 2)
  #relay VKPAGE               — v19.2: оформить VK-сообщество и заполнить Маркет
  #relay HELP                 — список команд

Безопасность: капчи не обходятся никогда; лимиты публикаций по умолчанию 2/сайт
в день и 12/день всего; паузы между публикациями 20–40 с; реклама только
собственных товаров магазина, тексты честные (из tasks.json).
"""
import base64
import hashlib
import html as htmllib
import json
import os
import random
import re
import threading
import time
import traceback
import urllib.parse
import zipfile

import requests

try:
    import shop_ai
except Exception:
    shop_ai = None

TOKEN = "9195823571:AAE5Ayc3x-sxwC4b90deLCuK0Ukkg21GXAM"
CHANNEL = "@poleznye_gaidy"
_OUTBOX = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                       "..", "relay_work", "outbox.json")
_outbox_lock = threading.Lock()
_poll_busy = threading.Lock()
_post_lock = threading.Lock()   # v15: команды приходят и из tgbot, и из скрейпа — нужен мьютекс
_CMD_SEEN = {}   # v19.4.18: дедуп тяжёлых команд (tgbot-мост + скрейп давали двойные «ГОТОВО»)
_HEAVY_CMDS = {"run", "api", "make", "fixlinks", "verify", "pdf", "shopsync",
               "sync", "seed", "vitall", "vitrina", "uapi", "scout", "adv",
               "trends", "vk", "fill", "content", "master", "vkpage"}
BASE = "https://x99999.ru"
SITE_USER = "z6857392"
SITE_PASS = "UcQ18KHn6a"
WORK = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "relay_work")
os.makedirs(WORK, exist_ok=True)

_lock = threading.Lock()
_abort = threading.Event()
_code_wait = {}      # section|dom:domain -> threading.Event
_codes = {}          # section|dom:domain -> код капчи
_t64_parts = {}      # n/total -> список частей
_last_id = 0
_auto = {"scout": 0.0, "adv": 0.0, "trends": 0.0, "vk": 0.0,
         "poll_errs": 0, "day": ""}   # время последних автозапусков (v19.1 + watchdog)
UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/126.0",
      "Accept-Language": "ru-RU,ru;q=0.9",
      "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8"}


# ---------------- v19.4.6: ПУЛЬТ (личка бота-пульта) ----------------
# Команды теперь работают и в личке бота: кнопки-клавиатура или текст
# («ОТЧЁТ», «/report», «#relay REPORT …»). Ответ уходит туда, откуда пришла
# команда: из лички — в личку, из канала — в канал (как раньше).
_PULT_FILE = os.path.join(WORK, "pult_admin.json")
_PULT_CHAT = {"id": None}   # чат для ответов (личка пульта)
_PULT_ROWS = [
    ["📊 ОТЧЁТ", "⚙️ СОСТОЯНИЕ"],
    ["🖥 САЙТ", "📌 ПЛОЩАДКИ", "🌐 РЕСУРСЫ"],
    ["🛍 ТОВАРЫ", "📣 VK", "🛰 СКАУТ"],
    ["💬 КОНСУЛЬТАНТЫ", "🏪 ВИТРИНА", "🚀 АВТОПИЛОТ"],
    ["📣 КАНАЛ", "🏪 МАГАЗИН БОТ", "🛍 СИНК"],
    ["❓ КОМАНДЫ", "⏹ СТОП"],
]
_PULT_BTN2CMD = {
    "ОТЧЁТ": "report", "ОТЧЕТ": "report", "REPORT": "report",
    "СОСТОЯНИЕ": "state", "СТАТУС": "state", "STATE": "state",
    "САЙТ": "sitestatus", "SITESTATUS": "sitestatus",
    "ПЛОЩАДКИ": "placed", "PLACED": "placed",
    "РЕСУРСЫ": "sites", "SITES": "sites",
    "ТОВАРЫ": "goods", "GOODS": "goods",
    "VK": "vkstatus", "VKSTATUS": "vkstatus",
    "СКАУТ": "scout", "SCOUT": "scout",
    "СИНК": "shopsync", "SHOPSYNC": "shopsync", "СИНК МАГАЗИН": "shopsync",
    "МАГАЗИН БОТ": "shopbot", "SHOPBOT": "shopbot",  # v19.5.3
    "КОНСУЛЬТАНТЫ": "shopai", "SHOPAI": "shopai", "SHOPSTOP": "shopstop",
    "ВИТРИНА": "vitrina", "VITRINA": "vitrina",
    "АВТОПИЛОТ": "auto", "AUTO": "auto",
    "КАНАЛ": "catalog", "CATALOG": "catalog",  # v19.5.4
    "ОКУПАЕТ": "report", "ОКУПАЕМОСТЬ": "report",
    "КОМАНДЫ": "help", "HELP": "help",
    "СТОП": "stop", "STOP": "stop",
    "ПУЛЬТ": "@pult", "МЕНЮ": "@pult",
}


def _pult_admin():
    """ID чата, закреплённого за пультом (кто первым нажал «ПУЛЬТ»)."""
    try:
        j = json.load(open(_PULT_FILE, encoding="utf-8"))
        return int(j.get("id") or 0)
    except Exception:
        return 0


def _pult_claim(chat_id):
    """Первое обращение закрепляет пульт; дальше — только владелец."""
    cur = _pult_admin()
    if cur:
        return cur == int(chat_id)
    json.dump({"id": int(chat_id), "since": time.strftime("%d.%m.%Y %H:%M")},
              open(_PULT_FILE, "w", encoding="utf-8"), ensure_ascii=False)
    return True


def _pult_send(chat_id, text):
    """Клавиатура пульта + текст прямо в личку."""
    kb = {"keyboard": [[{"text": w} for w in row] for row in _PULT_ROWS],
          "resize_keyboard": True, "is_persistent": True,
          "input_field_placeholder": "ОТЧЁТ / REPORT / #relay …"}
    _tg_post("sendMessage", {"chat_id": chat_id, "text": text[:3900],
                             "reply_markup": json.dumps(kb, ensure_ascii=False)})


def _pult_cmd(txt):
    """Текст из лички → команда релея. None — не команда (молчим).
    Мёртвые форматы покупок (buy_…) игнорируем всегда и первыми."""
    low = (txt or "").strip().lower()
    if not low or low.startswith("buy_") or low.startswith("/start buy"):
        return None
    if low.startswith("#relay"):
        return ("raw", txt.strip()[6:].strip())
    if low in ("пульт", "меню", "/пульт", "/меню", "start", "/start"):
        return "@start"
    word = re.sub(r"[^0-9a-zа-яё]+", " ", low).split()
    word = word[0] if word else ""
    word = word.replace("ё", "ё")
    cmd = _PULT_BTN2CMD.get(word.upper())
    if not cmd:
        # кнопка целиком (с эмодзи): берём самое длинное слово строки
        up = re.sub(r"[^0-9A-ZА-ЯЁ]+", " ", txt.strip().upper()).split()
        for w in sorted(up, key=len, reverse=True):
            if w in _PULT_BTN2CMD:
                return _PULT_BTN2CMD[w]
    return cmd


def _bridge_private(msg):
    """v19.4.6: мост на старый бот-магазин (оплата/выдача файлов, /setphone…)."""
    try:
        import tgbot
    except Exception:
        return False
    try:
        chat = msg.get("chat") or {}
        chat_id = chat.get("id")
        if not chat_id:
            return False
        tgbot._handle_private(int(chat_id), (msg.get("text") or "").strip())
        return True
    except Exception:
        return False


def _bridge_callback(cq):
    """v19.4.6: кнопки старого магазина («Я оплатил», «Подтвердить ✓») — старому боту."""
    try:    # v19.6.0: покупка и подбор планов прямо в постах канала
        d = (cq.get("data") or "")
        if d.startswith("ccat:"):
            _ccat_cb(cq)
            return
        if d.startswith("pbuy:"):
            _pbuy_cb(cq)
            return
        if d.startswith("psim:"):
            _psim_cb(cq)
            return
        if d.startswith("pback:"):
            _pback_cb(cq)
            return
    except Exception:
        pass
    try:
        import tgbot
    except Exception:
        return
    try:
        msg = cq.get("message") or {}
        chat_id = (msg.get("chat") or {}).get("id")
        tgbot._answer_callback(cq.get("id", ""))
        if chat_id:
            tgbot._handle_callback(int(chat_id), msg.get("message_id"),
                                   cq.get("data", ""), cq.get("from") or {})
    except Exception:
        pass


def _proc_private(msg):
    """Команда из лички (v19.4.6): покупки — старому боту-магазину (мост),
    команды пульта — релею, незнакомое (/status, /setphone…) — старому боту.
    Релей теперь ЕДИНСТВЕННЫЙ читатель Telegram: старый пульт больше не
    перехватывает /start (гонку двух опросов убрали)."""
    chat = msg.get("chat") or {}
    chat_id = chat.get("id")
    txt = (msg.get("text") or "").strip()
    if not chat_id or not txt:
        return
    low = txt.lower()
    if low.startswith("buy_") or low.startswith("/start buy") or low.startswith("/start pay"):
        _bridge_private(msg)        # покупатель магазина — старому боту доставки
        return
    admin = _pult_admin()
    alien = bool(admin) and admin != int(chat_id)
    if alien:
        # v19.5.2: МАГАЗИН ОТКРЫТ С УЛИЦЫ — любое сообщение покупателя
        # ведёт в витрину (папки/карточки/оплата). Раньше чужой /start
        # падал в тишину: мост работал только на deep-links buy_/pay_.
        _bridge_private(msg)
        return
    c = _pult_cmd(txt)
    if c in ("@start", "@pult"):
        if _pult_claim(chat_id):
            _PULT_CHAT["id"] = int(chat_id)
            try:                    # владелец старого пульта = владелец нового
                d = _db()
                if d and not d.get_setting("admin_chat_id"):
                    d.set_setting("admin_chat_id", str(chat_id))
            except Exception:
                pass
            _pult_send(chat_id,
                       "🎛 ПУЛЬТ «ГОТОВЫЙ СТАРТ» v19.6.0 «ПОРЯДОК» готов. Жми кнопку внизу — или пиши слово "
                       "(ОТЧЁТ, СТАТУС, САЙТ…). Полный формат: "
                       "#relay REPORT, #relay STATE, #relay HELP.")
        return
    if c:
        if not _pult_claim(chat_id):
            return
        _PULT_CHAT["id"] = int(chat_id)   # ответы команды идут в личку пульта
        full = "#relay " + (c[1] if isinstance(c, tuple) else c)
        try:
            _handle(full)
        except Exception as e:
            _send("#relay> ошибка команды: " + str(e)[:160])
        return
    _bridge_private(msg)      # админ: /status, /setphone, /run… — старому боту (мост)


# ---------------- v19.5.3: бот-магазин на старом адресе ----------------
_SHOPBOT = {"thr": None, "tok": ""}


def _shop_bot_loop(tok):
    """Поллер ОТДЕЛЬНОГО бота-магазина (адрес @www5xxx_mk_bot): /start,
    папки витрины, «Я оплатил», выдача файлов — всё от имени магазина."""
    import tgbot as _tgb  # noqa: PLC0415
    _tgb._SHOPCTX.token = tok
    off = 0
    try:
        me = _tgb.requests.get(f"https://api.telegram.org/bot{tok}/getMe",
                               timeout=15).json()
        uname = ((me.get("result") or {}).get("username") or "").strip()
        if uname:
            try:
                d0 = _db()
                if d0:
                    d0.set_setting("shop_username", uname)
            except Exception:  # noqa: BLE001
                pass
            try:
                _refresh_bot_shop()  # v19.5.3c: buy-ссылки сразу на адрес магазина
            except Exception:  # noqa: BLE001
                pass
            _send(f"#relay> 🏪 МАГАЗИН-БОТ в строю: @{uname} — витрина "
                  "«ГОТОВЫЙ СТАРТ» на этом адресе, папки и оплата работают.")
            try:
                d0 = _db()
                if d0:
                    d0.log("Магазин", f"Бот-магазин @{uname} подключён (витрина с папками).")
            except Exception:  # noqa: BLE001
                pass
    except Exception:  # noqa: BLE001
        pass
    while True:
        try:
            d0 = _db()
            if not d0 or d0.get_setting("tg_token_shop") != tok:
                _tgb._SHOPCTX.token = None
                break
            r = _tgb.requests.get(
                f"https://api.telegram.org/bot{tok}/getUpdates",
                params={"timeout": 25, "offset": off}, timeout=35).json()
            for upd in (r.get("result") or []):
                off = max(off, upd.get("update_id", off) + 1)
                cq = upd.get("callback_query")
                msg = upd.get("message") or upd.get("edited_message") or {}
                chat = msg.get("chat") or {}
                if cq:
                    m2 = cq.get("message") or {}
                    cid = ((m2.get("chat") or {}).get("id")) or 0
                else:
                    cid = chat.get("id") or 0
                _tgb._SHOPCTX.chat = cid or None  # v19.5.3b: чат абонента
                if cid:
                    try:
                        d0 = _db()
                        if d0:
                            d0.set_setting(f"delivery_via_{cid}", "shop")
                    except Exception:  # noqa: BLE001
                        pass
                if cq:
                    _tgb._handle_callback(int(cid), (cq.get("message") or {}).get("message_id"),
                                          cq.get("data", ""), cq.get("from") or {})
                elif chat.get("type") == "private" and (msg.get("text") or "").strip():
                    _tgb._handle_private(int(chat["id"]), msg["text"].strip(),
                                         force_shop=True)
        except BaseException as e:  # noqa: BLE001 — цикл неубиваемый
            try:
                with open(os.path.join(WORK, "loop_log.txt"), "a",
                          encoding="utf-8") as f:
                    f.write(time.strftime("%d.%m %H:%M:%S") + " shop_bot: "
                            + repr(e)[:200] + "\n")
            except Exception:  # noqa: BLE001
                pass
            time.sleep(5)


def _start_shop_bot():
    """v19.5.3: включить бот-магазин, если задан токен (db tg_token_shop
    или файл relay_work/tg_token_shop). Идемпотентно; при смене токена
    старый поток завершается сам."""
    tok = ""
    try:
        d0 = _db()
        tok = (d0.get_setting("tg_token_shop") or "").strip() if d0 else ""
    except Exception:  # noqa: BLE001
        tok = ""
    if not tok:
        try:
            tok = open(os.path.join(WORK, "tg_token_shop"),
                       encoding="utf-8").read().strip()
        except Exception:  # noqa: BLE001
            return False
    if not tok:
        return False
    alive = _SHOPBOT["thr"] is not None and _SHOPBOT["thr"].is_alive()
    if alive and _SHOPBOT["tok"] == tok:
        return False
    th = threading.Thread(target=_shop_bot_loop, args=(tok,),
                          daemon=True, name="shop-bot")
    _SHOPBOT["thr"] = th
    _SHOPBOT["tok"] = tok
    th.start()
    return True



# ---------------- v19.5.4: КАТАЛОГ С КНОПКАМИ ПРЯМО В КАНАЛЕ ----------------
# Пост-каталог в @poleznye_gaidy: разделы-кнопки, страницы, «Купить» —
# deep link бот-магазина. Кнопки обслуживает пульт-бот (он и постит),
# правки поста — на месте, закрепление — автоматом.

_CCAT_PAGE = 6   # планов на страницу раздела


def _ccat_api(method, payload):
    """Bot API от имени пульт-бота (он админ канала) — возвращает ответ JSON."""
    tok = TOKEN
    try:
        d0 = _db()
        t = d0.get_setting("tg_bot_token") if d0 else None
        if t:
            tok = t
    except Exception:
        pass
    r = requests.post(f"https://api.telegram.org/bot{tok}/{method}",
                      json=payload, timeout=30)
    return r.json()


def _shop_un():
    """Юзернейм бота выдачи планов. v19.6.0: приоритет — ЖИВОЙ getMe,
    старый адрес @www5xxx_mk_bot в Telegram мёртв («Удалённый аккаунт»)."""
    un = ""
    try:
        d0 = _db()
        un = (d0.get_setting("shop_username") or "").strip() if d0 else ""
    except Exception:
        un = ""
    if not un or un == "www5xxx_mk_bot":      # мёртвый адрес из старых настроек
        try:
            import urllib.request as _u
            tok = ""
            try:
                d1 = _db()
                tok = (d1.get_setting("tg_bot_token") or "").strip() if d1 else ""
            except Exception:
                tok = ""
            if tok:
                j = json.load(_u.urlopen(f"https://api.telegram.org/bot{tok}/getMe",
                                         timeout=12))
                live = ((j.get("result") or {}).get("username") or "").strip()
                if live:
                    un = live
                    try:
                        if d0:
                            d0.set_setting("shop_username", live)  # самолечение
                    except Exception:
                        pass
        except Exception:
            pass
    return un or "www5xxx_mk_75_bot"


def _ccat_items(key):
    """Опубликованные товары раздела key (или все, если key='all')."""
    d0 = _db()
    if not d0:
        return []
    pubs = d0.products(status="published") or []
    if key == "all":
        return sorted(pubs, key=lambda x: x.get("id") or 0)
    try:
        import shop_ai
        cls = shop_ai._classify_cat
    except Exception:
        def cls(_t):
            return "other"
    return sorted((p for p in pubs if cls(str(p.get("title") or "")) == key),
                  key=lambda x: x.get("id") or 0)


def _ccat_menu_view():
    """Меню разделов канального каталога: текст + клавиатура."""
    try:
        import shop_ai
        meta = list(shop_ai.CAT_META)
    except Exception:
        meta = []
    total = len(_ccat_items("all"))
    un = _shop_un()
    lines = ["🛍 <b>КАТАЛОГ «ГОТОВЫЙ СТАРТ»</b>",
             f"📦 Готовых бизнес-планов: <b>{total}</b> — выбери раздел:",
             "",
             "👇 Жми на раздел — планы откроются кнопками прямо здесь.",
             "Оплата — СБП/картой ПРЯМО В КАНАЛЕ (кнопка «🛒 Купить» под планом), "
             "файл придёт по кнопке «📁 Получить файл»."]
    rows = []
    for key, head in meta:
        n = len(_ccat_items(key))
        if n:
            rows.append([{"text": f"{head} · {n}", "callback_data": f"ccat:{key}:0"}])
    n_other = len(_ccat_items("other"))   # v19.6.0: планы вне 4 разделов — отдельная папка
    if n_other:
        rows.append([{"text": f"📚 РАЗНОЕ · {n_other}", "callback_data": "ccat:other:0"}])
    rows.append([{"text": "📁 Получить купленный план (бот выдачи)",
                  "url": f"https://t.me/{un}"}])
    return "\n".join(lines), {"inline_keyboard": rows}


def _ccat_page_view(key, page):
    """Страница раздела: планы кнопками «Купить» + пагинация."""
    items = _ccat_items(key)
    pages = max(1, (len(items) + _CCAT_PAGE - 1) // _CCAT_PAGE)
    page = max(0, min(page, pages - 1))
    part = items[page * _CCAT_PAGE:(page + 1) * _CCAT_PAGE]
    head = "ПЛАНЫ РАЗДЕЛА"
    try:
        import shop_ai
        head = dict(shop_ai.CAT_NAMES).get(key, head)
    except Exception:
        pass
    un = _shop_un()
    lines = [f"<b>{head}</b>",
             f"📦 Планов в разделе: <b>{len(items)}</b>"
             + (f" · страница {page + 1}/{pages}" if pages > 1 else ""),
             "Нажми на план — бот выдачи откроется с этим планом 👇", ""]
    rows = []
    for p in part:
        t = str(p.get("title") or "")[:38]
        price = float(p.get("price_rub") or 0)
        rows.append([{"text": f"{price:.0f} ₽ · {t}",
                      "url": f"https://t.me/{un}?start=buy_{p['id']}"}])
    nav = []
    if page > 0:
        nav.append({"text": "◀️", "callback_data": f"ccat:{key}:{page - 1}"})
    nav.append({"text": f"📄 {page + 1}/{pages}", "callback_data": "noop"})
    if page < pages - 1:
        nav.append({"text": "▶️", "callback_data": f"ccat:{key}:{page + 1}"})
    if len(nav) > 1:
        rows.append(nav)
    rows.append([{"text": "⬅️ Все разделы", "callback_data": "ccat:menu:0"}])
    return "\n".join(lines), {"inline_keyboard": rows}


def _ccat_cb(cq):
    """Кнопки канального каталога: правим пост канала на месте."""
    cqid = cq.get("id", "")
    msg = cq.get("message") or {}
    mid = msg.get("message_id")
    data = (cq.get("data") or "").split(":")
    if mid:
        try:
            if len(data) > 1 and data[1] == "menu":
                text, kb = _ccat_menu_view()
            else:
                key = data[1] if len(data) > 1 else "all"
                page = int(data[2]) if (len(data) > 2 and data[2].lstrip("-").isdigit()) else 0
                text, kb = _ccat_page_view(key, page)
            _ccat_api("editMessageText", {
                "chat_id": CHANNEL, "message_id": mid, "text": text[:4000],
                "parse_mode": "HTML", "reply_markup": kb,
                "disable_web_page_preview": True})
        except Exception:
            pass
    try:
        _ccat_api("answerCallbackQuery", {"callback_query_id": cqid})
    except Exception:
        pass


def _p_of_cq(cq):
    """Товар по callback «pbuy:/psim:/pback:<id>» (или None, если архив/нет)."""
    try:
        pid = int((cq.get("data") or "").split(":", 1)[1])
    except Exception:
        return None
    try:
        import db
        p = db.product_by_id(pid)
        if p and (p.get("status") == "published" or p.get("tg_message_id")):
            return p
    except Exception:
        pass
    return None


def _pbuy_cb(cq):
    """v19.6.0: «Купить» в посте канала — реквизиты POPUP-ом ПРЯМО В КАНАЛЕ,
    покупатель не уходит на страницу бота (бот — только выдача файла)."""
    cqid = cq.get("id", "")
    p = _p_of_cq(cq)
    if not p:
        try:
            _ccat_api("answerCallbackQuery", {
                "callback_query_id": cqid,
                "text": "Этот план обновляется — загляните в закреплённый каталог канала.",
                "show_alert": True})
        except Exception:
            pass
        return
    try:
        import publisher
        txt = publisher.pay_alert_text(p)
    except Exception:
        txt = f"Оплата: СБП/карта (реквизиты в посте), коммент. GS{p.get('id')}."
    try:
        _ccat_api("answerCallbackQuery", {
            "callback_query_id": cqid, "text": txt[:200], "show_alert": True})
    except Exception:
        pass


def _psim_cb(cq):
    """v19.6.0: «Похожие планы» — пост перестраивается в подборку того же
    раздела (кнопки-планы ведут на выдачу файла), «К плану» возвращает товар."""
    cqid = cq.get("id", "")
    msg = cq.get("message") or {}
    mid = msg.get("message_id")
    p = _p_of_cq(cq)
    try:
        _ccat_api("answerCallbackQuery", {"callback_query_id": cqid})
    except Exception:
        pass
    if not p or not mid:
        return
    key = None
    try:
        import shop_ai
        key = shop_ai._classify_cat(str(p.get("title") or ""))
        items = [x for x in _ccat_items(key) if x.get("id") != p.get("id")]
    except Exception:
        items = []
    if not items:
        try:
            _ccat_api("answerCallbackQuery", {
                "callback_query_id": cqid,
                "text": "Подбираем похожие планы — загляните в каталог канала.",
                "show_alert": True})
        except Exception:
            pass
        return
    un = _shop_un()
    rows = []
    for x in items[:6]:
        t = str(x.get("title") or "")[:38]
        price = float(x.get("price_rub") or 0)
        rows.append([{"text": f"{price:.0f} ₽ · {t}",
                      "url": f"https://t.me/{un}?start=buy_{x['id']}"}])
    rows.append([{"text": "⬅️ К плану №%s" % p.get("id"),
                  "callback_data": f"pback:{p['id']}"}])
    head = "ПОХОЖИЕ ПЛАНЫ"
    try:
        import shop_ai
        head = dict(shop_ai.CAT_NAMES).get(key, head)
    except Exception:
        pass
    text = (f"<b>{head}</b>\nПохожие на «{str(p.get('title') or '')[:60]}»:\n\n"
            "Нажми на план — бот выдачи откроется сразу с этим планом 👇")
    try:
        _ccat_api("editMessageText", {
            "chat_id": CHANNEL, "message_id": mid, "text": text[:4000],
            "parse_mode": "HTML", "reply_markup": {"inline_keyboard": rows},
            "disable_web_page_preview": True})
    except Exception:
        pass


def _pback_cb(cq):
    """v19.6.0: «К плану» — возвращаем посту товарный вид после «Похожих планов»."""
    cqid = cq.get("id", "")
    msg = cq.get("message") or {}
    mid = msg.get("message_id")
    p = _p_of_cq(cq)
    try:
        _ccat_api("answerCallbackQuery", {"callback_query_id": cqid})
    except Exception:
        pass
    if not p or not mid:
        return
    try:
        import publisher
        text = publisher.build_post_text(p)
        kb = publisher.post_kb(p)
        _ccat_api("editMessageText", {
            "chat_id": CHANNEL, "message_id": mid, "text": text[:4000],
            "parse_mode": "HTML", "reply_markup": kb,
            "disable_web_page_preview": True})
    except Exception:
        pass


def _catpost_update():
    """Пост-каталог в канале: есть — обновляем, нет — публикуем и закрепляем."""
    text, kb = _ccat_menu_view()
    mid = 0
    try:
        d0 = _db()
        mid = int(d0.get_setting("catpost_msg_id") or 0) if d0 else 0
    except Exception:
        mid = 0
    if mid:
        try:
            j = _ccat_api("editMessageText", {
                "chat_id": CHANNEL, "message_id": mid, "text": text[:4000],
                "parse_mode": "HTML", "reply_markup": kb,
                "disable_web_page_preview": True})
            if j.get("ok") or "not modified" in str(j.get("description", "")).lower():
                return True
        except Exception:
            pass
    try:
        j = _ccat_api("sendMessage", {
            "chat_id": CHANNEL, "text": text[:4000], "parse_mode": "HTML",
            "reply_markup": kb, "disable_web_page_preview": True})
        if j.get("ok"):
            mid2 = (j.get("result") or {}).get("message_id")
            if mid2:
                try:
                    d0 = _db()
                    if d0:
                        d0.set_setting("catpost_msg_id", str(mid2))
                except Exception:
                    pass
                try:
                    _ccat_api("pinChatMessage", {"chat_id": CHANNEL,
                                                 "message_id": mid2})
                except Exception:
                    pass
                return True
    except Exception:
        pass
    return False


def _cmd_catpost():
    ok = _catpost_update()
    _send("#relay> 📣 КАНАЛ: каталог с кнопками " +
          ("обновлён и закреплён в @poleznye_gaidy ✅"
           if ok else "не прошёл — проверь права бота в канале (посты + закреп)."))


def _cmd_shopbot(rest):
    """SHOPBOT <токен> | SHOPBOT GO | SHOPBOT OFF | SHOPBOT — управление."""
    arg = (rest or "").strip()
    d0 = None
    try:
        d0 = _db()
    except Exception:  # noqa: BLE001
        pass
    if not arg:
        tok = (d0.get_setting("tg_token_shop") if d0 else "") or ""
        alive = _SHOPBOT["thr"] is not None and _SHOPBOT["thr"].is_alive()
        if tok:
            _send("#relay> 🏪 бот-магазин: токен задан, поток "
                  + ("работает ✅" if alive else "не запущен — скажи SHOPBOT GO") + ".")
        else:
            _send("#relay> 🏪 бот-магазин не подключён. Создай/переименуй бота "
                  "@www5xxx_mk_bot в @BotFather и пришли токен: SHOPBOT <токен>.")
        return
    if arg.upper() in ("OFF", "ВЫКЛ", "СТОП"):
        if d0:
            d0.set_setting("tg_token_shop", "")
        _send("#relay> 🏪 бот-магазин выключен: токен очищен, поток завершится сам.")
        return
    if arg.upper() == "GO":
        ok = _start_shop_bot()
        _send("#relay> 🏪 бот-магазин: " + ("запущен ✅" if ok
               else "поток уже работает или токена нет."))
        return
    if not re.match(r"^\d{6,10}:[A-Za-z0-9_-]{30,}$", arg):
        _send("#relay> 🏪 это не похоже на токен (формат 1234567890:AA…). "
              "Токен бери в @BotFather → /mybots → API Token.")
        return
    if d0:
        d0.set_setting("tg_token_shop", arg)
    _start_shop_bot()
    _send("#relay> 🏪 токен бота-магазина принят, поток запущен — отчёт придёт следом.")

# ---------------- отправка в канал ----------------
def _tg_post(method, payload):
    """POST к Bot API с проверкой тела; возвращает (ok, error_code).
    Токен отправки берём из БД (бот-пульт) — у него живая исходящая связь;
    при сбое пробуем собственный TOKEN. Вход (getUpdates) остаётся на своём
    токене, поэтому конфликтов двух потребителей нет."""
    toks = []
    try:
        d = _db()
        t = d.get_setting("tg_bot_token") if d else None
        if t:
            toks.append(t)
    except Exception:
        pass
    if TOKEN not in toks:
        toks.append(TOKEN)
    err = None
    for t in toks:
        try:
            r = requests.post(f"https://api.telegram.org/bot{t}/{method}",
                              json=payload, timeout=25)
            d2 = r.json()
            if d2.get("ok"):
                return True, None
            err = d2.get("error_code")
        except Exception:
            err = None
    return False, err


def _admin_chat():
    """v16: ID админа (пульт) из БД — вся техпереписка релея идёт в личку,
    канал магазина остаётся только для продуктовых постов."""
    try:
        d = _db()
        v = d.get_setting("admin_chat_id") if d else None
        return int(v) if v else None
    except Exception:
        return None


def _outbox_queue(text):
    """v19.4.18: техсообщение в очередь outbox — доставим, когда пульт
    привяжут (кнопка в личке бота). В публичный канал НЕ попадает."""
    try:
        with _outbox_lock:
            ob = _outbox_load()
            ob.append([time.strftime("%H:%M:%S"), str(text)[:2000]])
            open(_OUTBOX, "w", encoding="utf-8").write(
                json.dumps(ob[-40:], ensure_ascii=False))
    except Exception:
        pass


def _send(text):
    """v19.4.18: техпереписка НИКОГДА не выходит в публичный канал (жалоба
    юзера: «[API load] ГОТОВО...» выходил в канал новинок). Маршрут:
    пульт (личка) → админ из БД → очередь outbox. Продуктовые посты канала
    публикуются отдельными функциями, их это не касается."""
    chat = _PULT_CHAT.get("id") or _admin_chat()
    if not chat:
        _outbox_queue(text)
        return False
    ok, _err = _tg_post("sendMessage", {"chat_id": chat, "text": text[:3900]})
    if not ok:
        _outbox_queue(text)
        return False
    return True


def _outbox_load():
    try:
        return json.load(open(_OUTBOX, encoding="utf-8"))
    except Exception:
        return []


def _flush_outbox():
    """Повторная отправка недоставленных сообщений (вызывается из _loop)."""
    try:
        with _outbox_lock:
            ob = _outbox_load()
            if not ob:
                return
            chat = _PULT_CHAT.get("id") or _admin_chat()
            if not chat:
                return      # v19.4.18: некуда доставлять — ждём привязки пульта
            rest = []
            sent_any = False
            for item in ob[-20:]:
                ts, txt = item
                ok, _err = _tg_post("sendMessage",
                                    {"chat_id": chat, "text": txt[:3900]})
                if ok:
                    sent_any = True
                else:
                    rest.append(item)
            if sent_any or len(rest) != len(ob):
                open(_OUTBOX, "w", encoding="utf-8").write(
                    json.dumps(rest[-40:], ensure_ascii=False))
    except Exception:
        pass



def _send_photo(path, caption=""):
    """v19.4.18: фото и капчи — ТОЛЬКО в пульт/личку админа; в публичный канал
    техфото не утекают. Некуда слать — подпись уходит в очередь outbox."""
    chat = _PULT_CHAT.get("id") or _admin_chat()
    if not chat:
        _outbox_queue("[фото] " + (caption or os.path.basename(path)))
        return
    try:
        with open(path, "rb") as f:
            r = requests.post(f"https://api.telegram.org/bot{TOKEN}/sendPhoto",
                              data={"chat_id": chat, "caption": caption[:900]},
                              files={"photo": (os.path.basename(path), f)}, timeout=120)
            try:
                okj = bool(r.json().get("ok"))
            except Exception:
                okj = False
            if not okj:
                _outbox_queue("[фото не ушло] " + (caption or ""))
    except Exception as e:
        _outbox_queue("[фото не ушло] " + (caption or "") + " " + str(e)[:80])


def _send_doc(path, caption=""):
    """v19.4.18: файл (tasks.json / results.json) — только в пульт/личку админа."""
    chat = _PULT_CHAT.get("id") or _admin_chat()
    if not chat:
        _outbox_queue("[файл] " + (caption or os.path.basename(path)))
        return
    try:
        with open(path, "rb") as f:
            requests.post(f"https://api.telegram.org/bot{TOKEN}/sendDocument",
                          data={"chat_id": chat, "caption": caption[:900]},
                          files={"document": (os.path.basename(path), f)}, timeout=180)
    except Exception as e:
        _send(f"#relay> файл не ушёл: {str(e)[:120]}")


# ---------------- чтение канала через t.me/s/ ----------------
def _load_last_id():
    global _last_id
    p = os.path.join(WORK, "last_id.txt")
    if os.path.exists(p):
        try:
            _last_id = int(open(p).read().strip() or 0)
        except Exception:
            _last_id = 0
    if _last_id == 0:
        posts = _fetch_page()
        if posts:
            _last_id = max(i for i, _, _ in posts)
            _save_last_id()


def _save_last_id():
    open(os.path.join(WORK, "last_id.txt"), "w").write(str(_last_id))


def _fetch_page():
    """Возвращает [(msg_id, text, photo_url)] последних постов канала."""
    try:
        r = requests.get(f"https://t.me/s/{CHANNEL.lstrip('@')}", timeout=30, headers=UA)
        raw = r.text
    except Exception:
        return []
    out = []
    pos = [m.start() for m in re.finditer(r'data-post="[^"]*/(\d+)"', raw)]
    for i, p in enumerate(pos):
        end = pos[i + 1] if i + 1 < len(pos) else min(len(raw), p + 12000)
        mid_m = re.match(r'data-post="[^"]*/(\d+)"', raw[p:p + 40])
        mid = int(mid_m.group(1))
        blk = raw[p:end]
        tm = re.search(r'class="tgme_widget_message_text[^"]*"[^>]*>(.*?)</div>', blk, re.S)
        text = ""
        if tm:
            t = re.sub(r"<br\s*/?>", "\n", tm.group(1))
            t = re.sub(r"<[^>]+>", "", t)
            text = htmllib.unescape(t).strip()
        pm = re.search(r"background-image:url\('([^']+)'", blk)
        if not pm:
            pm = re.search(r'<img[^>]*class="tgme_widget_message_photo[^>]*src="([^"]+)"', blk)
        photo = htmllib.unescape(pm.group(1).replace("&amp;", "&")) if pm else ""
        out.append((mid, text, photo))
    return out


def _poll_once():
    """Обработка новых постов: текст-команды + фото с подписями.
    Мьютекс: при нескольких циклах _loop обрабатывает только один."""
    global _last_id
    if not _poll_busy.acquire(False):
        return
    try:
        _poll_once_inner()
    finally:
        _poll_busy.release()


def _poll_once_inner():
    global _last_id   # v19.4.7 ФИКС: без global здесь был UnboundLocalError каждый цикл
    # v15: основной вход команд — через tgbot (_relay_channel_post, опрос 1 с).
    # Скрейп публичной страницы канала остаётся резервным: если tgbot почему-то
    # не передал пост, релей найдёт команду сам. Дедуп по _last_id + _post_lock.
    posts = _fetch_page()
    if not posts:
        return
    for mid, text, photo in sorted(posts):
        if mid <= _last_id:
            continue
        _last_id = mid
        _save_last_id()
        cap_m = re.search(r"#relay IMG (\d+)", text or "")
        if cap_m and photo:
            p = _accept_photo(mid, photo)
            num = cap_m.group(1)
            if p:
                src = os.path.join(WORK, "img", f"photo_{mid}.jpg")
                dst = os.path.join(WORK, "img", f"gaid_{num}.jpg")
                os.replace(src, dst)
                _send(f"#relay> фото для товара №{num} принято ✅")
            continue
        if not text or text.startswith("#relay>"):
            continue
        if text.startswith("#relay "):
            _PULT_CHAT["id"] = None   # команда из канала — ответы в канал
            try:
                _handle(text)
            except Exception as e:
                _send(f"#relay> ошибка команды: {str(e)[:160]}")


def _bg(fn, *a, **k):
    """Безопасный запуск задачи: любое падение видно в канале.
    v19.4.11: принимает kwargs — диспетчер передаёт send_fn/workdir/…,
    раньше поток умирал с TypeError и кнопки молчали."""
    try:
        fn(*a, **k)
    except Exception:
        ls = traceback.format_exc().strip().splitlines()
        _send(f"#relay> ⚠️ СБОЙ задачи {getattr(fn, '__name__', '?')}: "
              + " | ".join(ls[-2:])[:420])


def _handle(text):
    parts = text.split(maxsplit=1)
    rest = parts[1] if len(parts) > 1 else ""
    head = rest.split(maxsplit=2)
    cmd = head[0].lower() if head else ""
    # v19.4.18: тяжёлая команда, повторённая раньше 5 мин (двойной вход
    # tgbot-мост + скрейп или повторный пост) — второй раз НЕ запускается:
    # раньше это давало два одинаковых «ГОТОВО» и двойной RUN
    if cmd in _HEAVY_CMDS:
        key = " ".join((text or "").split())
        now = time.time()
        if now - _CMD_SEEN.get(key, 0) < 300:
            _send(f"#relay> ⏳ команда «{cmd}» уже запускалась "
                  f"{int(now - _CMD_SEEN.get(key, 0))} с назад — повтор не нужен, "
                  "работаю. Отчёт придёт сюда.")
            return
        _CMD_SEEN[key] = now

    if cmd == "ping":
        _send(f"#relay> PONG 🟢 {time.strftime('%H:%M:%S')} · v19.3 VK-работник · отправка через бот-пульт (fallback — свой токен) "
              f"(вход команд: tgbot → релей + резервный скрейп канала; доски + сайт x99999.ru)")
    elif cmd == "nettest":
        threading.Thread(target=_bg, args=(_nettest,), daemon=True).start()
    elif cmd == "t64":
        m = re.match(r"(\d+)/(\d+)\s+(\S+)", rest[len("t64"):].strip())
        if not m:
            _send("#relay> формат: #relay T64 <n>/<всего> <данные>")
            return
        n, total, chunk = int(m.group(1)), int(m.group(2)), m.group(3)
        _t64_parts.setdefault(total, {})[n] = chunk
        if len(_t64_parts[total]) == total:
            b64 = "".join(_t64_parts[total][i] for i in range(1, total + 1))
            try:
                data = base64.b64decode(b64)
                open(os.path.join(WORK, "tasks.json"), "wb").write(data)
                tasks = json.loads(data)
                _send(f"#relay> TASKS получены: {len(tasks['products'])} товаров ✅")
            except Exception as e:
                _send(f"#relay> ошибка сборки tasks.json: {str(e)[:150]}")
            _t64_parts.clear()
        else:
            _send(f"#relay> часть {n}/{total} принята")
    elif cmd == "img":
        return  # фото принимаются в _poll_once по подписи сообщения
    elif cmd == "run":
        if _lock.locked():
            _send("#relay> задача уже выполняется")
            return
        threading.Thread(target=_bg, args=(_run, head[1:]), daemon=True).start()
    elif cmd == "verify":
        if _lock.locked():
            _send("#relay> задача уже выполняется")
            return
        threading.Thread(target=_bg, args=(_verify,), daemon=True).start()
    elif cmd == "code":
        p = rest.split()
        if len(p) >= 3:
            sec, code = p[1].lower(), p[2]
            _codes[sec] = code
            ev = _code_wait.get(sec)
            if ev:
                ev.set()
            _send(f"#relay> код для «{sec}» принят")
    elif cmd == "cookie":
        body = rest[len("cookie"):].strip()
        if not body:
            _send("#relay> пришли куки строкой или построчно (имя=значение): "
                  "F12 → Хранилище → Куки → https://x99999.ru → ПКМ → «Копировать всё»")
            return
        kvs = []
        for line in body.splitlines():
            if "=" not in line and "\t" in line:
                cols = line.split("\t")
                if len(cols) >= 2 and cols[0].strip() and cols[1].strip():
                    kvs.append([cols[0].strip(), cols[1].strip()])
                continue
            for kv in line.replace(";", "; ").split(";"):
                kv = kv.strip()
                if "=" in kv:
                    k, v = kv.split("=", 1)
                    k, v = k.strip(), v.strip().strip('"').strip("'")
                    if k and v:
                        kvs.append([k, v])
        if not kvs:
            _send("#relay> не нашёл ни одной пары имя=значение — пришли в виде имя=значение")
            return
        json.dump(kvs, open(os.path.join(WORK, "site_cookies.json"), "w",
                            encoding="utf-8"), ensure_ascii=False)
        _send(f"#relay> ✅ куки сохранены ({len(kvs)} шт), проверяю сессию…")
        threading.Thread(target=_bg, args=(_cookie_probe,), daemon=True).start()
    elif cmd == "auth":
        body = rest[len("auth"):].strip()
        pairs = []
        for tok in body.replace(";", " ").replace(",", " ").split():
            if "|" in tok:
                u, p = tok.split("|", 1)
                if u and p:
                    pairs.append({"user": u.strip(), "pwd": p.strip()})
        if pairs:
            json.dump(pairs, open(os.path.join(WORK, "site_auth.json"), "w",
                                  encoding="utf-8"), ensure_ascii=False)
            _send(f"#relay> ✅ пары входа записаны: {len(pairs)} шт. "
                  f"Проверка: #relay SITEPROBE")
        else:
            _send("#relay> формат: #relay AUTH логин|пароль логин2|пароль2")
    elif cmd == "apiset":
        body = rest[len("apiset"):].strip()
        if not body:
            _send("#relay> формат: #relay APISET <токен> "
                  "(панель: Сайт -> uAPI -> Создать ключ, от имени Аббат)")
            return
        json.dump({"token": body.split()[0],
                   "created": time.strftime("%Y-%m-%d %H:%M")},
                  open(os.path.join(WORK, "uapi_keys.json"), "w", encoding="utf-8"),
                  ensure_ascii=False)
        _send("#relay> ✅ API-токен сохранён, проверяю эндпоинты…")
        threading.Thread(target=_bg, args=(_apiset_probe,), daemon=True).start()
    elif cmd == "apitest":
        threading.Thread(target=_bg, args=(_apitest,), daemon=True).start()
    elif cmd == "apistatus":
        threading.Thread(target=_bg, args=(_apiset_probe,), daemon=True).start()
    elif cmd == "dump":
        for fn in ("tasks.json", "results.json"):
            fp = os.path.join(WORK, fn)
            if os.path.exists(fp):
                _send_doc(fp, "#relay> " + fn)
        _send("#relay> 📤 файлы в личке: tasks.json — карточки товаров, "
              "results.json — статус размещения")
    elif cmd == "maxset":
        body = rest[len("maxset"):].strip()
        if not body:
            _send("#relay> формат: #relay MAXSET <полная ссылка max.ru/join/…>")
            return
        json.dump({"url": body.split()[0],
                   "created": time.strftime("%d.%m.%Y")},
                  open(os.path.join(WORK, "max_url.json"), "w",
                       encoding="utf-8"), ensure_ascii=False)
        _send("#relay> ✅ ссылка MAX сохранена: " + body.split()[0] +
              "\nДалее: #relay FIXLINKS (отчёт) → #relay FIXLINKS GO (правки)")
    elif cmd == "fixlinks":
        body = rest[len("fixlinks"):].strip().upper()
        threading.Thread(target=_bg,
                         args=(lambda: _fixlinks(body == "GO"),),
                         daemon=True).start()
    elif cmd == "sitestatus":
        nums = _site_nums()
        res = _site_results()
        parts, pending = [], []
        for section in ("board", "load", "dir"):
            items = res.get(section, {})
            okc = sum(1 for n in nums if (items.get(str(n)) or {}).get("ok"))
            parts.append(f"{section} {okc}/{len(nums)}")
            pending += [f"№{n}" for n in nums if not (items.get(str(n)) or {}).get("ok")]
        msg = "#relay> 🖥 САЙТ x99999.ru: " + (", ".join(parts) if parts else "нет данных")
        if nums and pending:
            msg += "\nНе размещены: " + ", ".join(pending[:24]) + \
                   (" …" if len(pending) > 24 else "")
        elif nums:
            msg += "\nВсе " + str(3 * len(nums)) + " размещены ✅"
        msg += "\nЗапуск: #relay RUN · проверка страниц: #relay VERIFY"
        _send(msg)
    elif cmd == "siteprobe":
        threading.Thread(target=_bg, args=(_site_probe,), daemon=True).start()
    elif cmd == "stop":
        _abort.set()
        _send("#relay> останавливаю…")
    elif cmd == "logintest":
        threading.Thread(target=_bg, args=(_logintest,), daemon=True).start()
    # ---------- команды v2 ----------
    elif cmd == "help":
        _send(_help_text())
    elif cmd == "scout":
        if _lock.locked():
            _send("#relay> задача уже выполняется")
            return
        threading.Thread(target=_bg, args=(_scout_cycle,), daemon=True).start()
        _send("#relay> 🔭 СКАУТ: запускаю разведку поисковиков…")
    elif cmd == "sites":
        try:
            _send(_sites_report())
        except Exception as e:
            _send(f"#relay> ошибка: {str(e)[:160]}")
    elif cmd == "factory":
        try:
            _send(_factory_preview())
        except Exception as e:
            _send(f"#relay> ошибка: {str(e)[:160]}")
    elif cmd == "adv":
        if _lock.locked():
            _send("#relay> задача уже выполняется")
            return
        args = head[1:]
        threading.Thread(target=_bg, args=(_adv_cycle, args), daemon=True).start()
    elif cmd == "advone":
        p = rest.split()
        if len(p) < 3:
            _send("#relay> формат: #relay ADVONE <домен> <№товара>")
            return
        if _lock.locked():
            _send("#relay> задача уже выполняется")
            return
        threading.Thread(target=_bg, args=(_adv_one, p[1].lower(), int(p[2])), daemon=True).start()
    elif cmd == "addsite":
        p = rest.split()
        urls = [x for x in p[1:6] if "." in x]
        if not urls:
            _send("#relay> формат: #relay ADDSITE <url1> <url2> … (до 5 сайтов за раз)")
            return
        if _lock.locked():
            _send("#relay> задача уже выполняется")
            return
        _send(f"#relay> ✋ принял {len(urls)} адрес(ов), проверяю каждый. "
              f"Промежуточные ответы будут в этом канале; это занимает 2–10 минут.")
        threading.Thread(target=_bg, args=(_add_sites, urls), daemon=True).start()
    elif cmd == "goods":
        _send(_goods_report())
    elif cmd == "state":
        try:
            _send(_state_report())
        except Exception as e:
            _send(f"#relay> ошибка: {str(e)[:160]}")
    elif cmd == "placed":
        try:
            _send(_placed_report())
        except Exception as e:
            _send(f"#relay> ошибка: {str(e)[:160]}")
    elif cmd == "limit":
        p = rest.split()
        if len(p) >= 3 and p[1].isdigit() and p[2].isdigit():
            cfg = _scfg()
            cfg["per_site_day"], cfg["total_day"] = int(p[1]), int(p[2])
            _sc_save("config", cfg)
            _send(f"#relay> лимиты: {cfg['per_site_day']}/сайт в день, {cfg['total_day']}/день всего")
        else:
            _send("#relay> формат: #relay LIMIT <на_сайт> <всего>")
    elif cmd == "limitprd":
        # v14: постоянный дневной лимит производства гайдов (автопилот фабрики)
        p = rest.split()
        if p and p[0].isdigit() and int(p[0]) > 0:
            nlim = int(p[0])
            dlim = _db()
            if dlim:
                dlim.set_setting("daily_product_limit", str(nlim))
                dlim.set_setting("prd_limit_user", str(nlim))
                _send(f"#relay> 🏭 дневной лимит фабрики: {nlim} планов/день "
                      f"(сохранён, MAKE делает партию поверх лимита)")
        else:
            _send("#relay> формат: #relay LIMITPRD <сколько_планов_в_день>")
    elif cmd == "skip":
        p = rest.split()
        if len(p) >= 2:
            _stoplist_add(p[1].lower())
            _send(f"#relay> домен {p[1].lower()} добавлен в стоп-лист")
    elif cmd == "allow":
        p = rest.split()
        if len(p) >= 2:
            _stoplist_remove(p[1].lower())
            _ma = _sc_load("master_allow", [])
            if p[1].lower() not in _ma:
                _ma.append(p[1].lower())
                _sc_save("master_allow", _ma)
            _send(f"#relay> домен {p[1].lower()} убран из стоп-листа и разрешён "
                  "в мастер-режиме (ALLOW)")
    elif cmd == "restore":
        threading.Thread(target=_bg, args=(_restore_products_from_tasks,),
                         daemon=True).start()
        _send("#relay> 🛠 Подъём витрины запущен: товары из tasks.json, "
              "id = номерам buy_<num>, отчёт придёт сюда.")
    elif cmd == "sync":
        threading.Thread(target=_bg, args=(_sync_products_from_tasks,),
                         daemon=True).start()
        _send("#relay> 🧭 Синхронизация витрины с БД запущена — отчёт придёт сюда.")
    elif cmd == "vkrecover":
        threading.Thread(target=_bg, args=(_vk_recover_from_wall,),
                         daemon=True).start()
        _send("#relay> 🛬 VKRECOVER запущен: читаю стену club" + VK_GROUP_ID +
              ", воскресаю товары из старых постов — отчёт придёт сюда.")
    elif cmd == "fill":
        threading.Thread(target=_bg, args=(_fill_contentless,),
                         daemon=True).start()
        _send("#relay> ✍️ Заливка контента запущена: главы для товаров без "
              "контента + PDF нового дизайна — отчёт придёт сюда.")
    elif cmd == "pdf":
        threading.Thread(target=_bg, args=(_pdf_regen_all, rest.strip()),
                         daemon=True).start()
        _send("#relay> 📄 Пересборка PDF запущена (новый дизайн, обложки по "
              "категории) — отчёт придёт сюда.")
    elif cmd == "shopsync":
        threading.Thread(target=_bg, args=(_shop_sync,), daemon=True).start()
        _send("#relay> 🛍 Синхронизация магазина запущена — отчёт придёт "
              "сюда. Кнопка пульта: 🛍 СИНК.")
    elif cmd == "shopbot":
        _cmd_shopbot(rest)  # v19.5.3
    elif cmd == "master":
        # v19.4.8: MASTER ON|OFF — строгий режим площадок (по умолчанию ON)
        p = rest.split()
        v = (p[1].lower() if len(p) > 1 else "on")
        saved = _sc_load("config", {})
        if v in ("off", "no", "выкл"):
            saved["master_list_only"] = False
            _sc_save("config", saved)
            _send("#relay> 📋 MASTER OFF — работники могут размещать на любых "
                  "найденных площадках (старый режим)")
        else:
            saved["master_list_only"] = True
            _sc_save("config", saved)
            _send("#relay> 📋 MASTER ON — размещения СТРОГО по мастер-списку "
                  "(проверенные домены «source: master» + разрешённые ALLOW). "
                  "Список: #relay SITES")
    elif cmd == "email":
        p = rest.split()
        if len(p) >= 2 and "@" in p[1]:
            cfg = _scfg()
            cfg["email_base"] = p[1].strip()
            _sc_save("config", cfg)
            _send(f"#relay> почта для регистраций: {cfg['email_base']} "
                  f"(метки +домен падают в один инбокс)")
        else:
            _send("#relay> формат: #relay EMAIL <ваш@адрес>")
    elif cmd == "phone":
        p = rest.split()
        if len(p) >= 2 and re.sub(r"\D", "", p[1]):
            cfg = _scfg()
            cfg["ad_phone"] = p[1].strip()
            _sc_save("config", cfg)
            _send(f"#relay> телефон для полей «телефон» на досках: {cfg['ad_phone']}")
        else:
            _send("#relay> формат: #relay PHONE +7ХХХХХХХХХХ (пусто = поля телефона не заполнять)")
    elif cmd == "auto":
        p = rest.split()
        cfg = _scfg()
        if len(p) >= 2 and p[1].lower() in ("on", "off"):
            cfg["auto"] = (p[1].lower() == "on")
            _sc_save("config", cfg)
            _send(f"#relay> автопилот {'ВКЛЮЧЁН 🤖 (SCOUT каждые %s ч, ADV каждые %s ч)' % (cfg['auto_scout_h'], cfg['auto_adv_h']) if cfg['auto'] else 'ВЫКЛЮЧЕН'}")
        else:
            _send(f"#relay> автопилот сейчас: {'ВКЛЮЧЁН' if cfg.get('auto') else 'ВЫКЛЮЧЕН'}")
    elif cmd == "vkpage":
        _send("#relay> 🎨 VKPAGE: оформляю сообщество и заполняю Маркет "
              "(несколько минут, отчёт пришлю в личку)")
        threading.Thread(target=_bg, args=(_cmd_vkpage,), daemon=True).start()
    elif cmd == "vkdaily":
        _cmd_vkdaily(rest)
    elif cmd == "status":
        try:
            _send(_state_report())
        except Exception:
            pass
    elif cmd == "report":
        try:
            _send(_report_text())
        except Exception as e:
            _send(f"#relay> ошибка отчёта: {str(e)[:160]}")
    elif cmd == "form":
        p = rest.split()
        if len(p) >= 2 and p[1].lower() in ("board", "load", "dir"):
            threading.Thread(target=_bg, args=(_form_dump, p[1].lower()), daemon=True).start()
        else:
            _send("#relay> формат: #relay FORM <board|load|dir>")
    elif cmd == "sync":
        threading.Thread(target=_bg,
                         args=(_cmd_sync,
                               rest[len("sync"):].strip().lower() == "all"),
                         daemon=True).start()
    elif cmd == "trends":
        _send("#relay> 🔭 ТРЕНДЫ: собираю горячие запросы России и темы для Фабрики…")
        threading.Thread(target=_bg, args=(_trends_cycle,), daemon=True).start()
    elif cmd == "vkset":
        _cmd_vkset(rest[len("vkset"):].strip())
    elif cmd == "vkrun":
        p = rest[len("vkrun"):].split()
        a = int(p[0]) if p and p[0].isdigit() else None
        b = int(p[1]) if len(p) > 1 and p[1].isdigit() else None
        threading.Thread(target=_bg, args=(_cmd_vkrun, a, b),
                         daemon=True).start()
    elif cmd == "vkstop":
        _VK_STOP["flag"] = True
        _send("#relay> ⏹ VKRUN: остановка после текущего поста…")
    elif cmd == "vkstatus":
        threading.Thread(target=_bg, args=(_cmd_vkstatus,),
                         daemon=True).start()
    elif cmd == "catalog":
        threading.Thread(target=_bg, args=(_cmd_catpost,),
                         daemon=True).start()
    elif cmd == "vitrina":
        if shop_ai:
            _send("#relay> 🏪 Публикую витрину в клуб и канал — отчёт придёт "
                  "сюда (до ~40 с).")
            threading.Thread(target=_bg, args=(shop_ai.post_vitrina,
                                              _vk_token()),
                             kwargs={"send_fn": _send,
                                     "include_channel": True},
                             daemon=True).start()
        else:
            _send("#relay> shop_ai недоступен")
    elif cmd == "uiapi":
        if shop_ai:
            _send("#relay> 🌐 UIAPI: публикую каталог «ГОТОВЫЙ СТАРТ» (41 бизнес-план) "
                  "на сайт (board → load → dir, фото если есть)…")
            threading.Thread(target=_bg, args=(shop_ai.uapi_publish_all, WORK),
                             kwargs={"send_fn": _send}, daemon=True).start()
        else:
            _send("#relay> shop_ai недоступен")
    elif cmd == "shopai":
        if shop_ai:
            m = re.match(r"([A-Za-z0-9_\-:]{20,})\s*$", rest[len("shopai"):].strip())
            _send("#relay> 💬 Запускаю консультантов — отчёт придёт сюда.")
            threading.Thread(target=_bg, args=(shop_ai.shop_start,),
                             kwargs={"send_fn": _send, "workdir": WORK,
                                     "tg2_token": (m.group(1) if m
                                                   else _tg2_file_token())},
                             daemon=True).start()
        else:
            _send("#relay> shop_ai недоступен")
    elif cmd == "shopstop":
        if shop_ai:
            _send(shop_ai.shop_stop())
    elif cmd == "vkpreview":
        p = rest[len("vkpreview"):].split()
        if p and p[0].isdigit():
            _vk_preview(int(p[0]))
        else:
            _send("#relay> формат: #relay VKPREVIEW <номер>")
    elif cmd == "vkseed":
        m = re.match(r"(\d+)(?:-(\d+))?\s*$", rest[len("vkseed"):].strip())
        if not m:
            _send("#relay> формат: #relay VKSEED 33-94 "
                  "(пометить диапазон как уже опубликованный на стене VK)")
            return
        a, b = int(m.group(1)), int(m.group(2) or m.group(1))
        vkres = _vk_results()
        n = 0
        for num in range(a, b + 1):
            if not vkres.get(str(num), {}).get("ok"):
                vkres[str(num)] = {"ok": 1, "post_id": None,
                                   "att": "", "note": "seed: был на стене"}
                n += 1
        _vk_results_save(vkres)
        _send("#relay> ✅ VKSEED: помечено " + str(n) + " продуктов (" +
              str(a) + "-" + str(b) + ") как уже на стене. "
              "Контроль: #relay VKSTATUS")
    elif cmd == "seed":
        m = re.match(r"(\d+)/(\d+)\s+(\S+)", rest[len("seed"):].strip())
        if not m:
            _send("#relay> формат (как T64): #relay SEED <n>/<всего> <данные b64>")
        else:
            _seed_save(m)
    elif cmd == "seedrun":
        threading.Thread(target=_bg, args=(_seedrun,), daemon=True).start()
    elif cmd == "make":
        p = rest.split()
        n = int(p[1]) if len(p) >= 2 and p[1].isdigit() else 4  # v19.4.12: партия 4
        threading.Thread(target=_bg, args=(_cmd_make, n), daemon=True).start()


def _help_text():
    return ("#relay> КОМАНДЫ v2.1\n"
            "Старые: PING · NETTEST · T64 n/всего … · IMG (подпись фото) · "
            "RUN [board|load|dir] [от] [до] · VERIFY · LOGINTEST · CODE <что> <код> · STOP\n"
            "Конвейер рекламщика:\n"
            "SCOUT — разведка поисковиков, поиск площадок\n"
            "SITES — реестр площадок\n"
            "FACTORY — образцы текстов\n"
            "ADV [от] [до] — размещение на готовых площадках\n"
            "ADVONE <домен> <№> — пробное размещение\n"
            "ADDSITE <url> … — добавить доски вручную (до 5)\n"
            "GOODS — список товаров tasks.json\n"
            "STATE — полный статус\n"
            "REPORT — ПОЛНЫЙ отчёт: VK, сайт, консультанты, площадки, публикации\n"
            "ПУЛЬТ — в личке бота: кнопки ОТЧЁТ/САЙТ/ПЛОЩАДКИ… или просто слово\n"
            "PLACED — все публикации со ссылками\n"
            "VKRECOVER — воскресить товары из старых постов стены VK\n"
            "VKRUN [от] [до] — посты товаров на стену VK\n"
            "LIMIT <на_сайт> <всего> — дневные лимиты\n"
            "LIMITPRD <n> — планов в день делает фабрика\n"
            "SKIP/ALLOW <домен> — стоп-лист\n"
            "TRENDS — тренды России → темы для Фабрики (v19)\n"
            "EMAIL <адрес> — почта для регистраций\n"
            "PHONE <номер> — телефон для полей «телефон» на досках\n"
            "AUTO ON|OFF — автопилот\n"
            "Ответ на капчу площадки: CODE dom:<домен> <цифры>")


def _nettest():
    try:
        t0 = time.time()
        r = requests.get(BASE + "/", timeout=25, headers=UA)
        _send(f"#relay> NETTEST: HTTP {r.status_code} за {time.time()-t0:.1f} с, "
              f"{len(r.text)} байт — путь открыт ✅")
    except Exception as e:
        _send(f"#relay> NETTEST: сайт недоступен: {str(e)[:160]} ❌")


# ---------------- сайт x99999.ru (v1 + автозапуск v2.1.1) ----------------
def _site_auth_list():
    """Варианты входа: site_auth.json + базовый набор. v16.3: файл ДОПОЛНЯЕТ
    список, а не заменяет — раньше из-за файла «Аббат» не тестировался вовсе."""
    p = os.path.join(WORK, "site_auth.json")
    base = [{"user": "Аббат", "pwd": SITE_PASS},
            {"user": "Аббат", "pwd": "8Kn0R2H3SH"},
            {"user": "tft999@ya.ru", "pwd": SITE_PASS},
            {"user": "tft999@ya.ru", "pwd": "8Kn0R2H3SH"},
            {"user": "TFT999@ya.ru", "pwd": SITE_PASS},
            {"user": SITE_USER, "pwd": SITE_PASS}]
    if os.path.exists(p):
        try:
            v = json.load(open(p, encoding="utf-8"))
            if isinstance(v, list) and v:
                seen, out = set(), []
                for c in list(v) + base:
                    k = (str(c.get("user")), str(c.get("pwd")))
                    if k not in seen:
                        seen.add(k)
                        out.append(c)
                return out
        except Exception:
            pass
    return base


def _site_logged(t):
    """Мы вошли: слова «Панель управления» ИЛИ страница большая и без формы пароля
    (новая панель uCoz — SPA-оболочка, слов «Панель управления» в HTML может не быть)."""
    if "Панель управления" in t or "Вы вошли" in t:
        return True
    return 'name="password"' not in t and len(t) > 3000


def _attr(t, name):
    """Значение атрибута HTML-тега: с кавычками или без (uCoz пишет name=a value=dologin)."""
    m = re.search(name + r'=["\']([^"\']*)["\']', t, re.I) or \
        re.search(name + r"=([^\s>]+)", t, re.I)
    return m.group(1) if m else None


def _parse_pass_form(h):
    """Первая форма с полем password: (action, поля со скрытыми value, имя поля логина).
    Понимает кавыченные И безкавычные атрибуты — без этого терялись
    скрытые поля uCoz (a=dologin, ss=1) и вход не проходил."""
    for fm in re.findall(r"<form[^>]*>.*?</form>", h, re.S | re.I):
        if not re.search(r"name=[\"']?password", fm, re.I):
            continue
        act = re.search(r'action=["\']?([^"\'\s>]+)', fm, re.I)
        fields = {}
        user_key = None
        for mm in re.finditer(r"<input[^>]*>", fm, re.I):
            t = mm.group(0)
            nm = _attr(t, "name")
            if not nm:
                continue
            vv = _attr(t, "value")
            ty = _attr(t, "type")
            ty = ty.lower() if ty else "text"
            if ty in ("submit", "button", "image"):
                continue
            fields[nm] = vv if vv is not None else ""
            kl = nm.lower()
            if "pass" in kl:
                fields[nm] = ""
            elif kl in ("user", "username", "login", "email", "mail"):
                user_key = nm
        return ((act.group(1) if act else "/panel/"), fields, user_key)
    return None


def _cookie_session():
    """v16.2: сессия из куков браузера (relay_work/site_cookies.json).
    Куки сняты с x99999.ru уже вошедшего админа — вход без пароля."""
    p = os.path.join(WORK, "site_cookies.json")
    try:
        raw = json.load(open(p, encoding="utf-8"))
    except Exception:
        return None, "нет файла site_cookies.json (команда #relay COOKIE)"
    if isinstance(raw, dict):
        raw = [f"{k}={v}" for k, v in raw.items()]
    s = requests.Session()
    s.headers.update(UA)
    n = 0
    for line in raw:
        for kv in str(line).replace("\t", "; ").replace("\n", "; ").split(";"):
            kv = kv.strip()
            if "=" not in kv:
                continue
            k, v = kv.split("=", 1)
            k, v = k.strip(), v.strip().strip('"').strip("'")
            if k and v:
                try:
                    s.cookies.set(k, v, domain="x99999.ru")
                    n += 1
                except Exception:
                    pass
    if not n:
        return None, "в файле нет ни одной пары имя=значение"
    try:
        home = s.get(BASE + "/", timeout=40)
        t = home.text
        marks = [m for m in ("вы вошли как", ">выход<", ">выйти<")
                 if m in t.lower()]
        r2 = s.get(BASE + "/panel/?a=cp", timeout=40)
        pw = bool(re.search(r'name=["\']?password', r2.text, re.I))
        if _site_logged(r2.text) or marks:
            return s, "куки " + str(n) + " шт приняты, вход признан: " + \
                   (", ".join(marks) or "панель открыта без пароля")
        return None, ("куки " + str(n) + " шт есть, но вход не признан: "
                      "гл.стр " + str(len(t)) + "b " +
                      (", ".join(marks) or "без признаков входа") +
                      ", панель: пароль-форма " + ("есть" if pw else "нет"))
    except Exception as e:
        return None, "куки не применились: " + str(e)[:80]


def _cookie_probe():
    s, msg = _cookie_session()
    if s is not None:
        _send("#relay> 🍪 " + msg + " ✅ Можно запускать: #relay RUN")
    else:
        _send("#relay> 🍪 куки не сработали: " + msg +
              "\nПроверь, что куки скопированы с x99999.ru при входе на ФРОНТЕНТ "
              "(главная, «Вы вошли как Аббат»), и пришли снова.")


def _site_login():
    # v16.2: сначала пробуем сессию из куков браузера
    try:
        sc_s, _sc_msg = _cookie_session()
        if sc_s is not None:
            return sc_s, True
    except Exception:
        pass
    errs = []
    for cred in _site_auth_list():
        user, pwd = str(cred.get("user", SITE_USER)), str(cred.get("pwd", SITE_PASS))
        s = requests.Session()
        s.headers.update(UA)
        try:
            p0 = s.get(BASE + "/panel/", timeout=40)
            open(os.path.join(WORK, "diag_panel_before.html"), "w",
                 encoding="utf-8").write(p0.text)
            code = ""
            m = re.search(r'src="([^"]*secure[^"]*)"', p0.text)
            if m and _need_captcha(p0.text):
                img = m.group(1)
                if img.startswith("/"):
                    img = BASE + img
                try:
                    cr = s.get(img, timeout=40)
                    cap = os.path.join(WORK, "captcha_login.png")
                    open(cap, "wb").write(cr.content)
                    _send_photo(cap, "#relay> CAPTCHA на входе в панель сайта — "
                                     "ответьте: #relay code login <цифры>")
                    ev = _code_wait.setdefault("login", threading.Event())
                    ev.clear()
                    if ev.wait(timeout=600):
                        code = _codes.get("login", "")
                except Exception as e:
                    errs.append("капча входа: " + str(e)[:80])
            variants = []
            pf = _parse_pass_form(p0.text)
            if pf:
                act, fields, ukey = pf
                fields = dict(fields)
                if ukey:
                    fields[ukey] = user
                for nm in list(fields):
                    if "pass" in nm.lower():
                        fields[nm] = pwd
                if code:
                    fields["code"] = code
                url = act if act.startswith("http") else \
                    BASE + (act if act.startswith("/") else "/" + act)
                variants.append((url, fields, "форма панели"))
            sub = {"user": user, "password": pwd, "a": "dologin", "ss": 1,
                   "uri": "/panel/"}
            if code:
                sub["code"] = code
            variants.append((BASE + "/panel/sub/", sub, "panel/sub"))
            for url, data, label in variants:
                pr = s.post(url, data=data, timeout=40,
                            headers={"Referer": BASE + "/panel/"})
                pb = pr.text
                open(os.path.join(WORK, "diag_post_last.html"), "w",
                     encoding="utf-8").write(pb)
                low = pb.lower()
                marks = [m for m in ("неправильн", "неверн", "некоррект",
                                     "ошибка", "подтвер", "введите код")
                         if m in low]
                logged_marks = [m for m in ("вы вошли как", ">выход<", "a=exit")
                                if m in low]
                try:
                    sc = ",".join(x.split("=")[0] for x in
                                  pr.raw.headers.getlist("Set-Cookie"))[:80]
                except Exception:
                    sc = "—"
                home = s.get(BASE + "/", timeout=40)
                t3 = home.text
                hmarks = [m for m in ("вы вошли как", ">выход<", ">выйти<")
                          if m in t3.lower()]
                r2 = s.get(BASE + "/panel/?a=cp", timeout=40)
                t2 = r2.text
                open(os.path.join(WORK, "diag_login_last.html"), "w",
                     encoding="utf-8").write(t2)
                chain = "→".join(str(h.status_code) for h in pr.history) or "-"
                if _site_logged(t2) or hmarks:
                    return s, True
                if len(pb.strip()) <= 8:
                    errs.append(f"{user} [{label}]: почти пустой ответ "
                                f"({len(pb)}b): {pb[:20]!r}, цеп:{chain} — "
                                f"продолжаю остальные попытки")
                    time.sleep(4)
                    continue
                pw = bool(re.search(r'name=["\']?password', t2, re.I))
                tb = f", тело:{pb[:40]!r}" if len(pb) <= 80 else ""
                errs.append(f"{user} [{label}]: POST {pr.status_code}/{len(pb)}b"
                            f" цеп:{chain}{tb}"
                            f"{'/ошибка:' + ','.join(marks) if marks else ''}"
                            f"{'/вход-признак' if logged_marks else ''}"
                            f", sc:{sc} → панель {r2.status_code}/{len(t2)}b, "
                            f"пароль-форма {'есть' if pw else 'нет'}, "
                            f"гл.стр: {','.join(hmarks) or 'нет'}")
        except Exception as e:
            errs.append(f"{user}: {str(e)[:90]}")
        time.sleep(6)  # v16.1: пауза против флуд-контроля uCoz
    return None, "; ".join(errs[:8])


def _site_probe():
    """Диагностика: что реально видит бот на страницах входа сайта."""
    rep = []
    s = requests.Session()
    s.headers.update(UA)
    h = ""
    try:
        r = s.get(BASE + "/panel/", timeout=40)
        h = r.text
        open(os.path.join(WORK, "probe_panel.html"), "w", encoding="utf-8").write(h)
        title = (re.findall(r"<title>(.*?)</title>", h, re.I | re.S) or ["—"])[0]
        rep.append(f"/panel/: HTTP {r.status_code}, {len(h)}b, титул «{title[:70]}»")
        forms = []
        for fm in re.findall(r"<form[^>]*>.*?</form>", h, re.S | re.I)[:4]:
            act = re.search(r'action=["\']?([^"\'\s>]+)', fm, re.I)
            names = re.findall(r'name=["\']?([^"\'\s>]+)["\']?', fm, re.I)
            forms.append("action=" + (act.group(1) if act else "—") + " поля=" +
                         ",".join(dict.fromkeys(names))[:80])
        rep.append("формы: " + (" || ".join(forms) if forms else "не найдены"))
        rep.append("капча на входе: " + ("ДА" if _need_captcha(h) else "нет"))
    except Exception as e:
        rep.append("/panel/: ошибка " + str(e)[:120])
    if h:
        try:
            fm0 = re.search(r"<form[^>]*>.*?</form>", h, re.S | re.I)
            _send("#relay> ФОРМА ВХОДА /panel/ (как есть):\n" +
                  (fm0.group(0)[:4000] if fm0 else "не найдена"))
            hid = [( _attr(t,"name"), _attr(t,"value"), _attr(t,"type"))
                   for t in re.findall(r"<input[^>]*>", fm0.group(0), re.I)]
            hid = [(n, v, ty) for n, v, ty in hid if n]
            _send("#relay> СКРЫТЫЕ ПОЛЯ ФОРМЫ: " + "; ".join(
                f"{n}={'' if v is None else v[:40]}({ty or 'text'})" for n, v, ty in hid)[:900])
            scripts = re.findall(r"<script[^>]*>.*?</script>", h, re.S | re.I)
            body = "\n---\n".join(scripts)[:3000]
            _send(("#relay> СКРИПТЫ страницы входа (первые 3000 зн.):\n" + body)
                  if body else "#relay> СКРИПТЫ страницы входа: нет")
        except Exception as e:
            _send("#relay> дамп формы/скриптов: " + str(e)[:100])
        try:
            pf = _parse_pass_form(h)
            if pf:
                act, fields0, ukey = pf
                for cred in _site_auth_list():
                    u, pwd = str(cred.get("user")), str(cred.get("pwd"))
                    fields = dict(fields0)
                    if ukey:
                        fields[ukey] = u
                    for nm in list(fields):
                        if "pass" in nm.lower():
                            fields[nm] = pwd
                    url = act if act.startswith("http") else \
                        BASE + (act if act.startswith("/") else "/" + act)
                    sp = s.post(url, data=fields, timeout=40,
                                headers={"Referer": BASE + "/panel/"})
                    open(os.path.join(WORK, "probe_post.html"), "w",
                         encoding="utf-8").write(sp.text)
                    low = sp.text.lower()
                    em = [m for m in ("неправильн", "неверн", "некоррект",
                                      "ошибка", "подтвер", "введите код")
                          if m in low]
                    hm = [m for m in ("вы вошли как", ">выход<", ">выйти<")
                          if m in low]
                    try:
                        sc = ",".join(x.split("=")[0] for x in
                                      sp.raw.headers.getlist("Set-Cookie"))[:80]
                    except Exception:
                        sc = "—"
                    chain = "→".join(str(x.status_code) for x in sp.history) or "-"
                    tb = f", тело: {sp.text[:20]!r}" if len(sp.text) <= 60 else ""
                    rep.append(f"POST [{u} / …{pwd[-3:]}]: HTTP {sp.status_code}, "
                               f"{len(sp.text)}b, цеп:{chain}{tb}, "
                               f"ошибка-маркеры: {','.join(em) or 'нет'}, "
                               f"вход-маркеры: {','.join(hm) or 'нет'}, sc: {sc}")
                    if len(sp.text.strip()) <= 8:
                        if sp.text.strip():
                            rep.append("↑ код «" + sp.text.strip()[:12] +
                                       "» — неверная пара (отказ uID), пробую следующую")
                            time.sleep(2)
                            continue
                        rep.append("↑ пустой ответ — похоже на "
                                   "флуд-контроль; остальные POST отменены")
                        break
                    try:
                        r2p = s.get(BASE + "/panel/?a=cp", timeout=40)
                        if _site_logged(r2p.text):
                            rep.append("↑ ЭТОТ ВАРИАНТ РАБОТАЕТ [" + u +
                                       "] — RUN пройдёт с ним")
                            break
                    except Exception:
                        pass
                    if hm and not em:
                        rep.append("↑ ЭТОТ ВАРИАНТ РАБОТАЕТ [" + u +
                                   "] — RUN пройдёт с ним")
                        break
            else:
                rep.append("контрольные POST: форма входа не найдена")
        except Exception as e:
            rep.append("контрольные POST: " + str(e)[:100])
    try:
        r2 = s.get(BASE + "/panel/?a=cp", timeout=40)
        t2 = r2.text
        open(os.path.join(WORK, "probe_panel_cp.html"), "w", encoding="utf-8").write(t2)
        rep.append(f"/panel/?a=cp без входа: HTTP {r2.status_code}, {len(t2)}b, "
                   "пароль-форма " +
                   ("есть" if re.search(r'name=["\']?password', t2, re.I) else "нет"))
    except Exception as e:
        rep.append("/panel/?a=cp: ошибка " + str(e)[:120])
    try:
        r3 = s.get(BASE + "/", timeout=40)
        h3 = r3.text
        open(os.path.join(WORK, "probe_home.html"), "w", encoding="utf-8").write(h3)
        found = False
        for fm in re.findall(r"<form[^>]*>.*?</form>", h3, re.S | re.I):
            if re.search(r"name=[\"']?password", fm, re.I):
                act = re.search(r'action=["\']?([^"\'\s>]+)', fm, re.I)
                names = re.findall(r'name=["\']?([^"\'\s>]+)["\']?', fm, re.I)
                rep.append("гл. страница, форма входа: action=" +
                           (act.group(1) if act else "—") + " поля=" +
                           ",".join(dict.fromkeys(names))[:80])
                found = True
                break
        if not found:
            rep.append("гл. страница: формы входа с паролем нет")
    except Exception as e:
        rep.append("/: ошибка " + str(e)[:120])
    try:
        rep.append("cookies: " + (", ".join(sorted({c.name for c in s.cookies})) or "нет"))
    except Exception:
        pass
    rep.append("HTML целиком сохранён в relay_work: probe_panel.html, "
               "probe_panel_cp.html, probe_home.html (можно скачать из панели "
               "bot-hosting и прислать агенту).")
    _send("#relay> 🔍 ПРОБ САЙТА x99999.ru\n" + "\n".join(rep))


def _login_try(user, pwd):
    """Одна попытка входа на САЙТ (фронтенд-форма, не /panel/).
    Возвращает (session|None, описание попытки)."""
    s = requests.Session()
    s.headers.update(UA)
    try:
        h0 = s.get(BASE + "/", timeout=45).text
    except Exception as e:
        return None, f"гл.страница не открылась: {str(e)[:80]}"
    act, fields, ukey = None, {}, None
    for fm in re.findall(r"<form[^>]*>.*?</form>", h0, re.S | re.I):
        if re.search(r'name=["\']?password', fm, re.I):
            pf = _parse_pass_form(fm)
            if pf:
                act, fields, ukey = pf
                break
    if act:
        url = act if act.startswith("http") else \
            BASE + (act if act.startswith("/") else "/" + act)
        where = "форма гл.стр → " + url.split("?")[-1][:50]
    else:
        url = BASE + "/panel/sub/"
        fields = {"user": user, "password": pwd, "a": "dologin", "ss": 1,
                  "uri": "/"}
        where = "стандарт /panel/sub/ uri=/"
    data = dict(fields)
    if ukey:
        data[ukey] = user
    for nm in list(data):
        if "pass" in nm.lower():
            data[nm] = pwd
    try:
        pr = s.post(url, data=data, timeout=45, headers={"Referer": BASE + "/"})
    except Exception as e:
        return None, f"POST не прошёл: {str(e)[:80]}"
    chain = "→".join(str(h.status_code) for h in pr.history) or "-"
    try:
        h1 = s.get(BASE + "/", timeout=45).text
    except Exception:
        h1 = pr.text
    marks = [m for m in ("вы вошли как", ">выход<", ">выйти<",
                         "личный профиль", "мои материалы") if m in h1.lower()]
    if marks:
        return s, (f"OK ✅ POST {pr.status_code} цеп:{chain} ({where}), "
                   f"признаки входа: {','.join(marks[:3])}")
    cap2 = bool(re.search(r"введите код|secure[/-]", (pr.text + h1)[:200000], re.I))
    return None, (f"нет ❌ POST {pr.status_code}/{len(pr.text)}b цеп:{chain} ({where})"
                  f"{', КАПЧА на входе' if cap2 else ''}")


def _rights_probe(s):
    """Что даёт сессия: панель, права на материалы, группа."""
    out = []
    try:
        t2 = s.get(BASE + "/panel/?a=cp", timeout=45).text
        out.append("  панель той же сессией: " +
                   ("ОТКРЫТА ✅" if _site_logged(t2) else "нет (снова форма входа)"))
    except Exception as e:
        out.append("  панель: ошибка " + str(e)[:60])
    entry = ""
    lb = ""
    try:
        lb = s.get(BASE + "/board/", timeout=45).text
        m = re.search(r'href="(https?://[^"\']+/board/[^"\']+)"', lb)
        if m:
            entry = m.group(1)
            p1 = s.get(entry, timeout=45).text
            edit = bool(re.search(r"Редактировать материал", p1, re.I))
            out.append("  запись доски " + entry.rsplit("/", 1)[-1][:40] + ": " +
                       ("кнопки «Редактировать материал» ЕСТЬ ✅ (админ-права на материалы)"
                        if edit else "редактирование недоступно (права ограничены?)"))
    except Exception as e:
        out.append("  права на материалы: ошибка " + str(e)[:70])
    try:
        prof = ""
        for src in (lb, ""):
            mm = re.search(r'href="([^"]*index/8[^"]*)"', src, re.I)
            if mm:
                prof = mm.group(1)
                break
        if not prof:
            hm = s.get(BASE + "/", timeout=45).text
            mm = re.search(r'href="([^"]*index/8[^"]*)"', hm, re.I)
            prof = mm.group(1) if mm else ""
        if prof:
            uu = prof if prof.startswith("http") else BASE + prof
            pp = s.get(uu, timeout=45).text
            gm = re.search(r"Группа[:;]\s*(?:<[^>]*>\s*)*([^<]{2,40})", pp)
            out.append("  профиль: Группа: " + (gm.group(1).strip() if gm else "не найдена"))
    except Exception as e:
        out.append("  группа: ошибка " + str(e)[:60])
    return "\n".join(out)


def _logintest():
    """Проба входа на САЙТ паролем сайта UcQ18KHn6a (не панель).
    3 логина, пауза 5с, стоп на первом успехе."""
    pwd = "UcQ18KHn6a"
    combos = [("z6857392", pwd), ("TFT999@ya.ru", pwd), ("TFT999", pwd)]
    rep = ["🔍 LOGINTEST: вход на САЙТ x99999.ru (фронтенд-форма, не панель)"]
    for user, p in combos:
        s, info = _login_try(user, p)
        rep.append(f"  {user} / …{p[-3:]}: {info}")
        if s is not None:
            rep.append(_rights_probe(s))
            break
        time.sleep(5)
    else:
        rep.append("  ни одна пара на фронтенде не сработала → гостевой режим (v7) "
                   "или ключ uAPI")
    _send("\n".join(rep)[:3500])

def _hidden_fields(h):
    f = {}
    for m in re.finditer(r'<input[^>]*type="hidden"[^>]*>', h):
        t = m.group(0)
        nm = re.search(r'name="([^"]+)"', t)
        vl = re.search(r'value="([^"]*)"', t)
        if nm:
            f[nm.group(1)] = vl.group(1) if vl else ""
    return f


def _get_form(s, section, tries=3):
    last = ""
    for _ in range(tries):
        try:
            r = s.get(f"{BASE}/{section}/0-0-0-0-1", timeout=45)
            if r.status_code == 200 and len(r.text) > 5000:
                return r.text
            last = f"HTTP {r.status_code}, {len(r.text)}b"
        except Exception as e:
            last = str(e)[:150]
        time.sleep(3)
    raise RuntimeError(f"форма {section} не загрузилась: {last}")


def _need_captcha(h):
    return ("Код безопасности" in h) or ('name="code"' in h) or ("secure/?f=" in h)


def _pick_ocat(h, section):
    """Категория add-формы: подбираем по названию рядом с radio name="ocat"."""
    want = {"board": ("цифров", "программ", "электрон", "обучен", "курс", "книг",
                      "услуг", "бизнес", "интернет", "прода", "разн", "товар"),
            "load": ("план", "бизнес", "гайд", "цифров", "книг", "программ", "магаз", "прода", "товар"),
            "dir": ("интернет", "бизнес", "реклам", "магаз", "услуг", "потре")}.get(section, ())
    avoid = ("хозяйств", "животн", "одежд", "продукт", "строй", "мебел", "бижут")
    best = None
    first = None
    for m in re.finditer(r'name="ocat"[^>]*value="(\d+)"[^>]*>', h):
        val = m.group(1)
        nxt = h.find("<input", m.end())
        if nxt < 0:
            nxt = m.end() + 160
        txt = re.sub(r"<[^>]+>", " ", h[m.end():min(nxt, m.end() + 160)]).lower()
        if first is None:
            first = val
        hit = any(w in txt for w in want)
        bad = any(w in txt for w in avoid)
        if hit and not bad:
            return val
        if hit and best is None:
            best = val
    return best or first


def _file_inputs(h):
    out = []
    for m in re.finditer(r'<input[^>]*type="file"[^>]*>', h, re.I):
        nm = re.search(r'name="([^"]+)"', m.group(0))
        if nm and nm.group(1) not in out:
            out.append(nm.group(1))
    return out


def _form_names(h):
    names = set()
    for mm in re.finditer(r"<(input|select|textarea)[^>]*>", h, re.I):
        t = mm.group(0)
        nm = re.search(r'name=["\']?([^"\'>\s]+)', t, re.I)
        if nm:
            names.add(nm.group(1))
    return names


def _select_option(h, name, want_labels):
    """Значение option с нужной подписью в select name=..."""
    m = re.search(r'<select[^>]*name=["\']?' + name + r'["\'][^>]*>(.*?)</select>',
                  h, re.S | re.I)
    if not m:
        return None
    for om in re.finditer(r'<option[^>]*value=["\']?([^"\'>]*)["\']?[^>]*>(.*?)</option>',
                          m.group(1), re.S | re.I):
        label = re.sub(r"<[^>]+>", " ", om.group(2)).lower()
        if any(w in label for w in want_labels):
            return om.group(1)
    return None


_VITRINA = "https://x99999.ru/load/"

_COVER_COLORS = {  # (низ градиента, верх) — бренд «Тройка» по категории
    "ai": ((13, 25, 38), (43, 84, 150)), "family": ((44, 30, 20), (150, 84, 52)),
    "edu": ((16, 34, 28), (34, 120, 88)), "money": ((30, 24, 12), (168, 126, 44)),
    "work": ((20, 24, 44), (78, 96, 178)), "home": ((34, 20, 26), (172, 84, 102)),
    "kitchen": ((40, 26, 14), (196, 108, 46)), "road": ((18, 24, 34), (98, 118, 152)),
    "health": ((14, 36, 32), (36, 142, 106)),
}
_CAT_HINTS = {
    "ai": ("промпт", "нейросет", "gpt", "ии ", "chatgpt", "chat gpt", "астрой"),
    "family": ("ребен", "ребён", "семь", "школьник", "дет", "родител", "учебу", "учёб"),
    "edu": ("язык", "англ", "курс", "навык", "учить", "изуч"),
    "money": ("бюджет", "финанс", "деньг", "эконом", "зарплат"),
    "work": ("резюме", "работ", "карьер", "фриланс"),
    "home": ("дом", "квартир", "ремонт", "уборк"),
    "kitchen": ("меню", "рецепт", "кухн", "готов"),
    "road": ("путешеств", "поездк", "маршрут", "авто", "выходн"),
    "health": ("здоров", "привычк", "режим дня", "спорт", "сон"),
}


def _cat_of_prod(p):
    """Категория товара: cat из карточки или по ключевым словам названия."""
    cat = (p.get("cat") or "").lower()
    if cat in _COVER_COLORS:
        return cat
    try:
        import shop_ai  # noqa: PLC0415
        c = shop_ai._classify_cat(p.get("title") or "")
        if c in _COVER_COLORS:
            return c
    except Exception:
        pass
    t = (p.get("title") or " ").lower() + " " + (p.get("brief") or " ").lower()
    for c, hints in _CAT_HINTS.items():
        if any(h in t for h in hints):
            return c
    return "ai"


def _cover_png(num, p=None):
    """v19.4.18: УНИКАЛЬНАЯ обложка объявления (PIL), кэш relay_work/img/cover_<num>.png.
    Решает «фото одни и те же»: у каждого товара свой цвет/иконка/название/цена."""
    p = p or {}
    idir = os.path.join(WORK, "img")
    try:
        os.makedirs(idir, exist_ok=True)
    except Exception:
        pass
    out = os.path.join(idir, f"cover_{num}.png")
    if os.path.exists(out) and os.path.getsize(out) > 5000:
        return out
    try:
        from PIL import Image, ImageDraw, ImageFont
    except Exception:
        return None
    fdir = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "assets", "fonts")
    fb = os.path.join(fdir, "DejaVuSans-Bold.ttf")
    fr = os.path.join(fdir, "DejaVuSans.ttf")
    if not os.path.exists(fb):
        fb = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
        fr = "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"
    if not os.path.exists(fb):
        return None
    cat = _cat_of_prod(p)
    c0, c1 = _COVER_COLORS.get(cat, ((13, 25, 38), (150, 92, 34)))
    W0, H0 = 900, 640
    im = Image.new("RGB", (W0, H0), c0)
    d = ImageDraw.Draw(im)
    for i in range(H0):                      # вертикальный градиент
        t = i / H0
        col = tuple(int(a + (b - a) * (1 - t)) for a, b in zip(c0, c1))
        d.line([(0, i), (W0, i)], fill=col)
    d.rectangle([16, 16, W0 - 17, H0 - 17], outline=(255, 255, 255), width=3)
    # иконка категории из фотопула
    try:
        ic = os.path.join(_pool_dir(), POOL_MAP.get(cat, "cat_other.png"))
        if os.path.exists(ic):
            ico = Image.open(ic).convert("RGBA")
            ico = ico.resize((190, 190), Image.LANCZOS)
            im.paste(ico, (W0 // 2 - 95, 66), ico)
    except Exception:
        pass
    f_big = ImageFont.truetype(fb, 40)
    f_mid = ImageFont.truetype(fr, 27)
    f_sml = ImageFont.truetype(fr, 23)
    title = re.sub(r"\s+", " ", str(p.get("title") or "Готовый бизнес-план")).strip()
    words, lines, cur = title.split(" "), [], ""
    for w in words:                          # до 3 строк по ~24 символа
        t2 = (cur + " " + w).strip()
        if len(t2) > 24 and cur:
            lines.append(cur)
            cur = w
        else:
            cur = t2
        if len(lines) == 2:
            break
    if cur and len(lines) < 3:
        lines.append(cur)
    y = 286
    d.text((W0 // 2, y - 6), "— готовый бизнес-план —", font=f_sml, fill=(235, 238, 245), anchor="ma")
    y += 44
    for ln in lines:
        d.text((W0 // 2, y), ln, font=f_big, fill=(255, 255, 255), anchor="ma")
        y += 52
    price = p.get("price") or ""
    if price:
        pl = f"{price} ₽"
        bw = 190
        d.rounded_rectangle([W0 // 2 - bw // 2, y + 26, W0 // 2 + bw // 2, y + 86],
                            radius=14, fill=(242, 140, 30))
        d.text((W0 // 2, y + 40), pl, font=f_mid, fill=(20, 24, 34), anchor="ma")
    d.text((W0 // 2, H0 - 62), "Бизнес-планы «ГОТОВЫЙ СТАРТ» · x99999.ru",
           font=f_sml, fill=(255, 255, 255), anchor="ma")
    im.save(out)
    return out


_RE_URL = re.compile(r'(?<!href=")(?<!">)(https?://[^\s<"\']+)')


def _htmlize(text):
    """v19.4.18: голые URL → <a href> (в html-режиме uCoz простые адреса
    НЕ кликаются — «ссылки не живые»), переводы строк → <br>.
    Уже размеченные ссылки не трогаем (lookbehind на href=" и ">)."""
    t = _RE_URL.sub(r'<a href="\1">\1</a>', str(text or ""))
    return t.replace("\n", "<br>")


def _link_block(p):
    """v19.4.18: ссылочный блок в тексте КАЖДОГО объявления (витрина, бот, канал, контакты)."""
    buy = p.get("buy_link") or "https://t.me/www5xxx_mk_75_bot"
    return ("\n\n🔗 Все бизнес-планы «ГОТОВЫЙ СТАРТ» (витрина): https://x99999.ru/load/"
            "\n🤖 Заказ и мгновенная выдача файла: " + buy +
            "\n💬 Канал новинок: https://t.me/poleznye_gaidy"
            "\n☎️ +7 953 588-51-05 · x99999@ya.ru · Константин")


def _map_fields(section, h, p):
    """v3: собираем data строго по полям, реально присутствующим в форме.
    Board требует телефон и e-mail — их отсутствие и валило прошлые попытки.
    Все ссылочные поля: продукт (buy), магазин (shop), канал MAX — из текста."""
    data = _hidden_fields(h)
    names = _form_names(h)
    oc = _pick_ocat(h, section)
    if oc:
        data["ocat"] = oc
    buy = p.get("buy_link", "")
    shop = p.get("shop_url", "https://t.me/www5xxx_mk_75_bot")

    def setf(key, val):
        if key in names:
            data[key] = val

    lb = _link_block(p)
    if section == "board":
        setf("title", p.get("title", ""))
        setf("brief", p.get("brief", ""))
        setf("description", p.get("brief", ""))
        msg_b = p.get("board_message", p.get("brief", ""))
        # v19.4.18: полное объявление ВСЕГДА с витриной, ботом и каналом
        if "x99999.ru/load" not in (msg_b or ""):
            msg_b = (msg_b or "") + lb
        setf("message", _htmlize(msg_b))      # v19.4.18: живые ссылки
    elif section == "load":
        setf("title", p.get("load_title", p.get("title", "")))
        setf("brief", p.get("brief", ""))
        setf("description", p.get("brief", ""))
        msg_l = p.get("load_desc", p.get("board_message", p.get("brief", "")))
        if "x99999.ru/load" not in (msg_l or ""):
            msg_l = (msg_l or "") + lb
        setf("message", _htmlize(msg_l))      # v19.4.18: живые ссылки
    else:
        setf("title", p.get("dir_title", p.get("title", "")))
        msg_d = p.get("dir_desc", p.get("brief", ""))
        if "x99999.ru/load" not in (msg_d or ""):
            msg_d = (msg_d or "") + lb
        setf("message", _htmlize(msg_d))      # v19.4.18: живые ссылки
        # и краткое в списке — с витриной и живыми ссылками
        setf("description", _htmlize(p.get("brief", "") + lb))

    # формат полного описания — HTML, если форма позволяет
    setf("message_type", "html")

    # контактные поля (любые встречающиеся имена)
    for key in ("aname", "name"):
        setf(key, "Константин")
    for key in ("aemail", "email"):
        setf(key, "x99999@ya.ru")
    site_val = _VITRINA if section == "dir" else shop
    for key in ("asite", "author_site", "site", "web", "web_site", "website",
                "homepage", "sait", "user_site", "ssite"):
        setf(key, site_val)
    for key in ("phone", "aphone", "tel"):
        setf(key, "+79535885105")
    setf("other1", "Красноярск")
    setf("other2", buy)
    setf("other3", shop)

    # тип объявления: radio ad_type, иначе select-фильтр с «Продаю…»
    if re.search(r'name=["\']ad_type["\'][^>]*', h):
        data["ad_type"] = "3"
    else:
        for mm in re.finditer(r'name=["\'](filter\d+)["\']', h, re.I):
            fname = mm.group(1)
            val = _select_option(h, fname, ("прода", "товар", "услуг"))
            if val:
                data[fname] = val
                break

    if section == "load":
        for key in ("link", "url", "ss", "source"):
            if key in names:
                data[key] = buy
                break
    elif section == "dir":
        for key in ("url", "link", "surl", "web"):
            if key in names:
                data[key] = shop  # v17.7: «Перейти на сайт» → страница магазина
                break
    return data


# ---------------- uAPI (v17): публикация без входа и капч ----------------
def _uapi_token():
    try:
        j = json.load(open(os.path.join(WORK, "uapi_keys.json"), encoding="utf-8"))
        t = str(j.get("token") or "").strip()
        return t or None
    except Exception:
        return None


_UAPI_ADD = ["/uapi/{m}", "/uapi/{m}/add", "/uapi/{m}/entry", "/uapi/{m}/new",
             "/uapi/{m}/create", "/uapi/{m}/putadd", "/uapi/{m}/entries"]
_UAPI_GET = ["/uapi/{m}/category", "/uapi/{m}/cats", "/uapi/{m}/entries?page=1"]


def _label_field(h, label):
    """v17.3: имя поля формы по тексту лейбла (лейбл из ошибки API).
    v17.6: варианты с &nbsp;/неразрывным пробелом (uCoz так пишет лейблы)."""
    for variant in (label, label.replace(" ", "&nbsp;"),
                    label.replace(" ", "\u00a0")):
        try:
            m = re.search(re.escape(variant), h, re.I)
        except Exception:
            continue
        if m:
            im = re.search(r'name=["\']([A-Za-z0-9_\-]{2,32})["\']',
                           h[m.end():m.end() + 1500])
            if im:
                return im.group(1)
    return None


def _smart_fill(h, nm, label, p):
    """v17.3: осмысленное значение обязательного поля по смыслу лейбла."""
    ll = (label or "").lower()
    if any(w in ll for w in ("тип", "вид")):
        sv = _select_option(h, nm, ("прода", "услуг", "товар"))
        if sv:
            return sv
        for rm in re.finditer(r'name=["\']' + re.escape(nm) +
                              r'["\'][^>]*value=["\']([^"\']+)["\']',
                              h, re.I):
            seg = h[rm.end():rm.end() + 300].lower()
            if any(w in seg for w in ("прода", "услуг", "товар")):
                return rm.group(1)
        return "3"
    if any(w in ll for w in ("полное имя", "имя файла", "назван")):
        return str(p.get("title", "") or p.get("brief", "") or "Товар")[:100]
    if any(w in ll for w in ("город",)):
        return "Красноярск"
    if any(w in ll for w in ("телефон", "тел")):
        return "+79535885105"
    if any(w in ll for w in ("почт", "mail")):
        return "x99999@ya.ru"
    if any(w in ll for w in ("сайт", "ссылк", "url")):
        return str(p.get("buy_link", "") or p.get("shop_url", ""))
    if any(w in ll for w in ("цена", "стоимост")):
        return "300"
    return str(p.get("title", "") or "Товар")[:100]


def _uapi_call(meth, path, data=None, files=None):
    h = dict(UA)
    h["Authorization"] = "Bearer " + (_uapi_token() or "")
    h["Accept"] = "application/json"
    f = requests.request(meth, BASE + path, data=data, files=files,
                         headers=h, timeout=60)
    try:
        j = f.json()
    except Exception:
        j = None
    return f.status_code, j, f.text


def _uapi_probe():
    """v17.1: категории модулей через uAPI + тела ответов для диагностики."""
    if not _uapi_token():
        return None, "нет токена — команда: #relay APISET <токен>"
    rep, good = [], []
    for m in ("board", "load", "dir"):
        for path in [q.format(m=m) for q in _UAPI_GET]:
            try:
                st, j, txt = _uapi_call("GET", path)
                snip = (json.dumps(j, ensure_ascii=False)[:110] if j is not None
                        else txt[:110])
                rep.append(f"GET {path} -> {st} {snip}")
                if st == 200 and j is not None:
                    good.append(m)
                    break
            except Exception as e:
                rep.append(f"GET {path} -> сбой {str(e)[:60]}")
    return good, "\n".join(rep[:18])


def _apiset_probe():
    ok, rep = _uapi_probe()
    if ok is None:
        _send("#relay> 🟡 uAPI: " + rep)
    elif ok:
        _send("#relay> 🟢 uAPI отвечает для: " + ", ".join(ok) +
              "\n" + rep[:700] +
              "\nЗапуск: #relay RUN — публикация пойдёт через API (без капч и входа)")
    else:
        _send("#relay> 🟡 uAPI эндпоинты не ответили:\n" + rep[:700] +
              "\nПроверь в панели: Сайт -> uAPI -> модули включены "
              "(доска/файлы/каталог сайтов), ключ создан от имени Аббат; "
              "токен прислать целиком: #relay APISET <токен>")


def _post_one_api(section, p):
    """Один товар через uAPI: те же поля, что строит _map_fields для веб-формы
    (uCoz API зеркалит поля формы), минус капча/skey; фото — multipart-слотами."""
    s = requests.Session()
    s.headers.update(UA)
    try:
        h = _get_form(s, section)
        data = _map_fields(section, h, p)
    except Exception as e:
        return {"num": p["num"], "ok": False,
                "err": "форма/поля: " + str(e)[:120], "via": "api"}
    for k in list(data):
        if k.lower() in ("code", "skey", "seckey", "captcha", "seccode"):
            data.pop(k)
    # v17.1: канонические поля uAPI (по официальному примеру) поверх полей формы
    cat = data.pop("ocat", None) or data.pop("category", None) or "1"
    title = data.pop("title", "") or data.pop("name", "")
    brief = data.pop("brief", "") or data.pop("description", "")
    msg = data.pop("message", "")
    udata = {"category": str(cat), "title": str(title),
             "description": str(brief), "brief": str(brief),
             "message": str(msg), "pending": "0", "comments": "0", "ontop": "0",
             "description_type": "html", "message_type": "html",
             "html_message": "1", "html_brief": "1"}
    if section == "dir":
        # v19.4.18: каталог сайтов БЕЗ url давал site-shot «Invalid query /»
        # и мёртвую кнопку «Перейти на сайт» — теперь URL всегда ведёт в витрину
        udata["site"] = _VITRINA
        udata.setdefault("url", _VITRINA)
    udata.update({k: v for k, v in data.items() if v not in (None, "")})
    data = udata
    # v17.3: проактивно закрываем известные обязательные лейблы
    for lbl in ("Тип объявления", "Вид объявления", "Полное имя",
                "Полное имя файла"):
        nm = _label_field(h, lbl)
        if nm and nm not in data:
            data[nm] = _smart_fill(h, nm, lbl, p)
    # v17.4: текст-кандидаты «Полное имя» по именам полей формы
    try:
        nnames = set(_form_names(h))
    except Exception:
        nnames = set()
    for cn in ("fname", "fname1", "fname2", "fullname", "file_name", "yname",
               "pname", "polnoe", "f_name", "nfile", "filename"):
        if cn in nnames and cn not in data:
            data[cn] = str(p.get("title", "") or "Товар")[:100]
    if section == "load":
        # v17.5: «Ссылка для скачивания архива с другого сервера» = llink
        data.setdefault("llink", str(p.get("buy_link", "") or ""))
    ipath = _img_path(p.get("num"), p) or os.path.join(WORK, "img", p.get("image", ""))
    if not (ipath and os.path.exists(ipath)):
        # v17.5/v17.6: своего фото нет — готовое изображение из img/
        # (предпочитаем <=400Kb: лимиты слотов 450-500Kb)
        try:
            _idir = os.path.join(WORK, "img")
            _all = [f for f in os.listdir(_idir)
                    if f.lower().endswith((".jpg", ".jpeg", ".png"))
                    and os.path.getsize(os.path.join(_idir, f)) > 1000]
            _ok = [f for f in _all
                   if os.path.getsize(os.path.join(_idir, f)) <= 400_000]
            _pool = _ok or _all
            if _pool:
                _pool.sort(key=lambda f: os.path.getmtime(
                    os.path.join(_idir, f)))
                ipath = os.path.join(_idir, _pool[-1])
        except Exception:
            pass
    if not (ipath and os.path.exists(ipath)):
        # v17.5: изображений нет вообще — PNG-заглушка
        try:
            os.makedirs(os.path.join(WORK, "img"), exist_ok=True)
            ipath = os.path.join(WORK, "img", "_placeholder.png")
            if not os.path.exists(ipath):
                import base64
                open(ipath, "wb").write(base64.b64decode(
                    "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNk"
                    "YPhfDwAChwGA60e6kgAAAABJRU5ErkJggg=="))
        except Exception:
            pass
    slots = []
    if ipath and os.path.exists(ipath):
        mime = "image/png" if ipath.lower().endswith(".png") else "image/jpeg"
        fnames = {"file1", "file2", "file3", "photo", "fphoto", "ss", "scr",
                  "screen", "skrin", "img", "image", "f1", "f2", "f3", "fd",
                  "img1", "img2", "img3", "img0", "file0", "file4",
                  "ss1", "scr1", "screen1", "fd1",
                  "file", "img4", "img5"}
        for fm in re.finditer(
                r'type=["\']file["\'][^>]*?name=["\']([A-Za-z0-9_\-]{2,32})["\']'
                r'|name=["\']([A-Za-z0-9_\-]{2,32})["\'][^>]*?type=["\']file["\']',
                h, re.I):
            fnames.add(fm.group(1) or fm.group(2))
        # v17.5: имя файла = название товара («Полное имя» = имя файла)
        _tfn = re.sub(r'[^\w\- ]', '', str(p.get("title", "") or "Товар"))[:60] or "Товар"
        _fext = ".png" if ipath.lower().endswith(".png") else ".jpg"
        slots = [(fn, _tfn + _fext, mime) for fn in sorted(fnames)]
    tried = []
    cands = [c.format(m=section) for c in _UAPI_ADD]
    idx, fills = 0, 0
    while idx < len(cands):
        cand = cands[idx]
        files = {}
        for fn, nm, mime in slots:
            try:
                files[fn] = (nm, open(ipath, "rb"), mime)
            except OSError:
                pass
        try:
            st, j, txt = _uapi_call("POST", cand, data=data, files=files or None)
        except Exception as e:
            tried.append(f"{cand}: сбой {str(e)[:80]}")
            idx += 1
            continue
        if st == 404 or (isinstance(txt, str) and txt.lstrip().startswith("<")):
            tried.append(f"{cand}: HTTP {st} (нет эндпоинта)")
            idx += 1
            continue
        if isinstance(j, dict):
            code = str(j.get("code") or "")
            # v17.3/v17.4: самовосстановление — API называет недостающее поле
            if code == "MISSING_REQ_PARAM" and fills < 6:
                mlab = re.search(r'[«"„]([^»"“]{2,60})[»"“]',
                                 str(j.get("msg", "")))
                if mlab:
                    lbl = mlab.group(1).strip()
                    ll = lbl.lower()
                    if any(w in ll for w in ("скрин", "фото", "снимок",
                                             "изображ", "файл")):
                        # файловый слот — цепляем изображение
                        fnames2 = ["screen", "img1", "ss", "scr", "file1",
                                   "fphoto", "fd", "img", "photo"]
                        nmf = _label_field(h, lbl) or fnames2[min(
                            fills, len(fnames2) - 1)]
                        if ipath and os.path.exists(ipath):
                            files[nmf] = (os.path.basename(ipath),
                                          open(ipath, "rb"), mime)
                            fills += 1
                            tried.append(f"{cand}: файл-слот «{lbl}» → {nmf}")
                            continue
                    else:
                        nmf = _label_field(h, lbl)
                        if nmf:
                            data[nmf] = _smart_fill(h, nmf, lbl, p)
                            fills += 1
                            tried.append(f"{cand}: дозаполнено «{lbl}» → {nmf}")
                            continue
                # правильный путь найден, но поля не хватает — другие пути не нужны
                tried.append(f"{cand}: HTTP {st} " +
                             json.dumps(j, ensure_ascii=False)[:150])
                break
            eobj = j.get("error") or j.get("errors") or ""
            err = json.dumps(eobj, ensure_ascii=False)[:200] if eobj else ""
            dd = j.get("data") if isinstance(j.get("data"), dict) else {}
            ok = (not eobj and not code and
                  (j.get("status") in (None, "success", "ok")
                   or j.get("ok") or j.get("id") or j.get("entry")))
            url = ""
            aid = j.get("id") or dd.get("id")
            for k in ("url", "link", "entry_url", "href"):
                v = j.get(k) or dd.get(k)
                if v:
                    url = str(v)
                    break
            tried.append(f"{cand}: HTTP {st} " + (err or ("OK" if ok else
                         json.dumps(j, ensure_ascii=False)[:120])))
            if ok:
                return {"num": p["num"], "ok": True, "err": None,
                        "url": url or None, "id": aid, "http": st,
                        "via": "api", "path": cand}
        else:
            lowt = txt.lower()
            if st == 200 and ("добавлен" in lowt or "success" in lowt):
                return {"num": p["num"], "ok": True, "err": None,
                        "url": None, "http": st, "via": "api", "path": cand}
            tried.append(f"{cand}: HTTP {st} {txt[:80]!r}")
        time.sleep(2)
        idx += 1
    return {"num": p["num"], "ok": False,
            "err": "uAPI все пути | " + " | ".join(tried)[:450],
            "http": None, "via": "api"}


def _run_api(sections, frm, to, products):
    """v17: публикация через uAPI — без входа, капч и гостевого режима."""
    results = _site_results()
    rp = os.path.join(WORK, "results.json")
    _send("#relay> 🚀 API-RUN начат: разделы " + ", ".join(sections) +
          f", товары №{frm}–№{to} (uAPI, права ключа «Аббат»)")
    total_new = 0
    for section in sections:
        good, bad, skip = 0, [], 0
        for num in range(frm, to + 1):
            if _abort.is_set():
                _send("#relay> ⏹ остановлено")
                break
            p = products.get(num)
            if not p:
                continue
            if (results.get(section, {}).get(str(num)) or {}).get("ok"):
                skip += 1
                continue
            try:
                res = _post_one_api(section, p)
            except Exception as e:
                res = {"num": num, "ok": False, "err": str(e)[:160], "via": "api"}
            results.setdefault(section, {})[str(num)] = res
            if res["ok"]:
                if not res.get("url"):
                    try:
                        _u = _resolve_by_search(num, section)
                    except Exception:
                        _u = None
                    if _u:
                        res["url"] = _u
                        results[section][str(num)] = res
                good += 1
                total_new += 1
            else:
                bad.append(f"№{num}: {res.get('err') or '—'}")
            json.dump(results, open(rp, "w", encoding="utf-8"),
                      ensure_ascii=False, indent=1)
            time.sleep(4)
            if (good + len(bad)) % 7 == 0:
                _send(f"#relay> [API {section}] новых {good}, ошибок {len(bad)}, "
                      f"пропущено {skip}")
        msg = f"#relay> ✅ [API {section}] ГОТОВО: новых {good}, ошибок {len(bad)}, " \
              f"пропущено (было раньше) {skip}."
        if bad:
            msg += "\n" + "\n".join(bad[:10])
        _send(msg)
    _send("#relay> 🏁 API-RUN завершён: новых публикаций " + str(total_new) +
          ". Проверка страниц: #relay VERIFY")


def _post_one(s, section, p):
    h = _get_form(s, section)
    open(os.path.join(WORK, f"form_{section}_last.html"), "w", encoding="utf-8").write(h)
    data = _map_fields(section, h, p)
    files = {}
    fins = _file_inputs(h)
    ipath = _img_path(p.get("num"), p) or os.path.join(WORK, "img", p.get("image", ""))
    if fins and ipath and os.path.exists(ipath):
        mime = "image/png" if ipath.lower().endswith(".png") else "image/jpeg"
        for fname in fins:  # v3: заполняем ВСЕ файловые слоты (фото/скрин/архив)
            try:
                files[fname] = (os.path.basename(ipath), open(ipath, "rb"), mime)
            except OSError:
                pass
    if _need_captcha(h):
        skey = data.get("skey", "")
        r = s.get(f"{BASE}/secure/?f={section}-add&skey={skey}", timeout=40)
        img = os.path.join(WORK, f"captcha_{section}.png")
        open(img, "wb").write(r.content)
        _send_photo(img, f"#relay> CAPTCHA {section} для товара №{p['num']} — "
                         f"пришлите код: #relay CODE {section} <цифры>")
        ev = _code_wait.setdefault(section, threading.Event())
        ev.clear()
        if not ev.wait(timeout=600):
            return {"num": p["num"], "ok": False, "err": "капча не получена за 10 минут"}
        data["code"] = _codes.get(section, "")
    r = s.post(f"{BASE}/{section}/", data=data, files=files, timeout=60,
               headers={"Referer": f"{BASE}/{section}/0-0-0-0-1"})
    hh = r.text
    err = re.search(r"(Не заполнено[^<\n]*|Неправильный код[^<\n]*|Ошибка[^<\n]*|Недопустимые символы[^<\n]*)", hh)
    ok = re.search(r"(добавлен|успешно|модерац|ожидает проверки|Благодарим)", hh, re.I)
    um = re.search(r'href="([^"]*' + re.escape(section) + r'/[^"]*\d[^"]*)"', hh)
    return {"num": p["num"], "ok": bool(ok) and not err,
            "err": err.group(0)[:120] if err else None,
            "url": um.group(1) if um else None, "http": r.status_code}


def _site_nums():
    tp = os.path.join(WORK, "tasks.json")
    try:
        j = json.load(open(tp, encoding="utf-8"))
        ps = j.get("products") if isinstance(j, dict) else j
        return sorted({int(p["num"]) for p in ps if str(p.get("num", "")).isdigit()})
    except Exception:
        return []


def _site_results():
    rp = os.path.join(WORK, "results.json")
    return json.load(open(rp, encoding="utf-8")) if os.path.exists(rp) else {}


def _site_pending():
    """Номера товаров, ещё не размещённые на сайте (по results.json)."""
    res = _site_results()
    pending = []
    for section in ("board", "load", "dir"):
        items = res.get(section, {})
        pending += [n for n in _site_nums() if not (items.get(str(n)) or {}).get("ok")]
    return pending


def _run(arg):
    if not _enabled():
        return
    with _lock:
        _abort.clear()
        sections, frm, to = ["board", "load", "dir"], None, None
        if arg:
            if arg[0].lower() in ("board", "load", "dir"):
                sections = [arg[0].lower()]
            if len(arg) >= 2 and arg[1].isdigit():
                frm = int(arg[1])
            if len(arg) >= 3 and arg[2].isdigit():
                to = int(arg[2])
        products = {p["num"]: p for p in (
            (lambda j: j.get("products") if isinstance(j, dict) else j)(
                json.load(open(os.path.join(WORK, "tasks.json"), encoding="utf-8")) or []))}
        if not products:
            _send("#relay> нет tasks.json — сначала пришлите части T64")
            return
        nums = sorted(products)
        # диапазон по умолчанию — реальные номера товаров из tasks.json
        if frm is None or to is None:
            frm = nums[0] if frm is None else frm
            to = nums[-1] if to is None else to
        # v17: с API-токеном публикуем через uAPI — вход и капчи не нужны
        if _uapi_token():
            _run_api(sections, frm, to, products)
            return
        s, logged = _site_login()
        if s is None:
            # гостевой режим: если форма добавления открыта гостям — логин не нужен
            gs = requests.Session(); gs.headers.update(UA)
            guest_ok = False
            try:
                hf = _get_form(gs, sections[0])
                guest_ok = bool(re.search(
                    r'name=["\']?(ocat|message|title|other\d|brief|faw)', hf, re.I))
            except Exception:
                guest_ok = False
            if not guest_ok:
                _send("#relay> ❌ вход на сайт не удался, гостевая форма недоступна — "
                      "задача прервана\n" + str(logged)[:200])
                return
            s = gs
            _send("#relay> ⚠️ вход не удался, включаю гостевой режим "
                  "(форма добавления открыта без логина)")
        results = _site_results()
        rp = os.path.join(WORK, "results.json")
        todo = [n for n in range(frm, to + 1) if products.get(n)]
        _send(f"#relay> 🚀 RUN начат: разделы {', '.join(sections)}, товары №{frm}–№{to}")
        total_new = 0
        for section in sections:
            good, bad, skip = 0, [], 0
            for num in todo:
                if _abort.is_set():
                    _send("#relay> ⏹ остановлено")
                    break
                if (results.get(section, {}).get(str(num)) or {}).get("ok"):
                    skip += 1
                    continue
                p = products[num]
                try:
                    res = _post_one(s, section, p)
                except Exception as e:
                    res = {"num": num, "ok": False, "err": str(e)[:160]}
                results.setdefault(section, {})[str(num)] = res
                if res["ok"]:
                    good += 1
                    total_new += 1
                else:
                    bad.append(f"№{num}: {res.get('err') or 'HTTP ' + str(res.get('http'))}")
                json.dump(results, open(rp, "w", encoding="utf-8"),
                          ensure_ascii=False, indent=1)
                time.sleep(5)
                if (good + len(bad)) % 7 == 0:
                    _send(f"#relay> [{section}] новых {good}, ошибок {len(bad)}, "
                          f"уже было {skip}, осталось ~{len(todo) - skip - good - len(bad)}")
            msg = f"#relay> ✅ [{section}] ГОТОВО: новых {good}, ошибок {len(bad)}, " \
                  f"пропущено (было раньше) {skip}."
            if bad:
                msg += "\n" + "\n".join(bad[:10])
            _send(msg)
        _send(f"#relay> 🏁 RUN завершён: сегодня новых публикаций {total_new}. "
              f"Состояние: #relay SITESTATUS · проверка страниц: #relay VERIFY")


def _apitest():
    """v17.2: точечный тест путей создания board/load с реальным pending-товаром."""
    if not _uapi_token():
        _send("#relay> нет токена — сначала #relay APISET <токен>")
        return
    try:
        j = json.load(open(os.path.join(WORK, "tasks.json"), encoding="utf-8"))
        ps = j.get("products") if isinstance(j, dict) else j
        products = {int(p["num"]): p for p in ps
                    if str(p.get("num", "")).isdigit()}
    except Exception as e:
        _send("#relay> нет tasks.json: " + str(e)[:80])
        return
    results = _site_results()
    rep = []
    for section in ("board", "load"):
        rep.append("== " + section + " ==")
        # v17.4: карта полей формы для точной диагностики
        try:
            s2 = requests.Session()
            s2.headers.update(UA)
            h2 = _get_form(s2, section)
            nms = sorted(set(_form_names(h2)))
            lbls = []
            for lm in re.finditer(r'<t[dh][^>]*>([^<]{3,60})</t[dh]>', h2):
                lv = lm.group(1).strip()
                if lv and lv not in lbls:
                    lbls.append(lv)
            rep.append("имена: " + " ".join(nms)[:800])
            rep.append("лейблы: " + " | ".join(lbls)[:800])
        except Exception as e:
            rep.append("форма: " + str(e)[:80])
        pend = [n for n in sorted(products)
                if not (results.get(section, {}).get(str(n)) or {}).get("ok")]
        if not pend:
            rep.append("нет pending товаров")
            continue
        res = _post_one_api(section, products[pend[0]])
        if res.get("ok"):
            rep.append(f"№{pend[0]}: ✅ СОЗДАН путь={res.get('path')} "
                       f"url={res.get('url')} id={res.get('id')}")
            results.setdefault(section, {})[str(pend[0])] = res
            json.dump(results, open(os.path.join(WORK, "results.json"), "w",
                                    encoding="utf-8"),
                      ensure_ascii=False, indent=1)
        else:
            rep.append(f"№{pend[0]}: ❌ " + str(res.get("err"))[:1200])
    _send("#relay> 🧪 APITEST (реальная публикация первого pending-товара):\n" +
          "\n".join(rep)[:3800] +
          "\nЕсли где-то ✅ — сразу #relay RUN (готовое пропустит).")


def _uapi_update(section, res, p):
    """v17.7: правка существующего материала — тот же путь, что создал, + id."""
    s = requests.Session()
    s.headers.update(UA)
    try:
        h = _get_form(s, section)
        data = _map_fields(section, h, p)
    except Exception as e:
        return {"ok": False, "err": "форма: " + str(e)[:100]}
    if not res.get("id"):
        return {"ok": False, "err": "нет ID материала — правка невозможна"}
    data["id"] = res["id"]
    for k in list(data):
        if k.lower() in ("code", "skey", "seckey", "captcha", "seccode"):
            data.pop(k)
    # v19.4.18: канонические поля uAPI — как при добавлении (_post_one_api).
    # Без них правка падала: {'msg': 'Не выбрана категория',
    # 'code': 'EXCLUSIVE_DATA_RANGE'} — update шлёт ocat, а API ждёт category.
    cat = data.pop("ocat", None) or data.pop("category", None) or "1"
    ttl = str(data.pop("title", "") or data.pop("name", "")
              or p.get("title", "") or "")
    brf = str(data.pop("brief", "") or data.pop("description", "")
              or p.get("brief", "") or "")
    msg = str(data.pop("message", "")
              or p.get("board_message", p.get("brief", "")) or "")
    udata = {"id": res["id"], "category": str(cat), "title": ttl,
             "description": brf, "brief": brf, "message": msg,
             "pending": "0", "comments": "0", "ontop": "0",
             "description_type": "html", "message_type": "html",
             "html_message": "1", "html_brief": "1"}
    if section == "dir":
        udata["site"] = _VITRINA          # кнопка «Перейти на сайт» → витрина
        udata.setdefault("url", _VITRINA)
    if section == "load":
        udata.setdefault("llink", str(p.get("buy_link", "") or ""))
    udata.update({k: v for k, v in data.items() if v not in (None, "")})
    data = udata
    path = res.get("path") or "/uapi/" + section
    files = {}
    try:    # v19.4.18: правка обновляет и фото (уникальная обложка)
        ip = _img_path(int(res.get("num") or 0), p)
        if ip and os.path.exists(ip):
            mime = "image/png" if ip.lower().endswith(".png") else "image/jpeg"
            for fn in sorted(set(_file_inputs(h)) |
                             {"file1", "file2", "photo", "fphoto", "ss", "ss1",
                              "screen", "scr", "img", "image", "screenshot", "cover", "f1"}):
                try:
                    files[fn] = (os.path.basename(ip), open(ip, "rb"), mime)
                except OSError:
                    pass
    except Exception:
        files = {}
    try:
        st, j, txt = _uapi_call("POST", path, data=data, files=files or None)
    except Exception as e:
        return {"ok": False, "err": str(e)[:120]}
    if st != 200:
        return {"ok": False, "err": "HTTP " + str(st)}
    if isinstance(j, dict):
        code = str(j.get("code") or "")
        eobj = j.get("error") or j.get("errors") or ""
        if code or eobj:
            err = ((code + " " + str(j.get("msg", ""))[:80] + " " +
                    str(eobj)[:150]).strip() or str(j)[:180])
            return {"ok": False, "err": err}
        return {"ok": True}
    return {"ok": False, "err": "ответ не JSON: " + str(txt)[:150]}


def _fixlinks(apply=False):
    """v17.7: ремонт опубликованных материалов.
    Шаг 1: добор URL (поиск по уникальной buy-ссылке);
    Шаг 2: dir — «Перейти на сайт» → страница магазина (пере-заливка полей);
    Шаг 3: замена старой ссылки MAX на актуальную (#relay MAXSET).
    Без GO — только отчёт, ничего не меняет."""
    results = _site_results()
    tasks = {}
    try:
        j = json.load(open(os.path.join(WORK, "tasks.json"), encoding="utf-8"))
        ps = j.get("products") if isinstance(j, dict) else j
        tasks = {int(p["num"]): p for p in ps if str(p.get("num", "")).isdigit()}
    except Exception:
        pass
    mx_old = MAX_URL
    mx_new = _max_url()
    mx_changed = (mx_new != mx_old)
    rep = []
    need = 0
    _nocard = 0
    _stop = False
    for section in ("board", "load", "dir"):
        for num, res in sorted(results.get(section, {}).items(),
                               key=lambda kv: int(kv[0])):
            num = str(num)
            if not res.get("ok"):
                continue
            reasons = []
            if section == "dir" and not res.get("fixed_dir"):
                reasons.append("кнопка «Перейти на сайт» → магазин")
            if not res.get("repaired_417"):
                # v19.4.18: перезапуск для ВСЕХ — теперь ссылки живые (<a href>)
                reasons.append("живые ссылки+уникальная обложка (19.4.17)")
            if mx_changed and mx_old in json.dumps(res, ensure_ascii=""):
                reasons.append("старая ссылка MAX")
            p = tasks.get(int(num))
            if not p:
                _nocard += 1
                continue
            _urlnote = ""
            url = res.get("url") or ""
            _was_foreign = bool(url) and ("//" in url and "x99999.ru" not in url)
            if not url:
                u = _resolve_by_search(num, section)
                if u:
                    url = u
                    _urlnote = (f"[{section}] №{num}: ✅ URL " +
                                ("исправлен: " if _was_foreign else "найден: ")
                                + u)
                    if apply:
                        res["url"] = u
                        results[section][num] = res
                        json.dump(results, open(os.path.join(
                            WORK, "results.json"), "w", encoding="utf-8"),
                            ensure_ascii=False, indent=1)
                elif not _was_foreign:
                    rep.append(f"[{section}] №{num}: 🔍 URL поиском не найден")
                    continue
            if not res.get("id") and url:
                mt = re.search(r"-(\d+)/?$", url.split("?")[0])
                if mt:
                    res["id"] = int(mt.group(1))
                    if apply:
                        results[section][num] = res
                        json.dump(results, open(os.path.join(
                            WORK, "results.json"), "w", encoding="utf-8"),
                            ensure_ascii=False, indent=1)
            if url:
                if not url.startswith("http"):
                    url = BASE + url
                try:
                    hh = requests.get(url, timeout=40, headers=UA).text
                    if mx_changed and mx_old in hh and                             not any("MAX" in r for r in reasons):
                        reasons.append("старая ссылка MAX на странице")
                    # v19.4.18: VK-ссылка в объявлениях не публикуется —
                    # проверка «нет VK-ссылки» вечно требовала правку — убрана
                except Exception as e:
                    rep.append(f"[{section}] №{num}: ⚠️ страница не открылась "
                               f"({str(e)[:50]})")
                    continue
            elif _was_foreign:
                reasons.append("URL чужого раздела")
            if _urlnote:
                rep.append(_urlnote)
            if not reasons:
                continue
            need += 1
            if apply and need > 50:
                _stop = True
                break
            if not apply:
                rep.append(f"[{section}] №{num}: " + ", ".join(reasons) +
                           " (нужна правка)")
                continue
            r2 = _uapi_update(section, res, p)
            if r2.get("ok"):
                if section == "dir":
                    res["fixed_dir"] = 1
                res["repaired_417"] = 1
                json.dump(results, open(os.path.join(
                    WORK, "results.json"), "w", encoding="utf-8"),
                    ensure_ascii=False, indent=1)
                rep.append(f"[{section}] №{num}: ✅ исправлено (" +
                           ", ".join(reasons) + ")")
            else:
                rep.append(f"[{section}] №{num}: ✖ правка не прошла: " +
                           str(r2.get("err"))[:120])
            time.sleep(2)
        if _stop:
            break
    if len(rep) > 50:
        rep = rep[:50] + [f"…и ещё {len(rep) - 50} строк"]
    if _nocard:
        rep.append("— пропущено без карточек в tasks.json: " + str(_nocard) +
                   " (старые №53–72)")
    if _stop:
        rep.append("— лимит 50 правок за запуск: запустите #relay FIXLINKS GO "
                   "ещё раз для продолжения")
    total_ok = sum(1 for s in results.values()
                   for r in s.values() if r.get("ok"))
    head = ("#relay> 🔧 FIXLINKS " + ("ПРИМЕНЕНА ✅" if apply else "ОТЧЁТ (без GO)") +
            "\nОпубликованных: " + str(total_ok) + ", требуют правки: " + str(need) +
            ("" if mx_changed else "\n(MAXSET не задан — замену ссылки MAX пропускаю)"))
    _send(head + "\n" + "\n".join(rep)[:3200])


def _verify():
    """v16: глубокая проверка страниц — HTTP, фото, ссылки (бот/MAX/VK), SEO-title.
    Одно компактное сообщение: чистые товары не перечисляем, только проблемы."""
    with _lock:
        rp = os.path.join(WORK, "results.json")
        if not os.path.exists(rp):
            _send("#relay> нет результатов")
            return
        results = json.load(open(rp, encoding="utf-8"))
        tasks = {}
        try:
            for t in json.load(open(os.path.join(WORK, "tasks.json"), encoding="utf-8")):
                tasks[str(t.get("id"))] = str(t.get("title") or "")
        except Exception:
            pass
        lines, tot, okc = [], 0, 0
        sec_stat = {}
        for section, items in results.items():
            sok = 0
            for num, res in sorted(items.items(), key=lambda kv: int(kv[0])):
                tot += 1
                url = res.get("url")
                if not url:
                    if res.get("ok"):
                        lines.append(f"[{section}] №{num}: 🟡 создан "
                                     f"(API, путь {res.get('path') or '—'}), "
                                     f"URL не записан")
                    else:
                        lines.append(f"[{section}] №{num}: ✖ не создался")
                    continue
                if not url.startswith("http"):
                    url = BASE + url
                try:
                    r = requests.get(url, timeout=40, headers=UA)
                    hh = r.text
                    low = hh.lower()
                    miss = []
                    if r.status_code != 200:
                        miss.append(f"HTTP {r.status_code}")
                    if "<img" not in low:
                        miss.append("фото")
                    if f"t.me/www5xxx_mk_75_bot?start=buy_{num}" not in hh:
                        miss.append("ссылка-бот")
                    if "max.ru/join" not in low:
                        miss.append("MAX")
                    if "vk.ru/club243065024" not in low and "vk.com/club243065024" not in low:
                        miss.append("VK")
                    ttl0 = ""
                    m = re.findall(r"<title[^>]*>(.*?)</title>", hh, re.I | re.S)
                    if m:
                        ttl0 = re.sub(r"\s+", " ", m[0]).strip().lower()
                    t18 = tasks.get(str(num), "")[:18].strip().lower()
                    if t18 and t18 not in ttl0:
                        miss.append("SEO-title")
                    if miss:
                        lines.append(f"[{section}] №{num}: ⚠ нет → " + ", ".join(miss))
                    else:
                        okc += 1
                        sok += 1
                except Exception as e:
                    lines.append(f"[{section}] №{num}: ✖ недоступен {str(e)[:60]}")
            sec_stat[section] = f"{sok}/{len(items)}"
        head = ("✅ VERIFY: чисто " + str(okc) + "/" + str(tot) + " (" +
                ", ".join(k + " " + v for k, v in sec_stat.items()) + ")")
        msg = head if not lines else head + "\n" + "\n".join(lines)
        for i in range(0, len(msg), 3800):
            _send(msg[i:i + 3800])


# ---------------- v3: SYNC / SEED / MAKE / FORM (конвейер продукт→объявления) ----------------

BOT_SHOP = "https://t.me/www5xxx_mk_75_bot"
MAX_URL = "https://max.ru/join/XAKkUYvdFyb1VR7u7LEcqLEmrFtEmVt7AfUa-_izNhs"
MAX_NAME = "«ГОТОВЫЙ СТАРТ | Тройка»"


def _max_url():
    """v17.7: актуальная ссылка MAX (#relay MAXSET) или базовая из кода."""
    try:
        j = json.load(open(os.path.join(WORK, "max_url.json"), encoding="utf-8"))
        u = str(j.get("url") or "").strip()
        if u:
            return u
    except Exception:
        pass
    return MAX_URL


def _resolve_by_search(num, section=None):
    """v17.8: URL материала СВОЕГО раздела — поиск по buy_<num>."""
    import urllib.parse
    try:
        q = urllib.parse.quote("buy_{}".format(num))
        rr = requests.get(BASE + "/search/?q=" + q, timeout=40, headers=UA)
        hits = []
        for mm in re.finditer(
                r'href="((?:https?://x99999\.ru)?/(?:board|load|dir)/[^"]+)"',
                rr.text):
            u = mm.group(1)
            if u.startswith("/"):
                u = BASE + u
            if re.search(r"/\d+-\d+-\d+-\d+/?$", u.split("?")[0]):
                if u not in hits:
                    hits.append(u)
        if section:
            for u in hits:
                if "/" + section + "/" in u:
                    return u
            return None
        return hits[0] if hits else None
    except Exception:
        return None
VK_URL = "https://vk.ru/club243065024"
VK_CHANNEL_URL = "https://vk.ru/im/channels/-243145473"
_seed_parts = {}


# ---------------- v18: VK-публикация продуктов на стену сообщества ----------------

VK_GROUP_ID = "243065024"
VK_GROUP = "-" + VK_GROUP_ID
VK_API = "https://api.vk.com/method/"
VK_APIV = "5.199"
_VK_STOP = {"flag": False}


def _vk_token():
    try:
        return open(os.path.join(WORK, "vk_token"),
                    encoding="utf-8").read().strip() or ""
    except Exception:
        return ""


def _vk_call(method, **params):
    tok = _vk_token()
    if not tok:
        return {"error": "нет токена — сначала #relay VKSET <токен>"}
    params.update(access_token=tok, v=VK_APIV)
    last = ""
    for delay in (0, 4, 10):
        if delay:
            time.sleep(delay)
        try:
            r = requests.post(VK_API + method, data=params, timeout=(8, 40))
            d = r.json()
            if "error" in d:
                err = d["error"]
                if err.get("error_code") in (6, 9, 10):
                    last = str(err.get("error_msg", ""))[:140]
                    continue
                return {"error": str(err.get("error_code", "")) + " " +
                        str(err.get("error_msg", ""))[:160]}
            return d.get("response", {})
        except Exception as e:
            last = str(e)[:140]
    return {"error": last or "нет ответа"}


_VK_TAG = re.compile(r"<[^>]+>")


def _vk_plain(html):
    """HTML объявления -> читаемый текст стены VK (ссылки отдельной строкой)."""
    t = html.replace("<br>", "\n").replace("<br/>", "\n").replace("<br />", "\n")
    t = re.sub(r'<a [^>]*href="([^"]+)"[^>]*>(.*?)</a>',
               lambda m: (m.group(2).strip() + ": " + m.group(1))
               if m.group(1) not in m.group(2) else m.group(2), t, flags=re.S)
    t = t.replace("</p>", "\n").replace("&quot;", '"').replace("&amp;", "&")
    t = t.replace("&nbsp;", " ").replace("&laquo;", "«").replace("&raquo;", "»")
    t = _VK_TAG.sub("", t)
    t = re.sub(r"[ \t]+\n", "\n", t)
    t = re.sub(r"\n{3,}", "\n\n", t)
    return t.strip()


# -*- coding: utf-8 -*-
"""SEO-хэштеги по продуктам (num -> теги). Используют relay v18.1 и генератор постов."""
VK_TAGS_MAP = {
    33: "#домашниезадания #школьник #мотивация",
    34: "#путешествиясдетьми #выходные #россия",
    35: "#автопутешествие #маршрут #россия",
    36: "#бюджет #финансы #планирование",
    37: "#автопутешествие #чеклист #дорога",
    38: "#семейныйбюджет #планирование #экономия",
    39: "#менюнанеделю #рецепты #экономия",
    40: "#нейросети #промпты #шаблоны",
    41: "#нейросети #промпты #перевод",
    42: "#дизайнинтерьера #нейросети #промпты",
    43: "#английскийязык #путешествия #разговорник",
    44: "#собеседование #карьера #чеклист",
    45: "#детскийпраздник #игры #сценарии",
    46: "#финансы #экономия #учетрасходов",
    47: "#школьник #самостоятельность #мотивация",
    48: "#семейныйбюджет #таблицы #финансы",
    49: "#школьник #режим #чеклист",
    50: "#маркетплейсы #продажи #бизнес",
    51: "#автопутешествие #чеклист #маршрут",
    52: "#telegram #промпты #контент",
    75: "#уборка #чеклист #чистота",
    76: "#семейныйбюджет #финансы #планирование",
    77: "#новыйгод #подготовка #праздник",
    78: "#бюджет #финансы #семья",
    79: "#планирование #семейныйбюджет #накопления",
    80: "#школьник #планирование #мотивация",
    81: "#налоговыйвычет #инструкция #финансы",
    82: "#школьник #режим #привычки",
    83: "#автопутешествие #маршруты #россия",
    84: "#telegram #продажи #скрипты",
    85: "#фотография #промпты #мобильнаясъемка",
    86: "#питомцы #уход #чеклист",
    88: "#кошка #уход #чеклист",
    90: "#английскийязык #разговорник #путешествия",
    92: "#менюнанеделю #экономия #рецепты",
    93: "#егэ #подготовка #экзамен",
    94: "#менюнанеделю #рецепты #планирование",
}


def _vk_tags(num):
    t = VK_TAGS_MAP.get(int(num), "")
    return " ".join("#" + w.lstrip("#") for w in t.split())


def _vk_post_text(p, site_url):
    """Пост продукта для VK: SEO-заголовок + текст карточки + сайт + теги."""
    num = int(p.get("num") or 0)
    price = int(p.get("price") or 390)
    raw_title = (p.get("title") or p.get("board_title") or "").split(" — ")[0].strip()
    if not raw_title:
        raw_title = "План №" + str(num)
    head = ("📗 " + raw_title + " — купить бизнес-план за " + str(price) +
            " ₽ | Магазин «Тройка»")
    body = _vk_plain(p.get("board_message") or p.get("load_desc") or "")
    ls = body.split("\n")
    if len(ls) >= 2 and ls[0].strip() and \
            ls[1].strip().startswith(ls[0].strip()):
        body = "\n".join(ls[1:])
    body = "\n".join(ln for ln in body.split("\n")
                     if "poleznye_gaidy" not in ln
                     and not ln.startswith("Сайт магазина")).strip()
    if "max.ru" not in body:
        body += ("\n\n🛒 Все планы магазина: " + BOT_SHOP +
                 "\n📢 Канал с новинками: " + MAX_NAME + " (MAX) — " +
                 _max_url() +
                 "\n👥 Мы во ВКонтакте: группа «ГОТОВЫЙ СТАРТ» " + VK_URL +
                 " • VK-канал новинок " + VK_CHANNEL_URL)
    site = ""
    if site_url:
        site = "\n\n🌐 Страница плана на сайте: " + site_url
    tags = _vk_tags(num)
    if tags:
        tags = "\n\n" + tags + " #бизнесплан #какзаработать #готовыйстарт"
    return (head + "\n\n" + body + site + tags).strip()


def _vk_results():
    fp = os.path.join(WORK, "vk_results.json")
    try:
        d = json.load(open(fp, encoding="utf-8"))
        return d if isinstance(d, dict) else {}
    except Exception:
        return {}


def _vk_results_save(d):
    json.dump(d, open(os.path.join(WORK, "vk_results.json"), "w",
                      encoding="utf-8"), ensure_ascii=False, indent=1)


def _vk_upload_photo(num):
    ip = _img_path(num)
    if not ip:
        return ""
    gid = VK_GROUP_ID
    try:
        up = _vk_call("photos.getWallUploadServer", group_id=gid)
        if not isinstance(up, dict) or "upload_url" not in up:
            return ""
        with open(ip, "rb") as f:
            u = requests.post(up["upload_url"], files={"photo": f},
                              timeout=(8, 90)).json()
        save = _vk_call("photos.saveWallPhoto", group_id=gid,
                        photo=u.get("photo", ""), server=u.get("server", ""),
                        hash=u.get("hash", ""))
        if isinstance(save, list) and save:
            return "photo%d_%s" % (save[0].get("owner_id"), save[0].get("id"))
    except Exception:
        pass
    return ""


def _cmd_vkset(tok):
    if not tok or len(tok) < 60:
        _send("#relay> формат: #relay VKSET <access_token одной строкой> "
              "(scope: wall,photos,groups,offline)")
        return
    open(os.path.join(WORK, "vk_token"), "w",
         encoding="utf-8").write(tok.strip())
    g = _vk_call("groups.getById", group_id=VK_GROUP_ID,
                 fields="members_count,screen_name")
    if isinstance(g, dict) and g.get("groups"):
        gi = g["groups"][0]
        _send("#relay> ✅ VK-токен сохранён. Группа: " +
              str(gi.get("name", "")) + " (club" + VK_GROUP_ID +
              ", участников: " + str(gi.get("members_count", "?")) +
              ")\nПревью поста: #relay VKPREVIEW <номер>\n"
              "Запуск публикации: #relay VKRUN · контроль: #relay VKSTATUS")
    else:
        _send("#relay> ⚠️ токен сохранён, но группа недоступна: " +
              str(g)[:160] + "\nПроверь scope и срок действия токена.")


def _cmd_vkrun(a=None, b=None):
    tok = _vk_token()
    if not tok:
        _send("#relay> ❌ VKRUN: нет токена. Сначала: #relay VKSET <токен>")
        return
    tasks = {}
    try:
        j = json.load(open(os.path.join(WORK, "tasks.json"), encoding="utf-8"))
        ps = j.get("products") if isinstance(j, dict) else j
        tasks = {int(p["num"]): p for p in ps
                 if str(p.get("num", "")).isdigit()}
    except Exception as e:
        _send("#relay> ❌ VKRUN: tasks.json не читается: " + str(e)[:80])
        return
    results = _site_results()
    vkres = _vk_results()
    nums = sorted(n for n in tasks
                  if a is None or (a <= n <= (b if b is not None else 10 ** 9)))
    todo = [n for n in nums if not vkres.get(str(n), {}).get("ok")]
    if not todo:
        _send("#relay> ✅ VKRUN: публиковать нечего (все " + str(len(nums)) +
              " продуктов уже на стене). Контроль: #relay VKSTATUS")
        return
    _send("#relay> 🚀 VKRUN: к публикации " + str(len(todo)) +
          " постов (club" + VK_GROUP_ID + "), пауза ~65 c. "
          "Остановка: #relay VKSTOP")
    _VK_STOP["flag"] = False
    posted, noimg = 0, []
    for i, num in enumerate(todo):
        if _VK_STOP["flag"]:
            _send("#relay> ⏹ VKRUN остановлен (осталось " +
                  str(len(todo) - i) + ")")
            break
        p = tasks[num]
        rdir = (results.get("dir", {}) or {}).get(str(num)) or {}
        text = _vk_post_text(p, rdir.get("url") or "")
        att = _vk_upload_photo(num)
        if not att:
            noimg.append(num)
        kw = {"attachments": att} if att else {}
        r = _vk_call("wall.post", owner_id=VK_GROUP, from_group=1,
                     message=text[:15000], **kw)
        if isinstance(r, dict) and r.get("post_id"):
            vkres[str(num)] = {"ok": 1, "post_id": r["post_id"],
                               "att": att or ""}
            posted += 1
        else:
            vkres[str(num)] = {"ok": 0, "err": str(r)[:150]}
        _vk_results_save(vkres)
        if (i + 1) % 5 == 0:
            _send("#relay> VKRUN: " + str(i + 1) + "/" + str(len(todo)) +
                  " готово, опубликовано " + str(posted))
        time.sleep(65)
    errs = ["№" + str(k) + ": " + str(v.get("err", ""))[:70]
            for k, v in sorted(vkres.items(), key=lambda kv: int(kv[0]))
            if isinstance(v, dict) and not v.get("ok")]
    rep = ["#relay> ✅ VKRUN завершён: опубликовано " + str(posted) + "/" +
           str(len(todo))]
    if noimg:
        rep.append("Без фото: " +
                   ", ".join("№" + str(x) for x in noimg[:20]))
    if errs:
        rep.append("Ошибки:\n" + "\n".join(errs[:10]))
    _send("\n".join(rep))



_VKP_BOT = "https://t.me/www5xxx_mk_75_bot"
_VKP_SITE = "https://x99999.ru"
_VKP_TG = "https://t.me/poleznye_gaidy"
_VKP_MAX = "https://max.ru/join/XAKkUYvdFyb1VR7u7LEcqLEmrFtEmVt7AfUa-_izNhs"


def _vk_ok(r):
    return isinstance(r, dict) and not r.get("error")


def _vk_upfile(upload_url, field, path):
    with open(path, "rb") as f:
        return requests.post(upload_url, files={field: f},
                             timeout=(8, 180)).json()


def _vk_page_wall_photo(path, caption=""):
    """Загрузка фото для постов/обложки (нужен токен пользователя)."""
    up = _vk_call("photos.getWallUploadServer", group_id=VK_GROUP_ID)
    if not _vk_ok(up):
        return None
    u = _vk_upfile(up["upload_url"], "photo", path)
    save = _vk_call("photos.saveWallPhoto", group_id=VK_GROUP_ID,
                    photo=u.get("photo", ""), server=u.get("server", ""),
                    hash=u.get("hash", ""), caption=caption)
    if isinstance(save, list) and save:
        return "%d_%s" % (save[0].get("owner_id"), save[0].get("id"))
    return None


def _vk_page_cover(idir, rep):
    cov = os.path.join(idir, "cover.png")
    if not os.path.exists(cov):
        rep.append("обложка: нет img/cover.png"); return
    done = False
    try:
        up = _vk_call("photos.getCoverUploadServer", group_id=VK_GROUP_ID)
        if _vk_ok(up):
            u = _vk_upfile(up["upload_url"], "file", cov)
            r = _vk_call("photos.saveCoverPhoto", group_id=VK_GROUP_ID,
                         photos=u.get("photos", ""), hash=u.get("hash", ""))
            done = _vk_ok(r)
    except Exception:
        pass
    if not done:
        try:
            pid = _vk_page_wall_photo(cov)
            if pid:
                done = _vk_ok(_vk_call("groups.edit", group_id=VK_GROUP_ID,
                                       cover_id=pid))
        except Exception:
            pass
    rep.append("обложка: " + ("ок" if done else "не вышло"))


def _vk_page_avatar(idir, rep):
    av = os.path.join(idir, "avatar.png")
    if not os.path.exists(av):
        rep.append("аватар: нет img/avatar.png"); return
    try:
        up = _vk_call("photos.getOwnerPhotoUploadServer", oid=VK_GROUP)
        if _vk_ok(up):
            u = _vk_upfile(up["upload_url"], "photo", av)
            r = _vk_call("photos.saveOwnerPhoto", owner_id=VK_GROUP,
                         photo=u.get("photo", ""), hash=u.get("hash", ""))
            rep.append("аватар: " + ("ок" if _vk_ok(r) else str(r)[:60]))
        else:
            rep.append("аватар: " + str(up.get("error", ""))[:60])
    except Exception as e:
        rep.append("аватар: ошибка " + str(e)[:60])


def _vk_page_album(idir, rep):
    try:
        files = [os.path.join(idir, "album%d.png" % i) for i in range(1, 7)]
        files = [f for f in files if os.path.exists(f)]
        if not files:
            rep.append("альбом: нет img/album1..6.png"); return
        alb = _vk_call("photos.createAlbum", group_id=VK_GROUP_ID,
                       title="Бизнес в жизни 📷 фото сообщества",
                       description="Наши читатели и их старты. Каталог: " + _VKP_SITE)
        aid = (alb.get("album_id") or alb.get("aid")
               if isinstance(alb, dict) else None)
        if not aid:
            rep.append("альбом: " + str(alb)[:60]); return
        up = _vk_call("photos.getUploadServer", group_id=VK_GROUP_ID,
                      album_id=aid)
        if not _vk_ok(up):
            rep.append("альбом: сервер загрузки недоступен"); return
        fl = []
        for i, f in enumerate(files, 1):
            fl.append(("file%d" % i, (os.path.basename(f),
                                      open(f, "rb").read(), "image/png")))
        u = requests.post(up["upload_url"], files=fl, timeout=(8, 240)).json()
        r = _vk_call("photos.save", group_id=VK_GROUP_ID, album_id=aid,
                     server=u.get("server", ""), photos_list=u.get("photos_list", ""),
                     hash=u.get("hash", ""))
        rep.append("альбом: %d фото — %s" % (
            len(r) if isinstance(r, list) else 0, "ок" if r else str(r)[:60]))
    except Exception as e:
        rep.append("альбом: ошибка " + str(e)[:60])


def _vk_page_topics(rep):
    try:
        have = set()
        g = _vk_call("board.getTopics", group_id=VK_GROUP_ID, preview=0)
        if isinstance(g, dict):
            have = {str(t.get("title", "")) for t in g.get("items", []) or []}
        made = 0
        for title, msg in [
            ("💬 Вопросы и ответы",
             "Задавайте вопросы о бизнес-планах, оплате и файлах — отвечаем быстро. "
             "Бот-магазин: " + _VKP_BOT),
            ("⭐ Отзывы покупателей",
             "Купили план? Расскажите, что внедрили — отзывы помогают нам "
             "делать материалы лучше."),
        ]:
            if title in have:
                continue
            r = _vk_call("board.addTopic", group_id=VK_GROUP_ID,
                         title=title, text=msg)
            if _vk_ok(r):
                made += 1
        rep.append("обсуждения: +%d" % made)
    except Exception as e:
        rep.append("обсуждения: " + str(e)[:60])


def _vk_page_links(rep):
    try:
        g = _vk_call("groups.getById", group_id=VK_GROUP_ID, fields="links")
        have = {lk.get("url", "") for lk in
                ((g.get("groups") or [{}])[0].get("links") or [])}
        made = 0
        for url, text, desc in [
            (_VKP_BOT, "🛒 Купить план — бот-магазин",
             "Оплата картой/СБП, PDF приходит сразу после оплаты"),
            (_VKP_SITE, "🌐 Каталог всех планов — сайт",
             "Готовые бизнес-планы: вложения, запуск, доход"),
            (_VKP_TG, "📢 Канал новинок (Telegram)", "Новые планы и акции"),
            (_VKP_MAX, "💬 Сообщество в MAX", "Чат и новости"),
        ]:
            if url in have:
                continue
            r = _vk_call("groups.editLink", group_id=VK_GROUP_ID,
                         url=url, text=text, description=desc)
            if _vk_ok(r):
                made += 1
        rep.append("ссылки: +%d" % made)
    except Exception as e:
        rep.append("ссылки: " + str(e)[:60])


def _vk_page_pin(rep):
    try:
        n = len(_products()) if _products() else 102
        text = (
            "📚 Добро пожаловать в «ГОТОВЫЙ СТАРТ» — магазин готовых "
            "бизнес-планов!\n\n"
            "Мы делаем планы, которые реально работают: пошаговый запуск, "
            "вложения в рублях, честные цифры дохода и риски.\n\n"
            "🔥 Что у нас (%d+ планов):\n"
            "• 💻 Заработок в интернете без вложений — 20 планов\n"
            "• 🛠 Заработок в городе: услуги и выездная работа\n"
            "• 🏭 Производство дома: микрозелень, свечи, грибы, принты\n"
            "• 🤖 AI-идеи и цифровые продукты\n"
            "• 💎 Мега-пакет: все 40 планов одним файлом\n\n"
            "🛒 КАК КУПИТЬ (30 секунд):\n"
            "1️⃣ Бот-магазин: %s\n"
            "2️⃣ Выбираете план и оплачиваете (карта / СБП)\n"
            "3️⃣ PDF приходит сразу в чат\n\n"
            "🌐 Каталог: %s\n📢 Новинки: %s\n"
            "☎️ +79535885105 • x99999@ya.ru • Константин\n\n"
            "#бизнесплан #какзаработать #готовыйстарт #допдоход") % (
            n, _VKP_BOT, _VKP_SITE, _VKP_TG)
        att = ""
        cov = os.path.join(WORK, "img", "cover.png")
        if os.path.exists(cov):
            att = _vk_page_wall_photo(cov) or ""
        kw = {"attachments": att} if att else {}
        r = _vk_call("wall.post", owner_id=VK_GROUP, from_group=1,
                     message=text, **kw)
        if isinstance(r, dict) and r.get("post_id"):
            _vk_call("wall.pin", owner_id=VK_GROUP, post_id=r["post_id"])
            rep.append("закреп: ок (post %s%s)" % (r["post_id"],
                                                   ", с фото" if att else ""))
        else:
            rep.append("закреп: " + str(r)[:80])
    except Exception as e:
        rep.append("закреп: ошибка " + str(e)[:60])


def _vk_page_market(rep):
    try:
        j = json.load(open(os.path.join(WORK, "tasks.json"),
                           encoding="utf-8"))
        ps = j.get("products") if isinstance(j, dict) else j
        tasks = {int(p["num"]): p for p in ps
                 if str(p.get("num", "")).isdigit()}
        if not tasks:
            rep.append("маркет: tasks.json пуст"); return
        cat = 1
        try:
            cats = _vk_call("market.getCategories", count=1000)
            items = cats.get("items", []) if isinstance(cats, dict) else []
            for c in items:
                nm = str(c.get("name", "")).lower()
                if "электронн" in nm or ("книг" in nm and "журнал" in nm):
                    cat = c.get("id", 1); break
        except Exception:
            pass
        mres = _sc_load("vk_market", {})
        idir = os.path.join(WORK, "img")
        added, nophoto, errs = 0, 0, []
        for i, (num, p) in enumerate(sorted(tasks.items()), 1):
            if mres.get(str(num), {}).get("ok"):
                continue
            try:
                title = (p.get("title") or "").split(" — ")[0].strip() \
                        or ("План №%d" % num)
                price = max(int(p.get("price") or 390), 1)
                brief = re.sub(r"\s+", " ",
                               (p.get("brief") or p.get("board_message") or "")
                               ).strip()[:600]
                buy = p.get("buy_link") or (_VKP_BOT + "?start=buy_%d" % num)
                desc = ("🛒 Купить мгновенно (карта/СБП, файл сразу после "
                        "оплаты): %s\n🌐 Все планы: %s\n☎️ +79535885105 • "
                        "x99999@ya.ru\n\n%s\n%s" % (
                            buy, _VKP_SITE, brief,
                            VK_TAGS_MAP.get(num, "")))
                photo_id = None
                ip = _img_path(num)
                if not ip:
                    cand = os.path.join(idir, "prod_%d.png" % num)
                    ip = cand if os.path.exists(cand) else None
                if ip:
                    try:
                        up = _vk_call("photos.getMarketUploadServer",
                                      group_id=VK_GROUP_ID, main_photo=1)
                        u = _vk_upfile(up["upload_url"], "file", ip)
                        save = _vk_call("photos.saveMarketPhoto",
                                        group_id=VK_GROUP_ID,
                                        server=u.get("server", ""),
                                        photo=u.get("photo", ""),
                                        hash=u.get("hash", ""),
                                        crop_data=u.get("crop_data", ""),
                                        crop_hash=u.get("crop_hash", ""))
                        if isinstance(save, list) and save:
                            photo_id = save[0].get("id")
                    except Exception:
                        photo_id = None
                if not photo_id:
                    nophoto += 1
                kw = {"main_photo_id": photo_id} if photo_id else {}
                r = _vk_call("market.add", owner_id=VK_GROUP,
                             name=title[:100], description=desc[:1800],
                             category_id=cat, price=price, price_old=0, **kw)
                if isinstance(r, dict) and r.get("market_item_id"):
                    mres[str(num)] = {"ok": 1, "item": r["market_item_id"]}
                    added += 1
                else:
                    mres[str(num)] = {"ok": 0,
                                      "err": str(r.get("error", r))[:120]}
                    if len(errs) < 8:
                        errs.append("№%d %s" % (num, str(r)[:70]))
                _sc_save("vk_market", mres)
                if i % 20 == 0:
                    _send("#relay> VKPAGE маркет: " + str(i) + "/" +
                          str(len(tasks)) + " готово, добавлено " + str(added))
                time.sleep(1.2)
            except Exception as e:
                if len(errs) < 8:
                    errs.append("№%d %s" % (num, str(e)[:60]))
        rep.append("маркет: добавлено %d, без фото %d" % (added, nophoto))
        if errs:
            rep.append("маркет-ошибки:\n" + "\n".join(errs))
    except Exception as e:
        rep.append("маркет: ошибка " + str(e)[:80])


def _cmd_vkpage():
    rep = ["#relay> 🎨 VKPAGE — оформление club" + VK_GROUP_ID]
    try:
        r = _vk_call("wall.delete", owner_id=VK_GROUP, post_id=24)
        if isinstance(r, dict) and r.get("error"):
            rep.append("удаление черновика-24: " + str(r["error"])[:90])
        else:
            rep.append("тестовый черновик-24 удалён")
    except Exception as e:
        rep.append("удаление черновика-24: ошибка " + str(e)[:80])
    idir = os.path.join(WORK, "img")
    _vk_page_cover(idir, rep)
    _vk_page_avatar(idir, rep)
    _vk_page_album(idir, rep)
    _vk_page_topics(rep)
    _vk_page_links(rep)
    _vk_page_pin(rep)
    _send("#relay> 🎨 оформление:\n" + "\n".join(rep))
    _vk_page_market(rep)
    total = sum(1 for v in _sc_load("vk_market", {}).values()
                if isinstance(v, dict) and v.get("ok"))
    _send("#relay> ✅ VKPAGE готов. Маркет-товаров всего: " + str(total) +
          "\nДальше: #relay VKDAILY 12 2 (новинки на стену), "
          "#relay DUMP (файлы агенту)")


def _vk_auto_cycle():
    """v19.1: VK-работник — до auto_vk_n продуктов на стену club243065024.
    Дедупликация по vk_results.json; пауза 65 с между постами."""
    try:
        if not _vk_token():
            return
        tasks = {}
        j = json.load(open(os.path.join(WORK, "tasks.json"), encoding="utf-8"))
        ps = j.get("products") if isinstance(j, dict) else j
        tasks = {int(p["num"]): p for p in ps
                 if str(p.get("num", "")).isdigit()}
        if not tasks:
            return
        vkres = _vk_results()
        todo = [n for n in sorted(tasks)
                if not vkres.get(str(n), {}).get("ok")]
        n_max = max(int(_scfg().get("auto_vk_n", 2)), 1)
        todo = todo[:n_max]
        if not todo:
            return
        posted = 0
        for i, num in enumerate(todo):
            p = tasks[num]
            rdir = (_site_results().get("dir", {}) or {}).get(str(num)) or {}
            text = _vk_post_text(p, rdir.get("url") or "")
            att = _vk_upload_photo(num)
            kw = {"attachments": att} if att else {}
            r = _vk_call("wall.post", owner_id=VK_GROUP, from_group=1,
                         message=text[:15000], **kw)
            if isinstance(r, dict) and r.get("post_id"):
                vkres[str(num)] = {"ok": 1, "post_id": r["post_id"],
                                   "att": att or ""}
                posted += 1
            else:
                vkres[str(num)] = {"ok": 0, "err": str(r)[:150]}
            _vk_results_save(vkres)
            if i + 1 < len(todo):
                time.sleep(65)
        if posted:
            total = sum(1 for v in vkres.values()
                        if isinstance(v, dict) and v.get("ok"))
            _send("#relay> 📣 VK-работник: опубликовано " + str(posted) +
                  " новинок в https://vk.ru/club243065024 (всего на стене: " +
                  str(total) + "). Настройка: #relay VKDAILY часы штук")
    except Exception as e:
        _sc_log("vk_auto_cycle: " + str(e)[:120])


def _cmd_vkdaily(rest):
    """v19.1: #relay VKDAILY [часы] [штук] — VK-работник."""
    p = rest.split()
    cfg = _scfg()
    try:
        if p:
            cfg["auto_vk_h"] = max(int(p[0]), 0)
            if len(p) >= 2:
                cfg["auto_vk_n"] = min(max(int(p[1]), 1), 10)
            _sc_save("config", cfg)
    except Exception:
        pass
    h, n = cfg.get("auto_vk_h", 12), cfg.get("auto_vk_n", 2)
    if h <= 0:
        _send("#relay> VK-работник: ВЫКЛЮЧЕН (включить: #relay VKDAILY 12 2)")
    else:
        _send(f"#relay> VK-работник: {n} новинок раз в {h} ч на стену "
              f"club{VK_GROUP_ID} (дедупликация по vk_results). "
              f"Все сразу: #relay VKRUN")


def _cmd_vkstatus():
    vkres = _vk_results()
    tasks = 0
    try:
        j = json.load(open(os.path.join(WORK, "tasks.json"),
                           encoding="utf-8"))
        ps = j.get("products") if isinstance(j, dict) else j
        tasks = len(ps)
    except Exception:
        pass
    ok = [k for k, v in vkres.items()
          if isinstance(v, dict) and v.get("ok")]
    bad = [k for k, v in vkres.items()
           if isinstance(v, dict) and not v.get("ok")]
    rep = ("#relay> 📊 VKSTATUS: на стене " + str(len(ok)) + "/" +
           str(tasks) + " продуктов" +
           (", с ошибками: " + str(len(bad)) if bad else ""))
    det = ["№" + k + " post_id=" + str(vkres[k].get("post_id"))
           for k in ok[:12]]
    if det:
        rep += "\n" + "\n".join(det)
    if bad:
        rep += "\nОшибки: " + ", ".join("№" + k for k in bad[:15])
    _send(rep)


def _vk_preview(num):
    p = None
    try:
        j = json.load(open(os.path.join(WORK, "tasks.json"),
                           encoding="utf-8"))
        ps = j.get("products") if isinstance(j, dict) else j
        for q in ps:
            if str(q.get("num")) == str(num):
                p = q
                break
    except Exception:
        pass
    if not p:
        _send("#relay> нет карточки №" + str(num))
        return
    results = _site_results()
    rdir = (results.get("dir", {}) or {}).get(str(num)) or {}
    t = _vk_post_text(p, rdir.get("url") or "")
    _send("#relay> 👁 Превью поста №" + str(num) + ":\n" + t[:3600])


def _db():
    """БД бота (troika.db) — доступна, т.к. релей живёт в одном процессе с агентом."""
    try:
        import db as _dbm
        return _dbm
    except Exception:
        return None


def _esc(t):
    return (t or "").replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def _contacts_line():
    """v19: контактная строка для HTML-объявлений."""
    cfg = _scfg()
    bits = []
    if cfg.get("ad_phone"):
        bits.append("📞 " + cfg["ad_phone"])
    if cfg.get("contact_email"):
        bits.append("✉️ " + cfg["contact_email"])
    bits.append("💬 Telegram-бот: " + BOT_SHOP)
    return " · ".join(bits)


def _contacts_plain():
    """v19: контакты обычным текстом — для досок объявлений."""
    cfg = _scfg()
    bits = []
    if cfg.get("ad_name"):
        bits.append(cfg["ad_name"])
    if cfg.get("ad_phone"):
        bits.append("тел. " + cfg["ad_phone"])
    if cfg.get("contact_email"):
        bits.append("почта " + cfg["contact_email"])
    bits.append("Telegram-бот магазина: " + BOT_SHOP)
    return ", ".join(bits)


def _parse_ts(s):
    """v19: «дд.мм.гггг чч:мм» → время (0, если не разобралось)."""
    try:
        return time.mktime(time.strptime(s, "%d.%m.%Y %H:%M"))
    except Exception:
        return 0.0


def _days_ago(date_str):
    """v19: сколько дней назад была дата «дд.мм.гггг» (999, если пусто)."""
    try:
        return (time.time() - time.mktime(time.strptime(date_str, "%d.%m.%Y"))) / 86400.0
    except Exception:
        return 999.0


def _task_message(pid, price, hook, desc, bullets):
    """Полный HTML объявления (новый стандарт): абзацы, жирный, иконки, 3 ссылки."""
    deep = f"{BOT_SHOP}?start=buy_{pid}"
    b = "<br>".join("— " + _esc(x) for x in bullets) if bullets else "— пошаговые материалы из бизнес-плана"
    return (
        f"<p><strong>{_esc(hook)}</strong></p>"
        f"<p>{_esc(desc)}</p>"
        f"<p>📐 <strong>ЧТО ВНУТРИ:</strong><br>{b}</p>"
        f"<p>📄 <strong>ФОРМАТ:</strong> PDF-файл &nbsp;•&nbsp; 💰 <strong>ЦЕНА:</strong> {price} ₽."
        f"<br>Оплата по СБП или карте прямо в боте — файл приходит в чат автоматически сразу после оплаты, 24/7.</p>"
        f"<p>📲 <strong>КАК ПОЛУЧИТЬ (2 минуты):</strong><br>"
        f"1. Откройте <a href=\"{deep}\">страницу продукта в магазине «ГОТОВЫЙ СТАРТ»</a> — бот сразу покажет этот план.<br>"
        f"2. Оплатите {price} ₽ в боте: СБП или карта.<br>"
        f"3. Нажмите «✅ Я оплатил» — файл придёт автоматически.</p>"
        f"<p>🛒 <strong>Все планы магазина:</strong> <a href=\"{BOT_SHOP}\">магазин «ГОТОВЫЙ СТАРТ»</a><br>"
        f"📢 <strong>Канал с новинками:</strong> <a href=\"{_max_url()}\">{MAX_NAME}</a> (MAX)<br>"
        f"👥 <strong>Мы во ВКонтакте:</strong> <a href=\"{VK_URL}\">группа «ГОТОВЫЙ СТАРТ»</a> • "
        f"<a href=\"{VK_CHANNEL_URL}\">VK-канал новинок</a></p>"
        f"<p>📇 <strong>Контакты:</strong> {_contacts_line()}</p>"
    )


def _task_dir_desc(pid, price, hook, desc):
    deep = f"{BOT_SHOP}?start=buy_{pid}"
    return (
        f"<p>{_esc(hook)} {_esc(desc[:200])}</p>"
        f"<p>💰 Цена: <strong>{price} ₽</strong> — оплата в боте (СБП или карта), файл приходит автоматически.</p>"
        f"<p>📲 Получить: <a href=\"{deep}\">страница продукта в боте «ГОТОВЫЙ СТАРТ»</a><br>"
        f"🛒 Все планы: <a href=\"{BOT_SHOP}\">магазин «ГОТОВЫЙ СТАРТ»</a><br>"
        f"📢 Канал новинок: <a href=\"{_max_url()}\">{MAX_NAME}</a> (MAX)<br>"
        f"👥 ВКонтакте: <a href=\"{VK_URL}\">группа «ГОТОВЫЙ СТАРТ»</a> • "
        f"<a href=\"{VK_CHANNEL_URL}\">VK-канал новинок</a></p>"
        f"<p>📇 Контакты: {_contacts_line()}</p>"
    )


def _build_task_from_product(p):
    """tasks-запись из строки products БД бота (новый формат объявлений)."""
    pid = int(p["id"])
    price = int(p.get("price_rub") or 390)
    title = (p.get("title") or "").strip()
    desc = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", p.get("description") or "")).strip()
    m = re.match(r"(.{30,160}?[.!?])\s", desc)
    hook = m.group(1) if m else (desc[:140] or title)
    bullets = []
    try:
        for sec in (_db().content_of(p) or [])[:5]:
            bt = ""
            if isinstance(sec, dict):
                bt = str(sec.get("title") or sec.get("h") or sec.get("heading") or "")[:80]
            elif isinstance(sec, str):
                bt = sec[:80]
            bt = bt.strip()
            if bt:
                bullets.append(bt)
    except Exception:
        pass
    deep = f"{BOT_SHOP}?start=buy_{pid}"
    board_title = f"{title} — купить за {price} ₽"
    msg = _task_message(pid, price, hook, desc, bullets)
    _cfgc = _scfg()
    brief = (f"{title} за {price} ₽ (PDF). {desc[:140]}… "
             f"Получить: {deep} | Все планы: {BOT_SHOP} | Канал в MAX: {_max_url()} | "
             f"Контакты: {_cfgc.get('ad_phone', '')}, {_cfgc.get('contact_email', '')}")
    return {
        "num": pid, "price": price, "buy_link": deep, "shop_url": BOT_SHOP,
        "title": board_title,
        "load_title": f"{title} (PDF, бизнес-план)",
        "dir_title": f"{title} — магазин «ГОТОВЫЙ СТАРТ»",
        "brief": brief[:400],
        "board_message": msg, "load_desc": msg,
        "dir_desc": _task_dir_desc(pid, price, hook, desc),
        "image": f"gaid_{pid}.jpg",
    }


def _cmd_sync(full=False):
    """Пересобрать tasks.json из опубликованных товаров БД бота (новые — добавить)."""
    d = _db()
    if not d:
        _send("#relay> ❌ SYNC: БД бота недоступна (релей отдельно от агента?)")
        return
    rows = d.products(status="published")
    if not rows:
        _send("#relay> SYNC: в БД нет опубликованных товаров")
        return
    tp = os.path.join(WORK, "tasks.json")
    try:
        cur = json.load(open(tp, encoding="utf-8"))
        cur = cur.get("products") if isinstance(cur, dict) else (cur or [])
    except Exception:
        cur = []
    by_num = {}
    for q in cur:
        try:
            by_num[int(q["num"])] = q
        except Exception:
            pass
    added, skipped = [], 0
    for p in rows:
        try:
            t = _build_task_from_product(p)
        except Exception as e:
            added.append(f"№{p.get('id')}: ошибка {str(e)[:60]}")
            continue
        if t["num"] not in by_num or full:
            if not _img_path(t["num"]):
                # нет фото — объявление без картинки не публикуем (условие проекта)
                skipped += 1
                continue
            by_num[t["num"]] = t
            added.append(f"№{t['num']} «{t['title'][:40]}…»")
    if skipped:
        added.append(f"(без фото пропущено {skipped})")
    tasks = {"products": [by_num[k] for k in sorted(by_num)]}
    json.dump(tasks, open(tp, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    nums = sorted(by_num)
    _send(f"#relay> 🔄 SYNC{' ALL — карточки пересобраны по шаблону с VK-ссылкой' if full else ''}: tasks.json теперь {len(by_num)} товаров (№{nums[0]}–№{nums[-1]}). "
          f"Новые: {('; '.join(added[:8]) + (' …' if len(added) > 8 else '')) if added else 'нет'}\n"
          f"Фото новых: канал + подпись #relay IMG <номер>. Публикация на сайт: #relay RUN")


def _seedrun():
    with _lock:
        d = _db()
        if not d:
            _send("#relay> ❌ SEEDRUN: БД бота недоступна")
            return
        fp = os.path.join(WORK, "opportunities.json")
        try:
            data = json.load(open(fp, encoding="utf-8"))
        except Exception as e:
            _send(f"#relay> ❌ SEEDRUN: нет opportunities.json ({str(e)[:80]})")
            return
        ok, dup = 0, 0
        for o in data:
            try:
                r = d.add_opportunity(o)
                ok += 1 if r > 0 else 0
                dup += 1 if r == -1 else 0
            except Exception:
                dup += 1
        # v19.4.12: заморозка автопилота УБРАНА — она оставляла фабрику на
        # паузе навсегда (factory_interval_h=999), и товары переставали
        # выходить без ручного MAKE. Конвейер теперь крутится сам.
        _send(f"#relay> 🌱 SEEDRUN: возможностей добавлено {ok}, дублей пропущено {dup}. "
              f"АВТО-ФАБРИКА произведёт их сама (пачками до 4) и опубликует.")


def _tasks_append_new():
    """v19.4.12: новинки Фабрики (БД) попадают в мастер-каталог tasks.json.
    Раньше каталог был заморожен на товарах №33–94: новые товары доезжали
    только до канала, а сайт (RUN), VK-работник и РЕКЛАМЩИК их не видели."""
    d = _db()
    if not d:
        return 0
    fp = os.path.join(WORK, "tasks.json")
    raw = {}
    try:
        j = json.load(open(fp, encoding="utf-8"))
        raw = j if isinstance(j, dict) else {"products": j}
    except Exception:
        raw = {"products": []}
    items = raw.get("products") or []
    have = set()
    for it in items:
        try:
            have.add(int(it.get("num") or it.get("id") or 0))
        except Exception:
            pass
    add = 0
    for p in d.products(status="approved") + d.products(status="published"):
        try:
            pid = int(p["id"])
        except Exception:
            continue
        if pid in have:
            continue
        title = str(p.get("title") or "").strip() or f"Гайд №{pid}"
        desc = str(p.get("description") or "").strip()
        post = re.sub(r"<[^>]+>", " ", str(p.get("tg_post") or "")).strip()
        body = (post or desc)[:750]
        items.append({
            "num": pid,
            "price": int(p.get("price_rub") or 390),
            "buy_link": f"https://t.me/www5xxx_mk_75_bot?start=buy_{pid}",
            "title": title,
            "load_title": f"{title} (PDF, бизнес-план)",
            "dir_title": f"{title} — магазин «ГОТОВЫЙ СТАРТ»",
            "brief": desc[:900],
            "board_message": body,
            "load_desc": body,
        })
        have.add(pid)
        add += 1
    if add:
        raw["products"] = items
        tmp = fp + ".tmp"
        json.dump(raw, open(tmp, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
        os.replace(tmp, fp)
        try:
            d.log("Менеджер", f"Каталог дополнен новинками Фабрики: +{add} (всего {len(items)}).")
        except Exception:
            pass
    return add


def _shop_sync():
    """v19.4.18: СИНХРОНИЗАЦИЯ МАГАЗИНА из БД (жалоба юзера: «в магазине
    «ГОТОВЫЙ СТАРТ» — каталог пивота от 16.12: 40 бизнес-планов + мега-пакет
    продукты»). Магазин и витрина читают relay_work/tasks.json — он замирал,
    если партия MAKE не сходилась до конца. Теперь: застрявшие draft-товары
    прогоняем через контроль качества, ВСЕ одобренные/опубликованные
    дописываем в tasks.json, кэш папок сбрасываем — магазин оживает сразу.
    Отчёт честный, по каждой полке."""
    d = _db()
    if not d:
        _send("#relay> SHOPSYNC: БД недоступна")
        return
    import manager as M
    import shop_ai
    approved = 0
    try:
        approved = M.run() or 0
    except Exception as e:  # noqa: BLE001
        _send(f"#relay> SHOPSYNC: контроль качества пропущен: {str(e)[:110]}")
    added = _tasks_append_new()
    try:    # кэш каталога — сброс, чтобы папки бота перечитались немедленно
        shop_ai._catalog_cache["mtime"], shop_ai._catalog_cache["items"] = None, []
    except Exception:  # noqa: BLE001
        pass
    cnt = {}
    for st in ("draft", "refining", "approved", "published", "rejected"):
        try:
            cnt[st] = len(d.products(status=st))
        except Exception:  # noqa: BLE001
            cnt[st] = 0
    items = shop_ai._catalog() or []
    folders = shop_ai._folders(items) or []
    on_sale = cnt.get("approved", 0) + cnt.get("published", 0)
    msg = (f"#relay> 🛍 SHOPSYNC готов: контроль качества прошло {approved}, "
           f"в каталог магазина добавлено +{added}.\n"
           f"Теперь в магазине: {len(items)} товаров в {len(folders)} папках.\n"
           f"БД: в продаже {on_sale} (approved {cnt.get('approved', 0)} + "
           f"published {cnt.get('published', 0)}), черновики {cnt.get('draft', 0)}, "
           f"доработка {cnt.get('refining', 0)}, отклонено {cnt.get('rejected', 0)}.")
    if cnt.get("draft", 0):
        msg += (f"\nЕщё {cnt['draft']} черновиков ждут контроля — попадут в "
                "магазин после одобрения (авто или #relay MAKE 1).")
    _send(msg)
    try:
        d.log("Менеджер", f"SHOPSYNC: контроль {approved}, каталог +{added}, "
              f"в магазине {len(items)} товаров / {len(folders)} папок.")
    except Exception:  # noqa: BLE001
        pass


def _auto_factory():
    """v19.4.12: АВТО-ФАБРИКА (ответ на «зачем мне MAKE 2 вручную»). Раз в
    auto_fab_h (по умолчанию 2 ч): если в очереди есть возможности без товара —
    партия до auto_fab_batch (4) по полному конвейеру. Очередь пуста — работает
    тихо, пульт не спамим. Ручной MAKE остаётся для внеплановых партий."""
    try:
        d = _db()
        if not d:
            return
        try:
            used = {int(p["opportunity_id"]) for p in d.products()
                    if p.get("opportunity_id") is not None}
        except Exception:
            used = set()
        todo = []
        for o in d.opportunities("new"):
            try:
                if int(o.get("id", 0)) in used:
                    continue
            except Exception:
                pass
            todo.append(o)
        if not todo:
            # v19.4.18: даже без новых тем — синк магазина (могли доодобриться
            # черновики), чтобы каталог не замирал, как с 10 декабря
            try:
                if _tasks_append_new():
                    import shop_ai
                    shop_ai._catalog_cache["mtime"], \
                        shop_ai._catalog_cache["items"] = None, []
                    _send("#relay> 🛍 Каталог магазина пополнен из БД (авто).")
            except Exception:  # noqa: BLE001
                pass
            return
        try:
            batch = min(len(todo), max(int(_scfg().get("auto_fab_batch", 4)), 1))
        except Exception:
            batch = min(len(todo), 4)
        if _lock.acquire(timeout=3):
            try:
                _abort.clear()
                _make_batch(batch, auto=True)
            finally:
                _lock.release()
    except Exception as e:  # noqa: BLE001
        _sc_log("auto_factory: " + str(e)[:140])


def db_prd_limit():
    """v19.4.12: дневной лимит производства по умолчанию 8 (было 2 — просилка
    юзера «увеличить лимит выпуска фабрики»). Пользовательский prd_limit_user
    старше 1 учитывается."""
    try:
        d = _db()
        keep = str(d.get_setting("prd_limit_user") or "").strip()
        if keep.isdigit() and int(keep) >= 1:
            return keep
    except Exception:
        pass
    return "8"


def _make_batch(n, auto=False):
    """Тело MAKE без захвата _lock (её берёт обёртка/авто-фабрика).
    v19.4.12: полный конвейер: производство → CJK-фильтр → контроль качества →
    канал → каталог новинок → сайт (RUN) → витрина. Больше никаких
    «Дальше: #relay SYNC, фото, #relay RUN» руками."""
    d = _db()
    if not d:
        _send("#relay> ❌ MAKE: БД бота недоступна")
        return
    import factory as F
    import manager as M
    import publisher as P
    who = "АВТО-ФАБРИКА" if auto else "MAKE"
    d.set_setting("daily_product_limit", str(int(n) + 8))
    made = 0
    _send(f"#relay> 🏭 {who}: начинаю производство {n} планов (лимит поднят)…")
    for i in range(int(n)):
        if _abort.is_set():
            _send("#relay> ⏹ производство остановлено")
            break
        try:
            made += F.run(1)
        except Exception as e:
            _send(f"#relay> {who}: шаг {i + 1} ошибка: {str(e)[:120]}")
        if (i + 1) % 3 == 0:
            _send(f"#relay> 🏭 {who}: произведено {made}/{n}…")
    # v14: CJK-фильтр — гайды с иероглифами отклоняем ДО контроля качества
    cjk = re.compile(r"[\u3040-\u30ff\u3400-\u4dbf\u4e00-\u9fff\uf900-\ufaff]")
    bad_cjk = 0
    try:
        for p in d.products(status="draft"):
            blob = str(p.get("title") or "") + " " + " ".join(
                str(c) for c in (d.content_of(p) or []))
            if cjk.search(blob):
                d.update_product(p["id"], status="rejected", quality_score=0)
                bad_cjk += 1
    except Exception as e:
        _send(f"#relay> {who}: CJK-фильтр не сработал: {str(e)[:120]}")
    if bad_cjk:
        _send(f"#relay> 🧹 {who}: отклонено {bad_cjk} план(ов) с иероглифами (до публикации)")
    approved = M.run()
    d.set_setting("daily_product_limit", db_prd_limit())
    d.set_setting("factory_interval_h", "4")
    d.set_setting("scout_interval_h", "8")
    published = 0
    try:
        published = P.run()
    except Exception as e:
        _send(f"#relay> публикация в канал: ошибка {str(e)[:120]}")
    added = 0
    try:
        added = _tasks_append_new()
        try:    # v19.4.18: папки магазина перечитываются сразу после партии
            import shop_ai
            shop_ai._catalog_cache["mtime"], \
                shop_ai._catalog_cache["items"] = None, []
        except Exception:  # noqa: BLE001
            pass
    except Exception as e:
        _send(f"#relay> каталог новинок: ошибка {str(e)[:120]}")
    ran_site = "сайт: новых записей нет"
    if added:
        try:    # v19.4.18: новинкам без фото — обложки из фотопула (до RUN)
            nph = _pool_assign_all(quiet=True)
            if nph:
                _send(f"#relay> 📷 Фотопул: обложки назначены {nph} новинкам "
                      "(фотопул «ГОТОВЫЙ СТАРТ»).")
        except Exception:  # noqa: BLE001
            pass
        prods = _products()
        nums = sorted(prods)
        if nums:
            lo, hi = min(nums), max(nums)
            threading.Thread(target=_bg, args=(_run_api, ["board", "load", "dir"], lo, hi, prods),
                             daemon=True).start()
            ran_site = f"сайт: RUN №{lo}–№{hi} запущен (отчёт следом)"
    _send(f"#relay> 🏁 {who} готов: произведено {made}, контроль качества {approved}, "
          f"в канал вышло {published}, новинок в каталоге {added}. {ran_site}.")
    if made and _scfg().get("auto_vitrina", True):
        # v19.4.12: витрина с папками обновляется сама после каждой партии
        try:
            import shop_ai
            threading.Thread(target=_bg, args=(shop_ai.post_vitrina, _vk_token()),
                             kwargs={"send_fn": _send, "include_channel": True},
                             daemon=True).start()
        except Exception:
            pass
    try:    # v19.5.4: канальный каталог с кнопками обновляется сам
        threading.Thread(target=_bg, args=(_catpost_update,),
                         daemon=True).start()
    except Exception:
        pass


def _pdf_selfheal():
    """v19.4.12: само-ремонт материалов (P2). Старые PDF (~41 КБ, старый
    дизайн) пересобираем в новом дизайне по 8 за проход; товарам без глав
    LLM пишет контент. Фоново каждые 6 ч — модель не перегружаем."""
    d = _db()
    if not d:
        return
    try:
        import accountant as _acc
    except Exception:
        return
    targets = []
    for p in d.products():
        try:
            if p.get("status") not in ("published", "approved"):
                continue
            fp = (p.get("file_path") or "").strip()
            path = d.resolve_path(fp) if fp else ""
            small = True
            if path and os.path.exists(path):
                small = os.path.getsize(path) < _PDF_MIN_OK
            content = bool(d.content_of(p) or [])
            if small or not content:
                targets.append((p, small, content))
        except Exception:
            continue
    if not targets:
        return
    fixed = filled = 0
    for p, small, content in targets[:8]:
        if not content:
            try:
                chapters = _llm_chapters_for(p)
                if len(chapters) >= 3:
                    d.update_product(p["id"],
                                     content_json=json.dumps(chapters, ensure_ascii=False))
                    filled += 1
                    p = d.product_by_id(p["id"]) or p
                    content = True
            except Exception:
                time.sleep(3)
                continue
        if small and content:
            try:
                if _acc._ensure_fresh_pdf(p, quiet=True):
                    fixed += 1
            except Exception:
                pass
        time.sleep(2)
    rest = max(len(targets) - 8, 0)
    if fixed or filled:
        d.log("Кассир", f"Само-ремонт материалов: PDF нового дизайна {fixed}, "
              f"глав залито {filled}" + (f", в очереди ещё {rest}." if rest else "."))
        _send(f"#relay> 📄 САМО-РЕМОНТ: пересобрано PDF {fixed}, залито глав {filled}"
              + (f". В очереди ещё {rest} — продолжу через 6 ч." if rest
                 else ". Материалы в новом дизайне."))


def _cmd_make(n):
    with _lock:
        _abort.clear()
        _make_batch(n, auto=False)


def _form_dump(section):
    gs = requests.Session(); gs.headers.update(UA)
    try:
        _get_form(gs, section)
        s = gs
    except Exception:
        if not _lock.acquire(timeout=8):
            _send("#relay> FORM: замок занят другой задачей — повторите позже")
            return
        try:
            s, logged = _site_login()
        finally:
            _lock.release()
        if s is None:
            _send("#relay> FORM: вход не удался и гостевая форма недоступна: "
                  + str(logged)[:180])
            return
        try:
            h = _get_form(s, section)
        except Exception as e:
            _send(f"#relay> FORM {section}: форма не загрузилась: {str(e)[:120]}")
            return
        open(os.path.join(WORK, f"form_debug_{section}.html"), "w",
             encoding="utf-8").write(h)
        lines = [f"FORM {section}: {len(h)} байт, поля:"]
        for mm in re.finditer(r"<(input|select|textarea)[^>]*>", h, re.I):
            t = mm.group(0)
            tag = mm.group(1).lower()
            nm = re.search(r'name=["\']?([^"\'>\s]+)', t, re.I)
            if not nm:
                continue
            ty = re.search(r'type=["\']?([^"\'>\s]+)', t, re.I)
            lines.append(f"  {(ty.group(1).lower() if ty else tag)}:{nm.group(1)}")
        for grp in sorted(set(re.findall(r'name=["\'](ocat|ad_type|filter\d+)["\']', h, re.I))):
            vals = re.findall(r'name=["\']' + grp + r'["\'][^>]*value=["\']?([^"\'> ]+)',
                              h, re.I)[:10]
            lines.append(f"  GROUP {grp}: {vals}")
        for i in range(0, len(lines), 40):
            _send("\n".join(lines[i:i + 40]))
        _send("#relay> FORM: полный HTML формы сохранён на хосте (form_debug_"
              + section + ".html)")


def _seed_save(m):
    n, total, chunk = int(m.group(1)), int(m.group(2)), m.group(3)
    _seed_parts.setdefault(total, {})[n] = chunk
    if len(_seed_parts[total]) == total:
        b64 = "".join(_seed_parts[total][i] for i in range(1, total + 1))
        try:
            data = base64.b64decode(b64)
            json.loads(data)  # валидация
            open(os.path.join(WORK, "opportunities.json"), "wb").write(data)
            _send(f"#relay> 🌱 SEED получен: {len(json.loads(data))} возможностей ✅ "
                  f"Дальше: #relay SEEDRUN")
        except Exception as e:
            _send(f"#relay> ошибка сборки opportunities.json: {str(e)[:150]}")
        _seed_parts.clear()
    else:
        _send(f"#relay> часть {n}/{total} принята")


def _enabled():
    return not os.path.exists(os.path.join(WORK, "off"))


def _images_note():
    n = _images_count()
    if n < 20:
        _send(f"#relay> фото получено {n}/20. Пришлите каждое фото в канал с подписью "
              f"#relay IMG <номер товара>. Номера — команда GOODS.")


def _accept_photo(mid, photo):
    idir = os.path.join(WORK, "img")
    os.makedirs(idir, exist_ok=True)
    try:
        r = requests.get(photo, timeout=60, headers=UA)
        ext = ".jpg"
        p = os.path.join(idir, f"photo_{mid}{ext}")
        open(p, "wb").write(r.content)
        return True
    except Exception:
        return False



# ---------- v3.4: вход команд через Bot API getUpdates ----------
_UPD_OFF = os.path.join(WORK, "upd_offset.txt")
_upd_offset = None


def _proc_channel_post(mid, text, photo_bytes):
    """Обработка одного поста канала (общая для входа через tgbot и скрейпа)."""
    global _last_id
    with _post_lock:
        if mid and mid <= _last_id:
            return
        _last_id = mid or _last_id
        _save_last_id()
        cap_m = re.search(r"#relay IMG (\d+)", text or "")
        if cap_m and photo_bytes is not None:
            idir = os.path.join(WORK, "img")
            os.makedirs(idir, exist_ok=True)
            num = cap_m.group(1)
            src = os.path.join(idir, f"photo_{mid}.jpg")
            try:
                open(src, "wb").write(photo_bytes)
                os.replace(src, os.path.join(idir, f"gaid_{num}.jpg"))
                _send(f"#relay> фото для товара №{num} принято ✅")
            except Exception as e:
                _send(f"#relay> фото №{num} не сохранено: {str(e)[:120]}")
            return
        if not text or text.startswith("#relay>"):
            return
        if text.startswith("#relay "):
            _PULT_CHAT["id"] = None   # команда из канала — ответы в канал
            try:
                _handle(text)
            except Exception as e:
                _send(f"#relay> ошибка команды: {str(e)[:160]}")


_TG_INPUT = {"thr": None}


def _slug_words(s):
    return set(re.findall(r"[0-9a-zа-яё]+", (s or "").lower()))


def _match_existing_pdf(d, title):
    """v19.4.9: найти уцелевший на хостинге PDF для восстановленного товара
    (имена файлов строились из заголовков) — выдача заработает сразу."""
    try:
        files = [f for f in os.listdir(d.PRODUCTS_DIR) if f.lower().endswith(".pdf")]
    except Exception:
        return ""
    if not files:
        return ""
    tw = _slug_words(title)
    best, score = "", 0
    for f in files:
        common = len(tw & _slug_words(os.path.splitext(f)[0].replace("-", " ").replace("_", " ")))
        if common > score:
            best, score = f, common
    return f"products/{best}" if best and score >= 2 else ""


def _tg2_file_token():
    """v19.4.11: токен TG-консультанта из relay_work/tg_token2 (файл уже в
    архиве) — кнопка КОНСУЛЬТАНТЫ работает без передачи токена в чат."""
    try:
        return open(os.path.join(WORK, "tg_token2"),
                    encoding="utf-8").read().strip()
    except Exception:
        return ""


def _load_tasks_items():
    """v19.4.10: общий загрузчик мастер-каталога: relay_work/tasks.json →
    вшитый tasks_seed.json. Возвращает (items, имя_источника)."""
    for src in (os.path.join(WORK, "tasks.json"), os.path.join(WORK, "tasks_seed.json")):
        try:
            raw = json.load(open(src, encoding="utf-8"))
        except Exception:
            continue
        items = raw.get("products") if isinstance(raw, dict) else raw
        if items:
            return items, os.path.basename(src)
    return [], ""


def _restore_products_from_tasks(quiet=False):
    """v19.4.9: поднять витрину, если таблица товаров ПУСТА (инцидент 11.12:
    установка «с заменой» затёрла БД). Источники: relay_work/tasks.json
    (уцелевший на хостинге) → вшитый tasks_seed.json (товары 33–52)."""
    d = _db()
    try:
        if d.products():
            if not quiet:
                _send("#relay> RESTORE: в БД уже есть товары — восстановление не нужно.")
            return 0
    except Exception as e:  # noqa: BLE001
        if not quiet:
            _send("#relay> RESTORE: БД недоступна: " + str(e)[:90])
        return 0
    items, used = _load_tasks_items()
    if not items:
        if not quiet:
            _send("#relay> RESTORE: tasks.json не найден — пришли его командами T64 "
                  "и скажи #relay RESTORE")
        return 0
    add = 0
    with_file = 0
    for it in items:
        try:
            pid = int(it.get("num") or it.get("id") or 0)
        except Exception:
            continue
        title = str(it.get("title") or "").strip()
        if pid <= 0 or not title:
            continue
        desc = str(it.get("brief") or it.get("load_desc") or it.get("description") or "").strip()
        try:
            price = int(it.get("price") or it.get("price_rub") or 390)
        except Exception:
            price = 390
        fp = _match_existing_pdf(d, title)
        if fp:
            with_file += 1
        d.add_product_raw({"title": title, "description": desc, "price_rub": price,
                           "status": "published", "file_path": fp}, pid)
        add += 1
    d.log("Менеджер", f"Витрина восстановлена из {used}: товаров {add}, "
          f"с файлами PDF {with_file}.")
    _send(f"#relay> 🛠 ВИТРИНА ПОДНЯТА из {used}: товаров {add}, с файлами {with_file}. "
          "Покупки работают. Товарам без файла — контент: #relay MAKE 20 (Фабрика) "
          "или пришли tasks.json с контентом (T64).")
    return add


def _build_pdf_for(d, pid: int):
    """v19.5.0: собрать PDF товара из content_json в БД (пивот-каталог).
    Пересборка только если файла нет или он меньше _PDF_MIN_OK."""
    try:
        p = d.product_by_id(pid)
        if not p:
            return
        fp = (p.get("file_path") or "").strip()
        import db as _dbmod  # noqa: PLC0415
        path = _dbmod.resolve_path(fp) if fp else None
        if path and os.path.exists(path) and os.path.getsize(path) >= _PDF_MIN_OK:
            return
        try:
            cont = json.loads(p.get("content_json") or "[]")
        except Exception:
            return
        if not cont:
            return
        import pdf as pdfmod  # noqa: PLC0415
        os.makedirs(_dbmod.PRODUCTS_DIR, exist_ok=True)
        fpath = fp or f"products/prod_{pid}.pdf"
        product = dict(p, content=cont)
        pdfmod.build(product, _dbmod.resolve_path(fpath) or fpath)
        d.update_product(pid, file_path=fpath)
        d.log("Менеджер", f"PDF №{pid} собран из вшитого бизнес-плана.")
    except Exception as e:  # noqa: BLE001
        try:
            d.log("Менеджер", f"PDF №{pid}: ошибка сборки: {str(e)[:120]}", "error")
        except Exception:
            pass


def _sync_products_from_tasks(quiet=False):
    """v19.4.10: витрина и БД совпадают ВСЕГДА. Мастер-каталог (tasks.json /
    seed) выравнивает БД: добавляет недостающие товары (id = num, published),
    поднимает «не в продаже», правит цену/название, привязывает файл PDF.
    Гарантия: каждый buy_<num> витрины находит товар."""
    d = _db()
    items, used = _load_tasks_items()
    if not items:
        if not quiet:
            _send("#relay> SYNC: каталог tasks.json не найден — пришли его (T64).")
        return (0, 0, 0)
    # v19.5.0: пивот — старый ассортимент в архив (купившие сохраняют файлы)
    try:
        gone = d.archive_before(100)
        if gone:
            d.log("Менеджер", f"Пивот: в архив ушло товаров старого каталога: {gone}.")
            _send(f"#relay> 📦 ПИВОТ: старых товаров в архиве: {gone}. "
                  "Купившие сохраняют свои файлы.")
    except Exception as e:  # noqa: BLE001
        d.log("Менеджер", f"Пивот: архивация не удалась: {str(e)[:120]}", "error")
    added = fixed = 0
    for it in items:
        try:
            pid = int(it.get("num") or it.get("id") or 0)
        except Exception:
            continue
        title = str(it.get("title") or "").strip()
        if pid <= 0 or not title:
            continue
        desc = str(it.get("brief") or it.get("load_desc") or it.get("description") or "").strip()
        try:
            price = int(it.get("price") or it.get("price_rub") or 390)
        except Exception:
            price = 390
        cur = d.product_by_id(pid)
        cont = it.get("content") if isinstance(it.get("content"), list) else None
        if not cur:
            fp = _match_existing_pdf(d, title)
            d.add_product_raw({"title": title, "description": desc, "price_rub": price,
                               "status": "published" if 100 <= pid <= 140 else "archived",  # v19.5.1
                               "file_path": fp,
                               "subtitle": str(it.get("subtitle") or ""),
                               "content": cont or []}, pid)
            added += 1
            if cont:
                _build_pdf_for(d, pid)
            continue
        upd = {}
        if str(cur.get("title") or "").strip() != title:
            upd["title"] = title
        try:
            if abs(float(cur.get("price_rub") or 0) - price) > 0.5:
                upd["price_rub"] = price
        except Exception:
            pass
        if (100 <= pid <= 140) and cur.get("status") not in ("published", "approved"):
            upd["status"] = "published"   # v19.5.1: вне пивот-каталога архив уважаем
        if not (cur.get("file_path") or "").strip():
            fp = _match_existing_pdf(d, title)
            if fp:
                upd["file_path"] = fp
        if cont and not (cur.get("content_json") or "").strip():
            upd["content_json"] = json.dumps(cont, ensure_ascii=False)
        if upd:
            d.update_product(pid, **upd)
            fixed += 1
        _build_pdf_for(d, pid)
    if added or fixed:
        d.log("Менеджер", f"Синхронизация витрины ({used}): добавлено {added}, "
              f"поправлено {fixed}.")
        _send(f"#relay> 🧭 SYNC витрины ({used}): добавлено {added}, поправлено {fixed} — "
              "все buy-ссылки витрины работают.")
    elif not quiet:
        _send("#relay> 🧭 SYNC: витрина и БД совпадают, расхождений нет.")
    return (added, fixed, len(items))


def _llm_chapters_for(p):
    """v19.4.10: главы товара через LLM (как у Фабрики: chapters[].title/text)."""
    import llm as llmmod  # noqa: PLC0415
    brief = (p.get("description") or "").strip()[:700]
    low = (p.get("title") or "").lower()
    kind = ("чек-лист" if "чек-лист" in low else "планер" if "планер" in low
            else "шаблон" if "шаблон" in low else "бизнес-план")
    data = llmmod.chat_json([{"role": "user", "content":
        f"Напиши полный текст PDF-продукта ({kind}) на русском языке.\n"
        f"Название: {p.get('title')}\nСуть: {brief}\nЦена: {p.get('price_rub')} ₽\n\n"
        "Требования: 5-7 глав по 250-400 слов; конкретные шаги, примеры и цифры "
        "вместо общих фраз; таблицы-заготовки и поля для заполнения — списками; "
        "маркированные списки начинай с '- '; без воды, клише, медицинских "
        "диагнозов и финансовых гарантий. Тон — уверенный друг-практик.\n"
        "Верни строго JSON: {\"chapters\":[{\"title\":\"...\",\"text\":\"параграфы "
        "через пустую строку, списки с '- '\"}]}"
    }], temperature=0.6)
    return data.get("chapters") or []


def _fill_contentless(quiet=False):
    """v19.4.10: залить контент (главы) товарам с пустым content_json, затем
    печать PDF нового дизайна. Автозапуск на старте + команда #relay FILL."""
    import llm as llmmod  # noqa: PLC0415
    d = _db()
    # v19.4.10-fix: пустой контент — это не только "" но и "[]" (так пишет
    # add_product_raw при восстановлении). Сверяемся через content_of.
    targets = [p for p in d.products()
               if not (d.content_of(p) or [])
               and p.get("status") in ("published", "approved")]
    if not targets:
        if not quiet:
            _send("#relay> ✍️ FILL: товаров без контента нет — все с главами.")
        return 0
    if not llmmod.available():
        if not quiet:
            _send("#relay> ✍️ FILL: LLM недоступен (нет ключа или песочница) — "
                  "контент не залит.")
        return 0
    _send(f"#relay> ✍️ ЗАЛИВКА КОНТЕНТА: товаров без глав {len(targets)} — пишу "
          "главы (5-7 на товар), это несколько минут. Отчёт пришлю.")
    ok = fail = 0
    for i, p in enumerate(targets, 1):
        try:
            chapters = _llm_chapters_for(p)
            if len(chapters) >= 3:
                d.update_product(p["id"],
                                 content_json=json.dumps(chapters, ensure_ascii=False))
                ok += 1
            else:
                fail += 1
        except llmmod.LLMError as e:  # noqa: PERF203 — прерываем цикл, повтор при старте
            d.log("Фабрика", f"Заливка контента прервана: модель недоступна "
                  f"({str(e)[:100]}). Продолжится при следующем старте или #relay FILL.",
                  "warn")
            break
        except Exception as e:  # noqa: BLE001
            fail += 1
        if i % 5 == 0:
            _send(f"#relay> ✍️ заливка: {i}/{len(targets)} готово…")
    d.log("Фабрика", f"Контент залит: {ok}, с ошибкой {fail} (было без контента "
          f"{len(targets)}).")
    _send(f"#relay> ✅ КОНТЕНТ ЗАЛИТ: {ok} из {len(targets)} (ошибок {fail}). "
          "Печатаю PDF в новом дизайне — отчёт следом.")
    try:
        _pdf_regen_all("")
    except Exception:  # noqa: BLE001
        pass
    return ok


def _vk_recover_from_wall(quiet=False):
    """v19.4.11: воскресить товары из старых постов стены VK (club243065024).
    Инцидент 11.12 стёр БД, а посты стены остались: в тексте каждого есть
    buy_<num> и цена. Добавляем ОТСУТСТВУЮЩИЕ товары (id = num, published,
    PDF — по совпадению имени файла) и закрываем пропуски трекера стены
    (post_id None у №33–52), чтобы VKRUN не плодил дубли."""
    d = _db()
    r = _vk_call("wall.get", owner_id=VK_GROUP, count=100, filter="owner")
    items = []
    if isinstance(r, dict) and r.get("response"):
        items = (r["response"].get("items") or [])[:100]
    if not items:
        if not quiet:
            _send("#relay> 🛬 VKRECOVER: стену прочитать не удалось — "
                  + str(r)[:140] + ". Нужен валидный vk_token: #relay VKSET <ключ>")
        return 0
    add = 0
    seen = {}
    for it in items:
        txt = str(it.get("text") or "")
        m = re.search(r"buy[_=-](\d+)", txt)
        if not m:
            continue
        num = int(m.group(1))
        seen[num] = int(it.get("id") or 0)
        if d.product_by_id(num):
            continue
        title = ""
        pm = re.search(r"[«\"]([^»\"]{8,180})[»\"]", txt)
        if pm:
            title = pm.group(1).strip()
        if not title:
            head = [ln.strip() for ln in txt.splitlines() if ln.strip()]
            title = (head[0] if head else "")[:180]
        title = re.sub(r"^[🛍💰📦🎁\W]+", "", title).strip()
        if not title:
            title = "План №" + str(num)
        pr = re.search(r"(\d{2,5})\s*₽", txt)
        price = int(pr.group(1)) if pr else 390
        desc = re.sub(r"\s+", " ",
                      re.sub(r"[\U0001F000-\U0001FAFF\u2600-\u27BF\uFE0F]",
                             "", txt))[:300]
        d.add_product_raw({"title": title[:220], "description": desc,
                           "price_rub": price, "status": "published",
                           "file_path": _match_existing_pdf(d, title)}, num)
        add += 1
    vkres = _vk_results()
    closed = 0
    for num, pid in seen.items():
        cur = vkres.get(str(num)) or {}
        if pid and not cur.get("ok"):
            vkres[str(num)] = {"ok": 1, "post_id": pid,
                               "att": cur.get("att", "")}
            closed += 1
    _vk_results_save(vkres)
    if add or closed:
        d.log("Менеджер", f"VKRECOVER: стена прочитана ({len(items)} постов): "
              f"воскресили товаров {add}, трекер стены дополнен {closed}.")
        _send(f"#relay> 🛬 VKRECOVER: стена club{VK_GROUP_ID} прочитана "
              f"({len(items)} постов): воскресили товаров {add}, закрыли "
              f"пропуски трекера {closed}. Контент и PDF нового дизайна "
              "подтянутся автоматически.")
    elif not quiet:
        _send("#relay> 🛬 VKRECOVER: новых товаров на стене нет — всё в базе.")
    return add


def _startup_recover():
    """v19.4.10: через 30 с после старта — подъём витрины (если БД пуста),
    синхронизация витрина↔БД, заливка контента безконтентным, PDF-прогон."""
    time.sleep(30)
    try:
        _restore_products_from_tasks(quiet=True)
    except Exception as e:  # noqa: BLE001
        try:
            d = _db()
            d.log("Менеджер", "Автовосстановление не удалось: " + str(e)[:120], "warn")
        except Exception:
            pass
    try:
        _sync_products_from_tasks(quiet=True)
    except Exception:  # noqa: BLE001
        pass
    try:
        _vk_recover_from_wall(quiet=True)
    except Exception:  # noqa: BLE001
        pass
    try:
        _fill_contentless(quiet=True)
    except Exception:  # noqa: BLE001
        pass
    try:
        _pdf_regen_all("")
    except Exception:  # noqa: BLE001
        pass
    try:    # v19.4.18: фотопул — товарам без своих фото раздаём обложки
        _pool_assign_all(quiet=True)
    except Exception:  # noqa: BLE001
        pass


def _tg_input_loop():
    """v19.4.8: непрерывный опрос Telegram (личка/канал/кнопки) в своём потоке.
    Любой сбой пишется в loop_log, пауза — и дальше; поток не умирает."""
    while True:
        try:
            if _enabled():
                _poll_updates()
        except BaseException as e:  # noqa: BLE001 — поток ввода неубиваемый
            try:
                with open(os.path.join(WORK, "loop_log.txt"), "a", encoding="utf-8") as f:
                    f.write(time.strftime("%d.%m %H:%M:%S") + " tg_input: "
                            + repr(e)[:220] + "\n")
            except Exception:
                pass
        time.sleep(1.0)


def _tg_input_kick():
    """Запустить поток ввода Telegram один раз (idempotent)."""
    t = _TG_INPUT.get("thr")
    if t is not None and t.is_alive():
        return
    thr = threading.Thread(target=_tg_input_loop, daemon=True, name="tg-input")
    _TG_INPUT["thr"] = thr
    thr.start()


_PDF_MIN_OK = 100 * 1024   # старый примитив ~41 КБ; новый дизайн — заметно больше


def _clean_pdf_title(t):
    for a, b in (("Бизнес-план «", ""), ("Гайд «", ""), ("Чек-лист «", ""), ("Шаблон «", ""),
                 ("Трекер «", ""), ("Планер ", "Планер "), ("»", "")):
        t = (t or "").replace(a, b)
    return (t or "").strip()


def _pdf_style_num(num):
    """Карта стилей 09.12 (утверждена юзером); вне карты pdf.py решает сам."""
    try:
        num = int(num)
    except Exception:
        return None
    if num in (36, 38, 40, 41, 42, 46, 48, 50, 52):
        return "premium"
    if num in (34, 35, 37, 43, 51):
        return "elegant"
    if num in (33, 39, 45, 47, 49):
        return "workbook"
    return None


def _pdf_regen_all(arg=""):
    """v19.4.18: пересборка PDF в новом дизайне. 'pdf' — только битые/мелкие
    файлы (идемпотентно), 'pdf force' — ВСЕ товары БД ПРИНУДИТЕЛЬНО (юзер:
    «переделать все старые файлы как образец»: разные дизайны
    premium/elegant/workbook, обложки-фото, живые ссылки, консультант),
    'pdf 33 52' — диапазон."""
    try:
        import accountant as _acc
    except Exception as e:  # noqa: BLE001
        _send("#relay> PDF: модуль кассира недоступен: " + str(e)[:100])
        return
    a = (arg or "").split()
    force = any(x.lower() in ("force", "все", "all") for x in a)
    nums = [int(x) for x in a if x.isdigit()]
    lo = nums[0] if nums else None
    hi = nums[1] if len(nums) > 1 else None
    n_ok = n_skip = n_fail = 0
    d = _db()
    for p in d.products():
        try:
            pid = int(p.get("id"))
        except Exception:
            continue
        if lo is not None and pid < lo:
            continue
        if hi is not None and pid > hi:
            continue
        if not (p.get("content_json") or "").strip():
            n_skip += 1
            continue
        try:
            fp = _acc._ensure_fresh_pdf(p, quiet=True, force=force)
            path = db.resolve_path(fp) if fp else ""
            if path and os.path.exists(path) and os.path.getsize(path) >= _PDF_MIN_OK:
                n_ok += 1
            else:
                n_fail += 1
        except Exception:  # noqa: BLE001
            n_fail += 1
    _send(f"#relay> 📄 PDF{' FORCE: пересобраны ВСЕ файлы' if force else ''}: "
          f"пересобрано {n_ok}, без контента в БД {n_skip}, с ошибкой {n_fail}. "
          f"Дизайн новый (у каждого товара свой), обложка — по категории."
          + ("" if force or n_ok else
             " Файлы уже были в новом дизайне — для полной переработки: #relay PDF FORCE"))


def _poll_updates():
    """Официальный вход: getUpdates (не зависит от блокировок t.me/s).
    Возвращает число обработанных апдейтов; -1 — сам канал недоступен."""
    global _upd_offset
    try:
        off = None
        try:
            off = int(open(_UPD_OFF).read().strip())
        except Exception:
            off = None
        params = {"timeout": 0,
                  "allowed_updates": json.dumps(
                      ["message", "edited_message", "channel_post",
                       "edited_channel_post", "callback_query"])}
        if off:
            params["offset"] = off
        r = requests.get(f"https://api.telegram.org/bot{TOKEN}/getUpdates",
                         params=params, timeout=25)
        data = r.json()
        if not data.get("ok"):
            return -1
        ups = data.get("result", [])
        n = 0
        for u in ups:
            cq = u.get("callback_query")
            if cq:                  # v19.4.6: кнопки магазина — старому боту
                _bridge_callback(cq)
                continue
            cp = u.get("channel_post") or u.get("edited_channel_post") or {}
            if not cp:
                pm = u.get("message") or u.get("edited_message") or {}
                if (pm.get("chat") or {}).get("type") == "private":
                    lowp = ((pm.get("text") or "").strip().lower())
                    fresh = time.time() - (pm.get("date") or time.time()) < 1200
                    if fresh or lowp.startswith(("buy_", "/start buy", "/start pay")):
                        try:          # v19.4.7: старые команды молча, покупки всегда
                            _proc_private(pm)
                        except Exception:
                            pass
                continue
            text = (cp.get("text") or cp.get("caption") or "").strip()
            photo_bytes = None
            ph = (cp.get("photo") or [None])[-1]
            if ph:
                try:
                    pf = requests.get(
                        f"https://api.telegram.org/bot{TOKEN}/getFile",
                        params={"file_id": ph["file_id"]}, timeout=25).json()
                    fp = (pf.get("result") or {}).get("file_path")
                    if fp:
                        photo_bytes = requests.get(
                            f"https://api.telegram.org/file/bot{TOKEN}/{fp}",
                            timeout=60).content
                except Exception:
                    photo_bytes = None
            before = _last_id
            _proc_channel_post(cp.get("message_id", 0), text, photo_bytes)
            if _last_id != before:
                n += 1
        mx = max((u["update_id"] for u in ups), default=0)
        if mx:
            _upd_offset = mx + 1
            try:
                open(_UPD_OFF, "w").write(str(_upd_offset))
            except Exception:
                pass
        return n
    except Exception:
        return -1


# ============================================================
# ==============  v2.0 · СКАУТ → ФАБРИКА → РЕКЛАМЩИК  ========
# ============================================================

SC_DIR = os.path.join(WORK, "scout")
os.makedirs(SC_DIR, exist_ok=True)

DEFAULT_CFG = {
    "auto": False,
    "per_site_day": 4,      # v19.6.2 публикаций на площадку в день (было 3)
    "total_day": 36,        # v19.6.2 публикаций всего в день (было 30)
    "pause_min": 14,        # v19.6.2 пауза между публикациями, сек (было 20) — живой темп
    "pause_max": 28,
    "quiet_night": True,    # v19.6.2: ночью (01-07 МСК) ADV отдыхает — ночная публикация палится
    "auto_scout_h": 4,      # период разведки в автопилоте (круглосуточный скан интернета)
    "auto_adv_h": 2,        # период размещений в автопилоте
    "auto_vk_h": 12,        # v19.1: период VK-работника (стена club243065024)
    "auto_vk_n": 2,         # v19.1: сколько новинок за цикл VK-работника
    "email_base": "troika.shop.ads@gmail.com",  # ящик админа: +метки падают в один инбокс
    "ad_phone": "+79535885105",  # v14: телефон по умолчанию (doski.ru требует E-mail ИЛИ телефон); #relay PHONE меняет
    "ad_name": "Константин",
    "city": "Красноярск",
    # v19: паузы между площадками и видимая контактная строка в объявлениях
    "board_pause_min": 30,            # сек — отдых между площадками в цикле ADV
    "board_pause_max": 60,
    "contact_email": "x99999@ya.ru",  # почта в тексте объявлений
    "master_list_only": True,  # v19.4.8: TRUE — размещения строго по мастер-списку
}

# v19.6.3: справочники для площадок, чьи формы требуют числовые ID из своих
# справочников (doska.info /item/add: cat_id/city_id — скрытые поля, JS их
# выбирает из дерева категорий и гео-базы; текстовые значения доска бракует).
# cat_id 675 = «Бизнес»; city_ids — из встроенного гео-справочника doska.info.
_SITE_PRESETS = {
    "doska.info": {
        # v19.6.3b: 798 = «Бизнес → Бизнес образование» (ЛИСТ; верхний 675 «Бизнес»
        # имеет подкатегории и доской отвергается: «Категория указана некорректно»)
        "cat_id": 798,
        "city_id": 2960,  # Красноярск — дефолт, если город не в списке
        "city_ids": {
            "москва": 1002, "санкт-петербург": 1004, "волгоград": 1875,
            "владивосток": 3644, "хабаровск": 4717, "екатеринбург": 4058,
            "казань": 4403, "калининград": 2408, "краснодар": 2734,
            "красноярск": 2960, "нижний новгород": 3227, "новосибирск": 3341,
            "омск": 3395, "пермь": 3559, "ростов-на-дону": 3754,
            "самара": 3897, "уфа": 1623, "челябинск": 4814,
            "майкоп": 1420, "барнаул": 1445, "благовещенск": 1532,
            "архангельск": 1549, "астрахань": 1594, "белгород": 1714,
            "брянск": 1756, "улан-удэ": 1801, "владимир": 1829,
        },
    },
}


def _phone_digits(ph):
    """v19.6.3: номер БЕЗ кода страны — 10 цифр (9535885105).
    Поля вида doski.ru phone ждут именно их: код страны живёт в отдельном
    поле phcd (+7), дублирование даёт ошибку «укажите телефонный код страны»."""
    d = re.sub(r"\D", "", ph or "")
    if len(d) == 11 and d[0] in "78":
        d = d[1:]
    return d


def _sc_load(name, default):
    p = os.path.join(SC_DIR, name + ".json")
    if os.path.exists(p):
        try:
            return json.load(open(p, encoding="utf-8"))
        except Exception:
            pass
    return default


def _sc_save(name, obj):
    p = os.path.join(SC_DIR, name + ".json")
    tmp = p + ".tmp"
    json.dump(obj, open(tmp, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    os.replace(tmp, p)


def _scfg():
    cfg = dict(DEFAULT_CFG)
    cfg.update(_sc_load("config", {}))
    # v19.4.12: разовая миграция старых сохранённых лимитов (2/12 и 2/20) на
    # новые 3/30. Значения админа выше новых минимумов не трогаются.
    try:
        psd, td = int(cfg.get("per_site_day", 0)), int(cfg.get("total_day", 0))
        if 0 < psd < 4 and 0 < td <= 30:  # v19.6.2: старые лимиты (2/12, 3/30) -> 4/36
            cfg["per_site_day"] = DEFAULT_CFG["per_site_day"]
            cfg["total_day"] = DEFAULT_CFG["total_day"]
            _sc_save("config", cfg)
            _sc_log(f"лимиты подняты: {psd}/{td} → {cfg['per_site_day']}/{cfg['total_day']} (v19.4.12)")
    except Exception:
        pass
    if not cfg.get("ad_phone"):
        # v14: телефон по умолчанию — доски вида «Обязательно укажите или свой
        # E-mail или телефон» (doski.ru) валили публикацию с пустым полем
        cfg["ad_phone"] = DEFAULT_CFG["ad_phone"]
    return cfg


def _sc_log(line):
    stamp = time.strftime("%d.%m %H:%M")
    try:
        open(os.path.join(SC_DIR, "scout_log.txt"), "a", encoding="utf-8").write(f"[{stamp}] {line}\n")
    except Exception:
        pass


def _stoplist():
    return set(_sc_load("stoplist", [
        # гиганты и площадки со строгими правилами — СКАУТ их не предлагает
        "avito.ru", "youla.ru", "vk.com", "ok.ru", "dzen.ru", "youtube.com", "pikabu.ru",
        "ozon.ru", "wildberries.ru", "market.yandex.ru", "aliexpress.ru", "avito.ma",
        "auto.ru", "drom.ru", "cian.ru", "domclick.ru", "hh.ru", "superjob.ru", "habr.com",
        "vc.ru", "dtf.ru", "reddit.com", "wikipedia.org", "github.com", "t.me", "telegram.org",
        "facebook.com", "instagram.com", "twitter.com", "x.com", "tiktok.com", "irr.ru",
    ]))


def _stoplist_add(domain):
    sl = _sc_load("stoplist", [])
    d = _norm_domain(domain)
    if d and d not in sl:
        sl.append(d)
        _sc_save("stoplist", sl)


def _stoplist_remove(domain):
    sl = _sc_load("stoplist", [])
    d = _norm_domain(domain)
    if d in sl:
        sl.remove(d)
        _sc_save("stoplist", sl)
        sites = _sc_load("sites", {})
        if d in sites:
            sites[d]["status"] = "new"
            _sc_save("sites", sites)


_BLOCK_RE = re.compile(
    r"(avito|youla|vk\.com|ok\.ru|dzen|youtube|youtu\.be|pikabu|reddit|ozon|wildberries|"
    r"yandex|ya\.ru|market\.|google|bing\.|mojeek|duckduckgo|yahoo|baidu|github|gitlab|"
    r"stackoverflow|habr|vc\.ru|dtf|wikipedia|livejournal|instagram|facebook|twitter|"
    r"tiktok|telegram|t\.me|tgstat|telemetr|hh\.ru|superjob|cian|domclick|drom|auto\.ru|"
    r"aliexpress|lamoda|wixsite|w3schools|php\.net|mysite\.ru|narod\.ru|docs\.|\.pdf$|"
    r"facebook\.com|linkedin|vk\.ru|ok\.ru|sberbank|gismeteo|yandex\.ru|kinopoisk)",
    re.I)

_RELEVANT_RE = re.compile(
    r"(доск[аиу]|объявлен|board|ads|classified|baraholka|барахолк|announce|obyavl|"
    r"объявления|обьявления|doska|obyavleniya)", re.I)


def _norm_domain(u):
    u = (u or "").strip().lower()
    u = re.sub(r"^https?://", "", u)
    u = re.sub(r"^www\.", "", u)
    u = u.split("/")[0].split("?")[0].split(":")[0]
    return u if re.match(r"^[a-z0-9\-]+(\.[a-z0-9\-]+)+$", u) else ""


# ---------------- СКАУТ: поисковики ----------------
QUERIES = [
    "доска объявлений добавить объявление бесплатно",
    "разместить объявление бесплатно доска объявлений Россия",
    "добавить объявление на доску объявлений онлайн",
    "доска объявлений подать объявление без регистрации",
    "free classified ads Russia post ad online",
    "доска частных объявлений добавить товар",
    "барахолка разместить объявление о продаже",
    "сайт объявлений бесплатное размещение с фото",
    "добавить объявление на сайт бесплатно без регистрации",
    "разместить объявление онлайн форма добавления",
    "каталог сайтов добавить свой сайт бесплатно",
    "сайт объявлений подать объявление регистрация",
]
# движки: СКАУТ перебирает их по очереди, пока не наберёт кандидатов
# (датацентр-IP часто блокируют — поэтому движков много и ошибки глотаются)
ENGINES = ("bing", "mojeek", "mailru", "yandex", "ddg", "ddglite", "yahoo",
           "ecosia", "startpage")   # v14: +2 движка на случай блокировок датацентр-IP

_ENGINE_INTERNAL = re.compile(
    r"(bing\.com|microsoft|msn\.com|duckduckgo|mojeek|go\.mail\.ru|mail\.ru|img\.mail\.ru|"
    r"yandex|ya\.ru|clck\.|yabs|yastat|mc\.yandex|doubleclick|goo\.gl|recaptcha|gstatic|"
    r"ecosia\.org|startpage\.com)",
    re.I)


def _parse_ddg(html):
    out = []
    for m in re.finditer(r'uddg=([^&"\'<>]+)', html):
        u = urllib.parse.unquote(m.group(1))
        if u.startswith("http"):
            out.append(u)
    return out


def _parse_bing(html):
    return re.findall(r'<h2[^>]*><a[^>]*href="(http[^"]+)"', html)


def _parse_mojeek(html):
    return (re.findall(r'<a class="title[^"]*" href="(http[^"]+)"', html)
            or re.findall(r'<h2><a href="(http[^"]+)"', html))


def _parse_yahoo(html):
    """Yahoo заворачивает ссылки: r.search.yahoo.com/.../RU=<закодированный URL>/RK=..."""
    out = []
    for m in re.finditer(r'[?&/]RU=([^&"/]+)', html):
        u = urllib.parse.unquote(m.group(1))
        if u.startswith("http"):
            out.append(u)
    return out


def _generic_links(html):
    """Внешние ссылки из любой выдачи (для движков без стабильной разметки)."""
    seen, out = set(), []
    for m in re.finditer(r'href="(https?://[^"\'<> ]+)"', html):
        u = m.group(1)
        if _ENGINE_INTERNAL.search(u) or u in seen:
            continue
        seen.add(u)
        out.append(u)
    return out


def _se_fetch(engine, q):
    """Возвращает список URL из поисковой выдачи. Ошибки глотаются."""
    out = []
    try:
        if engine == "ddg":
            r = requests.get("https://html.duckduckgo.com/html/", params={"q": q},
                             headers=UA, timeout=30)
            out = _parse_ddg(r.text) or _generic_links(r.text)
        elif engine == "bing":
            r = requests.get("https://www.bing.com/search",
                             params={"q": q, "setmkt": "ru-RU", "count": "25"},
                             headers=UA, timeout=30)
            out = _parse_bing(r.text) or _generic_links(r.text)
        elif engine == "mojeek":
            r = requests.get("https://www.mojeek.com/search", params={"q": q},
                             headers=UA, timeout=30)
            out = _parse_mojeek(r.text) or _generic_links(r.text)
        elif engine == "mailru":
            r = requests.get("https://go.mail.ru/search", params={"q": q},
                             headers=UA, timeout=30)
            out = _generic_links(r.text)
        elif engine == "ddglite":
            r = requests.get("https://lite.duckduckgo.com/lite/", params={"q": q},
                             headers=UA, timeout=30)
            out = _parse_ddg(r.text) or _generic_links(r.text)
        elif engine == "yahoo":
            r = requests.get("https://search.yahoo.com/search",
                             params={"q": q, "ei": "UTF-8"}, headers=UA, timeout=30)
            out = _parse_yahoo(r.text) or _generic_links(r.text)
        elif engine == "yandex":
            r = requests.get("https://yandex.ru/search/", params={"text": q},
                             headers=UA, timeout=30)
            out = _generic_links(r.text)
        elif engine == "ecosia":
            r = requests.get("https://www.ecosia.org/search", params={"q": q},
                             headers=UA, timeout=30)
            out = _generic_links(r.text)
        elif engine == "startpage":
            r = requests.get("https://www.startpage.com/sp/search", params={"query": q},
                             headers=UA, timeout=30)
            out = _generic_links(r.text)
    except Exception as e:
        _sc_log(f"поисковик {engine}: {str(e)[:100]}")
    return out


def _catalog_candidates():
    """Запасной источник кандидатов: каталог досок doski.ru («Все доски»).
    Работает даже когда поисковики блокируют датацентр-IP."""
    out, seen = [], set()
    r = _get("https://www.doski.ru/")
    if not r or r.status_code >= 400:
        return out
    for u in _generic_links(r.text):
        d = _norm_domain(u)
        if (not d or d in seen or d.endswith("doski.ru") or _BLOCK_RE.search(d)):
            continue
        seen.add(d)
        out.append(d)
    return out


def _scout_cycle():
    """Один цикл разведки: движки перебираются по очереди (2 запроса каждый),
    пока не наберётся 8 кандидатов → проверка → реестр."""
    if not _enabled():
        return
    with _lock:
        _abort.clear()
        cfg = _scfg()
        sites = _sc_load("sites", {})
        stop = _stoplist()
        qi = int(time.time() // 3600) % len(QUERIES)
        q_pair = [QUERIES[qi], QUERIES[(qi + 1) % len(QUERIES)]]
        ri = int(time.time() // 3600) % len(ENGINES)
        order = ENGINES[ri:] + ENGINES[:ri]     # стартуем с нового движка каждый цикл
        cands, seen, silent = [], set(), []
        for engine in order:
            if _abort.is_set() or len(seen) >= 8:
                break
            got = 0
            for q in q_pair:
                if _abort.is_set():
                    break
                for u in _se_fetch(engine, q):
                    d = _norm_domain(u)
                    if (not d or d in seen or d in stop or d in sites
                            or _BLOCK_RE.search(d)):
                        continue
                    if os.path.exists(os.path.join(SC_DIR, "stop_extra", d)):
                        continue
                    seen.add(d)
                    cands.append(d)
                    got += 1
            if got:
                _sc_log(f"СКАУТ: движок {engine}: кандидатов {got}")
            else:
                silent.append(engine)
        if len(seen) < 5:                      # поисковики дали мало — добираем из каталога досок
            extra = [d for d in _catalog_candidates()
                     if d not in seen and d not in sites and d not in stop]
            for d in extra[:10]:
                seen.add(d)
                cands.append(d)
            if extra:
                _sc_log(f"СКАУТ: добор из каталога doski.ru: {min(len(extra), 10)} доменов")
        new, ready, dead = 0, [], 0
        for d in cands[:10]:
            if _abort.is_set():
                break
            st = _classify_with_limit(d, cfg)
            sites[d] = st
            _sc_save("sites", sites)
            if st["status"] == "dead" or st["status"] == "skip":
                dead += 1
            else:
                new += 1
                if st["status"] in ("ready", "needs_reg"):
                    ready.append(f"{d} [{st['status']}{' / капча' if st.get('captcha') else ''}]")
            time.sleep(random.uniform(6, 10))
        _sc_log(f"СКАУТ: новых {new}, готовых {len(ready)}, отбраковано {dead}; "
                f"молчат: {', '.join(silent) or 'нет'}")
        if not cands:
            _send("#relay> 🔭 СКАУТ: поисковики не дали ни одной площадки. IP "
                  "датацентра, вероятно, блокируется (журнал: relay_work/scout/"
                  "scout_log.txt). Решение: добавьте доски вручную — "
                  "#relay ADDSITE <url> — или повторите SCOUT позже.")
            return
        msg = (f"#relay> 🔭 СКАУТ готов: проверено {len(cands[:10])} новых доменов, "
               f"площадок добавлено {new}, отбраковано {dead}.")
        if ready:
            msg += "\nГотовые к работе:\n" + "\n".join(ready[:8])
        if silent:
            msg += f"\n(молчали движки: {', '.join(silent)})"
        msg += f"\nВсего в реестре: {len(sites)}. Детали: SITES · запуск: ADV"
        _send(msg)


# ------------- v19: ТРЕНДЫ РОССИИ → ТЕМЫ ДЛЯ ФАБРИКИ -------------
TRENDS_RSS = "https://trends.google.com/trending/rss?geo=RU"


def _trends_fetch():
    """Горячие поисковые запросы России (Google Trends RSS — работает с любого IP)."""
    try:
        r = requests.get(TRENDS_RSS, headers=UA, timeout=25)
        r.raise_for_status()
    except Exception as e:
        _sc_log(f"ТРЕНДЫ: источник недоступен: {str(e)[:120]}")
        return []
    items = re.findall(r"<title>(?:<!\[CDATA\[)?(.*?)(?:\]\]>)?</title>", r.text, re.S)
    return [re.sub(r"\s+", " ", t).strip() for t in items
            if t.strip() and "Данные" not in t][1:21]


def _trends_cycle():
    """Скаут-тренды: тренды России → LLM → темы бизнес-планов → очередь Фабрики."""
    if not _enabled():
        return
    tr = _trends_fetch()
    if not tr:
        _send("#relay> 🔭 ТРЕНДЫ: источник недоступен, попробую в следующий цикл")
        return
    _sc_save("trends_raw", {"date": time.strftime("%d.%m.%Y %H:%M"), "items": tr})
    topics, err = [], ""
    try:
        import llm as L
        if L.available():
            prompt = (
                "Ты — маркетолог магазина бизнес-планов «ГОТОВЫЙ СТАРТ» (аудитория РФ, "
                "готовые бизнес-планы по актуальным идеям заработка: онлайн без вложений, "
                "услуги в городе, производство дома; без медицины, без финансовых обещаний, без 18+). "
                "Вот топ трендов Google Trends Россия сегодня: "
                + "; ".join(tr[:15]) + ". "
                "Выбери 3-5 трендов, которые можно упаковать в готовый бизнес-план, "
                "и верни СТРОГО JSON без пояснений: "
                '{"topics": [{"title": "название бизнес-плана", "audience": "кому", '
                '"description": "1-2 предложения о пользе", "price_rub": 550, '
                '"demand_score": 7, "competition_score": 4, "total_score": 8.0}]}')
            out = L.chat_json([{"role": "user", "content": prompt}])
            if isinstance(out, dict):
                out = out.get("topics") or []
            topics = [t for t in out if isinstance(t, dict) and t.get("title")][:5]
        else:
            err = "LLM-ключ не задан"
    except Exception as e:
        err = str(e)[:140]
    added, dup = 0, 0
    if topics:
        try:
            import db as D
            for t in topics:
                oid = D.add_opportunity({
                    "source": "Скаут-тренды",
                    "niche": "тренды поиска РФ",
                    "title": str(t.get("title") or "")[:200],
                    "audience": str(t.get("audience") or "")[:200],
                    "description": str(t.get("description") or "")[:600],
                    "price_rub": t.get("price_rub") or 390,
                    "demand_score": t.get("demand_score") or 7,
                    "competition_score": t.get("competition_score") or 4,
                    "total_score": t.get("total_score") or 8.0,
                })
                if oid > 0:
                    added += 1
                else:
                    dup += 1
        except Exception as e:
            err = str(e)[:140]
    _sc_log(f"ТРЕНДЫ: запросов {len(tr)}, тем добавлено {added}, дублей {dup}"
            + (f", ошибка {err}" if err else ""))
    msg = f"#relay> 🔭 ТРЕНДЫ: собрано {len(tr)} горячих запросов России."
    if added:
        msg += (f"\n✅ Новых тем для Фабрики: {added} — АВТО-ФАБРИКА произведёт их "
                "сама (канал → каталог → сайт → витрина) в ближайший цикл."
                "\nРучной запуск, если хочется сразу: #relay MAKE 4")
    elif topics:
        msg += "\nТемы отфильтрованы как дубли — Фабрика уже получала похожие."
    else:
        msg += "\nТемы не сформированы: " + (err or "LLM недоступен")
        msg += "\nСырые тренды: " + ", ".join(tr[:5])
    _send(msg)


# ---------------- ВЕРИФИКАТОР: формы и движки ----------------
def _req_session():
    s = requests.Session()
    s.headers.update(UA)
    return s


def _decode(r):
    """Нормализует decoding ответа: сайты без charset в заголовке ломают кириллицу."""
    if not r.encoding or r.encoding.lower() == "iso-8859-1":
        try:
            r.encoding = r.apparent_encoding or r.encoding
        except Exception:
            pass
    return r


def _enc_post_data(data, enc):
    """Кодирует значения POST-формы в кодировку сайта. doski.ru и старые доски —
    windows-1251; requests по умолчанию шлёт UTF-8, сервер читает текст как
    кракозябры («Ð“Ð°Ð¹…») и бракует объявление («большое количество символов
    в ВЕРХНЕМ РЕГИСТРЕ», «Регистр изменён»)."""
    if not enc or enc.lower().replace("-", "") in ("utf8",):
        return data
    out = {}
    for k, v in data.items():
        if isinstance(v, str):
            try:
                # v19.6.3: в cp1251 нет символа ₽ — в объявлениях он превращался в
                # «?» («бизнес-план за 800 ?»). Пишем словами.
                v = v.replace("₽", " руб.")
                out[k] = v.encode(enc, "replace")
            except Exception:
                out[k] = v
        else:
            out[k] = v
    return out


def _base_url(u):
    m = re.match(r"(https?://[^/]+)", u or "")
    return (m.group(1) + "/") if m else (u or "")


def _fill_chooser(s, page_html, page_url, form, data, cfg):
    """Доски с попап-рубрикатором (стиль doski.ru): hidden cat/reg пустые,
    рубрика и регион выбираются поиском do.php?tp=3 (рубрика) и tp=4 (регион).
    Лист рубрики отдаёт JS «cat').value=NNN» и селект типа объявления
    («Продам» = 1). Рубрику ищем по словам «книги/журналы/обучение»
    (наши бизнес-планы), регион — по cfg["city"]."""
    base = _base_url(page_url)
    mid = re.search(r"do=7&id=(\d+)", page_html)

    def _q(tp, word):
        w = urllib.parse.quote(word.encode("windows-1251", "replace"))
        rr = _get(f"{base}do.php?tp={tp}&sr={w}", s, timeout=25)
        return rr.text if rr else ""

    # рубрика + тип объявления
    if data.get("cat", "") in ("", "0"):
        for word in ("книги", "журналы", "обучение", "услуги"):
            t3 = _q(3, word)
            # только блок «Найдены…», иначе поймаем «Прочее разное» из бокового дерева
            leaf = re.search(r"Найдены следующие рубрики.*?Mn\(8,\d+,(\d+)\)", t3, re.S) \
                or re.search(r"Mn\(8,0,(\d+)\)", t3) \
                or re.search(r"Mn\(8,\d+,(\d+)\)", t3)
            if leaf:
                data["cat"] = leaf.group(1)
                break
    if data.get("cat"):
        if mid:
            rr = _get(f"{base}post.php?do=8&id={mid.group(1)}&id2={data['cat']}", s, timeout=25)
            lt = rr.text if rr else ""
            setcat = re.search(r"cat['\"]?\)\.value=(\d+)", lt)
            if setcat:
                data["cat"] = setcat.group(1)
            opts = re.findall(r"<option value=(\d+)>", lt)
            prod = re.search(r"<option value=(\d+)>(?:Продам|Прода)", lt)
            if prod:
                data["mtp"] = prod.group(1)
            elif [o for o in opts if o != "0"]:
                data["mtp"] = [o for o in opts if o != "0"][0]
    # регион: город ПЛОЩАДКИ (для doski каждый город — отдельный поддомен-доска).
    # Город берём из заголовка главной страницы доски («Доски бесплатных
    # объявлений в Санкт-Петербурге…»); doski ищет регионы в именительном
    # падеже — пробуем слово как есть и без хвостовой «е» (…Петербурге → …Петербург).
    if data.get("reg", "") in ("", "0"):
        city = ""
        root = _get(_base_url(page_url), s, timeout=25)
        if root:
            tm = re.search(r"<title[^>]*>(.*?)</title>", root.text, re.S | re.I)
            # 1–2 слова с заглавной («Новосибирске», «Нижний Новгород»),
            # не глотая хвост «на сайте Доски.ру»
            mt = re.search(r"объявлений\s+в\s+((?:[А-ЯЁ][а-яё\-]+)(?:\s+(?:на\s+)?[А-ЯЁ][а-яё\-]+)?)",
                           tm.group(1)) if tm else None
            if mt:
                city = mt.group(1).strip()
        if not city or city.lower().startswith("росси"):
            city = cfg.get("city") or city or "Москва"
        cands = [city]
        if city.lower().endswith("е") and len(city) > 6:
            cands.append(city[:-1])
        reg = None
        for i, c in enumerate(cands):
            t4 = _q(4, c)
            m2 = re.search(r"St\((\d+)\)[^<]*<label[^>]*>\s*" + re.escape(c) + r"\b", t4)
            if m2:
                reg = m2
                break
            if i == len(cands) - 1:
                reg = re.search(r"St\((\d+)\)", t4)  # последний шанс — первый из результатов
        if reg:
            data["reg"] = reg.group(1)
    # «Частное лицо» — первое радио ptp
    ptp = next((f for f in form["fields"] if f["name"].lower() == "ptp" and f["type"] == "radio"), None)
    if ptp and "ptp" not in data:
        data["ptp"] = ptp.get("value", "1")
    # doski-класс досок не принимает плюс в e-mail: dot-alias того же ящика gmail
    if "mail" in data and "+" in str(data["mail"]):
        data["mail"] = str(data["mail"]).replace("+", ".")


def _get(url, s=None, timeout=25):
    s = s or _req_session()
    try:
        r = s.get(url, timeout=timeout, allow_redirects=True)
        return _decode(r)
    except Exception:
        return None


def _abs_url(base, href):
    return urllib.parse.urljoin(base, href.strip())


def _find_add_link(html, base_url):
    """Ищет ссылку «добавить объявление» в разметке главной.
    v14: doski.ru даёт кнопку без слова add в href — <a href="/post.php" class=add>;
    смотрим также class/name ссылки, иначе страница добавления не находится."""
    anchors = re.findall(r'<a\b([^>]*?)>(.*?)</a>', html, re.S | re.I)
    best, best_score = "", 0
    for attrs, txt in anchors:
        hm = re.search(r'href=["\']([^"\']+)["\']', attrs, re.I) or re.search(r"href=([^\s>]+)", attrs, re.I)
        if not hm:
            continue
        href = hm.group(1)
        t = re.sub(r"<[^>]+>", "", txt).lower()
        h = href.lower()
        cm = re.search(r'class=["\']?([^"\'>\s]+)', attrs, re.I)
        cls = cm.group(1).lower() if cm else ""
        score = 0
        if _RELEVANT_RE.search(t) and re.search(r"(добав|размест|подать|подать|new|add|create|submit)", t + " " + h):
            score += 3
        if re.search(r"(add|new|dobav|create|submit)", h) and _RELEVANT_RE.search(h):
            score += 2
        if cls and ("add" in cls.split() or cls == "add" or "post" in cls.split()):
            score += 4  # doski-стиль: class=add на кнопке «подать объявление»
        if h.startswith("javascript") or h.startswith("#") or "login" in h or "register" in h:
            score = 0
        if score > best_score:
            best, best_score = href, score
    return _abs_url(base_url, best) if best else ""


COMMON_ADD_PATHS = [
    "/board/0-0-0-0-1", "/add.html", "/add-adv.html", "/dobavit-obyavlenie.html",
    "/add-advert.html", "/new-ad.html", "/submit-ad.html", "/index.php?do=addnews",
    "/item/new", "/ads/new", "/board/add", "/obyavlenie/add", "/post/add/",
    "/post.php", "/add.php", "/newad.php", "/add_ad.php", "/advert_add.php",
]
COMMON_REG_PATHS = [
    "/index/3", "/register", "/registration", "/signup", "/sign-up",
    "/index.php?do=register", "/user/register", "/registraciya",
]
PW_INPUT_RE = re.compile(r"<input[^>]+type=[\"']?password", re.I)


def _has_pw_input(html):
    """Настоящее поле пароля (input type=password), а не слово «password» в JS-скрипте.
    Слово password встречается в скриптах валидации почти на каждом сайте —
    по нему регистрация находилась ложно (пример: terdo.ru)."""
    return bool(PW_INPUT_RE.search(html or ""))


def _forms(html):
    """Все формы страницы: [{action, method, fields:[{name,type,tag,value}], has_file, has_password}]"""
    out = []
    for m in re.finditer(r'<form\b([^>]*)>(.*?)</form>', html, re.S | re.I):
        attrs, body = m.group(1), m.group(2)
        am = re.search(r'action=["\']?([^"\'\s>]+)', attrs, re.I)
        mm = re.search(r'method=["\']?([a-z]+)', attrs, re.I)
        fields = []
        for im in re.finditer(r'<(input|textarea|select)\b([^>]*)>', body, re.I):
            tag, at = im.group(1).lower(), im.group(2)
            nm = re.search(r'name=["\']?([^"\'\s>]+)', at, re.I)
            ty = re.search(r'type=["\']?([^"\'\s>]+)', at, re.I)
            vl = re.search(r'value=["\']?([^"\'\s>]+)', at, re.I)  # doski.ru: value без кавычек
            f = {"name": nm.group(1) if nm else "", "tag": tag,
                 "type": (ty.group(1) if ty else ("textarea" if tag == "textarea" else "select" if tag == "select" else "text"))}
            if vl:
                f["value"] = vl.group(1)
            if re.search(r"(?<![-_a-z])checked(?![a-z])", at, re.I):
                f["checked"] = True
            # v19.6.2: подпись поля (placeholder/title) — по ней ищем город/телефон
            ph_ = re.search(r'placeholder=["\']([^"\']+)', at, re.I) or re.search(r'placeholder=([^\s>]+)', at, re.I)
            tt_ = re.search(r'title=["\']([^"\']+)', at, re.I)
            if ph_:
                f["ph"] = ph_.group(1)
            if tt_:
                f["ttl"] = tt_.group(1)
            fields.append(f)
        out.append({
            "action": _abs_url(base_of(html) or "", am.group(1)) if am else "",
            # v19.4.12: у форм бывает нет method= — раньше NoneType.group
            # браковал товар («№39: 'NoneType' object has no attribute 'group'»)
            "method": ((mm.group(1) if mm else "get") or "get").lower(),
            "fields": fields,
            "has_file": any(f["type"] == "file" for f in fields),
            "has_password": any(f["type"] == "password" for f in fields),
        })
    return out


def base_of(_html):
    """Заглушка: action уже нормализован при парсинге через текущий URL (см. _forms_at)."""
    return ""


def _forms_at(html, page_url):
    """Формы с нормализацией action относительно адреса страницы."""
    out = _forms(html)
    for f in out:
        if f["action"] and not f["action"].startswith("http"):
            f["action"] = _abs_url(page_url, f["action"])
    return out


def _score_form(form):
    """Насколько форма похожа на «добавить объявление»."""
    names = " ".join(f["name"].lower() for f in form["fields"])
    s = 0
    # sbj/txt (doski.ru), tema/msg — типовые «криптонимы» полей заголовка/текста
    if re.search(r"(title|subject|heading|заголовк|name_t|ad_title|\bsbj\b|\btema\b)", names):
        s += 2
    if re.search(r"(message|\btext\b|\btxt\b|\bmsg\b|descr|content|body|текст|описан)", names) \
            or any(f["tag"] == "textarea" for f in form["fields"]):
        s += 2
    if form["has_file"]:
        s += 1
    if form["has_password"]:
        s -= 3
    if re.search(r"(captcha|sec_code|code)", names):
        s += 0  # капча не плюс и не минус — обрабатываем отдельно
    return s


def _detect_engine(html, url):
    if re.search(r"(/board/0-0-0-0-1|ucoz|uCoz)", html, re.I) or "0-0-0-0-1" in url:
        return "ucoz"
    if re.search(r"(oc-content|osclass)", html, re.I):
        return "osclass"
    if "com_adsmanager" in html:
        return "joomla"
    if re.search(r"wp-content", html, re.I):
        return "wordpress"
    if re.search(r"(engine/classes|dle_news|/engine/)", html, re.I):
        return "dle"
    return ""


def _has_captcha_img(html, page_url):
    """Простая графическая капча (img с captcha/kcaptcha в адресе). reCAPTCHA -> 'recaptcha'."""
    if re.search(r"(recaptcha|g-recaptcha|h-captcha)", html, re.I):
        return "recaptcha"
    for m in re.finditer(r'<img[^>]*src=["\']([^"\']+)["\']', html, re.I):
        src = m.group(1).lower()
        if re.search(r"(captcha|kcaptcha|securitycode|secure_image|img\.php\?|code\.php)", src):
            return _abs_url(page_url, m.group(1))
    if re.search(r'name=["\']?(code|captcha|sec_code)["\']?', html, re.I) and re.search(r"Код безопасности|капч", html, re.I):
        return "text"
    return ""


def _classify_site(domain, cfg):
    """Проверка кандидата: живой? есть форма добавления? капча? ссылки можно?"""
    st = {"url": f"https://{domain}/", "engine": "", "status": "new", "score": 0,
          "links_ok": False, "captcha": "", "add_url": "", "reg_url": "", "notes": "",
          "found": time.strftime("%d.%m.%Y"), "last_try": time.strftime("%d.%m.%Y")}
    r = _get(st["url"])
    if not r or r.status_code >= 400 or len(r.text or "") < 500:
        r2 = _get(f"http://{domain}/")
        if not r2 or r2.status_code >= 400 or len(r2.text or "") < 500:
            st["status"] = "dead"
            st["notes"] = "не отвечает или пустая страница"
            return st
        r = r2
    html = r.text
    st["url"] = r.url
    title = ""
    tm = re.search(r"<title[^>]*>(.*?)</title>", html, re.S | re.I)
    if tm:
        title = htmllib.unescape(re.sub(r"<[^>]+>", "", tm.group(1))).lower()
    st["engine"] = _detect_engine(html, r.url)
    if st["engine"]:
        st["score"] += 3
    if _BLOCK_RE.search(domain) or _BLOCK_RE.search(title):
        st["status"] = "skip"
        st["notes"] = "попал в чёрный список по содержимому"
        return st
    # УНИВЕРСАЛЬНЫЙ РЕЖИМ: сайт не обязан быть доской объявлений. Если пометки
    # «доска/объявления» нет, проверяем дальше — вдруг есть форма публикации
    # (каталоги, форумы, городские порталы, сайты объявлений — как x99999.ru).
    relevant = bool(_RELEVANT_RE.search(title + " " + domain + " " + html[:3000]))
    add_url = _find_add_link(html, r.url)
    if not add_url and st["engine"] == "ucoz":
        add_url = _abs_url(r.url, "/board/0-0-0-0-1")
    if not add_url:
        srv_bad = False
        for path in COMMON_ADD_PATHS:  # v14: перебираем ВЕСЬ список (doski: /post.php — №14, в первых 6 его нет)
            cand = _abs_url(r.url, path)
            rr = _get(cand)
            if rr and rr.status_code == 200:
                fs = _forms_at(rr.text, cand)
                if any(_score_form(f) >= 3 for f in fs):
                    add_url = cand
                    break
            elif rr and rr.status_code >= 500:
                srv_bad = True
            time.sleep(1)
    if not add_url:
        for path in COMMON_REG_PATHS:
            cand = _abs_url(r.url, path)
            rr = _get(cand)
            if rr and rr.status_code == 200 and _has_pw_input(rr.text):
                st["reg_url"] = cand
                break
            time.sleep(1)
        st["status"] = "needs_reg" if st["reg_url"] else ("unclear" if not relevant else "no_form")
        st["notes"] = "форма добавления не найдена" + (", но есть регистрация" if st["reg_url"] else "")
        if srv_bad:
            st["notes"] += "; страница подачи объявления не работает (ошибка сервера)"
        if not relevant and st["status"] == "needs_reg":
            st["notes"] += " · универсальная площадка: ADV зарегистрируется и ищет форму сам"
        return st
    ar = _get(add_url)
    if not ar or ar.status_code >= 400:
        st["status"] = "no_form"
        st["notes"] = "страница добавления не открылась"
        return st
    st["add_url"] = add_url
    fs = _forms_at(ar.text, add_url)
    form = max(fs, key=_score_form, default=None)
    need = 3 if relevant else 4      # не-доскам нужна явная форма «заголовок + текст»
    if not form or _score_form(form) < need:
        st["status"] = "no_form"
        st["notes"] = "форма добавления не распознана" + (
            "" if relevant else " (для универсальной площадки нужна форма с заголовком и текстом)")
        return st
    st["score"] += _score_form(form)
    names = " ".join(f["name"].lower() for f in form["fields"])
    st["links_ok"] = bool(re.search(r"(asite|^url$|^site$|^link$|^web$|site_url|source)", names))
    cap = _has_captcha_img(ar.text, add_url)
    if cap:
        st["captcha"] = cap if cap in ("recaptcha", "text") else "img"
    st["status"] = "ready"
    st["notes"] = f"движок: {st['engine'] or 'неизвестный'}, поля: {names[:80]}"
    if not relevant:
        st["notes"] = "универсальная площадка (не доска объявлений); " + st["notes"]
    if form["has_password"]:
        st["status"] = "needs_reg"
        st["notes"] += "; на форме добавления требуется пароль — нужна регистрация"
    return st


# ---------------- ФАБРИКА текстов ----------------
CTAS = [
    "Подробности и покупка — в боте магазина (ссылка ниже).",
    "Оплата и мгновенная выдача — в Telegram-боте магазина.",
    "Забрать план можно в пару кликов — ссылка в объявлении.",
    "Читать первые страницы и купить — по ссылке ниже.",
    "Полное описание и покупка — в боте магазина.",
    "Файл приходит сразу после оплаты — ссылка на бот ниже.",
    "Все детали и быстрый заказ — по ссылке в объявлении.",
    "Забрать в один клик — ссылка ниже.",
]

TITLE_TPL = [
    "{title}",
    "{title} (PDF, {price} ₽)",
    "План: {title}",
    "Готовый бизнес-план: {title}",
    "{title} — инструкция PDF",
    "Скачать {title} (PDF)",
    "{title}: пошаговый план с расчётами",
    "{title} + бонусы, {price} ₽",
]

# v19.6.2: вступления для повторных попыток — доски бракуют повтор как дубликат
INTROS = [
    "Актуально в этом месяце:",
    "Снова в наличии:",
    "Новинка в подборке материалов:",
    "Напомню о полезном:",
    "Проверено на практике:",
    "Свежая редакция материала:",
]

LINK_LINE_OK = "Заказ и мгновенная выдача: {link}"
LINK_LINE_NO = ("Выдача сразу после оплаты через Telegram-бот магазина — "
                "ник продавца указан в профиле.")


def _factory_text(domain, p, links_ok, variant=0):
    """Уникальный текст объявления для пары «сайт×товар» из реальных полей tasks.json.
    v19.6.2: variant — номер повторной попытки: меняются заголовок, CTA и вступление,
    иначе доска видит тот же отклонённый текст и снова бракует как дубликат."""
    seed = int(hashlib.md5(f"{domain}:{p['num']}:{variant}".encode("utf-8")).hexdigest(), 16)
    title = TITLE_TPL[seed % len(TITLE_TPL)].format(title=p["title"], price=p.get("price", ""))
    hook = (p.get("brief") or "").strip().split("\n")[0][:220]
    if variant:
        hook = f"{INTROS[(seed >> 5) % len(INTROS)]} {hook}".strip()
    body_src = (p.get("board_message") or p.get("load_desc") or p.get("brief") or "").strip()
    body = body_src[:750]
    cta = CTAS[(seed >> 3) % len(CTAS)]
    link_line = LINK_LINE_OK.format(link=p["buy_link"]) if links_ok else LINK_LINE_NO
    parts = [x for x in (hook, body, cta, link_line,
                         f"Цена: {p.get('price', '')} ₽. Город: Константин-online, выдача онлайн."
                         .replace("Константин-online", "онлайн-магазин")) if x]
    # v19: видимые контакты в каждом объявлении (телефон, почта, бот)
    parts.append("Контакты: " + _contacts_plain())
    return {"title": title, "body": "\n\n".join(parts)}


def _products():
    tp = os.path.join(WORK, "tasks.json")
    if not os.path.exists(tp):
        return None
    try:
        return {p["num"]: p for p in json.load(open(tp, encoding="utf-8"))["products"]}
    except Exception:
        return None


def _factory_preview():
    prods = _products()
    if not prods:
        return "#relay> нет tasks.json — пришлите его командами T64"
    sites = _sc_load("sites", {})
    ready = [d for d, st in sites.items() if st.get("status") == "ready"]
    dom = ready[0] if ready else "(пример-сайта)"
    links_ok = bool(ready) and sites[ready[0]].get("links_ok")
    lines = [f"#relay> 🏭 ФАБРИКА: образцы текстов для «{dom}» (ссылки: {'можно' if links_ok else 'нельзя'})"]
    for num in sorted(prods)[:3]:
        t = _factory_text(dom, prods[num], links_ok)
        lines.append(f"\n— товар №{num} —\nЗАГОЛОВОК: {t['title']}\nТЕКСТ: {t['body'][:600]}")
    return "\n".join(lines)


# ---------------- РЕКЛАМЩИК: регистрация и публикация ----------------
USERNAME = "KonstantinT"


def _site_email(domain, cfg, variant=0):
    """Контактный e-mail для полей доски.
    v19.6.3c: ротация — доски (doska.info: «Этот e-mail нельзя использовать»)
    режут повторный адрес, а один и тот же ящик на все объявления — бот-шаблон.
    Чётные варианты: dot-алиас базового ящика (gmail игнорирует точки — инбокс тот же,
    строка другая), с перестановкой точки по номеру попытки. Нечётные: запасной
    ящик cfg["contact_email"] — реально другой адрес."""
    local, _, edom = cfg["email_base"].partition("@")
    if variant % 2 == 1 and cfg.get("contact_email"):
        return str(cfg["contact_email"])
    # doski-класс досок бракует «+» в e-mail → dot-алиас того же ящика
    base = local.replace(".", "") + "." + domain.replace(".", "")
    if variant <= 0:
        return base + "@" + edom
    s = base
    shift = (variant * 3) % max(1, len(s) - 3)
    if shift < 2:
        shift = 2
    return s[:shift] + "." + s[shift:] + "@" + edom


def _site_pass():
    abc = "abcdefghjkmnpqrstuvwxyz23456789"
    return "".join(random.choice(abc) for _ in range(12)) + "1A"


def _img_path(num, p=None):
    """Фото объявления: gaid_NN.* → УНИКАЛЬНАЯ обложка cover_NN.png (v19.4.18) → None.
    Раньше товары без своего фото получали ОДНУ картинку из img/ (последнюю по времени)."""
    idir = os.path.join(WORK, "img")
    for ext in (".jpg", ".jpeg", ".png"):
        pth = os.path.join(idir, f"gaid_{num}{ext}")
        if os.path.exists(pth):
            return pth
    cov = _cover_png(num, p)
    if cov and os.path.exists(cov):
        return cov
    return None


def _pool_dir():
    return os.path.join(WORK, "img_pool")


# v19.5.0: фотопул — обложка по категории, если у товара нет своего фото
POOL_MAP = {
    "ai":      "cat_ai.png",      # компьютер — ПРОМПТЫ И НЕЙРОСЕТИ
    "family":  "persona_02_middle_aged_woman.png",  # лицо — СЕМЬЯ И ДЕТИ
    "edu":     "cat_edu.png",     # карандаш — ОБУЧЕНИЕ И НАВЫКИ
    "money":   "cat_money.png",   # молния — ФИНАНСЫ И БЮДЖЕТ
    "work":    "cat_work.png",    # рукопожатие — РАБОТА И БИЗНЕС
    "home":    "cat_home.png",    # дом — ДОМ И ДАЧА
    "kitchen": "cat_kitchen.png", # книга — КУХНЯ И МЕНЮ
    "road":    "cat_road.png",    # машина — АВТОПУТЕШЕСТВИЯ
    "health":  "persona_05_young_woman.png",  # лицо — ЗДОРОВЫЙ БЫТ
    "other":   "cat_other.png",   # блокнот — РАЗНОЕ
}


def _pool_assign(num, title="", quiet=True):
    """Одному товару без фото — обложка из фотопула по категории товара.
    Круглые аватары и иконки с прозрачными углами кладём на белый фон (JPEG).
    Возвращает True, если файл создан. Свои фото не перезаписываются."""
    if _img_path(num):
        return False
    pdir = _pool_dir()
    cat = None
    try:
        import shop_ai as _sa  # noqa: PLC0415
        for p in _sa._catalog():
            if int(p["num"]) == int(num):
                cat = p["cat"]
                break
        if cat is None and title:
            cat = _sa._classify_cat(title)
    except Exception:
        pass
    cat = cat or "other"
    cand = os.path.join(pdir, POOL_MAP.get(cat) or POOL_MAP["other"])
    if not os.path.exists(cand):
        try:
            lst = sorted(f for f in os.listdir(pdir) if f.endswith(".png"))
        except Exception:
            lst = []
        if not lst:
            return False
        cand = os.path.join(pdir, lst[0])
    idir = os.path.join(WORK, "img")
    os.makedirs(idir, exist_ok=True)
    dst = os.path.join(idir, f"gaid_{num}.jpg")
    try:
        from PIL import Image  # noqa: PLC0415
        im = Image.open(cand)
        if im.mode in ("RGBA", "LA", "P"):
            im = im.convert("RGBA")
            bg = Image.new("RGB", im.size, (255, 255, 255))
            bg.paste(im, mask=im.split()[-1])
            im = bg
        else:
            im = im.convert("RGB")
        im.save(dst, "JPEG", quality=88)
    except Exception as e:  # noqa: BLE001 — Pillow нет: копируем как есть
        _sc_log(f"фотопул №{num}: {str(e)[:90]} — копирую PNG без конвертации")
        shutil.copyfile(cand, os.path.join(idir, f"gaid_{num}.png"))
    if not quiet:
        _send(f"#relay> 📷 Фотопул: товар №{num} получил обложку ({cat}).")
    return True


def _pool_assign_all(quiet=True):
    """Раздать обложки из фотопула всем товарам каталога без своего фото.
    Вызывается на старте и после каждой партии MAKE (до RUN — чтобы сайт и
    VK публиковали уже с фото). Возвращает число назначенных."""
    try:
        items, _used = _load_tasks_items()  # v19.4.18-fix: функция возвращает КОРТЕЖ
    except Exception:
        items = []
    if not items:
        return 0
    n = 0
    for it in items:
        try:
            num = int(it.get("num") or it.get("id") or 0)
        except Exception:
            continue
        if num <= 0:
            continue
        try:
            if _pool_assign(num, str(it.get("title") or ""), quiet=quiet):
                n += 1
        except Exception:
            continue
    if n:
        try:
            d = _db()
            d.log("Публикатор", f"Фотопул: обложки назначены {n} товарам без фото "
                  f"(фотопул «ГОТОВЫЙ СТАРТ»).")
        except Exception:
            pass
    return n


def _images_count():
    idir = os.path.join(WORK, "img")
    return (len([f for f in os.listdir(idir) if f.endswith((".jpg", ".jpeg", ".png"))])
            if os.path.isdir(idir) else 0)


def _try_register(s, domain, site, cfg):
    """Пытается зарегистрироваться по найденной форме. False = не вышло."""
    url = site.get("reg_url") or ""
    if not url:
        # v19.4.12: у площадок из seed-реестра поля url нет — фолбэк на домен.
        # Раньше KeyError 'url' ронял ВЕСЬ цикл РЕКЛАМЩИКА каждые 2 часа.
        base = site.get("url") or f"https://{domain}/"
        for path in COMMON_REG_PATHS:
            cand = _abs_url(base, path)
            rr = _get(cand, s)
            if rr and rr.status_code == 200 and _has_pw_input(rr.text):
                url = cand
                site["reg_url"] = url
                break
            time.sleep(1)
    if not url:
        site["status"], site["notes"] = "no_form", "страница регистрации не найдена"
        return False
    r = _get(url, s)
    if not r or r.status_code >= 400:
        site["status"], site["notes"] = "reg_fail", "регистрация не открылась"
        return False
    fs = _forms_at(r.text, url)
    form = next((f for f in fs if f["has_password"]), None)
    if not form:
        site["status"], site["notes"] = "needs_admin", "форма регистрации не распознана"
        return False
    user = USERNAME + str(random.randint(1000, 9999))
    email = _site_email(domain, cfg)
    pwd = _site_pass()
    data = {}
    for f in form["fields"]:
        n = f["name"].lower()
        if f["type"] in ("password",):
            data[f["name"]] = pwd
        elif f["type"] == "hidden":
            data[f["name"]] = f.get("value", "")
        elif re.search(r"(user|login|nick|uname|username)", n):
            data[f["name"]] = user
        elif re.search(r"(email|mail)", n):
            data[f["name"]] = email
        elif re.search(r"(name|fio|имя)", n):
            data[f["name"]] = cfg["ad_name"]
        elif re.search(r"(city|gorod|город)", n):
            data[f["name"]] = cfg["city"]
        elif f["type"] == "select":
            continue
        elif f["type"] == "checkbox":
            if re.search(r"(apr|agree|sogl|consent|person|rules|term)", n):
                data[f["name"]] = f.get("value") or "on"
    if _has_captcha_img(r.text, url):
        site["status"], site["notes"] = "captcha", "на регистрации капча — вынесено админу"
        return False
    rr = s.post(form["action"] or url, data=_enc_post_data(data, r.encoding), timeout=60, headers={"Referer": url})
    _decode(rr)
    hh = rr.text.lower()
    if re.search(r"(успешн|активаци|подтверд|завершена|welcome|добро пожаловать|complete)", hh) \
            and not re.search(r"(ошибка|error|заполн|неверн|некорректн)", hh):
        acc = {"user": user, "email": email, "pass": pwd, "status": "ok",
               "created": time.strftime("%d.%m.%Y")}
        accounts = _sc_load("accounts", {})
        accounts[domain] = acc
        _sc_save("accounts", accounts)
        if re.search(r"(активир|подтверд|activation|confirm)", hh):
            acc["status"] = "email_confirm"
            site["status"], site["notes"] = "needs_email", "аккаунт создан, нужно подтвердить почту админом"
            return False
        site["status"], site["notes"] = "ready", f"аккаунт {user} создан"
        return True
    site["status"], site["notes"] = "reg_fail", "форма не принята (смотрите reg_last.html)"
    open(os.path.join(SC_DIR, f"reg_{domain}_last.html"), "w", encoding="utf-8").write(rr.text[:200000])
    return False


TITLE_F = re.compile(r"(title|subject|heading|ad_title|obj_title|заголовок|\bsbj\b|\btema\b)", re.I)
BODY_F = re.compile(r"(message|\btext\b|\btxt\b|\bmsg\b|content|descr|description|body|ad_text|описан|текст)", re.I)
PRICE_F = re.compile(r"^(price|cost|cena|цена)$", re.I)
# v19.6.2: расширено — доски называют поле города по-разному; «Укажите город»
# больше не бракует товар. Дополнительный поиск по подписи поля (placeholder).
CITY_F = re.compile(r"^(city|city1|city_name|gorod|gorod_name|town|town_name|geocity|geo_city|"
                    r"locality|location|region|город|регион|насел[её]нный[_-]?пункт)$", re.I)
CITY_HINT = re.compile(r"(city|gorod|town|город|городу|регион|насел[её]нн|местополож|location|locality)", re.I)
EMAIL_F = re.compile(r"(email|mail)", re.I)
NAME_F = re.compile(r"(aname|author|contact|user_name|fio|имя|kontakt|\bname\b)", re.I)
LINK_F = re.compile(r"^(asite|url|site|link|web|site_url|source|сайт|ссылка)$", re.I)
CODE_F = re.compile(r"(sec_code|^code$|captcha)", re.I)


def _map_generic(form, p, pack, domain, cfg, variant=0):
    """Заполняет произвольную форму добавления объявления. Возвращает (data, files, err).
    v19.6.3c: variant — номер попытки (ротация текста и контактного e-mail)."""
    data, files = {}, {}
    title_done, body_done, brief_done = False, False, False
    textareas = [f for f in form["fields"] if f["tag"] == "textarea"]
    text_i = 0
    for f in form["fields"]:
        n = f["name"]
        ln = n.lower()
        ty = f["type"]
        if ty == "file":
            ipath = _img_path(p["num"])
            if ipath:
                mime = "image/png" if ipath.endswith(".png") else "image/jpeg"
                files[n] = (os.path.basename(ipath), open(ipath, "rb"), mime)
            continue
        if ty == "hidden":
            data[n] = f.get("value", "")
            # v19.6.3: скрытые cat_id/city_id (doska.info /item/add) приходят из формы
            # нулями, а доска требует числовые ID из своих справочников — иначе
            # «Категория указана некорректно» / «Укажите город». Подставляем.
            if str(data[n]) in ("", "0"):
                pre = _SITE_PRESETS.get(domain, {})
                if ln in ("cat_id", "id_cat", "category_id", "cat") and pre.get("cat_id"):
                    data[n] = str(pre["cat_id"])
                elif ln in ("city_id", "id_city", "gorod_id", "city"):
                    cid = (pre.get("city_ids") or {}).get(
                            (cfg.get("city") or "").lower().strip()) or pre.get("city_id")
                    if cid:
                        data[n] = str(cid)
            continue
        if ty in ("button", "submit", "reset", "image"):
            continue
        if ty in ("checkbox", "radio"):
            # согласие на обработку персональных данных и отмеченные по умолчанию
            if f.get("checked") or re.search(r"(apr|agree|sogl|consent|person|rules|term)", ln):
                data[n] = f.get("value") or "on"
            continue
        if ty == "select":
            continue  # оставляем выбранный по умолчанию пункт
        if ty == "password":
            continue
        if re.match(r"^(pas|pass|password)$", ln):
            # текстовое поле «пароль для изменения объявления» (как на doski.ru):
            # заполняем паролем аккаунта площадки, если он есть, иначе новым
            acc = _sc_load("accounts", {}).get(domain, {})
            data[n] = acc.get("pass") or _site_pass()
            continue
        if not title_done and TITLE_F.search(ln):
            data[n] = pack["title"][:200]
            title_done = True
            continue
        if f["tag"] == "textarea" or BODY_F.search(ln):
            if not body_done:
                data[n] = pack["body"][:4000]
                body_done = True
            elif not brief_done:
                data[n] = (p.get("brief") or "")[:500]
                brief_done = True
            continue
        if PRICE_F.match(ln):
            data[n] = str(p.get("price", ""))
            continue
        if CITY_F.match(ln):
            data[n] = cfg["city"]
            continue
        if EMAIL_F.search(ln):
            data[n] = _site_email(domain, cfg, variant)
            continue
        if NAME_F.search(ln):
            data[n] = cfg["ad_name"]
            continue
        if LINK_F.match(ln):
            data[n] = p["buy_link"]
            continue
        if re.match(r"^(phcd|phone_code|ccode|country_code|code_phone)$", ln):
            # v19.6.3: отдельное поле «код страны» (doski.ru phcd) — шлём +7 явно
            data[n] = "+7"
            continue
        if re.compile(r"^(phone|tel|telefon|телефон)$", re.I).match(ln):
            # v19.6.3: если в форме есть отдельное поле кода страны (phcd у doski.ru),
            # поле телефона ждёт 10 цифр маски (___)___-__-__ БЕЗ «+7». Полный
            # «+79535885105» доска бракует: «Пожалуйста, укажите телефонный код страны».
            has_cc = any(re.match(r"^(phcd|phone_code|ccode|country_code|code_phone)$",
                                  f2["name"], re.I) for f2 in form["fields"])
            data[n] = _phone_digits(cfg.get("ad_phone") or "") if has_cc \
                else (cfg.get("ad_phone") or "")  # телефон админа (#relay PHONE)
            continue
        # v19.6.2: город/телефон по подписи поля — «Укажите город», «Телефон»
        # часто живут не в name, а в placeholder/label рядом с полем
        lnx = f"{n} {f.get('ph', '')} {f.get('ttl', '')}".lower()
        if CITY_HINT.search(lnx) and f["tag"] != "textarea":
            data[n] = cfg["city"]
            continue
        if re.search(r"(tel|telefon|телефон|phone)", lnx) and f["tag"] != "textarea":
            data[n] = cfg.get("ad_phone") or ""
            continue
        # прочее обязательное текстовое поле — не трогаем (пустое)
    if not title_done or not body_done:
        return data, files, "в форме не нашлись поля заголовка/текста"
    return data, files, ""


def _site_captcha(s, domain, page_html, page_url, form, data):
    """Графическая/text-капча: вынести админу и дождаться код. reCAPTCHA — отказ."""
    cap = _has_captcha_img(page_html, page_url)
    if not cap:
        return True, ""
    if cap == "recaptcha":
        return False, "reCAPTCHA — только вручную, площадка помечена"
    key = f"dom:{domain}"
    if cap.startswith("http"):
        r = s.get(cap, timeout=40)
        img = os.path.join(SC_DIR, f"captcha_{domain}.png")
        open(img, "wb").write(r.content)
        _send_photo(img, f"#relay> CAPTCHA на {domain} — пришлите: #relay CODE dom:{domain} <цифры>")
    else:
        _send(f"#relay> на {domain} капча-текст — пришлите: #relay CODE dom:{domain} <код>")
    ev = _code_wait.setdefault(key, threading.Event())
    ev.clear()
    if not ev.wait(timeout=600):
        return False, "капча не получена за 10 минут"
    code = _codes.get(key, "")
    target = next((f["name"] for f in form["fields"] if CODE_F.search(f["name"])), "code")
    data[target] = code
    return True, ""


def _post_to_site(s, domain, site, p, cfg, variant=0):
    """Публикация одного товара на внешней площадке. Возвращает результат-словарь.
    v19.6.2: variant — номер попытки, прокидывается в фабрику текста."""
    r = None
    for attempt in range(3):  # доски троттлят датацентровые IP: до 3 попыток с паузами
        r = _get(site["add_url"], s, timeout=30)
        if r and r.status_code < 400:
            break
        time.sleep(5 + attempt * 5)
    if not r or r.status_code >= 400:
        # форма могла переехать — перепроверяем площадку один раз
        st2 = _classify_site(domain, cfg)
        if st2.get("add_url"):
            site.update(st2)
            r = _get(site["add_url"], s, timeout=30)
        if not r or r.status_code >= 400:
            return {"ok": False, "err": "страница добавления не открылась (3 попытки)",
                    "http": getattr(r, "status_code", 0)}
    fs = _forms_at(r.text, site["add_url"])
    form = max(fs, key=_score_form, default=None)
    if not form or _score_form(form) < 3:
        site["status"], site["notes"] = "no_form", "форма исчезла — нужна повторная разведка"
        return {"ok": False, "err": "форма добавления не распознана", "http": r.status_code}
    pack = _factory_text(domain, p, site.get("links_ok"), variant)
    data, files, err = _map_generic(form, p, pack, domain, cfg, variant)
    if err:
        return {"ok": False, "err": err, "http": r.status_code}
    if "do.php?tp=" in r.text or re.search(r"Snd\(['\\\"]?post\.php\?do=[79]", r.text):
        # попап-рубрикатор doski-стиля (выбор рубрики/региона через попап)
        try:
            _fill_chooser(s, r.text, site["add_url"], form, data, cfg)
        except Exception:
            pass
    # чекбоксы согласия вне <form> (у doski apr стоит после таблицы формы)
    for m in re.finditer(r'<input[^>]*type=["\']?checkbox[^>]*name=["\']?(\w+)["\']?', r.text, re.I):
        nm = m.group(1)
        if nm not in data and re.search(r"(apr|agree|sogl|consent|person|rules|term)", nm, re.I):
            data[nm] = "on"
    # текстовые поля вне <form> (doski рвёт разметку: часть input'ов после таблицы) —
    # добираем контакты, иначе доска отвечает «Обязательно укажите или свой E-mail или телефон»
    for m in re.finditer(r'<input[^>]*name=["\']?(\w+)["\']?[^>]*>', r.text, re.I):
        tag, nm = m.group(0), m.group(1)
        if nm in data or re.search(r'type=["\']?(hidden|checkbox|radio|submit|button|image|file)', tag, re.I):
            continue
        ln = nm.lower()
        if re.search(r"(mail|email)", ln):
            data[nm] = _site_email(domain, cfg, variant)
        elif re.match(r"^(tel|telefon|phone)", ln):
            if cfg.get("ad_phone"):
                # v19.6.3: doski-стиль — код страны в отдельном поле phcd
                if re.search(r'name=["\']?phcd', r.text, re.I):
                    data[nm] = _phone_digits(cfg["ad_phone"])
                else:
                    data[nm] = cfg["ad_phone"]
        elif re.match(r"^(pas|pass)$", ln):
            acc = _sc_load("accounts", {}).get(domain, {})
            data[nm] = acc.get("pass") or _site_pass()
    okc, cerr = _site_captcha(s, domain, r.text, site["add_url"], form, data)
    if not okc:
        return {"ok": False, "err": cerr, "http": r.status_code}
    try:
        rr = s.post(form["action"] or site["add_url"], data=_enc_post_data(data, r.encoding),
                    files=files, timeout=70, headers={"Referer": site["add_url"]})
    except Exception as e:
        return {"ok": False, "err": str(e)[:140], "http": 0}
    _decode(rr)
    hh = rr.text
    try:
        open(os.path.join(SC_DIR, f"post_{domain}_last.html"), "w", encoding="utf-8", errors="ignore").write(hh[:200000])
    except Exception:
        pass
    errm = re.findall(r"(ошибка[^<\n]{0,140}|обязатель[^<\n]{0,120}|не заполнен[^<\n]{0,100}|"
                      r"заполните[^<\n]{0,100}|неверн[^<\n]{0,100}|недопустим[^<\n]{0,100}|"
                      r"некорректн[^<\n]{0,100}|не выбрана[^<\n]{0,100}|введите[^<\n]{0,100})", hh, re.I)
    okm = re.search(r"(добавлен|размещен|успешн|модерац|ожидает|проверк|благодарим|"
                    r"опубликован|success)", hh, re.I)
    um = re.search(r'href=["\']([^"\']*(?:board|ads|item|ad[-_/]|obyavlen|announ|msg)[^"\']*\d[^"\']*)["\']', hh, re.I)
    if not um:
        # постоянный адрес объявления (doski: https://city.doski.ru/…-msg9449474.htm)
        um = re.search(r"(https?://[^\s<\"']+-msg\d+\.htm)", hh, re.I)
    still = any(_score_form(f) >= 3 for f in _forms_at(hh, rr.url))
    errs = " / ".join(list(dict.fromkeys(" ".join(e.split()) for e in errm))[:2])
    ok = bool(okm) and not errm and not still
    if ok:
        err = None
    elif errm:
        err = errs[:160]
    elif still:
        err = "форма не принята — сервер вернул форму снова (детали: post_%s_last.html)" % domain
    else:
        err = "подтверждения публикации не найдено"
    return {"ok": ok, "err": err,
            "url": _abs_url(rr.url, um.group(1)) if um else None,
            "http": rr.status_code, "text": pack,
            "pas": str(data.get("pas") or "")}  # пароль управления объявлением


# ---------------- АДМИНИСТРАТОР: лимиты, учёт, отчёты ----------------
def _counters():
    c = _sc_load("counters", {})
    today = time.strftime("%d.%m.%Y")
    if c.get("date") != today:
        c = {"date": today, "sites": {}, "total": 0, "att": {}}
    return c


def _limits_ok(domain, cfg):
    c = _counters()
    per_site = c["sites"].get(domain, 0)
    att = c.get("att", {}).get(domain, 0)
    return (per_site < cfg["per_site_day"] and c["total"] < cfg["total_day"]
            and att < cfg["per_site_day"] * 3)


def _bump(domain):
    c = _counters()
    c["sites"][domain] = c["sites"].get(domain, 0) + 1
    c["total"] += 1
    _sc_save("counters", c)


def _bump_att(domain):
    """Счётчик ПОПЫТОК публикации: неудачные попытки не должны повторяться
    бесконечно каждые 2 часа — это спам и риск бана. Кап = 3 × дневной лимит."""
    c = _counters()
    att = c.setdefault("att", {})
    att[domain] = att.get(domain, 0) + 1
    _sc_save("counters", c)


def _msk_hour():
    """Час в Москве (UTC+3 круглый год, перехода нет)."""
    return (time.gmtime().tm_hour + 3) % 24


def _adv_cycle(args=None):
    if not _enabled():
        return
    args = args or []
    with _lock:
        _abort.clear()
        cfg = _scfg()
        # v19.6.2: тихие ночные часы — ночью публикация выглядит ботовской и
        # чаще улетает в бан, цикл пропускается (отключается quiet_night: False)
        if cfg.get("quiet_night", True) and 1 <= _msk_hour() < 7:
            _sc_log("ADV: тихие часы 01-07 МСК — цикл пропущен (v19.6.2)")
            return
        prods = _products()
        if not prods:
            _send("#relay> нет tasks.json — пришлите его командами T64")
            return
        # диапазон по умолчанию — реальные номера товаров из tasks.json
        nums_all = sorted(prods)
        frm, to = nums_all[0], nums_all[-1]
        if args:
            if len(args) >= 1 and args[0].isdigit():
                frm = int(args[0])
            if len(args) >= 2 and args[1].isdigit():
                to = int(args[1])
        sites = _sc_load("sites", {})
        stop = _stoplist()
        now0 = time.time()
        cooling = [d for d, st in sites.items()
                   if st.get("cool_until") and _parse_ts(st["cool_until"]) > now0
                   and d not in stop
                   and st.get("status") in ("ready", "needs_reg")]
        targets = sorted(
            [d for d, st in sites.items()
             if st.get("status") in ("ready", "needs_reg") and d not in stop
             and not (st.get("cool_until") and _parse_ts(st["cool_until"]) > now0)],
            key=lambda d: -sites[d].get("score", 0))
        # v19.4.8: MASTER ON — работники размещают СТРОГО по мастер-списку
        # (домены «source: master» из проверенного реестра + домены, разрешённые
        # админом командой ALLOW). СКАУТ новых досок предлагает, но не публикует.
        if _scfg().get("master_list_only", True):
            _ma = set(_sc_load("master_allow", []))
            drop = [d for d in targets if sites[d].get("source") != "master" and d not in _ma]
            for d in drop:
                sites.setdefault(d, {}).setdefault("notes", "")
                sites[d]["notes"] = ("ожидает проверки мастера (MASTER ON) — "
                                     + str(sites[d].get("notes") or ""))[:140]
            targets = [d for d in targets if d not in drop]
        targets = targets[:15]  # v19.6.2: больше площадок за цикл (было 12)
        if not targets:
            _send("#relay> нет готовых площадок. Сначала: #relay SCOUT, потом SITES")
            return
        _send(f"#relay> 📣 РЕКЛАМЩИК: площадок в работе {len(targets)}, товары №{frm}–№{to}, "
              f"лимиты {cfg['per_site_day']}/сайт и {cfg['total_day']}/день")
        placements = _sc_load("placements", {})
        total_ok = 0
        _today = time.strftime("%d.%m.%Y")
        for domain in targets:
            if _abort.is_set():
                break
            if not _limits_ok(domain, cfg):
                _sc_log(f"{domain}: лимит на день исчерпан")
                continue
            site = sites[domain]
            s = _req_session()
            if site.get("status") == "needs_reg":
                _send(f"#relay> [{domain}] пробую регистрацию…")
                # v19.4.12: попытки регистрации считаются в дневном лимите —
                # иначе «вечно регистрирующийся» сайт (online24.ru) долбился
                # каждые 2 часа без остановки. Сбой регистрации больше НЕ
                # роняет весь цикл — площадка пропускается, цикл продолжается.
                _bump_att(domain)
                try:
                    reg_ok = _try_register(s, domain, site, cfg)
                except Exception as rex:
                    reg_ok = False
                    site["notes"] = ("сбой регистрации: " + str(rex)[:110])[:140]
                if not reg_ok:
                    _sc_save("sites", sites)
                    _send(f"#relay> [{domain}] регистрация не удалась: {site['notes']}")
                    continue
                _sc_save("sites", sites)
                _send(f"#relay> [{domain}] аккаунт создан ✅")
                try:
                    st2 = _classify_site(domain, cfg)  # форма добавления после входа
                except Exception as cex:
                    st2 = {}
                    _sc_log(f"{domain}: классификация после регистрации: {str(cex)[:110]}")
                if st2.get("add_url"):
                    site.update(st2)
                _sc_save("sites", sites)
            good, bad, skipped, retried = 0, [], 0, 0
            for num in range(frm, to + 1):
                if _abort.is_set() or not _limits_ok(domain, cfg):
                    break
                p = prods.get(num)
                if not p:
                    continue
                # v19: не дублируем живые объявления, повторяем неудачные
                pl = placements.get(domain, {}).get(str(num))
                if pl:
                    age = _days_ago(pl.get("date") or "")
                    if pl.get("ok") and age <= 5:
                        skipped += 1      # объявление живо — дубль не нужен
                        continue
                    if (not pl.get("ok") and int(pl.get("tries") or 0) >= 3
                            and age < 7):
                        skipped += 1      # 3 неудачи подряд — пауза на неделю
                        continue
                    if not pl.get("ok"):
                        retried += 1      # автоматический повтор
                variant = int((pl or {}).get("tries") or 0)  # v19.6.2: ротация текста
                try:
                    res = _post_to_site(s, domain, site, p, cfg, variant)
                except Exception as e:
                    res = {"ok": False, "err": str(e)[:140]}
                _bump_att(domain)
                placements.setdefault(domain, {})[str(num)] = {
                    "date": time.strftime("%d.%m.%Y"), "ok": res["ok"],
                    "url": res.get("url"), "http": res.get("http"),
                    "err": res.get("err"), "text": res.get("text", {}).get("body", "")[:300],
                    "pas": res.get("pas"), "variant": variant,
                    "tries": 0 if res["ok"] else (int((pl or {}).get("tries") or 0) + 1)}
                _sc_save("placements", placements)
                if res["ok"]:
                    good += 1
                    total_ok += 1
                    _bump(domain)
                else:
                    bad.append(f"№{num}: {res.get('err') or 'HTTP ' + str(res.get('http'))}")
                    errtxt = str(res.get("err") or "")
                    if "reCAPTCHA" in errtxt:
                        site["status"], site["notes"] = "captcha", "reCAPTCHA — размещать вручную"
                        site["cool_until"] = time.strftime(
                            "%d.%m.%Y %H:%M", time.localtime(time.time() + 24 * 3600))
                        _sc_log(f"{domain}: капча — пауза 24 ч (v19)")
                        break
                    if res.get("http") in (0, 403, 429, 500, 502, 503)                             or "не открылась" in errtxt:
                        # v19: площадка троттлит/недоступна — отдых 2 ч, потом ретрай
                        site["cool_until"] = time.strftime(
                            "%d.%m.%Y %H:%M", time.localtime(time.time() + 2 * 3600))
                        _sc_log(f"{domain}: сбой — пауза 2 ч (v19)")
                # v19.6.2: адаптивный темп — после успеха отдых короче (успех
                # не привлекает модераторов), после сбоя — длиннее (остыть)
                if res["ok"]:
                    time.sleep(random.uniform(cfg["pause_min"], cfg["pause_max"]))
                else:
                    time.sleep(random.uniform(45, 75))
            _sc_save("sites", sites)
            msg = f"#relay> ✅ [{domain}] опубликовано {good}"
            if skipped:
                msg += f", живых пропущено {skipped}"
            if retried:
                msg += f", повторов {retried}"
            if bad:
                msg += ", проблемы: " + "; ".join(bad[:4])
            _send(msg)
            # v19: пауза между площадками — доски не любят частые заходы;
            # v19.6.2: после сайта со сбоями отдых длиннее
            if domain != targets[-1] and not _abort.is_set():
                extra = 30 if bad else 0
                time.sleep(random.uniform(cfg.get("board_pause_min", 30) + extra,
                                          cfg.get("board_pause_max", 60) + extra))
        _sc_log(f"ADV: публикаций успешно {total_ok}")
        extra = (f" На паузе ({len(cooling)}): " + ", ".join(cooling[:4])) if cooling else ""
        _send(f"#relay> 🏁 цикл завершён. Успешных публикаций: {total_ok}.{extra} "
              f"Статус: STATE · реестр: SITES")


def _goods_report():
    """Список товаров из tasks.json: номера и названия."""
    prods = _products()
    if not prods:
        return "#relay> нет tasks.json — пришлите его командами T64"
    nums = sorted(prods)
    lines = [f"#relay> 📦 товаров в tasks.json: {len(nums)} (номера {nums[0]}–{nums[-1]}):"]
    for n in nums[:25]:
        lines.append(f"  №{n} — {(prods[n].get('title') or '')[:46]}")
    if len(nums) > 25:
        lines.append(f"  … и ещё {len(nums) - 25}")
    lines.append("Проба одного: ADVONE <домен> <№> · массово: ADV [от] [до]")
    return "\n".join(lines)


def _adv_one(domain, num):
    if not _enabled():
        return
    with _lock:
        _abort.clear()
        cfg = _scfg()
        prods = _products()
        if not prods:
            _send("#relay> нет tasks.json — пришлите его командами T64")
            return
        if num not in prods:
            nums = sorted(prods)
            _send(f"#relay> товара №{num} нет в tasks.json. Есть номера "
                  f"{nums[0]}–{nums[-1]}, всего {len(nums)}. Список: #relay GOODS")
            return
        sites = _sc_load("sites", {})
        if domain not in sites:
            _send(f"#relay> домена {domain} нет в реестре — сначала SCOUT")
            return
        site = sites[domain]
        s = _req_session()
        if site["status"] == "needs_reg":
            if not _try_register(s, domain, site, cfg):
                _sc_save("sites", sites)
                _send(f"#relay> [{domain}] регистрация не удалась: {site['notes']}")
                return
        try:
            res = _post_to_site(s, domain, site, prods[num], cfg,
                                int((_sc_load("placements", {}).get(domain, {}).get(str(num)) or {})
                                    .get("tries") or 0))  # v19.6.2: ротация текста как в ADV
        except Exception as e:
            res = {"ok": False, "err": str(e)[:140]}
        _bump_att(domain)
        placements = _sc_load("placements", {})
        pl_old = placements.get(domain, {}).get(str(num)) or {}
        placements.setdefault(domain, {})[str(num)] = {
            "date": time.strftime("%d.%m.%Y"), "ok": res["ok"], "url": res.get("url"),
            "http": res.get("http"), "err": res.get("err"),
            "text": res.get("text", {}).get("body", "")[:300],
            "pas": res.get("pas"),
            "tries": 0 if res["ok"] else int(pl_old.get("tries") or 0) + 1}
        _sc_save("placements", placements)
        if res["ok"]:
            _bump(domain)
        _sc_save("sites", sites)
        msg = (f"#relay> ADVONE {domain} №{num}: "
               f"{'✅ опубликовано' if res['ok'] else '❌ ' + str(res.get('err') or res.get('http'))}")
        if res.get("url"):
            msg += f"\nURL: {res['url']}"
        _send(msg)


def _classify_with_limit(d, cfg, limit=180):
    """Проверка сайта с жёстким лимитом времени: если сайт отвечает дольше
    limit секунд, помечаем его «не отвечает» и идём дальше (поток-проверка
    может виснуть на медленных сайтах с датацентр-IP)."""
    box = {}

    def _run():
        try:
            box["st"] = _classify_site(d, cfg)
        except Exception as e:
            box["st"] = {"url": f"https://{d}/", "engine": "", "status": "dead",
                         "score": 0, "links_ok": False, "captcha": "",
                         "add_url": "", "reg_url": "",
                         "notes": f"ошибка проверки: {str(e)[:80]}",
                         "found": time.strftime("%d.%m.%Y"),
                         "last_try": time.strftime("%d.%m.%Y")}

    th = threading.Thread(target=_bg, args=(_run,), daemon=True)
    th.start()
    th.join(limit)
    if "st" not in box:
        return {"url": f"https://{d}/", "engine": "", "status": "dead",
                "score": 0, "links_ok": False, "captcha": "",
                "add_url": "", "reg_url": "",
                "notes": f"проверка прервана: сайт не ответил за {limit} с",
                "found": time.strftime("%d.%m.%Y"),
                "last_try": time.strftime("%d.%m.%Y")}
    return box["st"]


def _add_sites(urls):
    """Ручное добавление площадок (до 5): проверить каждую и внести в реестр."""
    try:
        with _lock:
            _abort.clear()
            cfg = _scfg()
            sites = _sc_load("sites", {})
            stop = _stoplist()
            ok = 0
            for u in urls[:5]:
                if _abort.is_set():
                    break
                d = _norm_domain(u if "://" in u else "https://" + u)
                if not d:
                    _send(f"#relay> ❌ {u[:40]}: адрес не распознан")
                    continue
                if d in stop or _BLOCK_RE.search(d):
                    _send(f"#relay> ⛔ {d}: в стоп-листе / чёрном списке")
                    continue
                st = _classify_with_limit(d, cfg)
                sites[d] = st
                _sc_save("sites", sites)
                _sc_log(f"ADDSITE {d}: {st['status']} ({st['notes'][:60]})")
                marks = {"ready": "✅ готова к размещению",
                         "needs_reg": "🔑 нужна регистрация (ADV попробует сам)",
                         "needs_email": "📧 ждёт подтверждения почты",
                         "captcha": "🧩 капча",
                         "no_form": "🚫 форма добавления не найдена",
                         "unclear": "❓ не похоже на доску объявлений",
                         "dead": "💀 не отвечает"}
                mark = marks.get(st["status"], st["status"])
                extra = f" · капча: {st['captcha']}" if st.get("captcha") else ""
                extra += " · ссылки: можно" if st.get("links_ok") else ""
                if st["status"] in ("ready", "needs_reg", "needs_email"):
                    ok += 1
                _send(f"#relay> 📌 {mark} — {d}{extra}")
                time.sleep(2)
            _send(f"#relay> 📌 ADDSITE завершён: рабочих площадок {ok} из {len(urls[:5])}. "
                  f"Список: SITES · запуск: ADV")
    except Exception as e:
        _send(f"#relay> ошибка ADDSITE: {str(e)[:150]}")


def _sites_report():
    sites = _sc_load("sites", {})
    stop = _stoplist()
    if not sites:
        return "#relay> реестр пуст. Запустите: #relay SCOUT"
    by = {}
    for d, st in sites.items():
        by.setdefault(st.get("status", "?"), []).append((d, st))
    order = ["ready", "needs_reg", "needs_email", "captcha", "reg_fail", "no_form",
             "unclear", "dead", "skip", "new"]
    names = {"ready": "✅ готовые", "needs_reg": "🔑 нужна регистрация",
             "needs_email": "📧 ждать подтверждения почты", "captcha": "🧩 капча",
             "reg_fail": "⚠️ регистрация не удалась", "no_form": "🚫 форма не найдена",
             "unclear": "❓ не похоже на доску", "dead": "💀 мёртвые", "skip": "⛔ пропуск",
             "new": "🆕 новые"}
    lines = [f"#relay> РЕЕСТР ПЛОЩАДОК: всего {len(sites)}"]
    for st in order:
        if st not in by:
            continue
        lines.append(names.get(st, st) + f" ({len(by[st])}):")
        for d, info in sorted(by[st], key=lambda kv: -kv[1].get("score", 0))[:10]:
            extra = []
            if info.get("links_ok"):
                extra.append("ссылки:можно")
            if info.get("captcha"):
                extra.append(f"капча:{info['captcha']}")
            if info.get("engine"):
                extra.append(info["engine"])
            lines.append(f"  {d} [{', '.join(extra)}]")
    if stop:
        lines.append(f"Стоп-лист: {len(stop)} доменов")
    lines.append("Размещение: #relay ADV · пробное: #relay ADVONE <домен> <№>")
    return "\n".join(lines)


def _placed_report():
    placements = _sc_load("placements", {})
    rows = []
    for dom, items in placements.items():
        for num, it in items.items():
            rows.append((str(it.get("date") or ""), dom, num, it))
    rows.sort(key=lambda r: r[0], reverse=True)
    lines = [f"#relay> 📋 ПУБЛИКАЦИИ: всего {sum(1 for _, _, _, it in rows if it.get('ok'))} "
             f"успешных из {len(rows)}"]
    for date, dom, num, it in rows[:14]:
        if it.get("ok"):
            lines.append(f"✅ {dom} №{num} ({date}) {it.get('url') or '-'}")
        else:
            lines.append(f"💀 {dom} №{num} ({date}) — {(it.get('err') or '-')[:70]}")
    if not rows:
        lines.append("Пока пусто — первые записи появятся после цикла ADV")
    return "\n".join(lines)


def _state_report():
    cfg = _scfg()
    sites = _sc_load("sites", {})
    accounts = _sc_load("accounts", {})
    placements = _sc_load("placements", {})
    c = _counters()
    ready = [d for d, st in sites.items() if st.get("status") == "ready"]
    ok_pl = sum(1 for dom in placements.values() for it in dom.values() if it.get("ok"))
    ths = ",".join((t._target.__name__ if getattr(t, "_target", None)
                    else "?") for t in threading.enumerate())[:170]
    lines = [f"#relay> 📊 СОСТОЯНИЕ {time.strftime('%d.%m.%Y %H:%M')}",
             f"🔧 замок: {'ЗАНЯТ' if _lock.locked() else 'свободен'}; "
             f"потоки: {ths}",
             f"Площадки: всего {len(sites)}, готовых {len(ready)}, аккаунтов {len(accounts)}",
             f"Публикации: всего успешно {ok_pl}; сегодня {_counters()['total']} "
             f"(лимиты {cfg['per_site_day']}/сайт, {cfg['total_day']}/день)",
             f"Автопилот: {'ВКЛ' if cfg.get('auto') else 'ВЫКЛ'} "
             f"(SCOUT каждые {cfg['auto_scout_h']} ч, ADV каждые {cfg['auto_adv_h']} ч)",
             f"Фото-пакет: {_images_count()} шт. · tasks.json: {'есть' if os.path.exists(os.path.join(WORK, 'tasks.json')) else 'НЕТ'}",
             f"Сайт: {_site_counts()} · заполнение: #relay RUN"]
    if ready:
        lines.append("Готовые: " + ", ".join(sorted(ready)[:10]))
    log = os.path.join(SC_DIR, "scout_log.txt")
    if os.path.exists(log):
        tail = open(log, encoding="utf-8").read().strip().split("\n")[-3:]
        lines.append("Журнал: " + " | ".join(tail))
    return "\n".join(lines)




def _report_text():
    """v19.4.4: ПОЛНЫЙ отчёт — где опубликовано, где не прошло, что молчит,
    какие ресурсы найдены Скаутом и в каком они состоянии."""
    cfg = _scfg()
    sites = _sc_load("sites", {})
    placements = _sc_load("placements", {})
    accounts = _sc_load("accounts", {})
    lines = ["#relay> 📊 ПОЛНЫЙ ОТЧЁТ " + time.strftime("%d.%m.%Y %H:%M")]

    # VK
    lines.append("— VK —")
    try:
        g = _vk_call("groups.getById", group_id=VK_GROUP_ID, fields="members_count,status")
        gi = (g.get("groups") or [{}])[0] if isinstance(g, dict) else {}
        lines.append(f"Клуб club{VK_GROUP_ID}: участников {gi.get('members_count', '?')}; "
                     f"статус: «{(gi.get('status') or 'пусто')[:50]}»")
    except Exception as e:
        lines.append("Клуб: недоступен (" + str(e)[:60] + ")")
    lines.append("Ключ VK: " + ("есть ✅" if _vk_token() else "НЕТ ❌ — #relay VKSET"))
    try:
        vk_on = "✅" if (shop_ai._threads_started.get("vk") and not shop_ai._stop.get("vk")) else "❌"
        tg_on = "✅" if (shop_ai._threads_started.get("tg2") and not shop_ai._stop.get("tg2")) else "❌"
        lines.append(f"ИИ-консультанты: VK-личка {vk_on} · TG-бот {tg_on} "
                     "(SHOPAI — запустить, SHOPSTOP — остановить)")
    except Exception:
        lines.append("ИИ-консультанты: модуль shop_ai не загружен")
    lines.append("Токены: канал TG " + ("есть" if os.path.exists(os.path.join(WORK, "tg_token")) else "НЕТ") +
                 " · консультант TG " + ("есть" if os.path.exists(os.path.join(WORK, "tg_token2")) else "НЕТ"))

    # Сайт — живая проверка
    lines.append("— САЙТ x99999.ru (живая проверка) —")
    tok_site = _uapi_token() or getattr(shop_ai, "UAPI_DEFAULT_TOKEN", "")
    for mod in ("board", "load", "dir"):
        try:
            ents = shop_ai._uapi_req(shop_ai.BASE, tok_site, "GET", "/" + mod)
            if isinstance(ents, dict) and ents.get("error"):
                lines.append(f"{mod}: ОШИБКА API ❌ ({str(ents.get('error'))[:60]})")
                continue
            lst = ents if isinstance(ents, list) else ents.get("entries") or []
            if lst:
                lines.append(f"{mod}: {len(lst)} записей ✅")
            else:
                lines.append(f"{mod}: 0 записей ⚠️ ПУСТО — покупатель каталога не видит!")
        except Exception as e:
            lines.append(f"{mod}: МОЛЧИТ ❌ ({str(e)[:70]})")
    try:    # v19.4.8: публичная страница глазами покупателя
        rr = requests.get("https://x99999.ru/load/", timeout=25, headers=UA)
        n_pub = len(re.findall(r'href=["\'][^"\']*/load/[^"\']+["\']', rr.text))
        if rr.status_code == 200 and n_pub:
            lines.append(f"Публичная /load/: HTTP {rr.status_code}, карточек видно {n_pub} ✅")
        else:
            lines.append(f"Публичная /load/: HTTP {rr.status_code}, карточек {n_pub} ⚠️ "
                         "— САЙТ ДЛЯ ПОКУПАТЕЛЕЙ НЕ ПОЛНОЦЕННЫЙ!")
    except Exception as e:
        lines.append("Публичная /load/: НЕ ОТВЕЧАЕТ ❌ (" + str(e)[:60] + ") — "
                     "покупатели не видят каталог, продажи под угрозой!")

    # Публикации на площадках
    rows = []
    for dom, items in placements.items():
        for num, it in items.items():
            rows.append((str(it.get("date") or ""), dom, num, it))
    rows.sort(key=lambda r: r[0], reverse=True)
    ok_pl = sum(1 for _, _, _, it in rows if it.get("ok"))
    lines.append(f"— ПЛОЩАДКИ: публикации — успешно {ok_pl} из {len(rows)} —")
    for date, dom, num, it in rows[:6]:
        if it.get("ok"):
            lines.append(f"✅ {dom} №{num} ({date}) {(it.get('url') or '-')[:60]}")
        else:
            lines.append(f"💀 {dom} №{num} ({date}) — {(it.get('err') or '-')[:60]}")
    if not rows:
        lines.append("Пока пусто — запустите #relay ADV (или автопилот AUTO ON)")

    # Реестр ресурсов Скаута
    lines.append(f"— РЕСУРСЫ СКАУТА: найдено {len(sites)}, аккаунтов {len(accounts)} —")
    if sites:
        by = {}
        for d, st in sites.items():
            by.setdefault(st.get("status", "?"), []).append(d)
        names = {"ready": "✅ готовы к размещению", "new": "🆕 найдены недавно",
                 "needs_reg": "🔑 нужна регистрация", "needs_email": "📧 ждут письма с почты",
                 "captcha": "🧩 капча (в разработке)", "reg_fail": "⚠️ регистрация не удалась",
                 "no_form": "🚫 форма не найдена", "unclear": "❓ не похожи на доску",
                 "dead": "💀 мёртвые", "skip": "⛔ стоп-лист"}
        order = ["ready", "new", "needs_reg", "needs_email", "captcha", "reg_fail",
                 "no_form", "unclear", "dead", "skip"]
        lines.append(" · ".join(f"{names.get(st, st)}: {len(by[st])}" for st in order if st in by))

    # Общее состояние
    c = _counters()
    lines.append(f"— СОСТОЯНИЕ — публикаций сегодня: {c.get('total', 0)} "
                 f"(лимиты {cfg['per_site_day']}/сайт, {cfg['total_day']}/день); "
                 f"автопилот: {'ВКЛ' if cfg.get('auto') else 'ВЫКЛ'}; "
                 f"замок: {'ЗАНЯТ' if _lock.locked() else 'свободен'}")
    lines.append(f"Фото-пакет: {_images_count()} шт. · tasks.json: "
                 f"{'есть' if os.path.exists(os.path.join(WORK, 'tasks.json')) else 'НЕТ'} · "
                 f"сайт (локально): {_site_counts()}")
    log = os.path.join(SC_DIR, "scout_log.txt")
    if os.path.exists(log):
        tail = open(log, encoding="utf-8").read().strip().split("\n")[-2:]
        lines.append("Журнал: " + " | ".join(tail))
    lines.append("Детали: #relay SITES · PLACED · STATE · VKSTATUS")
    return "\n".join(lines)

# ---------------- цикл и автопилот ----------------
def _site_counts():
    nums = _site_nums()
    if not nums:
        return "нет tasks.json"
    res = _site_results()
    ok = sum(1 for sec in ("board", "load", "dir") for n in nums
             if (res.get(sec, {}).get(str(n)) or {}).get("ok"))
    return f"{ok}/{3 * len(nums)}"


def _site_autostart():
    """При старте бота добираем то, чего ещё нет на сайте (каждое — 1 раз)."""
    time.sleep(45)
    try:
        if not _enabled() or _lock.locked():
            return
        nums = _site_nums()
        if not nums:
            return
        pending = _site_pending()
        if not pending:
            return
        _send(f"#relay> 🖥 САЙТ: не размещено {len(pending)} из {3 * len(nums)} "
              f"— автозапуск отключён (защита от дублей). "
              f"Команда: #relay RUN [раздел] [от] [до]")
    except Exception:
        pass


def _unpack_img_zip():
    """Если в relay_work лежит upload_images.zip — распаковать фото в relay_work/img.
    Так фото можно загрузить ОДНИМ файлом, а не 20 по одному."""
    zp = os.path.join(WORK, "upload_images.zip")
    if not os.path.exists(zp):
        return
    import zipfile
    idir = os.path.join(WORK, "img")
    os.makedirs(idir, exist_ok=True)
    try:
        n0 = len([f for f in os.listdir(idir)
                  if f.endswith((".jpg", ".jpeg", ".png"))])
        with zipfile.ZipFile(zp) as z:
            for info in z.infolist():
                if os.path.basename(info.filename).endswith((".jpg", ".jpeg", ".png")):
                    z.extract(info, idir)
        n1 = len([f for f in os.listdir(idir)
                  if f.endswith((".jpg", ".jpeg", ".png"))])
        os.rename(zp, zp + ".done")
        _send(f"#relay> 🖼 фото-пакет распакован: было {n0}, стало {n1}")
    except Exception as e:
        _send("#relay> ошибка распаковки upload_images.zip: " + str(e)[:100])


def _daily_report():
    """v19: сводка за сутки админу — конвейер, площадки, тренды, темы."""
    try:
        prods = _products()
        sites = _sc_load("sites", {})
        placements = _sc_load("placements", {})
        today = time.strftime("%d.%m.%Y")
        ok24 = sum(1 for dd in placements.values() for pl in dd.values()
                   if pl.get("ok") and pl.get("date") == today)
        fail24 = sum(1 for dd in placements.values() for pl in dd.values()
                     if not pl.get("ok") and pl.get("date") == today)
        ready = sum(1 for st in sites.values()
                    if st.get("status") in ("ready", "needs_reg"))
        cfg = _scfg()
        lines = [f"#relay> 📊 ИТОГИ СУТОК {today}",
                 f"📦 товаров готово: {len(prods) if prods else 0}",
                 f"📣 публикаций сегодня: {ok24} ок / {fail24} неуспешных",
                 f"🌐 площадок в работе: {ready} из {len(sites)}",
                 "🤖 автопилот: " + (
                     f"ВКЛ (СКАУТ {cfg.get('auto_scout_h')} ч · "
                     f"РЕКЛАМЩИК {cfg.get('auto_adv_h')} ч · ТРЕНДЫ 6 ч · "
                     f"VK {cfg.get('auto_vk_h', 12)} ч)"
                     if cfg.get("auto") else "ВЫКЛ — включить: #relay AUTO ON")]
        tr = _sc_load("trends_raw", {})
        if tr.get("items") and str(tr.get("date", "")).startswith(today[:6]):
            lines.append(f"🔭 трендов собрано: {len(tr['items'])} ({tr.get('date')})")
        try:
            import db as D
            nnew = len(D.opportunities(status="new"))
            if nnew:
                lines.append(f"🏭 тем в очереди Фабрики: {nnew} — АВТО-ФАБРИКА сделает сама (или #relay MAKE 4)")
        except Exception:
            pass
        _send("\n".join(lines))
    except Exception as e:
        _sc_log("суточный отчёт не удался: " + str(e)[:120])


def _shop_autostart():
    try:
        if not shop_ai:
            return
        tg2 = ""
        p2 = os.path.join(WORK, "tg_token2")
        if os.path.isfile(p2):
            tg2 = open(p2, encoding="utf-8").read().strip()
        shop_ai.shop_start(send_fn=_send, workdir=WORK, tg2_token=tg2)
    except Exception:
        pass


def _seed_board_registry():
    """v19.4.8: вшить проверенный мастер-список площадок в реестр Скаута.
    Существующие статусы хоста НЕ перезаписываются — добавляются только новые
    домены, у своих проставляется метка source=master."""
    src = os.path.join(WORK, "board_registry_seed.json")
    if not os.path.exists(src):
        return
    try:
        seed = json.load(open(src, encoding="utf-8"))
    except Exception as e:  # noqa: BLE001
        print("seed registry broken:", e)
        return
    sites = _sc_load("sites", {})
    add = 0
    for dom, st in seed.items():
        if dom in sites:
            sites[dom]["source"] = "master"
            sites[dom].setdefault("url", f"https://{dom}/")  # v19.4.12
            continue
        s = dict(st)
        s.setdefault("url", f"https://{dom}/")  # v19.4.12: без url падала регистрация
        s["source"] = "master"
        s["added"] = "11.12.2026 мастер-список"
        sites[dom] = s
        add += 1
    _sc_save("sites", sites)
    try:    # v19.4.8: доступ к БД через ленивый _db() (в реле нет прямого import db)
        d = _db()
        d.log("Рекламщик", f"Мастер-список площадок: новых {add}, всего в реестре {len(sites)}.")
    except Exception:
        pass
    if add:
        _send(f"#relay> 📋 Мастер-список площадок: добавлено {add} проверенных, "
              f"всего в реестре {len(sites)}. Режим MASTER ON — строго по списку.")


def _refresh_bot_shop():
    """v19.4.18: ссылка на бот покупок — из getMe (реальный юзернейм токена).
    Если токен сменят — все новые ссылки (сайт, VK, планы) сами станут верными."""
    global BOT_SHOP
    try:
        me = requests.get(f"https://api.telegram.org/bot{TOKEN}/getMe",
                          timeout=15).json()
        if me.get("ok") and me["result"].get("username"):
            shopu = ""
            try:    # v19.5.3: если подключён бот-магазин — адрес его
                d0 = _db()
                shopu = (d0.get_setting("shop_username") or "").strip() if d0 else ""
            except Exception:  # noqa: BLE001
                shopu = ""
            BOT_SHOP = "https://t.me/" + (shopu or me["result"]["username"])
    except Exception:
        pass


def start():
    _refresh_bot_shop()
    _unpack_img_zip()
    _load_last_id()
    try:    # v19.4.8: мастер-список площадок до старта конвейера
        _seed_board_registry()
    except Exception as e:  # noqa: BLE001
        print("seed registry off:", e)
    try:    # v19.4.9: автоподъём витрины (если БД пуста) + PDF-прогон
        threading.Thread(target=_startup_recover, daemon=True).start()
    except Exception as e:  # noqa: BLE001
        print("pdf autoregen off:", e)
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
                                     "text": "#relay> 🎛 РЕЛЕЙ v19.4.18 запущен · пульт активен. "
                                             "Откройте личку бота → /start → кнопки. "
                                             "Пульс «пульт жив» — каждые 15 мин."})
    except Exception:
        pass
    return t


def _sim_interval_h():
    """v19.6.0: период циклов САМОСОВЕРШЕНСТВА (настройка, часы; по умолчанию 3)."""
    try:
        d0 = _db()
        return max(float(d0.num("selfimprove_interval_h", 3)) if d0 else 3.0, 1.0)
    except Exception:
        return 3.0


def _selfimprove_cycle():
    """v19.6.0: цикл РЕКУРСИВНОГО САМОСОВЕРШЕНСТВА — нейросети (GLM + Gemini)
    читают телеметрию работников и правят параметры проекта из белого списка."""
    try:
        import selfimprove
        selfimprove.run_once(send_fn=_send)
    except Exception as e:  # noqa: BLE001 — воркер не должен валить автопилот
        _send("#relay> 🧠 САМОСОВЕРШЕНСТВО: ошибка цикла — " + str(e)[:160])


def _loop_guard():
    """v19.4.7: опрос невозможно убить — падение пишем в loop_log и продолжаем."""
    while True:
        try:
            _loop_body()
        except BaseException as e:  # noqa: BLE001 — даже SystemExit не глушит пульт
            try:
                with open(os.path.join(WORK, "loop_log.txt"), "a", encoding="utf-8") as f:
                    f.write(time.strftime("%d.%m %H:%M:%S") + " _loop упал: "
                            + repr(e)[:300] + "\n")
            except Exception:
                pass
        time.sleep(5)


def _loop_body():
    while True:
        try:
            if _enabled():
                _tg_input_kick()  # v19.4.8: опрос Telegram в ОТДЕЛЬНОМ потоке —
                                  # тяжёлые циклы ADV/SCOUT больше не задерживают
                                  # команды пульта (раньше /start ждал очереди
                                  # 20+ минут и отбрасывался фильтром свежести)
                _poll_once()
                _auto["poll_errs"] = 0
                cfg = _scfg()
                if cfg.get("auto") and not _lock.locked():
                    now = time.time()
                    if now - _auto["scout"] >= cfg["auto_scout_h"] * 3600:
                        _auto["scout"] = now
                        threading.Thread(target=_bg, args=(_scout_cycle,), daemon=True).start()
                    elif now - _auto["adv"] >= cfg["auto_adv_h"] * 3600:
                        _auto["adv"] = now
                        threading.Thread(target=_bg, args=(_adv_cycle, []), daemon=True).start()
                    # v19: тренды в автопилоте — раз в ~6 ч (не чаще СКАУТа)
                    if now - _auto["trends"] >= max(cfg.get("auto_scout_h", 4), 6) * 3600:
                        _auto["trends"] = now
                        threading.Thread(target=_bg, args=(_trends_cycle,), daemon=True).start()
                    # v19.1: VK-работник — новинки на стену сообщества
                    if now - _auto.get("vk", 0.0) >= max(cfg.get("auto_vk_h", 12), 1) * 3600:
                        _auto["vk"] = now
                        threading.Thread(target=_bg, args=(_vk_auto_cycle,), daemon=True).start()
                    # v19.4.12: АВТО-ФАБРИКА — темы ТРЕНДОВ превращаются в товары
                    # и публикуются (канал → каталог → сайт → витрина) БЕЗ ручного
                    # MAKE. Ручной MAKE остаётся резервом.
                    if now - _auto.get("fab", 0.0) >= max(cfg.get("auto_fab_h", 2), 1) * 3600:
                        _auto["fab"] = now
                        threading.Thread(target=_bg, args=(_auto_factory,), daemon=True).start()
                    # v19.4.12: само-ремонт материалов — старые PDF (~41 КБ, старый
                    # дизайн) пересобираем в новом, безконтентным пишем главы
                    if now - _auto.get("pdfheal", 0.0) >= 6 * 3600:
                        _auto["pdfheal"] = now
                        threading.Thread(target=_bg, args=(_pdf_selfheal,), daemon=True).start()
                    # v19.6.0: САМОСОВЕРШЕНСТВО — нейросети улучшают работников
                    # и проект (правки только из белого списка параметров)
                    if now - _auto.get("selfimp", 0.0) >= _sim_interval_h() * 3600:
                        _auto["selfimp"] = now
                        threading.Thread(target=_bg, args=(_selfimprove_cycle,),
                                         daemon=True).start()
                # v19: суточный отчёт админу после 20:05, раз в сутки
                if time.strftime("%H:%M") >= "20:05" \
                        and _auto["day"] != time.strftime("%d.%m.%Y"):
                    _auto["day"] = time.strftime("%d.%m.%Y")
                    threading.Thread(target=_bg, args=(_daily_report,), daemon=True).start()
        except Exception:
            # v19: watchdog — длительный обрыв связи не молчим
            _auto["poll_errs"] = _auto.get("poll_errs", 0) + 1
            if _auto["poll_errs"] in (10, 30, 100):
                _send(f"#relay> ⚠️ связь с Telegram рвётся {_auto['poll_errs']} "
                      "опросов подряд — проверьте хостинг/интернет")
        _flush_outbox()
        try:
            if time.time() - _auto.get("beat", 0.0) >= 900:   # v19.4.7: пульс 15 мин
                _auto["beat"] = time.time()
                ok, err = _tg_post("sendMessage",
                    {"chat_id": _admin_chat() or _pult_admin(),
                     "text": "#relay> 💡 пульт жив · v19.4.18 · "
                     + time.strftime("%H:%M")
                     + " · очередь отчётов: " + str(len(_outbox_load()))
                     + (" · ошибка связи " + str(err) if err else "")})
                if not ok:
                    with _outbox_lock:
                        ob = _outbox_load()
                        ob.append([time.strftime("%H:%M:%S"),
                                   "#relay> 💡 НЕ доставлен пульс "
                                   + time.strftime("%H:%M")])
                        open(_OUTBOX, "w", encoding="utf-8").write(
                            json.dumps(ob[-40:], ensure_ascii=False))
        except Exception:
            pass
        time.sleep(18)


