# -*- coding: utf-8 -*-
"""ТРОЙКА · Публикатор. Публикует продукт в Telegram-канал.
Оплата — по реквизитам владельца: СБП по номеру телефона (главный способ)
и перевод на карту (запасной). Prodamus/ЮKassa остались как запасной вариант,
но приоритет всегда у ручного режима, если заполнены телефон или карта."""
import hashlib
import hmac
import json
import re
import threading
import time
import uuid

import requests

import db

AGENT = "Публикатор"
YK_BASE = "https://api.yookassa.ru/v3"


def tg_ready() -> bool:
    return bool(db.get_setting("tg_bot_token") and db.get_setting("tg_channel"))


def yk_ready() -> bool:
    return bool(db.get_setting("yookassa_shop_id") and db.get_setting("yookassa_secret_key"))


def prodamus_ready() -> bool:
    return bool(db.get_setting("prodamus_domain") and db.get_setting("prodamus_secret"))


def manual_ready() -> bool:
    """Ручной режим готов, если заполнен телефон СБП или номер карты владельца."""
    return bool((db.get_setting("pay_sbp_phone") or "").strip()
                or (db.get_setting("pay_card_number") or "").strip())


def pay_provider() -> str:
    """Активный способ оплаты: 'manual' (по реквизитам владельца) / 'prodamus' /
    'yookassa' / '' (ничего не настроено). Ручной режим — в приоритете: если заполнены
    телефон СБП или карта, работают они, платёжные сервисы не используются."""
    if manual_ready():
        return "manual"
    explicit = (db.get_setting("payment_provider") or "").strip().lower()
    if explicit in ("prodamus", "yookassa"):
        return explicit
    if prodamus_ready():
        return "prodamus"
    if yk_ready():
        return "yookassa"
    return ""


def manual_requisites_block() -> str:
    """Блок реквизитов для поста в канале и сообщений бота (HTML-разметка)."""
    phone = (db.get_setting("pay_sbp_phone") or "").strip()
    name = (db.get_setting("pay_receiver_name") or "").strip()
    card = (db.get_setting("pay_card_number") or "").strip()
    bank = (db.get_setting("pay_card_bank") or "").strip()
    holder = (db.get_setting("pay_card_holder") or "").strip()
    lines = []
    if phone:
        who = f" ({name})" if name else ""
        lines.append(f"📲 СБП по номеру телефона{who}:\n<code>{phone}</code> — основной способ")
    if card:
        tail = f" {bank}" if bank else ""
        who2 = f", получатель {holder}" if holder else ""
        lines.append(f"💳 Карта{tail}{who2}:\n<code>{_card_spaces(card)}</code> — запасной способ")
    return "\n".join(lines)


def _card_spaces(card: str) -> str:
    """2200700712345678 -> 2200 7007 1234 5678 (читаемее для покупателя)."""
    digits = re.sub(r"\D", "", card)
    return " ".join(digits[i:i + 4] for i in range(0, len(digits), 4)) or card


def pay_ready() -> bool:
    return bool(pay_provider())


def bot_username() -> str:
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
    card = re.sub(r"\D", "", str(db.get_setting("pay_card_number") or ""))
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
    ]}


def run() -> int:
    fix_old_posts()  # разовое обновление старых постов канала (см. докстринг)
    published = 0
    for p in db.products(status="approved"):
        if db.flag("paused"):
            break
        if publish(p):
            published += 1
        time.sleep(3.5)  # вежливый темп: у Telegram лимит ~20 постов/мин на канал
    try:    # v19.5.4: канальный каталог (кнопки разделов) обновляем после партии
        import relay_standalone as rs
        threading.Thread(target=rs._catpost_update, daemon=True).start()
    except Exception:
        pass
    return published


