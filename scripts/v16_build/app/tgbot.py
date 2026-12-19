# -*- coding: utf-8 -*-
"""ТРОЙКА · Пульт в Telegram. Управление агентом личными сообщениями боту:
/статус, запуск этапов, пауза, продукты, отчёты, вставка ключей.
Первый, кто напишет боту /start в личку, становится администратором (если ID ещё не задан)."""
import threading
import uuid

import requests

import db
import publisher

AGENT = "Пульт"

MENU_TEXT = (
    "🕹 <b>Пульт агента «Тройка»</b>\n\n"
    "/status — что происходит (статус, деньги, ключи)\n"
    "/run — запустить этап (кнопками)\n"
    "/pause — пауза конвейера\n"
    "/resume — продолжить работу\n"
    "/products — витрина продуктов\n"
    "/report — последние действия агента\n\n"
    "<b>Оплата (по вашим реквизитам):</b>\n"
    "/setphone +79001234567 — телефон СБП (главный способ)\n"
    "/setholder Иван Иванович — имя получателя платежа\n"
    "/setcard 2200700123456789 — карта Тинькофф (запасной)\n"
    "/setbank Тинькофф — банк карты\n"
    "/pay — показать текущие реквизиты\n\n"
    "<b>Прочие ключи:</b>\n"
    "/setllm КЛЮЧ — ключ GLM (platform.z.ai)\n"
    "/setchannel @канал — канал продаж\n"
    "/mockon /mockoff — песочница вкл/выкл\n\n"
    "Покупатель: жмёт «Получить файл» в посте → переводит деньги → «✅ Я оплатил» →\n"
    "вам приходит заявка «Подтвердить ✓ / Отклонить ✗» → файл уходит сам."
)

STAGE_NAMES = {"scout": "🔍 Скаут", "factory": "🏭 Фабрика", "manager": "🧐 Менеджер",
               "publisher": "🚀 Публикатор", "accountant": "💰 Касса"}


def start():
    t = threading.Thread(target=_loop, daemon=True, name="troika-tgbot")
    t.start()
    return t


# ---------------- основной цикл ----------------
def _loop():
    offset = 0
    while True:
        if not db.get_setting("tg_bot_token"):
            import time
            time.sleep(30)
            continue
        try:
            token = db.get_setting("tg_bot_token")
            r = requests.get(f"https://api.telegram.org/bot{token}/getUpdates",
                             params={"timeout": 25, "offset": offset,
                                     "allowed_updates": '["message","callback_query",'
                                                        '"channel_post","edited_channel_post"]'},
                             timeout=35)
            data = r.json()
            if not data.get("ok"):
                db.log(AGENT, f"Telegram API: {str(data.get('description'))[:140]} — пауза 60 с.", "warn")
                import time
                time.sleep(60)
                continue
            for upd in data.get("result", []):
                offset = upd["update_id"] + 1
                try:
                    _route(upd)
                except Exception as e:  # noqa: BLE001 — пульт не должен падать
                    db.log(AGENT, f"Ошибка обработки обновления: {str(e)[:160]}", "warn")
        except Exception as e:  # noqa: BLE001
            db.log(AGENT, f"Пульт: связь с Telegram оборвалась ({str(e)[:140]}). Пауза 30 с.", "warn")
            import time
            time.sleep(30)


def _route(upd: dict):
    if "callback_query" in upd:
        q = upd["callback_query"]
        msg = q.get("message") or {}
        chat_id = msg.get("chat", {}).get("id")
        _answer_callback(q["id"])
        if chat_id:
            _handle_callback(chat_id, msg.get("message_id"), q.get("data", ""), q.get("from") or {})
        return
    # v15: посты канала (команды #relay …, фото с подписью #relay IMG …)
    # передаём релею — раньше фильтр allowed_updates их вообще не доставлял
    cp = upd.get("channel_post") or upd.get("edited_channel_post") or {}
    if cp:
        _relay_channel_post(cp)
        return
    msg = upd.get("message") or {}
    chat = msg.get("chat") or {}
    chat_id, chat_type, text = chat.get("id"), chat.get("type", ""), (msg.get("text") or "").strip()
    if not chat_id or not text:
        return
    if chat_type == "private":
        _handle_private(chat_id, text)
    # сообщения в группах/каналах не трогаем


