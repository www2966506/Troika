#!/usr/bin/env python3
"""Собирает v19.6.0 из чистых копий контейнера: чистая копия + детерминированные правки.
Проверяет, что каждая правка применена ровно один раз, и валидирует синтаксис."""
import ast
import sys

CLEAN_RELAY = '/tmp/relay_clean.py'
CLEAN_PUB = '/tmp/publisher_clean.py'
OUT_DIR = '/home/z/my-project/work/live_20261228'


def apply(src, edits, name):
    for i, (old, new) in enumerate(edits):
        n = src.count(old)
        if n != 1:
            print(f'{name}: правка #{i + 1} найдена {n} раз (ожидался 1) — СТОП')
            sys.exit(1)
        src = src.replace(old, new)
    try:
        ast.parse(src)
    except SyntaxError as e:
        print(f'{name}: SYNTAX ERROR {e}')
        sys.exit(1)
    open(f'{OUT_DIR}/{name}', 'w', encoding='utf-8').write(src)
    print(f'{name}: {len(edits)} правок, синтаксис OK, {len(src)} символов')


RELAY_EDITS = [
    # 1. живой юзернейм бота
    ('''def _shop_un():
    """Юзернейм бот-магазина для deep links."""
    try:
        d0 = _db()
        u = (d0.get_setting("shop_username") or "").strip() if d0 else ""
        return u or "www5xxx_mk_bot"
    except Exception:
        return "www5xxx_mk_bot"''',
     '''def _shop_un():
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
    return un or "www5xxx_mk_75_bot"'''),
    # 2. маршрутизация новых коллбэков
    ('''    try:    # v19.5.4: кнопки канального каталога обслуживает релей
        if (cq.get("data") or "").startswith("ccat:"):
            _ccat_cb(cq)
            return
    except Exception:
        pass''',
     '''    try:    # v19.6.0: покупка и подбор планов прямо в постах канала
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
        pass'''),
    # 3. обработчики pbuy/psim/pback перед _catpost_update
    ('def _catpost_update():',
     '''def _p_of_cq(cq):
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
    text = (f"<b>{head}</b>\\nПохожие на «{str(p.get('title') or '')[:60]}»:\\n\\n"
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


def _catpost_update():'''),
    # 4. меню каталога: живые ссылки и честная покупка в канале
    ('''    lines = ["🛍 <b>КАТАЛОГ «ГОТОВЫЙ СТАРТ»</b>",
             f"📦 Готовых бизнес-планов: <b>{total}</b> — выбери раздел:",
             "",
             "👇 Жми на раздел — планы откроются кнопками прямо здесь.",
             "«Купить» — откроется бот-магазин: оплата СБП/картой, файл в боте."]
    rows = []
    for key, head in meta:
        n = len(_ccat_items(key))
        if n:
            rows.append([{"text": f"{head} · {n}", "callback_data": f"ccat:{key}:0"}])
    rows.append([{"text": "🏪 Открыть магазин в боте",
                  "url": f"https://t.me/{un}"}])
    return "\\n".join(lines), {"inline_keyboard": rows}''',
     '''    lines = ["🛍 <b>КАТАЛОГ «ГОТОВЫЙ СТАРТ»</b>",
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
    rows.append([{"text": "📁 Получить купленный план (бот выдачи)",
                  "url": f"https://t.me/{un}"}])
    return "\\n".join(lines), {"inline_keyboard": rows}'''),
    # 5. страница раздела
    ('"Нажми «Купить» — бот-магазин откроется с этим планом 👇", ""]',
     '"Нажми на план — бот выдачи откроется с этим планом 👇", ""]'),
    # 6. воркер самосовершенствования
    ('def _loop_guard():',
     '''def _sim_interval_h():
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


def _loop_guard():'''),
    # 7. ветка автопилота
    ('''                    if now - _auto.get("pdfheal", 0.0) >= 6 * 3600:
                        _auto["pdfheal"] = now
                        threading.Thread(target=_bg, args=(_pdf_selfheal,), daemon=True).start()''',
     '''                    if now - _auto.get("pdfheal", 0.0) >= 6 * 3600:
                        _auto["pdfheal"] = now
                        threading.Thread(target=_bg, args=(_pdf_selfheal,), daemon=True).start()
                    # v19.6.0: САМОСОВЕРШЕНСТВО — нейросети улучшают работников
                    # и проект (правки только из белого списка параметров)
                    if now - _auto.get("selfimp", 0.0) >= _sim_interval_h() * 3600:
                        _auto["selfimp"] = now
                        threading.Thread(target=_bg, args=(_selfimprove_cycle,),
                                         daemon=True).start()'''),
]