def fix_old_posts() -> int:
    """РАЗОВОЕ обновление уже опубликованных постов канала.

    Бот хранит у каждого товара номер его поста в канале (tg_message_id), поэтому
    может сам поправить текст поста через editMessageText. Текст пересобирается
    из АКТУАЛЬНЫХ данных товара (название, описание, цена, реквизиты) — как будто
    товар публикуют сегодня, — и строка «👉 Получить файл» становится полной
    ссылкой вида https://t.me/бот?start=buy_N, которая не теряется при
    копировании поста в MAX, ВК и куда угодно ещё.

    Выполняется один раз при очередном запуске этапа «Публикатор»; отметка
    posts_link_fix_done предотвращает повторы. Посты без метки (tg_message_id
    пуст) пропускаются — их можно поправить вручную через «Изменить» в канале.
    """
    if db.get_setting("posts_kb_fix_done_196"):   # v19.6.0: переобновление кнопок
        return 0
    if not tg_ready():
        return 0  # токен/канал не настроены — попробуем при следующем цикле
    all_pub = db.products(status="published")
    items = [p for p in all_pub if p.get("tg_message_id")]
    skipped = len(all_pub) - len(items)
    ok = fail = 0
    for p in items:
        # v19.6.3: одна попытка + повтор после «Too Many Requests: retry after N» —
        # массовое обновление больше не сыплется 45 ошибками из-за флуд-лимита
        for attempt in (1, 2):
            try:
                _tg("editMessageText", chat_id=db.get_setting("tg_channel"),
                    message_id=p["tg_message_id"], text=build_post_text(p),
                    parse_mode="HTML", disable_web_page_preview=True,
                    reply_markup=post_kb(p))
                ok += 1
                break
            except Exception as e:  # noqa: BLE001 — посты чинятся по одному
                em = str(e)
                mra = re.search(r"retry after (\d+)", em, re.I)
                if mra and attempt == 1:
                    time.sleep(min(int(mra.group(1)) + 2, 60))
                    continue  # повтор той же правки после паузы
                if "not modified" in em.lower():
                    try:    # v19.5.4: текст уже верный — добавляем только кнопки
                        _tg("editMessageReplyMarkup",
                            chat_id=db.get_setting("tg_channel"),
                            message_id=p["tg_message_id"], reply_markup=post_kb(p))
                    except Exception:
                        pass
                    ok += 1  # пост уже актуален
                    break
                fail += 1
                db.log(AGENT, f"Пост товара №{p['id']} не удалось обновить: {em[:160]}. "
                              "Его можно поправить руками: «Изменить» в канале.", "warn")
                break
        time.sleep(1.6)  # v19.6.3: бережём лимиты Telegram (было 1.2 с)
    db.set_setting("posts_kb_fix_done_196", "1")
    db.log(AGENT, f"ОБНОВЛЕНИЕ ПОСТОВ ЗАВЕРШЕНО (v19.6.0): исправлено {ok}, пропущено {skipped}, "
                  f"ошибок {fail}. Кнопки теперь: «🛒 Купить» — оплата прямо в канале, "
                  "«📁 Получить файл» — бот выдачи, «Похожие планы» и «Каталог» — внутри канала.")
    return ok


def build_post_text(p: dict) -> str:
    """Текст поста товара для канала. Используется и при публикации нового товара,
    и при разовом обновлении старых постов (fix_old_posts) — так все посты
    собираются по одним правилам из актуальных данных товара."""
    manual = pay_provider() == "manual"
    post = (p.get("tg_post") or f"🛍 <b>{p['title']}</b>\n\n{p['description']}")
    # v19.5.4b: Telegram принимает ограниченный набор тегов — приводим к нему
    post = re.sub(r"<br\s*/?>", "\n", post, flags=re.I)
    post = re.sub(r"</?strong>", lambda m: "<b>" if m.group(0)[1] == "s" else "</b>", post, flags=re.I)
    post = re.sub(r"</?em>", lambda m: "<i>" if m.group(0)[1] == "e" else "</i>", post, flags=re.I)
    post = re.sub(r"</?p[^>]*>", "\n", post, flags=re.I)
    post = re.sub(r"</?(h[1-6]|ul|ol|li|div|span|table|tr|td|th|blockquote|font|small|sub|sup|hr|center)[^>]*>", " ", post, flags=re.I)
    if manual:
        bot_un = bot_username()
        post += (f"\n\n💰 <b>Цена: {p['price_rub']:.0f} ₽</b>\n\n"
                 "<b>Как получить файл (всё в этом канале):</b>\n" + manual_requisites_block() +
                 "\n\n1) Переведите сумму по реквизитам выше (кнопка «🛒 Купить» покажет их "
                 "одним нажатием, не уводя из канала).\n"
                 "2) Нажмите кнопку «📁 Получить файл» — откроется бот выдачи, "
                 "в нём кнопку «✅ Я оплатил».\n"
                 "3) После подтверждения продавца файл придёт вам автоматически.")
        if bot_un:
            # Ссылка обычным текстом, а не «красивая» кнопка: t.me-ссылки кликабельны
            # и в Telegram, и остаются рабочими, когда текст поста копируют в MAX, ВК
            # на стену, на сайты и куда угодно ещё (кнопка при копировании теряется).
            post += f"\n\n👉 Получить файл: https://t.me/{bot_un}?start=buy_{p['id']}"
        else:
            post += "\n\n👉 Бот для получения файла — в описании канала."
    else:
        url = p.get("payment_link") or ""
        if "http" not in post:
            post += f"\n\n👉 Оплатить: {url}"
        else:
            post += f"\n\n👉 {url}"
        post += "\n\nПосле оплаты нажмите «Запустить бота» (кнопка в чеке) — файл придёт автоматически."
    return post