def _relay_channel_post(cp: dict):
    """v15: мост канал → релей. Команды #relay выполняются в фоновых потоках
    самого релея, поэтому цикл пульта не блокируется."""
    text = (cp.get("text") or cp.get("caption") or "").strip()
    photo_bytes = None
    ph = (cp.get("photo") or [None])[-1]
    if ph:
        try:
            token = db.get_setting("tg_bot_token")
            pf = requests.get(f"https://api.telegram.org/bot{token}/getFile",
                              params={"file_id": ph["file_id"]}, timeout=(8, 25)).json()
            fp = (pf.get("result") or {}).get("file_path")
            if fp:
                photo_bytes = requests.get(
                    f"https://api.telegram.org/file/bot{token}/{fp}",
                    timeout=(8, 40)).content
        except Exception:
            photo_bytes = None
    try:
        import relay_standalone
        relay_standalone._proc_channel_post(cp.get("message_id", 0), text, photo_bytes)
    except Exception as e:  # noqa: BLE001 — команда не должна валить пульт
        db.log(AGENT, f"Ошибка команды канала: {str(e)[:160]}", "warn")


# ---------------- личный чат (админ) ----------------
def _is_admin(chat_id) -> bool:
    admin = db.get_setting("admin_chat_id")
    return bool(admin) and str(chat_id) == str(admin)


