# -*- coding: utf-8 -*-
"""ТРОЙКА · Панель управления (FastAPI + одностраничный дашборд)."""
import os

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, JSONResponse

import accountant
import db
import publisher
import scheduler

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
app = FastAPI(title="ТРОЙКА · Автономный агент", docs_url=None, redoc_url=None)

SECRET_KEYS = {"llm_api_key", "tg_bot_token", "yookassa_secret_key", "prodamus_secret",
               "pay_card_number"}
# реквизиты ручной оплаты можно сохранять из панели, даже если их нет в config.json
PAY_KEYS = ("pay_sbp_phone", "pay_receiver_name", "pay_card_number",
            "pay_card_bank", "pay_card_holder")


@app.get("/")
def index():
    return FileResponse(os.path.join(BASE_DIR, "static", "index.html"))


def _guard(pin: str):
    pwd = db.get_setting("dashboard_password")
    if pwd and pin != pwd:
        raise HTTPException(401, "Неверный PIN")


@app.get("/api/state")
def state(pin: str = ""):
    _guard(pin)
    st = db.stats()
    prods = db.products()
    for p in prods:
        p.pop("content_json", None)
        p["has_file"] = bool(p.get("file_path")) and os.path.exists(db.resolve_path(p["file_path"]))
    settings = db.all_settings()
    masked = {}
    for k, v in settings.items():
        if k in SECRET_KEYS and v:
            masked[k] = "•••" + str(v)[-4:] if len(str(v)) > 4 else "•••"
        else:
            masked[k] = v
    return JSONResponse({
        "stats": st,
        "scheduler": scheduler.status(),
        "mock_mode": db.flag("mock_mode"),
        "llm_ready": bool(db.get_setting("llm_api_key")) and not db.flag("mock_mode"),
        "tg_ready": publisher.tg_ready(),
        "yk_ready": publisher.yk_ready(),
        "prodamus_ready": publisher.prodamus_ready(),
        "manual_ready": publisher.manual_ready(),
        "pay_provider": publisher.pay_provider(),
        "opportunities": db.opportunities(),
        "products": prods,
        "sales": db.sales(),
        "journal": db.journal(150),
        "settings": masked,
        "password_set": bool(db.get_setting("dashboard_password")),
    })


@app.post("/api/run/{stage}")
def run_stage(stage: str, pin: str = ""):
    _guard(pin)
    if stage not in scheduler.STAGES:
        raise HTTPException(404, f"Нет такого этапа: {stage}")
    scheduler.run_stage(stage)
    return {"ok": True, "stage": stage}


@app.post("/api/pause/{onoff}")
def pause(onoff: str, pin: str = ""):
    _guard(pin)
    scheduler.set_paused(onoff in ("on", "1", "yes", "pause"))
    return {"ok": True, "paused": scheduler.is_paused()}


@app.post("/api/settings")
def save_settings(payload: dict, pin: str = ""):
    _guard(pin)
    saved = []
    for k, v in (payload or {}).items():
        if k not in db.DEFAULTS and k not in ("llm_api_key", "dashboard_password", *PAY_KEYS):
            continue
        if k in SECRET_KEYS and (v is None or str(v).startswith("•••")):
            continue  # пустое/замаскированное — не трогаем
        db.set_setting(k, "" if v is None else str(v).strip())
        saved.append(k)
    db.log("Система", f"Настройки обновлены: {', '.join(saved) if saved else 'без изменений'}.")
    return {"ok": True, "saved": saved}


@app.get("/api/product/{pid}/pdf")
def product_pdf(pid: int):
    p = db.product_by_id(pid)
    fp = db.resolve_path(p.get("file_path", ""))
    if not p or not p.get("file_path") or not os.path.exists(fp):
        raise HTTPException(404, "Файл не найден")
    return FileResponse(fp, filename=os.path.basename(fp),
                        media_type="application/pdf")


@app.post("/api/product/{pid}/publish")
def product_publish(pid: int, pin: str = ""):
    _guard(pin)
    p = db.product_by_id(pid)
    if not p:
        raise HTTPException(404, "Продукт не найден")
    if p["status"] == "draft":
        db.update_product(pid, status="approved")
    import threading  # noqa: PLC0415
    threading.Thread(target=publisher.publish, args=(db.product_by_id(pid),), daemon=True).start()
    return {"ok": True, "msg": "Публикация запущена — смотрите журнал"}


@app.post("/api/product/{pid}/delete")
def product_delete(pid: int, pin: str = ""):
    _guard(pin)
    p = db.product_by_id(pid)
    if not p:
        raise HTTPException(404, "Продукт не найден")
    fp = db.resolve_path(p.get("file_path", ""))
    if p.get("file_path") and os.path.exists(fp):
        try:
            os.remove(fp)
        except OSError:
            pass
    import sqlite3  # noqa: PLC0415
    c = db._get_conn()
    with db._lock:
        c.execute("DELETE FROM products WHERE id=?", (pid,))
        c.commit()
    db.log("Система", f"Продукт №{pid} удалён из витрины.")
    return {"ok": True}