def publish(p: dict) -> bool:
    if not tg_ready():
        db.log(AGENT, "Публикация невозможна: не заполнены токен бота / канал (Настройки). "
                      "Продукт №%d ждёт в очереди." % p["id"], "warn")
        return False
    if not pay_ready():
        db.log(AGENT, "Публикация невозможна: не заданы реквизиты оплаты — заполните телефон СБП "
                      "и/или номер карты в Настройках панели (или командами бота /setphone, /setcard). "
                      "Продукт №%d ждёт в очереди и выйдет в канал сразу после этого." % p["id"], "warn")
        return False

    manual = pay_provider() == "manual"
    if not manual:
        # запасные провайдеры (Prodamus/ЮKassa) — только если реквизиты владельца не заполнены
        try:
            payment_id, url = create_payment(p)
        except Exception as e:  # noqa: BLE001
            db.log(AGENT, f"Платёжка ({pay_provider()}) отказала в создании платежа для №{p['id']}: "
                          f"{str(e)[:200]}", "error")
            return False
        db.add_sale(p["id"], payment_id, float(p["price_rub"]))
        db.update_product(p["id"], payment_id=payment_id, payment_link=url)

    # Пост в канал — текст собирает единая функция (она же обновляет старые посты)
    post = build_post_text(p)

    try:
        msg_id = send_message(post, post_kb(p))
    except Exception as e:  # noqa: BLE001
        db.log(AGENT, f"Telegram не принял пост для №{p['id']}: {str(e)[:200]}. "
                      "Проверьте токен/канал/права бота.", "error")
        return False

    db.update_product(p["id"], status="published", tg_message_id=msg_id,
                      published_at=db.now())
    if manual:
        db.log(AGENT, f"ОПУБЛИКОВАНО: «{p['title'][:70]}…» — пост в канале с реквизитами "
                      f"(СБП/карта), цена {p['price_rub']} ₽. Жду заявок от покупателей.")
    else:
        db.log(AGENT, f"ОПУБЛИКОВАНО: «{p['title'][:70]}…» — пост в канале, цена {p['price_rub']} ₽, "
                      f"платёжная ссылка создана ({pay_provider()}). Жду продажи.")
    return True


# ---------------- Telegram Bot API ----------------
def _tg(method: str, **kwargs):
    token = db.get_setting("tg_bot_token")
    r = requests.post(f"https://api.telegram.org/bot{token}/{method}", json=kwargs, timeout=40)
    data = r.json()
    if not data.get("ok"):
        raise RuntimeError(f"{method}: {str(data.get('description'))[:180]}")
    return data["result"]


def send_message(text: str, reply_markup=None) -> int:
    kw = dict(chat_id=db.get_setting("tg_channel"), text=text,
              parse_mode="HTML", disable_web_page_preview=True)
    if reply_markup:
        kw["reply_markup"] = reply_markup
    res = _tg("sendMessage", **kw)
    return res["message_id"]


def send_document_to(chat_id: int, file_path: str, caption: str = ""):
    token = db.get_setting("tg_bot_token")
    try:    # v19.5.3: покупатель бота-магазина получает файл от магазина
        if str(db.get_setting(f"delivery_via_{chat_id}", "")) == "shop":
            token = db.get_setting("tg_token_shop") or token
    except Exception:  # noqa: BLE001
        pass
    with open(db.resolve_path(file_path), "rb") as fh:
        r = requests.post(
            f"https://api.telegram.org/bot{token}/sendDocument",
            data={"chat_id": chat_id, "caption": caption[:900]},
            files={"document": fh}, timeout=120)
    data = r.json()
    if not data.get("ok"):
        raise RuntimeError(f"sendDocument: {str(data.get('description'))[:180]}")
    return data["result"]["message_id"]