def _handle_private(chat_id: int, text: str):
    if not db.get_setting("admin_chat_id"):
        db.set_setting("admin_chat_id", chat_id)
        db.log(AGENT, f"Администратор пульта назначен: Telegram ID {chat_id}.")
        _send(chat_id, "👑 Вы назначены администратором агента. Это ваш пульт управления.\n\n" + MENU_TEXT)
        return

    if not _is_admin(chat_id):
        # покупатель пришёл сам по себе
        if text.startswith("/start pay_"):
            _buyer_start(chat_id, text)
        elif text.startswith("/start buy_"):
            _buyer_manual_start(chat_id, text)
        else:
            _send(chat_id, "Это служебный бот канала: он выдаёт цифровые товары после оплаты.\n"
                           "Выберите продукт в канале, оплатите — и нажмите «Получить файл».")
        return

    # v16: команды #relay из лички админа -> релей (мост)
    if text.startswith("#relay"):
        try:
            import relay_standalone
            relay_standalone._proc_channel_post(0, text, None)
        except Exception as e:  # noqa: BLE001 — команда не должна валить пульт
            db.log(AGENT, f"Ошибка личной команды релею: {str(e)[:160]}", "warn")
        return

    parts = text.split(maxsplit=1)
    cmd = parts[0].lower().split("@")[0]
    arg = parts[1].strip() if len(parts) > 1 else ""

    if text.startswith("/start pay_"):
        _buyer_start(chat_id, text)
    elif text.startswith("/start buy_"):
        _buyer_manual_start(chat_id, text)
    elif cmd in ("/start", "/help", "/menu"):
        _send(chat_id, MENU_TEXT)
    elif cmd == "/status":
        _send(chat_id, _status_text())
    elif cmd == "/run":
        _send_menu_run(chat_id)
    elif cmd == "/pause":
        _do_pause(chat_id, True)
    elif cmd == "/resume":
        _do_pause(chat_id, False)
    elif cmd == "/products":
        _send(chat_id, _products_text())
    elif cmd == "/report":
        _send(chat_id, _report_text())
    elif cmd == "/setllm":
        _set_key(chat_id, arg, "llm_api_key", "ключ GLM", example="/setllm sk-abc123...", after="mockoff")
    elif cmd == "/setchannel":
        if arg:
            db.set_setting("tg_channel", arg)
            _ok(chat_id, f"Канал продаж: {arg}. Убедитесь, что бот — администратор канала.")
        else:
            _send(chat_id, "Формат: /setchannel @имя_канала")
    elif cmd == "/setpd":
        if arg:
            dom = arg.strip().replace("https://", "").replace("http://", "").rstrip("/")
            db.set_setting("prodamus_domain", dom)
            _ok(chat_id, f"Домен платёжной формы Prodamus принят: {dom}\n"
                         "Осталось: /setpdsecret КЛЮЧ (секретный ключ из личного кабинета).")
        else:
            _send(chat_id, "Формат: /setpd moishop.payform.ru\n"
                           "Домен ищите в личном кабинете Prodamus → Настройки (адрес вашей платёжной страницы).")
    elif cmd == "/setpdsecret":
        _set_key(chat_id, arg, "prodamus_secret", "секретный ключ Prodamus", example="/setpdsecret abc123...")
    elif cmd == "/setshop":
        if arg:
            db.set_setting("yookassa_shop_id", arg)
            _ok(chat_id, f"shopId ЮKassa принят: {arg}")
        else:
            _send(chat_id, "Формат: /setshop 123456")
    elif cmd == "/setsecret":
        _set_key(chat_id, arg, "yookassa_secret_key", "секретный ключ ЮKassa", example="/setsecret live_abc123...")
    elif cmd == "/setphone":
        if arg in ("0", "нет", "удалить", "убрать"):
            db.set_setting("pay_sbp_phone", "")
            _ok(chat_id, "Телефон СБП убран — он больше не показывается покупателям.")
        elif arg:
            db.set_setting("pay_sbp_phone", arg)
            _ok(chat_id, f"Телефон СБП принят: {arg} — главный способ оплаты.\n"
                         "Дополнительно: /setholder Иван Иванович — имя получателя.")
        else:
            _send(chat_id, "Формат: /setphone +79001234567 (убрать: /setphone 0)")
    elif cmd == "/setholder":
        if arg:
            db.set_setting("pay_receiver_name", arg)
            _ok(chat_id, f"Имя получателя платежа: {arg}")
        else:
            _send(chat_id, "Формат: /setholder Иван Иванович")
    elif cmd == "/setcard":
        if arg in ("0", "нет", "удалить", "убрать"):
            db.set_setting("pay_card_number", "")
            _ok(chat_id, "Карта убрана — она больше не показывается покупателям.")
        elif arg:
            db.set_setting("pay_card_number", arg)
            _ok(chat_id, "Номер карты принят — запасной способ оплаты.\n"
                         "Дополнительно: /setbank Тинькофф и /setholder Иван Иванович.")
        else:
            _send(chat_id, "Формат: /setcard 2200700123456789 (убрать: /setcard 0)")
    elif cmd == "/setbank":
        if arg:
            db.set_setting("pay_card_bank", arg)
            _ok(chat_id, f"Банк карты: {arg}")
        else:
            _send(chat_id, "Формат: /setbank Тинькофф")
    elif cmd == "/pay":
        req = publisher.manual_requisites_block()
        state = "✅ оплата настроена" if publisher.pay_ready() else "❌ реквизиты не заданы"
        _send(chat_id, "💳 <b>Реквизиты оплаты</b>\n\n" + (req or "Пока пусто.") + f"\n\nСтатус: {state}")
    elif cmd == "/mockon":
        db.set_setting("mock_mode", "1")
        _ok(chat_id, "Песочница включена — агент работает на демо-данных.")
    elif cmd == "/mockoff":
        db.set_setting("mock_mode", "0")
        _ok(chat_id, "Песочница выключена — агент работает по-настоящему.")
    else:
        _send(chat_id, "Не понял команду. Вот что умею:\n\n" + MENU_TEXT)


def _buyer_start(chat_id: int, text: str):
    """Покупатель нажал «Запустить бота» с payload pay_<product_id>."""
    import accountant  # noqa: PLC0415
    payload = text.split(maxsplit=1)[1].strip() if " " in text else ""
    if not payload.startswith("pay_"):
        _send(chat_id, "Привет! Я выдаю файлы после оплаты. Выберите продукт в нашем канале, "
                       "оплатите по ссылке — и после оплаты нажмите «Запустить бота».")
        return
    product_id = payload[4:]
    sales = [s for s in db.sales() if str(s["product_id"]) == product_id]
    latest = sales[0] if sales else None
    if latest and latest["status"] == "succeeded":
        db.set_setting(f"delivery_chat_{latest['payment_id']}", chat_id)
        if accountant.try_deliver(latest):
            return
        _send(chat_id, "Оплата найдена, но файл временно не отправился — повторите через минуту.")
    elif latest:
        _send(chat_id, "Вижу вас! Платёж пока не прошёл. Если уже оплатили — подождите 1-2 минуты "
                       "и снова нажмите «Запустить бота».")
    else:
        _send(chat_id, "Платёж по этой ссылке не найден. Напишите, пожалуйста, в канал — разберёмся.")