@app.post("/api/pay/prodamus")
async def prodamus_webhook(request: Request):
    """Webhook Prodamus об оплате. Подпись проверяется — посторонние запросы отклоняются."""
    form_data = await request.form()
    form = {k: v for k, v in form_data.multi_items()}
    sign = request.headers.get("Sign") or form.get("signature") or form.get("Sign") or ""
    if not publisher._prodamus_verify(form, sign):
        db.log("Касса", "Prodamus: запрос отклонён — подпись не сошлась.", "warn")
        raise HTTPException(403, "Bad signature")
    order_id = str(form.get("order_id", ""))
    status = str(form.get("payment_status", form.get("status", ""))).lower()
    if status != "success":
        return {"ok": True, "ignored": status or "empty"}
    sales = [s for s in db.sales() if s["payment_id"] == order_id]
    if not sales:
        db.log("Касса", f"Prodamus: оплата по неизвестному заказу {order_id[:40]} — пропущена.", "warn")
        return {"ok": True, "unknown": True}
    s = sales[0]
    if s["status"] != "succeeded":
        db.update_sale_by_payment(order_id, status="succeeded", paid_at=db.now())
        p = db.product_by_id(s["product_id"]) or {}
        db.log("Касса", f"💰 ПРОДАЖА (Prodamus)! «{p.get('title', '?')[:60]}» оплачен: "
                       f"{s['amount']:.0f} ₽. Чек отправит Prodamus через «Мой налог».")
        publisher.notify_owner(f"💰 <b>Продажа!</b> «{p.get('title', '')[:70]}» — "
                               f"{s['amount']:.0f} ₽ (Prodamus). Если покупатель нажал «Запустить бота», "
                               "файл уже у него.")
    accountant.try_deliver(s)
    return {"ok": True}


@app.get("/api/opportunity/{oid}/reject")
def opportunity_reject(oid: int, pin: str = ""):
    _guard(pin)
    db.mark_opportunity(oid, "rejected")
    db.log("Система", f"Возможность №{oid} отклонена вручную.")
    return {"ok": True}


@app.post("/api/test/{what}")
def test_connection(what: str, pin: str = ""):
    _guard(pin)
    if what == "llm":
        import llm  # noqa: PLC0415
        if db.flag("mock_mode"):
            return {"ok": False, "msg": "Включён режим песочницы — выключите его, чтобы тестировать ключ."}
        try:
            llm.chat([{"role": "user", "content": "Ответь одним словом: готов"}], max_tokens=10)
            return {"ok": True, "msg": "Ключ работает, модель отвечает."}
        except Exception as e:  # noqa: BLE001
            return {"ok": False, "msg": f"Не прошло: {str(e)[:180]}"}
    if what == "tg":
        try:
            res = publisher._tg("getMe")
            return {"ok": True, "msg": f"Бот «{res['username']}» на связи."}
        except Exception as e:  # noqa: BLE001
            return {"ok": False, "msg": f"Не прошло: {str(e)[:180]}"}
    if what == "prodamus":
        import requests  # noqa: PLC0415
        domain = (db.get_setting("prodamus_domain") or "").strip().replace("https://", "").replace("http://", "").rstrip("/")
        if not domain or not db.get_setting("prodamus_secret"):
            return {"ok": False, "msg": "Заполните домен платёжной формы и секретный ключ Prodamus."}
        try:
            r = requests.get(f"https://{domain}/", timeout=20)
            if r.status_code < 300:
                return {"ok": True, "msg": f"Платёжная форма {domain} отвечает, ключ сохранён."}
            return {"ok": False, "msg": f"Форма отвечает кодом {r.status_code} — проверьте домен."}
        except Exception as e:  # noqa: BLE001
            return {"ok": False, "msg": f"Форма недоступна: {str(e)[:160]}"}
    if what == "yk":
        try:
            publisher.payment_status("00000000-0000-0000-0000-000000000000")
            return {"ok": True, "msg": "Ключи приняты (платёж-заглушка не найден — это норма)."}
        except Exception as e:  # noqa: BLE001
            msg = str(e)
            if "403" in msg or "401" in msg or "Unauthorized" in msg:
                return {"ok": False, "msg": "Ключи отклонены ЮKassa — проверьте shopId и секрет."}
            if "404" in msg or "not_found" in msg.lower():
                return {"ok": True, "msg": "Ключи приняты, платёж-заглушка не найден (это ожидаемо)."}
            return {"ok": False, "msg": f"Ответ ЮKassa: {msg[:180]}"}
    raise HTTPException(404, "Нет такого теста")