def notify_owner(text: str):
    """Уведомление хозяину: в личку админу пульта, иначе — в канал."""
    if not tg_ready() or not db.flag("owner_notify"):
        return
    admin = db.get_setting("admin_chat_id")
    target = admin or db.get_setting("tg_channel")
    if not target:
        return
    try:
        _tg("sendMessage", chat_id=target, text=text, parse_mode="HTML",
            disable_web_page_preview=True)
    except Exception as e:  # noqa: BLE001
        db.log(AGENT, f"Не отправилось уведомление: {str(e)[:140]}", "warn")


# ---------------- Платёжка ----------------
def create_payment(p: dict):
    """Создаёт платёж через активного провайдера. Возвращает (payment_id, confirmation_url)."""
    if pay_provider() == "prodamus":
        return create_payment_prodamus(p)
    return create_payment_yookassa(p)


# ---- Prodamus (payform) ----
def _prodamus_json_variants(data: dict):
    """Варианты JSON-сериализации для подписи: разные версии библиотеки Продамуса
    экранируют кириллицу и слеши по-разному. Пробуем все — форма примет свой."""
    yield json.dumps(data, ensure_ascii=False, separators=(",", ":"), sort_keys=True)
    yield json.dumps(data, ensure_ascii=False, separators=(",", ":"), sort_keys=True).replace("/", "\\/")
    yield json.dumps(data, ensure_ascii=True, separators=(",", ":"), sort_keys=True)
    yield json.dumps(data, ensure_ascii=True, separators=(",", ":"), sort_keys=True).replace("/", "\\/")


def _prodamus_sign(data: dict, secret: str) -> str:
    """Подпись Prodamus (основной вариант): сортировка ключей → JSON → HMAC-SHA256."""
    return next(iter(_prodamus_signatures(data, secret)))


def _prodamus_signatures(data: dict, secret: str):
    for s in _prodamus_json_variants(data):
        yield hmac.new(secret.encode("utf-8"), s.encode("utf-8"), hashlib.sha256).hexdigest()


def _prodamus_php2dict(payload: dict) -> dict:
    """Разворачивает PHP-стиль ключей (products[0][name]) во вложенный словарь."""
    def merge(dct, mdct):
        for k, v in mdct.items():
            if k not in dct:
                dct[k] = v
            elif isinstance(dct[k], dict) and isinstance(v, dict):
                merge(dct[k], v)
            elif isinstance(dct[k], list) and isinstance(v, list):
                for li, lv in enumerate(v):
                    if len(dct[k]) <= li:
                        dct[k].append(lv)
                    elif isinstance(dct[k][li], dict) and isinstance(lv, dict):
                        merge(dct[k][li], lv)
                    else:
                        dct[k][li] = lv
            else:
                dct[k] = v
        return dct
    def build(idx, value):
        if not idx:
            return value
        i, rest = idx[0], idx[1:]
        if re.fullmatch("[0-9]+", i):
            return [{} for _ in range(int(i))] + [build(rest, value)]
        return {i: build(rest, value)}

    out: dict = {}
    for key, val in payload.items():
        m = re.fullmatch(r"([^\[]+)(\[.+\])", key)
        if m:
            idx = [m.group(1)] + re.findall(r"\[([^\]]+)\]", m.group(2))
            out = merge(out, build(idx, val))
        else:
            out = merge(out, {key: val})
    return out


def _prodamus_verify(form: dict, sign_value: str) -> bool:
    """Проверка подписи входящего webhook от Prodamus."""
    secret = (db.get_setting("prodamus_secret") or "").strip()
    if not secret or not sign_value:
        return False
    data = _prodamus_php2dict({k: v for k, v in form.items() if k != "signature" and k != "Sign"})
    try:
        return any(hmac.compare_digest(sig, str(sign_value).lower())
                   for sig in _prodamus_signatures(data, secret))
    except Exception:  # noqa: BLE001
        return False


