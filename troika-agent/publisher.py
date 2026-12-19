# -*- coding: utf-8 -*-
"""ТРОЙКА · Публикатор. Публикует продукт в Telegram-канал и создаёт платёжную ссылку
(Prodamus, ЮKassa или приём перевода на карту — режим /setmode)."""
import hashlib
import hmac
import json
import re
import uuid

import requests

import db
import tgnet

AGENT = "Публикатор"
YK_BASE = "https://api.yookassa.ru/v3"


def tg_ready() -> bool:
    return bool(db.get_setting("tg_bot_token") and db.get_setting("tg_channel"))


def yk_ready() -> bool:
    return bool(db.get_setting("yookassa_shop_id") and db.get_setting("yookassa_secret_key"))


def prodamus_ready() -> bool:
    return bool(db.get_setting("prodamus_domain") and db.get_setting("prodamus_secret"))


def card_ready() -> bool:
    """Режим 'перевод на карту' готов, если задан номер карты (/setcard)."""
    return bool((db.get_setting("pay_card_number") or "").strip())


def pay_provider() -> str:
    """Какой способ оплаты активен: 'prodamus' / 'yookassa' / 'card' / '' (ничего).
    'card' включается только вручную (/setmode card или первой командой /setcard);
    остальное определяется по заполненным ключам."""
    explicit = (db.get_setting("payment_provider") or "").strip().lower()
    if explicit in ("prodamus", "yookassa"):
        return explicit
    if explicit == "card":
        return "card" if card_ready() else ""
    if prodamus_ready():
        return "prodamus"
    if yk_ready():
        return "yookassa"
    return ""


def pay_ready() -> bool:
    return bool(pay_provider())


def bot_username() -> str:
    """Юзернейм бота (кэшируется) — для ссылок вида t.me/бот?start=pay_N."""
    global _BOT_USERNAME
    if not _BOT_USERNAME:
        try:
            _BOT_USERNAME = _tg("getMe").get("username", "")
        except Exception:  # noqa: BLE001
            return ""
    return _BOT_USERNAME


_BOT_USERNAME = ""


def run() -> int:
    published = 0
    for p in db.products(status="approved"):
        if db.flag("paused"):
            break
        if publish(p):
            published += 1
    return published


def publish(p: dict) -> bool:
    if not tg_ready():
        db.log(AGENT, "Публикация невозможна: не заполнены токен бота / канал (Настройки). "
                      "Продукт №%d ждёт в очереди." % p["id"], "warn")
        return False
    if not pay_ready():
        db.log(AGENT, "Публикация невозможна: не настроен приём оплаты. Варианты: "
                      "/setcard НОМЕР | Имя | Банк (перевод на карту, без платёжки), "
                      "или Prodamus (/setpd + /setpdsecret), или ЮKassa (/setshop + /setsecret). "
                      "Продукт №%d ждёт в очереди и выйдет в канал сразу после настройки." % p["id"], "warn")
        return False

    # 1. Платёжная ссылка — или карточный заказ (режим перевода на карту)
    if pay_provider() == "card":
        bot_un = bot_username()
        if not bot_un:
            db.log(AGENT, f"Telegram не ответил на getMe — публикация №{p['id']} отложена.", "warn")
            return False
        payment_id = f"card-{p['id']}-{uuid.uuid4().hex[:8]}"
        url = f"https://t.me/{bot_un}?start=buy_{p['id']}"
    else:
        try:
            payment_id, url = create_payment(p)
        except Exception as e:  # noqa: BLE001
            db.log(AGENT, f"Платёжка ({pay_provider()}) отказала в создании платежа для №{p['id']}: "
                          f"{str(e)[:200]}", "error")
            return False

    db.add_sale(p["id"], payment_id, float(p["price_rub"]))
    db.update_product(p["id"], payment_id=payment_id, payment_link=url)

    # 2. Пост в канал
    post = (p.get("tg_post") or f"🛍 <b>{p['title']}</b>\n\n{p['description']}")
    if "http" not in post:
        post += f"\n\n👉 Купить: {url}"
    else:
        post += f"\n\n👉 {url}"
    if pay_provider() == "card":
        post += ("\n\n💳 Оплата переводом на карту. Нажмите «Купить» — бот пришлёт реквизиты, "
                 "а после подтверждения оплаты сам выдаст файл.")
    else:
        post += "\n\nПосле оплаты нажмите «Запустить бота» (кнопка в чеке) — файл придёт автоматически."

    try:
        msg_id = send_message(post)
    except Exception as e:  # noqa: BLE001
        db.log(AGENT, f"Telegram не принял пост для №{p['id']}: {str(e)[:200]}. "
                      "Проверьте токен/канал/права бота.", "error")
        return False

    db.update_product(p["id"], status="published", tg_message_id=msg_id,
                      published_at=db.now())
    how = "заказ через бота (перевод на карту)" if pay_provider() == "card" else f"платёжная ссылка создана ({pay_provider()})"
    db.log(AGENT, f"ОПУБЛИКОВАНО: «{p['title'][:70]}…» — пост в канале, цена {p['price_rub']} ₽, "
                  f"{how}. Жду продажи.")

    # 3. Автопостинг в ВКонтакте (не влияет на публикацию в Telegram)
    try:
        import vkpost
        vkpost.post_product(p, post, url)
    except Exception as _vke:  # noqa: BLE001
        db.log(AGENT, f"VK-кросспост пропущен: {str(_vke)[:140]}", "warn")
    return True


