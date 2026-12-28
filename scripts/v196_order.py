# -*- coding: utf-8 -*-
"""ТРОЙКА v19.6.0 «ПОРЯДОК» — контейнерный скрипт трёх этапов.

  python3 scripts/v196_order.py db        — ассортимент: только готовые бизнес-планы
  python3 scripts/v196_order.py channel   — канал: удалить посты архива, переобновить
                                            посты и каталог (новые кнопки/ссылки)
  python3 scripts/v196_order.py site      — сайт x99999.ru: удалить объявления о
                                            старых продуктах, выставить витрины

Решение заказчика от 28.12.2026 (пивот «ГОТОВЫЙ СТАРТ»):
  1) фабрика выпускает только готовые бизнес-планы (гайды/чек-листы — в архив);
  2) кнопки постов ведут на живые адреса (канал/бот выдачи 75_bot);
  3) покупка — на странице канала «ГОТОВЫЙ СТАРТ | Готовые бизнес-планы»;
  4) сайт: одно объявление = витрина схожих по тематике планов (экономия места).
"""
import json
import os
import re
import sys
import time

BASE_DIR = "/home/container"
APP = os.path.join(BASE_DIR, "app")
sys.path.insert(0, APP)
os.chdir(BASE_DIR)

import db  # noqa: E402
import publisher  # noqa: E402
import shop_ai  # noqa: E402

REPORT = {"db": {}, "channel": {}, "site": {}}
CHANNEL = (db.get_setting("tg_channel") or "@poleznye_gaidy").strip()
CH_USER = CHANNEL.lstrip("@").split("/")[-1]
SHOP_UN = "www5xxx_mk_75_bot"          # живой адрес бота выдачи (старый мёртв)
SITE = "https://x99999.ru"

# Решение по ассортименту (классификация согласована с приказом «только
# готовые бизнес-планы»): фабричные товары-БИЗНЕСЫ (продажа шаблонов/чек-листов/
# промптов/гайдов, услуги, производство) — остаются; бытовые гайды, курсы,
# планеры «для себя» — в архив.
KEEP_FACTORY = {
    240: 550,  # Создание и продажа гайда по автопутешествию по Золотому кольцу
    244: 550,  # Продажа системы уборки «Чистый дом за 30 минут»
    255: 550,  # Продажа готовых шаблонов для отмены навязанных услуг
    266: 550,  # Продажа чек-листа «Как накопить на мечту»
    273: 550,  # Создание и продажа чек-листа «Кошка к переезду на дачу»
    287: 550,  # Продажа планера для первых клиентов в Telegram
    297: 550,  # Продажа чек-листа «Режим дня школьника»
    304: 550,  # Разработка и продажа рабочего планера (дети и домашняя работа)
    313: 550,  # Продажа готовых шаблонов для самостоятельного оформления РВП
    317: 800,  # Организация безопасных пиротехнических шоу (услуга)
    322: 550,  # Создание и продажа чек-листа по налоговому вычету
    323: 550,  # Продажа чек-листа по налоговому вычету
    327: 550,  # Продажа готовых промптов для ChatGPT
    333: 550,  # Создание и продажа чек-листа для запуска на маркетплейсах
}


# ---------------------------------------------------------------- Telegram
def _tg(method, **payload):
    import requests
    tok = db.get_setting("tg_bot_token")
    r = requests.post(f"https://api.telegram.org/bot{tok}/{method}",
                      json=payload, timeout=30)
    try:
        return r.json()
    except Exception:
        return {"ok": False, "description": r.text[:120]}