# ---------------- покупатель · ручная оплата по реквизитам ----------------
def _buyer_manual_start(chat_id: int, text: str):
    """Покупатель открыл бота по кнопке «Получить файл» (payload buy_<id>) — ручная оплата."""
    import accountant  # noqa: PLC0415
    payload = text.split(maxsplit=1)[1].strip() if " " in text else ""
    if not payload.startswith("buy_"):
        _send(chat_id, "Привет! Я выдаю файлы после оплаты. Выберите продукт в канале "
                       "и нажмите «Получить файл» под постом.")
        return
    try:
        product_id = int(payload[4:])
    except ValueError:
        _send(chat_id, "Ссылка повреждена — выберите продукт в канале ещё раз.")
        return
    p = db.product_by_id(product_id)
    if not p or p["status"] not in ("published", "approved"):
        _send(chat_id, "Этот продукт сейчас не в продаже — посмотрите витрину в канале.")
        return
    if not p.get("file_path"):
        _send(chat_id, "Файл ещё готовится — загляните через пару минут.")
        return
    # покупатель уже получал этот продукт — просто выдам файл ещё раз
    for s in db.sales():
        if (s["product_id"] == product_id and s["status"] == "succeeded"
                and str(db.get_setting(f"buyer_chat_{s['payment_id']}", "")) == str(chat_id)):
            db.set_setting(f"delivery_chat_{s['payment_id']}", chat_id)
            if accountant.try_deliver(s):
                return
    # незакрытая заявка этого покупателя на этот продукт — продолжим её
    sale = None
    for s in db.sales():
        if (s["product_id"] == product_id and s["status"] == "pending"
                and str(db.get_setting(f"buyer_chat_{s['payment_id']}", "")) == str(chat_id)):
            sale = s
            break
    if sale is None:
        payment_id = f"m{product_id}-{uuid.uuid4().hex[:8]}"
        db.add_sale(product_id, payment_id, float(p["price_rub"]))
        db.set_setting(f"buyer_chat_{payment_id}", chat_id)
        db.set_setting(f"delivery_chat_{payment_id}", chat_id)
        sale = [s for s in db.sales() if s["payment_id"] == payment_id][0]
    kb = {"inline_keyboard": [[{"text": "✅ Я оплатил", "callback_data": f"paid:{sale['payment_id']}"}]]}
    _send(chat_id,
          f"🛍 <b>{p['title']}</b>\n💰 Цена: <b>{p['price_rub']:.0f} ₽</b>\n\n"
          f"Оплатите удобным способом:\n\n{publisher.manual_requisites_block()}\n\n"
          "<b>Важно:</b> после перевода обязательно нажмите кнопку ниже — "
          "по ней я передам продавцу, что оплатили именно вы.",
          kb)


def _buyer_declared_payment(chat_id: int, payment_id: str, user: dict):
    """Покупатель нажал «✅ Я оплатил» — передаю заявку администратору."""
    sales = [s for s in db.sales() if s["payment_id"] == payment_id]
    if not sales:
        _send(chat_id, "Заявка не найдена — откройте бота заново по ссылке из канала.")
        return
    s = sales[0]
    if str(db.get_setting(f"buyer_chat_{payment_id}", "")) not in ("", str(chat_id)):
        _send(chat_id, "Эта кнопка принадлежит другому чату.")
        return
    if s["status"] == "succeeded":
        _send(chat_id, "Эта покупка уже подтверждена — файл отправлен выше 📦")
        return
    if s["status"] != "pending":
        _send(chat_id, "Эта заявка закрыта. Откройте бота заново по ссылке из канала.")
        return
    if db.get_setting(f"declared_{payment_id}") == "1":
        _send(chat_id, "Заявка уже у продавца на проверке — ожидайте 🕒")
        return
    db.set_setting(f"declared_{payment_id}", "1")
    p = db.product_by_id(s["product_id"]) or {}
    uname = ("@" + user["username"]) if user.get("username") else ""
    who = f"{user.get('first_name', '')} {user.get('last_name', '')}".strip()
    buyer = (who + (" " + uname if uname else "") + f" (ID {chat_id})").strip()
    kb = {"inline_keyboard": [[
        {"text": "✅ Подтвердить — отправить файл", "callback_data": f"mok:{payment_id}"},
        {"text": "❌ Отклонить", "callback_data": f"mno:{payment_id}"},
    ]]}
    _send(chat_id, "Спасибо! Передал продавцу — как только он подтвердит перевод, "
                   "файл придёт сюда автоматически. Обычно это пара минут 🕒")
    admin = db.get_setting("admin_chat_id")
    if not admin:
        db.log(AGENT, f"Покупатель {buyer} заявил оплату «{p.get('title', '?')}» "
                      "— но admin_chat_id не задан, некому подтвердить.", "warn")
        return
    _send(int(admin),
          f"🛎 <b>Заявка на покупку</b>\n\n"
          f"Товар: «{p.get('title', '?')}»\n"
          f"Сумма: <b>{s['amount']:.0f} ₽</b>\n"
          f"Покупатель: {buyer}\n\n"
          "Проверьте перевод в приложении банка и решите:", kb)