# ---------------- Telegram Bot API ----------------
def _tg(method: str, **kwargs):
    """POST к Telegram Bot API с повторами — связь может «плавать».
    Повторяем только сетевые сбои; логические ошибки API отдаём сразу."""
    import time
    token = db.get_setting("tg_bot_token")
    last = None
    for delay in (0, 4, 10, 20):
        if delay:
            time.sleep(delay)
        try:
            r = tgnet.session().post(f"https://api.telegram.org/bot{token}/{method}", json=kwargs,
                                     timeout=(8, 40))
            data = r.json()
            if not data.get("ok"):
                raise RuntimeError(f"{method}: {str(data.get('description'))[:180]}")
            return data["result"]
        except RuntimeError:
            raise
        except Exception as e:  # noqa: BLE001 — сетевой сбой, пробуем снова
            last = e
    raise RuntimeError(f"{method}: Telegram недоступен после повторов ({str(last)[:120]})")


def send_message(text: str) -> int:
    res = _tg("sendMessage", chat_id=db.get_setting("tg_channel"), text=text,
              parse_mode="HTML", disable_web_page_preview=True)
    return res["message_id"]


def send_document_to(chat_id: int, file_path: str, caption: str = ""):
    """Отправка файла покупателю с повторами при сетевых сбоях."""
    import time
    token = db.get_setting("tg_bot_token")
    last = None
    for delay in (0, 5, 12, 25):
        if delay:
            time.sleep(delay)
        try:
            with open(db.resolve_path(file_path), "rb") as fh:
                r = tgnet.session().post(
                    f"https://api.telegram.org/bot{token}/sendDocument",
                    data={"chat_id": chat_id, "caption": caption[:900]},
                    files={"document": fh}, timeout=(8, 120))
            data = r.json()
            if not data.get("ok"):
                raise RuntimeError(f"sendDocument: {str(data.get('description'))[:180]}")
            return data["result"]["message_id"]
        except RuntimeError:
            raise
        except Exception as e:  # noqa: BLE001 — сетевой сбой, пробуем снова
            last = e
    raise RuntimeError(f"sendDocument: Telegram недоступен после повторов ({str(last)[:120]})")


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
    """Создаёт платёж через активного провайдера. Возвращает (payment_id, confirmation_url).
    В режиме 'card' внешних платежей нет — заказ ведёт бот (см. tgbot.py)."""
    if pay_provider() == "card":
        raise RuntimeError("Режим 'перевод на карту' не создаёт платёжных ссылок")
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