def stage_db():
    """Ассортимент: архив не-бизнесовых фабричных товаров, цена по линейке."""
    pubs = db.products(status="published")
    archived, repriced, kept = [], [], []
    for p in pubs:
        pid = int(p["id"])
        if pid > 140 and pid not in KEEP_FACTORY:
            db.update_product(pid, status="archived")
            archived.append(pid)
        elif pid in KEEP_FACTORY:
            want = KEEP_FACTORY[pid]
            if int(float(p.get("price_rub") or 0)) != want:
                db.update_product(pid, price_rub=want)
                repriced.append((pid, want))
            kept.append(pid)
        else:
            kept.append(pid)
    total = len(db.products(status="published"))
    REPORT["db"] = {"архив": archived, "пересчитано цен": repriced,
                    "осталось планов": total}
    print(f"[db] в архив: {len(archived)}; цены по линейке: {repriced}; "
          f"итого планов в продаже: {total}")
    db.log("Порядок v19.6.0", f"Ассортимент приведён к «ГОТОВЫЙ СТАРТ»: в архив "
            f"{len(archived)} бытовых гайдов/курсов, в продаже {total} готовых "
            "бизнес-планов (550/800/2800 ₽).")


def stage_channel():
    """Канал: посты архивных товаров удаляем, посты и каталог переобновляем."""
    gone = 0
    for p in db.products(status="archived"):
        mid = p.get("tg_message_id")
        if mid:
            try:
                j = _tg("deleteMessage", chat_id=CHANNEL, message_id=int(mid))
                if j.get("ok") or "message to delete not found" in str(j.get("description", "")):
                    db.update_product(p["id"], tg_message_id="")
                    gone += 1
            except Exception:
                pass
            time.sleep(0.7)
    print(f"[channel] удалено постов архива: {gone}")

    # переобновление постов живых планов: текст + НОВЫЕ кнопки (покупка в канале)
    db.set_setting("posts_kb_fix_done_196", "")
    fixed = publisher.fix_old_posts()
    # каталог канала: пересборка из актуального «published»
    cat = False
    try:
        import relay_standalone as rs
        cat = bool(rs._catpost_update())
    except Exception as e:
        cat = f"fallback ({str(e)[:80]})"
        mid = 0
        try:
            mid = int(db.get_setting("catpost_msg_id") or 0)
        except Exception:
            mid = 0
        if mid:
            items = db.products(status="published")
            text = (f"🛍 <b>КАТАЛОГ «ГОТОВЫЙ СТАРТ»</b>\n"
                    f"📦 Готовых бизнес-планов: <b>{len(items)}</b> — выбери раздел в "
                    "кнопках ниже.\nОплата СБП/картой прямо в канале, файл — по кнопке "
                    "«📁 Получить файл».")
            kb = {"inline_keyboard": [[{"text": "📁 Получить купленный план",
                                        "url": f"https://t.me/{SHOP_UN}"}]]}
            j = _tg("editMessageText", chat_id=CHANNEL, message_id=mid, text=text,
                    parse_mode="HTML", reply_markup=kb, disable_web_page_preview=True)
            cat = bool(j.get("ok"))
    print(f"[channel] переобновлено постов: {fixed}; каталог обновлён: {cat}")
    REPORT["channel"] = {"удалено постов архива": gone, "переобновлено постов": fixed,
                         "каталог": str(cat)}


# ---------------------------------------------------------------- сайт (uAPI)
UAPI_TOKEN = os.environ.get("UAPI_TOKEN", "")
if not UAPI_TOKEN:
    for cand in (os.path.join(BASE_DIR, "relay_work", "uapi_keys.json"),
                 "/home/z/my-project/История/КЛЮЧИ-НЕЙРОСЕТИ-и-ДОСТУПЫ.txt"):
        try:
            if cand.endswith(".json"):
                UAPI_TOKEN = str(json.load(open(cand)).get("token") or "").strip()
            elif os.path.isfile(cand):
                m = re.search(r"sk_live_[A-Za-z0-9]+", open(cand, encoding="utf-8").read())
                UAPI_TOKEN = m.group(0) if m else ""
        except Exception:
            UAPI_TOKEN = ""
if not UAPI_TOKEN:
    raise SystemExit("UAPI_TOKEN не найден: положи relay_work/uapi_keys.json "
                     "или задай переменную окружения UAPI_TOKEN")