def _admin_confirm(chat_id: int, msg_id, payment_id: str):
    import accountant  # noqa: PLC0415
    res = accountant.manual_confirm(payment_id)
    if not res.get("found"):
        _ok(chat_id, "Заявка не найдена — возможно, уже обработана.")
        return
    _remove_kb(chat_id, msg_id)
    if res.get("delivered"):
        _ok(chat_id, "✅ Подтверждено — файл отправлен покупателю. Деньги уже на вашей карте/телефоне.")
    else:
        _ok(chat_id, "✅ Подтверждено. Файл не ушёл автоматически — покупатель получит его, "
                     "как только снова откроет бота по ссылке из канала.")


def _admin_reject(chat_id: int, msg_id, payment_id: str):
    import accountant  # noqa: PLC0415
    accountant.manual_reject(payment_id)
    _remove_kb(chat_id, msg_id)
    buyer = db.get_setting(f"buyer_chat_{payment_id}", "")
    if buyer:
        _send(int(buyer), "Продавец не нашёл ваш перевод. Если вы уже платили — напишите "
                          "продавцу лично или повторите: откройте ссылку «Получить файл» "
                          "из канала и ещё раз нажмите «✅ Я оплатил».")
    _ok(chat_id, "Заявка отклонена — покупателю отправлено уведомление.")


def _remove_kb(chat_id: int, msg_id):
    """Убирает кнопки с обработанного сообщения (чтобы не нажать дважды)."""
    if not msg_id:
        return
    try:
        token = db.get_setting("tg_bot_token")
        requests.post(f"https://api.telegram.org/bot{token}/editMessageReplyMarkup",
                      json={"chat_id": chat_id, "message_id": msg_id}, timeout=15)
    except Exception:  # noqa: BLE001
        pass


# ---------------- команды ----------------
def _set_key(chat_id: int, arg: str, key: str, title: str, example: str, after: str = ""):
    if not arg:
        _send(chat_id, f"Отправьте ключ в одном сообщении.\nНапример: {example}")
        return
    db.set_setting(key, arg)
    db.log(AGENT, f"Через пульт установлен {title}.")
    msg = f"✅ {title.capitalize()} принят и сохранён."
    if after == "mockoff":
        db.set_setting("mock_mode", "0")
        msg += "\n🧪 Песочница выключена — агент работает по-настоящему."
    _ok(chat_id, msg)
    if after == "mockoff":
        import scheduler  # noqa: PLC0415
        scheduler.run_stage("scout")


def _do_pause(chat_id: int, paused: bool):
    import scheduler  # noqa: PLC0415
    scheduler.set_paused(paused)
    _send(chat_id, "⏸ Конвейер на паузе. Продажи и выдача файлов продолжают работать."
          if paused else "▶️ Конвейер запущен — агент снова ищет и создаёт продукты.")


