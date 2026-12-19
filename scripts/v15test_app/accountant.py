# -*- coding: utf-8 -*-
"""ТРОЙКА · Кассир. Следит за платежами, доставляет файл покупателям, ведёт отчётность.
(Бот доставки и пульт управления — в tgbot.py.)"""

import db
import publisher

AGENT = "Кассир"


def poll_payments():
    """Опрос статусов незавершённых платежей ЮKassa (Prodamus приходит сам по webhook)."""
    pend = db.pending_sales()
    if not pend:
        return
    if not publisher.yk_ready():
        prodamus_pend = [s for s in pend if str(s["payment_id"]).startswith("troika-")]
        if not prodamus_pend:
            db.log(AGENT, f"Есть {len(pend)} неоплаченных платежей, но ключи ЮKassa не заданы — "
                          "проверка отложена.", "warn")
        return
    for s in pend:
        if str(s["payment_id"]).startswith("troika-"):
            continue  # платёж Prodamus — придёт webhook'ом, опрашивать нечем
        try:
            status = publisher.payment_status(s["payment_id"])
        except Exception as e:  # noqa: BLE001
            db.log(AGENT, f"Не смог проверить платёж {s['payment_id'][:16]}…: {str(e)[:140]}", "warn")
            continue
        if status == "succeeded":
            db.update_sale_by_payment(s["payment_id"], status="succeeded", paid_at=db.now())
            p = db.product_by_id(s["product_id"]) or {}
            db.log(AGENT, f"💰 ПРОДАЖА! «{p.get('title', '?')[:60]}» оплачен: "
                          f"{s['amount']:.0f} ₽ (минус комиссия ЮKassa — увидите в личном кабинете). "
                          "Деньги уйдут на ваш счёт по графику ЮKassa.")
            publisher.notify_owner(f"💰 <b>Продажа!</b> «{p.get('title', '')[:70]}» — "
                                   f"{s['amount']:.0f} ₽. Если покупатель нажал «Запустить бота», "
                                   "файл уже у него.")
            try_deliver(s)
        elif status == "canceled":
            db.update_sale_by_payment(s["payment_id"], status="canceled")
            p = db.product_by_id(s["product_id"]) or {}
            db.log(AGENT, f"Платёж по «{p.get('title', '?')[:60]}» отменён покупателем.")


def try_deliver(sale: dict):
    """Автовыдача файла оплатившему, если он уже нажал /start боту."""
    p = db.product_by_id(sale["product_id"])
    if not p or not p.get("file_path"):
        return False
    chat_id = db.get_setting(f"delivery_chat_{sale['payment_id']}", "")
    if not chat_id:
        db.log(AGENT, "Оплата получена, но покупатель ещё не открыл бота — файл выдам, "
                      "как только он нажмёт «Запустить бота».", "info")
        return False
    try:
        publisher.send_document_to(int(chat_id), db.resolve_path(p["file_path"]),
                                   caption=f"Спасибо за покупку! «{p['title'][:80]}»\n"
                                           "Если файл не открывается — напишите сюда.")
    except Exception as e:  # noqa: BLE001
        db.log(AGENT, f"Не смог отправить файл: {str(e)[:140]} — повторю.", "warn")
        return False
    db.update_sale_by_payment(sale["payment_id"], delivered_at=db.now())
    db.update_product(p["id"], delivered=1)
    db.set_setting(f"delivery_chat_{sale['payment_id']}", "")
    db.log(AGENT, f"📦 Файл доставлен покупателю ({p['title'][:50]}…).")
    return True


def daily_report():
    st = db.stats()
    db.log("Отчёт", f"Итоги дня — витрина: {st['published']} опубликованных, "
                    f"продаж: {st['sales']} на {st['revenue']:.0f} ₽, "
                    f"ожидают оплаты: {st['pending_payments']}. "
                    f"Конвейер: {st['opportunities']} возможностей, {st['products']} продуктов.")
    publisher.notify_owner(f"📊 <b>Отчёт агента</b>\nОпубликованных продуктов: {st['published']}\n"
                           f"Продаж: {st['sales']} на {st['revenue']:.0f} ₽\n"
                           f"Ожидают оплаты: {st['pending_payments']}")