_KEYMAP = {"board": "ads", "load": "loads", "dir": "sites"}
_OLD_MARKS = ("бизнес-план", "бизнес план", "гайд", "гид по", "чек-лист",
              "планер", "готовый старт")


def _uapi(mod, meth, path="", fields=None, file_field=None, file_path=None):
    import random
    import urllib.parse
    import urllib.request
    url = f"{SITE}/uapi/{mod}{path}"
    hdr = {"Authorization": "Bearer " + UAPI_TOKEN, "Accept": "application/json"}
    data = None
    if meth == "GET" and fields:
        # v19.6.1: GET-параметры у uCoz живут ТОЛЬКО в query-string
        url += "?" + urllib.parse.urlencode(fields)
        fields = None
    if fields or file_path:
        b = "----bnd" + str(random.randint(10 ** 9, 10 ** 12))
        parts = []
        for k, v in (fields or {}).items():
            parts.append((f"--{b}\r\nContent-Disposition: form-data; name=\"{k}\"\r\n\r\n{v}\r\n")
                         .encode())
        if file_field and file_path and os.path.isfile(file_path):
            parts.append((f"--{b}\r\nContent-Disposition: form-data; name=\"{file_field}\"; "
                          f"filename=\"{os.path.basename(file_path)}\"\r\n"
                          f"Content-Type: image/png\r\n\r\n").encode()
                         + open(file_path, "rb").read() + b"\r\n")
        parts.append(f"--{b}--\r\n".encode())
        data = b"".join(parts)
        hdr["Content-Type"] = f"multipart/form-data; boundary={b}"
    req = urllib.request.Request(url, data=data, headers=hdr, method=meth)
    with urllib.request.urlopen(req, timeout=90) as r:
        body = r.read().decode("utf-8", "ignore")
    try:
        return json.loads(body)
    except Exception:
        return {"raw": body[:300]}


def _all_entries(mod):
    """Все записи модуля (с пагинацией через query-string ?page=N)."""
    out, page = [], 1
    seen = set()
    while True:
        j = _uapi(mod, "GET", "", {"page": str(page)})
        lst = (j.get(_KEYMAP.get(mod, "entries")) or []) if isinstance(j, dict) else (j or [])
        newcnt = 0
        for e in lst:
            if isinstance(e, dict):
                eid = str(e.get("id") or "")
                if eid and eid not in seen:
                    seen.add(eid)
                    out.append(e)
                    newcnt += 1
        pages = int((j or {}).get("pages") or 1) if isinstance(j, dict) else 1
        if newcnt == 0 or page >= min(pages, 60):
            break
        page += 1
        time.sleep(0.3)
    return out


_SHOWCASE_MARKS = ("витрина «готовый старт»", "мега-пакет: все бизнес-планы",
                   "оплата сбп/картой происходит прямо в канале")


def _is_our_old_entry(e):
    """Объявление О СТАРОМ ПРОДУКТЕ (гайды/чек-листы/планы линейки) —
    отличаем от обычного контента сайта по маркерам наших материалов.
    Новые витрины v19.6.0 НЕ трогаем."""
    title = str(e.get("title") or "").lower()
    msg = str(e.get("message") or e.get("description") or "").lower()
    if any(m in title for m in _SHOWCASE_MARKS) or \
            any(m in msg for m in _SHOWCASE_MARKS):
        return False
    if any(m in title for m in _OLD_MARKS):
        return True
    if "готовый старт" in msg or "x99999.ru/load" in msg or "t.me/www5xxx_mk" in msg:
        return True
    return False