def _status_text() -> str:
    import scheduler  # noqa: PLC0415
    st = db.stats()
    sch = scheduler.status()
    mode = "🧪 песочница" if db.flag("mock_mode") else "🟢 боевой"
    stage = f"⚙️ сейчас работает: {STAGE_NAMES.get(sch['running_stage'], sch['running_stage'])}" if sch["running_stage"] else ("⏸ пауза" if sch["paused"] else "✅ конвейер активен")
    pay = publisher.pay_provider()
    pay_name = {"manual": "по реквизитам (СБП/карта)", "prodamus": "Prodamus",
                "yookassa": "ЮKassa"}.get(pay, "")
    checks = [
        ("Ключ GLM", db.get_setting("llm_api_key")),
        ("Канал", db.get_setting("tg_channel")),
        ("Оплата", pay_name),
    ]
    checklist = "\n".join(f"{'✅' if v else '❌'} {n}" + (f": {v}" if n == "Оплата" and v else "")
                          for n, v in checks)
    return (
        f"📊 <b>Статус агента</b> — {mode}\n{stage}\n\n"
        f"Возможностей: <b>{st['opportunities']}</b>\n"
        f"Продуктов: <b>{st['products']}</b> (из них в продаже: <b>{st['published']}</b>)\n"
        f"Продаж: <b>{st['sales']}</b> на <b>{st['revenue']:.0f} ₽</b>\n"
        f"Ожидают оплаты: <b>{st['pending_payments']}</b>\n\n"
        f"<b>Подключение:</b>\n{checklist}\n\n"
        "Команды: /run /pause /resume /products /report"
    )


def _products_text() -> str:
    icons = {"draft": "🟡", "refining": "🛠", "approved": "🟢", "published": "💰", "rejected": "🔴"}
    rows = []
    for p in db.products()[:8]:
        icon = icons.get(p["status"], "⚪️")
        score = f", качество {p['quality_score']}/100" if p["quality_score"] else ""
        rows.append(f"{icon} №{p['id']} {p['title'][:60]}… — {p['price_rub']:.0f} ₽{score}")
    return "🛍 <b>Витрина</b>\n\n" + ("\n".join(rows) if rows else "Пока пусто. Запустите /run → Скаут.")


def _report_text() -> str:
    lines = []
    for j in db.journal(14)[::-1]:
        lines.append(f"{j['ts'][11:16]} [{j['agent']}] {j['message'][:90]}")
    return "🗒 <b>Последние действия</b>\n\n" + ("\n".join(lines) if lines else "Журнал пуст.")


# ---------------- клавиатуры ----------------
def _send_menu_run(chat_id: int):
    kb = {"inline_keyboard": [
        [{"text": n, "callback_data": f"run:{s}"}] for s, n in STAGE_NAMES.items()
    ] + [{"text": "🔄 Полный цикл (Скаут→Касса)", "callback_data": "run:cycle"}]}
    _send(chat_id, "Что запустить?", kb)


def _handle_callback(chat_id: int, msg_id, data: str, user: dict = None):
    user = user or {}
    if data.startswith("paid:"):
        _buyer_declared_payment(chat_id, data[5:], user)
        return
    if not _is_admin(chat_id):
        return
    if data.startswith("mok:"):
        _admin_confirm(chat_id, msg_id, data[4:])
    elif data.startswith("mno:"):
        _admin_reject(chat_id, msg_id, data[4:])
    elif data.startswith("run:"):
        stage = data[4:]
        import scheduler  # noqa: PLC0415
        if stage == "cycle":
            for s in ("scout", "factory", "manager", "publisher", "accountant"):
                scheduler.run_stage(s)
            _ok(chat_id, "🔄 Полный цикл запущен — смотрите /report через пару минут.")
        elif stage in STAGE_NAMES:
            scheduler.run_stage(stage)
            _ok(chat_id, f"{STAGE_NAMES[stage]} запущен.")


# ---------------- отправка ----------------
def _send(chat_id: int, text: str, kb: dict = None):
    try:
        token = db.get_setting("tg_bot_token")
        payload = {"chat_id": chat_id, "text": text[:4000], "parse_mode": "HTML",
                   "disable_web_page_preview": True}
        if kb:
            payload["reply_markup"] = kb
        requests.post(f"https://api.telegram.org/bot{token}/sendMessage", json=payload, timeout=30)
    except Exception as e:  # noqa: BLE001
        db.log(AGENT, f"Не отправил сообщение: {str(e)[:120]}", "warn")


def _ok(chat_id: int, text: str):
    _send(chat_id, text)


def _answer_callback(query_id: str):
    try:
        token = db.get_setting("tg_bot_token")
        requests.post(f"https://api.telegram.org/bot{token}/answerCallbackQuery",
                      json={"callback_query_id": query_id}, timeout=15)
    except Exception:  # noqa: BLE001
        pass