PUB_EDITS = [
    ('''def bot_username() -> str:
    """Юзернейм бота (кэшируется) — для ссылок вида t.me/бот?start=pay_N."""
    global _BOT_USERNAME
    if not _BOT_USERNAME:
        try:
            _BOT_USERNAME = ((db.get_setting("shop_username") or "").strip()  # v19.5.3
                         or _tg("getMe").get("username", ""))
        except Exception:  # noqa: BLE001
            return ""
    return _BOT_USERNAME


_BOT_USERNAME = ""


def bot_shop_url(deep: str = "") -> str:
    """v19.5.4: адрес бот-магазина для кнопок поста."""
    un = ((db.get_setting("shop_username") or "").strip()) or bot_username()
    return f"https://t.me/{un}" + (f"?start={deep}" if deep else "")


def post_kb(p: dict) -> dict:
    """v19.5.4: inline-кнопки под постом товара в канале: Купить (deep link
    магазина), похожие планы и весь каталог."""
    base = bot_shop_url()
    return {"inline_keyboard": [
        [{"text": f"🛒 Купить — {float(p.get('price_rub') or 0):.0f} ₽",
          "url": bot_shop_url(f"buy_{p['id']}")}],
        [{"text": "📂 Похожие планы", "url": bot_shop_url("vit")},
         {"text": "🏪 Весь каталог", "url": base}],
    ]}''',
     '''def bot_username() -> str:
    """Юзернейм бота (кэшируется) — для ссылок вида t.me/бот?start=pay_N.
    v19.6.0: бот сменил адрес на @www5xxx_mk_75_bot — старый @www5xxx_mk_bot
    в Telegram мёртв («Удалённый аккаунт»). Приоритет: живой getMe."""
    global _BOT_USERNAME
    if not _BOT_USERNAME:
        un = ""
        try:  # живой адрес бота — самый надёжный источник
            me = _tg("getMe") or {}
            un = (me.get("result") or me).get("username", "")
        except Exception:  # noqa: BLE001
            un = ""
        if not un:
            try:
                un = (db.get_setting("shop_username") or "").strip()  # v19.5.3
            except Exception:  # noqa: BLE001
                un = ""
        _BOT_USERNAME = un or "www5xxx_mk_75_bot"
    return _BOT_USERNAME


_BOT_USERNAME = ""


def bot_shop_url(deep: str = "") -> str:
    """v19.6.0: адрес бота выдачи планов для кнопок поста (живой: 75_bot)."""
    un = bot_username()
    return f"https://t.me/{un}" + (f"?start={deep}" if deep else "")


def channel_catalog_url() -> str:
    """v19.6.0: ссылка на пост-каталог ВНУТРИ канала (закреплённый пост)."""
    ch = (db.get_setting("tg_channel") or "@poleznye_gaidy")
    ch = str(ch).strip().lstrip("@").split("/")[-1]
    try:
        mid = int(db.get_setting("catpost_msg_id") or 0)
    except Exception:  # noqa: BLE001
        mid = 0
    return f"https://t.me/{ch}/{mid}" if mid else f"https://t.me/{ch}"


def pay_alert_text(p: dict) -> str:
    """v19.6.0: короткая оплата-подсказка для кнопки «Купить» (popup ≤200 знаков).
    Покупка происходит ПРЯМО В КАНАЛЕ: реквизиты под рукой, бот — только выдача."""
    card = re.sub(r"\\D", "", str(db.get_setting("pay_card_number") or ""))
    card = " ".join(card[i:i + 4] for i in range(0, len(card), 4)) if card else "—"
    snd = db.get_setting("pay_sbp_phone") or "—"
    rcv = (db.get_setting("pay_receiver_name") or "").strip()
    return (f"💳 {float(p.get('price_rub') or 0):.0f} ₽ — оплата из канала: "
            f"СБП {snd} или Тинькофф {card} ({rcv}), коммент. GS{p['id']}. "
            f"Оплатили — жми «📁 Получить файл» 👇")


def post_kb(p: dict) -> dict:
    """v19.6.0: кнопки поста товара — покупка НА СТРАНИЦЕ КАНАЛА.
    «🛒 Купить» — popup с реквизитами прямо в канале (без перехода в бот);
    «📁 Получить файл» — бот выдачи (единственная точка входа в бот);
    «📂 Похожие планы» — пост перестраивается в подборку раздела;
    «🏪 Весь каталог» — закреплённый пост-каталог этого же канала."""
    return {"inline_keyboard": [
        [{"text": f"🛒 Купить — {float(p.get('price_rub') or 0):.0f} ₽",
          "callback_data": f"pbuy:{p['id']}"},
         {"text": "📁 Получить файл", "url": bot_shop_url(f"buy_{p['id']}")}],
        [{"text": "📂 Похожие планы", "callback_data": f"psim:{p['id']}"},
         {"text": "🏪 Весь каталог", "url": channel_catalog_url()}],
    ]}'''),
    ('''    if manual:
        bot_un = bot_username()
        post += (f"\\n\\n💰 <b>Цена: {p['price_rub']:.0f} ₽</b>\\n\\n"
                 "<b>Как получить файл:</b>\\n" + manual_requisites_block() +
                 "\\n\\n1) Переведите сумму по реквизитам выше.\\n"
                 "2) Нажмите ссылку «Получить файл» ниже — откроется бот в Telegram, "
                 "в нём кнопку «✅ Я оплатил».\\n"
                 "3) После подтверждения продавца файл придёт вам автоматически.")''',
     '''    if manual:
        bot_un = bot_username()
        post += (f"\\n\\n💰 <b>Цена: {p['price_rub']:.0f} ₽</b>\\n\\n"
                 "<b>Как получить файл (всё в этом канале):</b>\\n" + manual_requisites_block() +
                 "\\n\\n1) Переведите сумму по реквизитам выше (кнопка «🛒 Купить» покажет их "
                 "одним нажатием, не уводя из канала).\\n"
                 "2) Нажмите кнопку «📁 Получить файл» — откроется бот выдачи, "
                 "в нём кнопку «✅ Я оплатил».\\n"
                 "3) После подтверждения продавца файл придёт вам автоматически.")'''),
    ('    if db.get_setting("posts_kb_fix_done"):   # v19.5.4: разовые кнопки постов',
     '    if db.get_setting("posts_kb_fix_done_196"):   # v19.6.0: переобновление кнопок'),
    ('''    db.set_setting("posts_kb_fix_done", "1")
    db.log(AGENT, f"ОБНОВЛЕНИЕ ПОСТОВ ЗАВЕРШЕНО: исправлено {ok}, пропущено {skipped} "
                  f"(у товара нет метки поста), ошибок {fail}. Теперь «Получить файл» во всех "
                  "постах канала — полной ссылкой, она не теряется при копировании в MAX.")
    return ok''',
     '''    db.set_setting("posts_kb_fix_done_196", "1")
    db.log(AGENT, f"ОБНОВЛЕНИЕ ПОСТОВ ЗАВЕРШЕНО (v19.6.0): исправлено {ok}, пропущено {skipped}, "
                  f"ошибок {fail}. Кнопки теперь: «🛒 Купить» — оплата прямо в канале, "
                  "«📁 Получить файл» — бот выдачи, «Похожие планы» и «Каталог» — внутри канала.")
    return ok'''),
]

if __name__ == '__main__':
    relay_src = open(CLEAN_RELAY, encoding='utf-8').read()
    pub_src = open(CLEAN_PUB, encoding='utf-8').read()
    apply(relay_src, RELAY_EDITS, 'relay_standalone.py')
    apply(pub_src, PUB_EDITS, 'publisher.py')