def _cover(title, subtitle, out_path):
    from PIL import Image, ImageDraw, ImageFont
    W, H = 820, 460
    im = Image.new("RGB", (W, H), (15, 27, 45))
    d = ImageDraw.Draw(im)
    for y in range(H):  # лёгкий градиент
        k = y / H
        d.line([(0, y), (W, y)], fill=(int(15 + 18 * k), int(27 + 26 * k), int(45 + 40 * k)))
    d.rectangle([6, 6, W - 7, H - 7], outline=(96, 140, 200), width=2)
    fb = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
    fr = "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"
    f_b = ImageFont.truetype(fb, 40)
    f_s = ImageFont.truetype(fr, 24)
    d.text((W // 2, 54), "— витрина «ГОТОВЫЙ СТАРТ» —", font=f_s,
           fill=(190, 210, 235), anchor="ma")
    words, lines, cur = title.split(" "), [], ""
    for w in words:
        t2 = (cur + " " + w).strip()
        if len(t2) > 30 and cur:
            lines.append(cur)
            cur = w
        else:
            cur = t2
        if len(lines) == 2:
            break
    if cur and len(lines) < 2:
        lines.append(cur)
    y = 150
    for ln in lines:
        d.text((W // 2, y), ln, font=f_b, fill=(255, 255, 255), anchor="ma")
        y += 56
    d.text((W // 2, y + 16), subtitle, font=f_s, fill=(255, 205, 120), anchor="ma")
    d.text((W // 2, H - 58), "Бизнес-планы «ГОТОВЫЙ СТАРТ» · x99999.ru",
           font=f_s, fill=(200, 214, 235), anchor="ma")
    im.save(out_path)
    return out_path


def _showcase(mod, key, head, items, cat_id, covers_dir):
    """Одно объявление = витрина схожих по тематике бизнес-планов."""
    n = len(items)
    prices = sorted({int(float(p.get("price_rub") or 0)) for p in items}) or [550]
    title = f"{head} — витрина «ГОТОВЫЙ СТАРТ» ({n} планов от {prices[0]} ₽)"
    rows = []
    for p in items[:14]:
        t = str(p.get("title") or "").strip()
        pr = int(float(p.get("price_rub") or 0))
        rows.append(f"<li>«{t}» — <b>{pr} ₽</b> — "
                    f"<a href=\"https://t.me/{SHOP_UN}?start=buy_{p['id']}\">📁 Получить файл</a></li>")
    more = f"<p>…и ещё {n - 14} планов этого раздела — полный каталог в канале и на сайте.</p>" \
        if n > 14 else ""
    html = (
        f"<h3>🎯 {head}</h3>"
        f"<p>Готовые бизнес-планы «ГОТОВЫЙ СТАРТ» по одной теме: вложения, пошаговый "
        f"план запуска, доход и риски. В этой витрине — <b>{n}</b> планов, цена от "
        f"{prices[0]} ₽ (линейка {(' / '.join(str(x) for x in prices))} ₽).</p>"
        f"<p><b>Планы витрины:</b></p><ul>{''.join(rows)}</ul>{more}"
        f"<p>💳 <b>Как купить:</b> оплата СБП/картой происходит ПРЯМО В КАНАЛЕ "
        f"<a href=\"https://t.me/{CH_USER}\">«ГОТОВЫЙ СТАРТ | Готовые бизнес-планы»</a> — "
        f"открой план, нажми «🛒 Купить» (реквизиты появятся одним нажатием), после оплаты "
        f"жми «📁 Получить файл» — бот выдачи пришлёт PDF автоматически.</p>"
        f"<p>💬 Вопросы — ИИ-консультанту: <a href=\"https://t.me/x99999_mk_ai_75_bot\">"
        f"@x99999_mk_ai_75_bot</a></p>"
        f"<p>📞 +7 953 588-51-05 · ✉️ x99999@ya.ru · Константин<br>"
        f"🌐 Каталог: <a href=\"{SITE}/load/\">x99999.ru/load/</a> · "
        f"📢 Новинки: <a href=\"https://t.me/{CH_USER}\">канал «ГОТОВЫЙ СТАРТ»</a></p>")
    cov = _cover(head, f"планов: {n} · от {prices[0]} ₽",
                 os.path.join(covers_dir, f"{mod}_{key}.png"))
    ff = {"board": "cover", "load": "screenshot", "dir": "screenshot"}[mod]
    fields = {"title": title, "category": str(cat_id),
              "description": f"Витрина готовых бизнес-планов «ГОТОВЫЙ СТАРТ»: {n} планов "
                             f"от {prices[0]} ₽. Оплата СБП/картой в канале, файл — автоматически.",
              "message": html, "message_type": "html", "includehtml_msg": 1, "pending": 0}
    j = _uapi(mod, "POST", "", fields, file_field=ff, file_path=cov)
    err = j.get("error") if isinstance(j, dict) else None
    return title, (None if err else json.dumps(j, ensure_ascii=False)[:80]), err


def _mega_showcase(mod, cat_id, covers_dir):
    mega = db.product_by_id(140)
    if not mega:
        return None
    title = ("⭐ Мега-пакет: ВСЕ бизнес-планы «ГОТОВЫЙ СТАРТ» одним файлом "
             "(2800 ₽) — витрина")
    html = (
        f"<h3>🎯 Мега-пакет «ГОТОВЫЙ СТАРТ»</h3>"
        f"<p>Весь ассортимент проекта — все готовые бизнес-планы линейки одним файлом: "
        f"онлайн-заработок, услуги в городе, производство дома. Вместо "
        f"{len(db.products(status='published')) - 1} отдельных планов — один PDF за "
        f"<b>2800 ₽</b> (выгода более 80%).</p>"
        f"<p>📁 Получить файл: <a href=\"https://t.me/{SHOP_UN}?start=buy_140\">"
        f"бот выдачи — план №140</a></p>"
        f"<p>💳 Оплата СБП/картой прямо в канале "
        f"<a href=\"https://t.me/{CH_USER}\">«ГОТОВЫЙ СТАРТ | Готовые бизнес-планы»</a>: "
        f"открой пост мега-пакета, «🛒 Купить», после оплаты файл придёт автоматически.</p>"
        f"<p>📞 +7 953 588-51-05 · ✉️ x99999@ya.ru · Константин · "
        f"🌐 <a href=\"{SITE}/load/\">x99999.ru/load/</a></p>")
    cov = _cover("Мега-пакет: все бизнес-планы", "одним файлом · 2800 ₽",
                 os.path.join(covers_dir, f"{mod}_mega.png"))
    ff = {"board": "cover", "load": "screenshot", "dir": "screenshot"}[mod]
    fields = {"title": title, "category": str(cat_id),
              "description": "Мега-пакет: все готовые бизнес-планы «ГОТОВЫЙ СТАРТ» "
                             "одним файлом за 2800 ₽.",
              "message": html, "message_type": "html", "includehtml_msg": 1, "pending": 0}
    j = _uapi(mod, "POST", "", fields, file_field=ff, file_path=cov)
    err = j.get("error") if isinstance(j, dict) else None
    return title, (None if err else json.dumps(j, ensure_ascii=False)[:80]), err


def stage_site():
    """Сайт: чистим объявления о старых продуктах, публикуем витрины."""
    covers = os.path.join(BASE_DIR, "relay_work", "v196_covers")
    os.makedirs(covers, exist_ok=True)
    rep = {}
    for mod in ("board", "load", "dir"):
        r = {"удалено старых": 0, "витрин размещено": 0, "ошибки": []}
        # 1) что там сейчас
        try:
            entries = _all_entries(mod)
        except Exception as e:
            rep[mod] = {"ошибка списка": str(e)[:120]}
            continue
        olds = [e for e in entries if _is_our_old_entry(e)]
        r["на сайте записей"] = len(entries)
        r["наших старых"] = len(olds)
        # 2) удаляем ТОЛЬКО объявления о старых продуктах
        for e in olds:
            eid = e.get("id") or e.get("ad_id") or e.get("load_id") or e.get("site_id")
            if not eid:
                continue
            try:
                # v19.6.1: правильный uAPI-путь удаления — /{mod}/entry?id=N
                j = _uapi(mod, "DELETE", f"/entry?id={eid}")
                if isinstance(j, dict) and (j.get("success") or
                                            "удалён" in str(j).lower()):
                    r["удалено старых"] += 1
                else:
                    r["ошибки"].append(f"#{eid}: {str(j)[:70]}")
            except Exception as ex:
                r["ошибки"].append(f"#{eid}: {str(ex)[:60]}")
            time.sleep(0.9)
        # 3) категория «Готовый бизнес-план» (создаём, если нет)
        cat_id = None
        try:
            cats = _uapi(mod, "GET", "/category")
            lst = cats if isinstance(cats, list) else (cats.get("entries") or
                                                       cats.get("categories") or [])
            for c in lst:
                if "готовый бизнес-план" in str(c.get("name", "")).lower():
                    cat_id = int(c["id"])
                    break
            if not cat_id:
                j = _uapi(mod, "POST", "/category", {"name": "Готовый бизнес-план"})
                cat_id = int(((j.get("response") or j).get("id")) or 0) or None
        except Exception as ex:
            r["ошибки"].append("категория: " + str(ex)[:60])
        if not cat_id:
            try:
                cats = _uapi(mod, "GET", "/category")
                lst = cats if isinstance(cats, list) else (cats.get("entries") or
                                                           cats.get("categories") or [])
                cat_id = int(lst[0]["id"]) if lst else 1
            except Exception:
                cat_id = 1
        # 4) витрины по разделам ассортимента
        items = db.products(status="published")
        groups = {"online": [], "services": [], "production": []}
        for p in items:
            if int(p["id"]) == 140:
                continue
            groups.setdefault(shop_ai._classify_cat(str(p.get("title") or "")),
                              []).append(p)
        heads = {"online": "💻 Бизнес-планы: Онлайн-заработок и нейросети",
                 "services": "🛠 Бизнес-планы: Заработок в городе и услуги",
                 "production": "🏭 Бизнес-планы: Производство дома"}
        existing = {str(e.get("title") or "").strip().lower() for e in
                    _all_entries(mod)}
        for key in ("online", "services", "production"):
            its = sorted(groups.get(key) or [], key=lambda x: x["id"])
            if not its:
                continue
            head = heads[key]
            if any(t.startswith(head.lower()[:30]) for t in existing):
                continue
            t, ok, err = _showcase(mod, key, head, its, cat_id, covers)
            if ok:
                r["витрин размещено"] += 1
            else:
                r["ошибки"].append(f"{key}: {str(err)[:90]}")
            time.sleep(1.5)
        # 5) мега-пакет
        if not any("мега-пакет" in t for t in existing):
            t, ok, err = _mega_showcase(mod, cat_id, covers)
            if ok:
                r["витрин размещено"] += 1
            else:
                r["ошибки"].append(f"mega: {str(err)[:90]}")
            time.sleep(1.5)
        rep[mod] = r
        print(f"[site] {mod}: {r}")
        db.log("Порядок v19.6.0", f"Сайт {mod}: удалено старых объявлений "
               f"{r['удалено старых']}, витрин размещено {r['витрин размещено']}.")
    REPORT["site"] = rep
    try:
        with open(os.path.join(BASE_DIR, "relay_work", "v196_order_report.json"),
                  "w", encoding="utf-8") as f:
            json.dump(REPORT, f, ensure_ascii=False, indent=1)
    except Exception:
        pass


if __name__ == "__main__":
    stage = sys.argv[1] if len(sys.argv) > 1 else "all"
    if stage in ("db", "all"):
        stage_db()
    if stage in ("channel", "all"):
        stage_channel()
    if stage in ("site", "all"):
        stage_site()
    print("V196-ORDER DONE:", json.dumps(REPORT, ensure_ascii=False)[:600])
