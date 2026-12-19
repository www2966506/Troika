# -*- coding: utf-8 -*-
"""ТРОЙКА · Пульт в Telegram. Управление агентом личными сообщениями боту:
/статус, запуск этапов, пауза, продукты, отчёты, вставка ключей.
Первый, кто напишет боту /start в личку, становится администратором (если ID ещё не задан)."""
import threading
import uuid

import requests

import db
import publisher
import tgnet

AGENT = "Пульт"

MENU_TEXT = (
    "🕹 <b>Пульт агента «Тройка»</b>\n\n"
    "/status — что происходит (статус, деньги, ключи)\n"
    "/run — запустить этап (кнопками)\n"
    "/pause — пауза конвейера\n"
    "/resume — продолжить работу\n"
    "/products — витрина продуктов\n"
    "/report — последние действия агента\n\n"
    "<b>Подключение ключей:</b>\n"
    "/setllm КЛЮЧ — ключ GLM (platform.z.ai)\n"
    "/setchannel @канал — канал продаж\n"
    "/setpd домен — платёжная форма Prodamus\n"
    "/setpdsecret КЛЮЧ — секретный ключ Prodamus\n"
    "/setshop ID — shopId ЮKassa (альтернатива)\n"
    "/setsecret КЛЮЧ — секретный ключ ЮKassa\n"
    "/setmode card — приём оплаты переводом на карту (без платёжки)\n"
    "/setmode prodamus — вернуть оплату через Prodamus\n"
    "/setcard НОМЕР | Имя | Банк [| БИК | Корсчёт] — реквизиты оплаты (включает режим card)\n"
    "/setphone ТЕЛЕФОН — оплата переводом по номеру телефона (СБП)\n"
    "/mockon /mockoff — песочница вкл/выкл\n\n"
    "Prodamus/ЮKassa: покупатель после оплаты жмёт «Запустить бота» — файл уходит сам.\n"
    "Перевод на карту: покупатель жмёт «Купить», потом «Я оплатил», вы подтверждаете — файл уходит сам."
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
    fail_streak = 0
    last_fail_log = 0.0
    while True:
        if not db.get_setting("tg_bot_token"):
            import time
            time.sleep(30)
            continue
        ok = True
        try:
            token = db.get_setting("tg_bot_token")
            r = tgnet.session().get(
                f"https://api.telegram.org/bot{token}/getUpdates",
                params={"timeout": 25, "offset": offset,
                        "allowed_updates": '["message","callback_query"]'},
                timeout=(8, 35))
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
            ok = False
            import time
            fail_streak += 1
            now = time.time()
            # не засоряем журнал: первый сбой и далее не чаще раза в 15 минут
            if fail_streak == 1 or now - last_fail_log > 900:
                db.log(AGENT, f"Пульт: связь с Telegram нестабильна ({str(e)[:110]}). "
                              f"Сбоев подряд: {fail_streak} — продолжаю пробовать.", "warn")
                last_fail_log = now
            time.sleep(8)
        if ok:
            fail_streak = 0


def _route(upd: dict):
    if "callback_query" in upd:
        q = upd["callback_query"]
        chat_id = (q.get("message") or {}).get("chat", {}).get("id")
        _answer_callback(q["id"])
        if chat_id:
            _handle_callback(chat_id, q.get("data", ""))
        return
    msg = upd.get("message") or {}
    chat = msg.get("chat") or {}
    chat_id, chat_type, text = chat.get("id"), chat.get("type", ""), (msg.get("text") or "").strip()
    if not chat_id or not text:
        return
    if chat_type == "private":
        _handle_private(chat_id, text)
    # сообщения в группах/каналах не трогаем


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
            _buyer_buy(chat_id, text.split(maxsplit=1)[1].strip()[4:])
        else:
            _send(chat_id, "Это бот канала: он принимает заказы и выдаёт файлы после подтверждения оплаты.\n"
                           "Выберите материал в канале и нажмите «Купить».")
        return

    parts = text.split(maxsplit=1)
    cmd = parts[0].lower().split("@")[0]
    arg = parts[1].strip() if len(parts) > 1 else ""

    if text.startswith("/start pay_"):
        _buyer_start(chat_id, text)
    elif text.startswith("/start buy_"):
        _buyer_buy(chat_id, text.split(maxsplit=1)[1].strip()[4:])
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
    elif cmd == "/setmode":
        mode = arg.strip().lower()
        if mode in ("card", "карта", "картой", "карту"):
            if not (db.get_setting("pay_card_number") or "").strip():
                _send(chat_id, "Сначала задайте реквизиты: /setcard НОМЕР | Имя | Банк")
            else:
                db.set_setting("payment_provider", "card")
                _ok(chat_id, "💳 Режим оплаты: перевод на карту. Покупатель жмёт «Купить» — бот даёт реквизиты "
                             "и код заказа, вы подтверждаете поступление кнопкой — файл уходит сам.")
        elif mode in ("prodamus", "продамус"):
            db.set_setting("payment_provider", "prodamus")
            _ok(chat_id, "🔗 Режим оплаты: Prodamus (нужны /setpd и /setpdsecret).")
        else:
            _send(chat_id, "Формат: /setmode card — перевод на карту, /setmode prodamus — платёжка Prodamus.")
    elif cmd == "/setcard":
        if not arg:
            _send(chat_id, "Формат: /setcard НОМЕР | Имя владельца | Банк [| БИК | Корсчёт]\n"
                           "Подходит номер карты или счёта. БИК и корсчёт — если принимаете перевод по реквизитам счёта.\n"
                           "Пример: /setcard 30232810100000000004 | Иван И. | АО ТБанк | 044525974 | 30101810145250000974")
        else:
            bits = [x.strip() for x in arg.split("|")]
            card_num = bits[0].replace(" ", "") if bits else ""
            if not card_num.isdigit() or len(card_num) < 12:
                _send(chat_id, "Номер карты/счёта выглядит странно. Формат: /setcard НОМЕР | Имя | Банк [| БИК | Корсчёт]")
            else:
                db.set_setting("pay_card_number", card_num)
                if len(bits) > 1 and bits[1]:
                    db.set_setting("pay_card_holder", bits[1])
                if len(bits) > 2 and bits[2]:
                    db.set_setting("pay_card_bank", bits[2])
                bik = bits[3].replace(" ", "") if len(bits) > 3 else ""
                corr = bits[4].replace(" ", "") if len(bits) > 4 else ""
                db.set_setting("pay_card_bik", bik if bik.isdigit() else "")
                db.set_setting("pay_card_corr", corr if corr.isdigit() else "")
                db.set_setting("payment_provider", "card")
                holder = (db.get_setting("pay_card_holder") or "—")
                bank = (db.get_setting("pay_card_bank") or "—")
                extra = f", БИК {bik}" if bik else ""
                _ok(chat_id, f"💳 Реквизиты приняты: номер …{card_num[-4:]}, получатель: {holder}, банк: {bank}{extra}.\n"
                             "Режим оплаты: перевод. Проверьте: /status")
    elif cmd == "/setphone":
        if not arg:
            cur = db.get_setting("pay_phone")
            _send(chat_id, "Формат: /setphone 8+7 953 ***-**-05\n"
                           "Телефон, привязанный к вашей карте/счёту: покупатели смогут переводить деньги "
                           "по нему через СБП — это проще, чем по реквизитам.\n"
                           + (f"Сейчас задан: {cur}" if cur else "Сейчас телефон не задан."))
        else:
            digits = "".join(ch for ch in arg if ch.isdigit())
            if len(digits) == 11 and digits[0] in "78":
                norm = "+7" + digits[1:]
            elif len(digits) == 10:
                norm = "+7" + digits
            else:
                norm = ""
            if not norm:
                _send(chat_id, "Номер выглядит странно. Пришлите 11 цифр: /setphone 8+7 953 ***-**-05")
            else:
                db.set_setting("pay_phone", norm)
                _ok(chat_id, f"📱 Оплата по номеру телефона включена: {_fmt_phone(norm)}.\n"
                             "Покупатель увидит его первым способом — перевод по СБП. "
                             "Реквизиты счёта останутся запасным способом.")
    elif cmd == "/setshop":
        if arg:
            db.set_setting("yookassa_shop_id", arg)
            _ok(chat_id, f"shopId ЮKassa принят: {arg}")
        else:
            _send(chat_id, "Формат: /setshop 123456")
    elif cmd == "/setsecret":
        _set_key(chat_id, arg, "yookassa_secret_key", "секретный ключ ЮKassa", example="/setsecret live_abc123...")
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


def _fmt_num(n: str) -> str:
    """Разбивает длинный номер (карта/счёт) на группы по 4 цифры: 3023 2810 …"""
    n = (n or "").strip()
    if n.isdigit() and len(n) % 4 == 0 and len(n) > 8:
        return " ".join(n[i:i + 4] for i in range(0, len(n), 4))
    return n


def _fmt_phone(p: str) -> str:
    """Красивый вид телефона: +7 953 588-51-05."""
    d = "".join(ch for ch in (p or "") if ch.isdigit())
    if len(d) == 11 and d[0] == "8":
        d = "7" + d[1:]
    if len(d) == 11 and d[0] == "7":
        return f"+7 {d[1:4]} {d[4:7]}-{d[7:9]}-{d[9:11]}"
    return (p or "").strip()


def _buyer_buy(chat_id: int, product_id_str: str):
    """Покупатель нажал «Купить» (payload buy_<product_id>): выдаём реквизиты и код заказа."""
    try:
        pid = int(product_id_str)
    except ValueError:
        pid = 0
    p = db.product_by_id(pid) if pid else None
    if not p or p.get("status") != "published":
        _send(chat_id, "Такого материала нет в продаже — загляните в канал, там актуальные.")
        return
    card = (db.get_setting("pay_card_number") or "").strip()
    phone = (db.get_setting("pay_phone") or "").strip()
    if not card and not phone:
        _send(chat_id, "Реквизиты оплаты временно недоступны — напишите, пожалуйста, в канал, "
                       "вышлем вручную.")
        return
    holder = (db.get_setting("pay_card_holder") or "").strip()
    bank = (db.get_setting("pay_card_bank") or "").strip()
    bik = (db.get_setting("pay_card_bik") or "").strip()
    corr = (db.get_setting("pay_card_corr") or "").strip()
    payment_id = f"card-{pid}-{uuid.uuid4().hex[:8]}"
    db.add_sale(pid, payment_id, float(p["price_rub"]))
    db.set_setting(f"delivery_chat_{payment_id}", chat_id)
    code = payment_id.split("-")[-1].upper()
    by_requisites = bool(bik)
    ways = []
    if phone:
        w = "📱 <b>Способ 1 — перевод по номеру телефона (СБП):</b>\n"
        w += f"Телефон: <code>{_fmt_phone(phone)}</code>\n"
        if holder:
            w += f"Получатель: {holder}\n"
        if bank:
            w += f"Банк получателя: {bank}\n"
        w += "В приложении банка: «Перевести» → «По номеру телефона» → введите номер и сумму.\n"
        ways.append(w)
    if card:
        n = "2" if phone else "1"
        w = (f"💳 <b>Способ {n} — перевод по реквизитам счёта:</b>\n" if by_requisites
             else f"💳 <b>Способ {n} — перевод на карту:</b>\n")
        w += (f"Счёт получателя: <code>{_fmt_num(card)}</code>\n" if by_requisites
              else f"Номер карты: <code>{_fmt_num(card)}</code>\n")
        w += f"Получатель: {holder}\n" if holder else ""
        w += f"Банк получателя: {bank}\n" if bank else ""
        if by_requisites:
            w += f"БИК: {bik}\nКорр. счёт: {_fmt_num(corr)}\n"
            w += "В приложении банка выберите «Перевод по реквизитам» и скопируйте поля из списка выше.\n"
        ways.append(w)
    text = (
        f"🛍 <b>{p['title']}</b>\n"
        + (f"{p['subtitle']}\n\n" if p.get("subtitle") else "\n")
        + f"💰 Стоимость: <b>{p['price_rub']:.0f} ₽</b>\n\n"
        + "\n".join(ways)
        + f"\nКод заказа: <code>{code}</code> — можно вписать в комментарий к переводу.\n\n"
        + "После перевода нажмите кнопку ниже: я передам заказ на подтверждение, "
          "и файл придёт сюда автоматически."
    )
    kb = {"inline_keyboard": [[{"text": "✅ Я оплатил", "callback_data": f"paid:{payment_id}"}]]}
    _send(chat_id, text, kb)
    db.log(AGENT, f"Новый заказ №{code} на «{p['title'][:50]}…» ({p['price_rub']:.0f} ₽) — жду отметки об оплате.")


def _buyer_paid(chat_id: int, payment_id: str):
    """Покупатель нажал «Я оплатил» — уведомляем админа кнопками подтверждения."""
    sale = next((s for s in db.sales() if s["payment_id"] == payment_id), None)
    if not sale:
        _send(chat_id, "Заказ не найден — нажмите «Купить» в канале ещё раз.")
        return
    if str(db.get_setting(f"delivery_chat_{payment_id}")) != str(chat_id):
        return  # чужая кнопка — игнорируем
    if sale["status"] == "succeeded":
        _send(chat_id, "Этот заказ уже подтверждён — файл должен быть у вас. Если нет, напишите сюда.")
        return
    if sale["status"] != "pending":
        _send(chat_id, "Этот заказ уже обработан. Оформите новый через «Купить» в канале.")
        return
    p = db.product_by_id(sale["product_id"]) or {}
    code = payment_id.split("-")[-1].upper()
    _send(chat_id, "Спасибо! Проверяю оплату — обычно это занимает от пары минут до пары часов. "
                   "Файл придёт сюда автоматически.")
    db.log(AGENT, f"Покупатель отметил оплату заказа №{code} («{p.get('title','?')[:50]}») — жду подтверждения.")
    admin = db.get_setting("admin_chat_id")
    if not admin:
        return
    kb = {"inline_keyboard": [[
        {"text": "✅ Подтвердить", "callback_data": f"ok:{payment_id}"},
        {"text": "✖️ Отклонить", "callback_data": f"no:{payment_id}"},
    ]]}
    _send(int(admin), f"🧾 <b>Заказ на проверку</b>\n"
                      f"Товар: {p.get('title','?')[:70]}\n"
                      f"Сумма: {sale['amount']:.0f} ₽\n"
                      f"Код: {code}\n"
                      f"Покупатель: chat {chat_id}\n\n"
                      "Проверьте поступление денег (по телефону/реквизитам) и подтвердите.", kb)


def _admin_review(chat_id: int, action: str, payment_id: str):
    """Админ подтвердил/отклонил оплату заказа с переводом на карту."""
    import accountant  # noqa: PLC0415
    sale = next((s for s in db.sales() if s["payment_id"] == payment_id), None)
    if not sale:
        _ok(chat_id, "Заказ не найден (возможно, уже обработан).")
        return
    code = payment_id.split("-")[-1].upper()
    buyer_chat = db.get_setting(f"delivery_chat_{payment_id}", "")
    if action == "ok":
        if sale["status"] == "succeeded":
            _ok(chat_id, f"Заказ №{code} уже подтверждён ранее.")
            return
        db.update_sale_by_payment(payment_id, status="succeeded", paid_at=db.now())
        p = db.product_by_id(sale["product_id"]) or {}
        db.log(AGENT, f"💰 ПРОДАЖА (перевод): «{p.get('title','?')[:60]}» — {sale['amount']:.0f} ₽.")
        _ok(chat_id, f"💰 Продажа подтверждена: {sale['amount']:.0f} ₽ — «{p.get('title','?')[:60]}».")
        fresh = next((s for s in db.sales() if s["payment_id"] == payment_id), sale)
        delivered = accountant.try_deliver(fresh)
        if buyer_chat:
            _send(int(buyer_chat), "✅ Оплату подтвердили! "
                   + ("Файл уже у вас в чате — приятной работы!" if delivered
                      else "Сейчас пришлю файл сюда — оставайтесь на связи."))
        if not delivered:
            _ok(chat_id, "Файл пока не ушёл покупателю: он ещё не открывал бота или у продукта нет файла. "
                         "Как только он нажмёт «Запустить бота» — выдача повторится автоматически.")
    else:
        if sale["status"] == "pending":
            db.update_sale_by_payment(payment_id, status="canceled")
        db.log(AGENT, f"Заказ №{code} отклонён (поступление не подтверждено).")
        _ok(chat_id, f"Заказ №{code} отклонён, покупателю отправлено пояснение.")
        if buyer_chat:
            _send(int(buyer_chat), "Оплату по этому заказу пока не нашли. Если уже перевели деньги — "
                                   "подождите пару минут и напишите сюда, разберёмся. "
                                   "Либо оформите заказ заново через «Купить» в канале.")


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


def _pay_label() -> str:
    """Человекочитаемое название активного способа оплаты."""
    pv = publisher.pay_provider()
    if pv == "prodamus":
        return "Prodamus"
    if pv == "yookassa":
        return "ЮKassa"
    if pv == "card":
        phone = (db.get_setting("pay_phone") or "").strip()
        tail = (db.get_setting("pay_card_number") or "")[-4:]
        if phone and tail:
            return f"телефон {_fmt_phone(phone)} (СБП) + счёт •{tail}"
        if phone:
            return f"перевод по телефону {_fmt_phone(phone)} (СБП)"
        if (db.get_setting("pay_card_bik") or "").strip():
            return f"перевод по реквизитам (счёт •{tail})"
        return f"перевод на карту •{tail}"
    return ""


def _status_text() -> str:
    import scheduler  # noqa: PLC0415
    st = db.stats()
    sch = scheduler.status()
    mode = "🧪 песочница" if db.flag("mock_mode") else "🟢 боевой"
    stage = f"⚙️ сейчас работает: {STAGE_NAMES.get(sch['running_stage'], sch['running_stage'])}" if sch["running_stage"] else ("⏸ пауза" if sch["paused"] else "✅ конвейер активен")
    checks = [
        ("Ключ GLM", db.get_setting("llm_api_key"), ""),
        ("Канал", db.get_setting("tg_channel"), ""),
        ("Платёжка", publisher.pay_provider(), _pay_label()),
    ]
    checklist = "\n".join(
        f"{'✅' if v else '❌'} {n}" + (f": {extra or v}" if (extra or v) and n == "Платёжка" else "")
        for n, v, extra in checks)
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


def _handle_callback(chat_id: int, data: str):
    if data.startswith("paid:"):
        _buyer_paid(chat_id, data[5:].strip())
        return
    if data.startswith(("ok:", "no:")):
        if _is_admin(chat_id):
            _admin_review(chat_id, data[:2], data[3:].strip())
        return
    if not _is_admin(chat_id):
        return
    if data.startswith("run:"):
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
def _tg_post(url: str, **kw):
    """POST к Telegram с повторами — связь может «плавать» (блокировки у хостера)."""
    import time
    last = None
    for delay in (0, 3, 8, 15):
        if delay:
            time.sleep(delay)
        try:
            return tgnet.session().post(url, **kw)
        except Exception as e:  # noqa: BLE001 — сетевой сбой, пробуем снова
            last = e
    raise last


def _send(chat_id: int, text: str, kb: dict = None):
    try:
        token = db.get_setting("tg_bot_token")
        payload = {"chat_id": chat_id, "text": text[:4000], "parse_mode": "HTML",
                   "disable_web_page_preview": True}
        if kb:
            payload["reply_markup"] = kb
        _tg_post(f"https://api.telegram.org/bot{token}/sendMessage", json=payload, timeout=30)
    except Exception as e:  # noqa: BLE001
        db.log(AGENT, f"Не отправил сообщение: {str(e)[:120]}", "warn")


def _ok(chat_id: int, text: str):
    _send(chat_id, text)


def _answer_callback(query_id: str):
    try:
        token = db.get_setting("tg_bot_token")
        tgnet.session().post(f"https://api.telegram.org/bot{token}/answerCallbackQuery",
                             json={"callback_query_id": query_id}, timeout=(8, 15))
    except Exception:  # noqa: BLE001
        pass