def create_payment_prodamus(p: dict):
    """Создаёт платёжную ссылку Prodamus. Возвращает (order_id, url)."""
    domain = (db.get_setting("prodamus_domain") or "").strip().replace("https://", "").replace("http://", "").rstrip("/")
    secret = (db.get_setting("prodamus_secret") or "").strip()
    if not domain or not secret:
        raise RuntimeError("Не заданы домен платёжной формы и секретный ключ Prodamus")
    order_id = f"troika-{p['id']}-{uuid.uuid4().hex[:8]}"
    data = {
        "do": "link",
        "order_id": order_id,
        "products": [{"name": p["title"][:128], "price": str(p["price_rub"]), "quantity": "1"}],
        "customer_extra": f"Цифровой товар №{p['id']}",
        "npd_income_type": "FROM_INDIVIDUAL",
        "paid_content": f"{p['title'][:120]}, стоимость {p['price_rub']} рублей",
        "sys": "",
    }
    bot_un = bot_username()
    if bot_un:
        data["urlSuccess"] = f"https://t.me/{bot_un}?start=pay_{p['id']}"
    public = (db.get_setting("public_base_url") or "").strip()
    if public:
        data["urlNotification"] = public.rstrip("/") + "/api/pay/prodamus"
    last_body = ""
    for sig in _prodamus_signatures(data, secret):
        attempt = dict(data)
        attempt["signature"] = sig
        r = requests.get(f"https://{domain}/", params=attempt, timeout=30)
        if r.status_code >= 300:
            raise RuntimeError(f"HTTP {r.status_code}: {r.text[:200]}")
        body = r.text.strip()
        last_body = body
        if "шибка подписи" in body or "ignature" in body and "rror" in body:
            continue  # не совпал вариант сериализации — пробуем следующий
        url = _prodamus_extract_url(body)
        if url:
            return order_id, url
        if body.startswith("{") or body.startswith("["):
            # это JSON с ошибкой не про подпись — дальше пробовать бессмысленно
            break
    raise RuntimeError(f"Prodamus не вернул ссылку: {last_body[:180]}")


def _prodamus_extract_url(body: str) -> str:
    """Достаёт платёжную ссылку из ответа Продамуса (JSON или текст)."""
    try:
        js = json.loads(body)
    except ValueError:
        js = None
    if isinstance(js, dict):
        if js.get("status") == "error":
            return ""
        for key in ("link", "data", "url"):
            val = js.get(key)
            if isinstance(val, str) and val.startswith("http"):
                return val
    m = re.search(r"https?://[A-Za-z0-9.-]*payform\.ru/\w+/?", body)
    if m:
        return m.group(0)
    if body.startswith("http"):
        return body.split()[0]
    return ""


# ---- ЮKassa ----
def create_payment_yookassa(p: dict):
    """Создаёт платёж ЮKassa. Возвращает (payment_id, confirmation_url)."""
    shop_id = db.get_setting("yookassa_shop_id")
    secret = db.get_setting("yookassa_secret_key")
    auth = (shop_id, secret)
    idem = str(uuid.uuid4())
    payload = {
        "amount": {"value": f"{float(p['price_rub']):.2f}", "currency": "RUB"},
        "capture": True,
        "description": f"{p['title'][:110]} (№{p['id']})",
        "confirmation": {
            "type": "redirect",
            "return_url": f"https://t.me/{str(db.get_setting('tg_channel')).lstrip('@').split('/')[-1]}"
                          f"?start=pay_{p['id']}",
        },
        "metadata": {"product_id": p["id"]},
    }
    r = requests.post(f"{YK_BASE}/payments", json=payload, auth=auth,
                      headers={"Idempotence-Key": idem}, timeout=30)
    if r.status_code >= 300:
        raise RuntimeError(f"HTTP {r.status_code}: {r.text[:200]}")
    data = r.json()
    url = (data.get("confirmation") or {}).get("confirmation_url", "")
    if not url:
        raise RuntimeError("ЮKassa не вернула ссылку оплаты")
    return data["id"], url


def payment_status(payment_id: str) -> str:
    shop_id = db.get_setting("yookassa_shop_id")
    secret = db.get_setting("yookassa_secret_key")
    r = requests.get(f"{YK_BASE}/payments/{payment_id}", auth=(shop_id, secret), timeout=30)
    if r.status_code >= 300:
        raise RuntimeError(f"HTTP {r.status_code}: {r.text[:160]}")
    return r.json().get("status", "unknown")
