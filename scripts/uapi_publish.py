#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
ТРОЙКА · uapi_publish.py — публикация объявлений продуктов №33–41 на сайт uCoz
(board → load → dir) через uAPI: 1 продукт = 1 объявление, SEO-текст с иконками + фото.

Запускать НА МАШИНЕ, ГДЕ САЙТ ДОСТУПЕН (домашний ПК / bot-hosting):
    python3 uapi_publish.py --base https://x99999.ru
    python3 uapi_publish.py --base https://x99999.ru --only 39     # один продукт
    python3 uapi_publish.py --base https://abat.ucoz.ru            # технический домен
Ключи уже внутри (созданы в панели: Сайт → uAPI, от имени Аббат / seoagent).
Повторный запуск безопасен: существующие объявления пропускаются (дедуп по названию).
"""
import argparse, json, os, sys, time, uuid, urllib.request, urllib.parse, mimetypes

TOKEN_MCP = "STRIPE-LIVE-КЛЮЧ-СКРЫТ"   # MCP / Аббат
TOKEN_SEO = "sk_live_vfRPBq2nnCgfMh-KQPQSB3CicAKFjsij4uCcCiKx0YA"   # seoagent / agentseo

PHOTO_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "ТРОЙКА-фото-товаров")

# (№, цена, SEO-название, краткое превью, ключевые слова для категории, хэштеги)
PRODUCTS = [
 (33, 490, "Домашние задания без слёз: как помочь ребёнку без скандалов",
  "Практическое руководство для родителей: уроки без конфликтов и нервов. Приёмы — применять уже сегодня вечером.",
  ("цифров", "товар", "обучение", "семья", "дет"), "#гайды #семья #учёба #родителям"),
 (34, 390, "5 идей для идеальных выходных с детьми: путешествия по России",
  "Готовые идеи семейных выходных и коротких путешествий по России: маршрут, досуг детей в дороге, сборы.",
  ("путешеств", "туризм", "отдых", "поездк"), "#гайды #путешествия #сдетьми #Россия"),
 (35, 290, "Автопутешествие по России на выходные: ваш идеальный маршрут",
  "Маршрут, остановки, бюджет и вещи, которые нельзя забыть. Поездка в удовольствие, а не в головную боль.",
  ("путешеств", "авто", "поездк", "туризм"), "#гайды #автопутешествие #дорога #Россия"),
 (36, 590, "Бюджет на месяц: пошаговый план без стресса",
  "Как распределить доход, не уйти в минус и откладывать даже с небольшой зарплатой. Готовая логика расчётов.",
  ("финанс", "бюджет", "экономик", "деньги"), "#гайды #бюджет #финансы #семья"),
 (37, 290, "Автопутешествие по России: чек-лист для новичка",
  "Автомобиль, документы, маршрут, ночёвки и бюджет. Пройдите по списку — и вы готовы к дороге.",
  ("путешеств", "авто", "поездк"), "#гайды #автопутешествие #чеклист #новичкам"),
 (38, 390, "Семейный бюджет на 30 дней: планер контроля финансов",
  "Ежедневные короткие шаги, учёт расходов и привычка откладывать. Подойдёт тем, кто никогда не вёл бюджет.",
  ("финанс", "бюджет", "планер", "деньги"), "#гайды #планер #бюджет #финансы"),
 (39, 490, "Меню на неделю для занятых: 7 простых рецептов",
  "Простые рецепты без редких продуктов и многочасовой готовки. «Что приготовить?» решён на неделю вперёд.",
  ("кулинар", "рецепт", "еда", "готовк", "питание"), "#гайды #меню #рецепты #занятым"),
 (40, 690, "Промпты для ИИ: от идеи до готового текста",
  "Рабочие промпты для нейросетей: тексты, идеи, планирование, повседневные задачи. Копируй — и получай результат.",
  ("нейросет", "ии", "технолог", "интернет", "обучение"), "#гайды #нейросети #промпты #ИИ"),
 (41, 590, "Переводчик-супермен: 50+ промптов для точных переводов",
  "50+ промптов, которые превращают нейросеть в профессионального переводчика: документы, письма, переговоры.",
  ("нейросет", "ии", "перевод", "технолог"), "#гайды #перевод #нейросети #промпты"),
]

MODULES = ["board", "load", "dir"]
CAT_HINT = {
    "board": ("цифров", "товар", "услуг", "прода", "прочее", "разное"),
    "load":  ("гайд", "файл", "книг", "программ", "прочее", "разное"),
    "dir":   ("бизнес", "товар", "услуг", "интернет", "прочее", "разное"),
}

def html_msg(num, price, title, short, tags):
    return (
        f"<h3>🎯 {title}</h3>"
        f"<p>{short}</p>"
        f"<p>✅ Проверенное содержание — только практика, без воды;<br>"
        f"✅ Формат «под ключ»: открывай и применяй сразу;<br>"
        f"✅ Подходит новичкам — шаги расписаны по порядку.</p>"
        f"<p>📌 Формат: цифровой товар (файл для скачивания)<br>"
        f"⚡ Выдача: автоматически сразу после оплаты<br>"
        f"💰 Цена: {price} ₽</p>"
        f"<p>🔗 Каталог «Тройки»: <a href=\"https://x99999.ru/\">x99999.ru</a> · "
        f"🛒 Быстрая покупка: бот <b>@www5xxx_mk_bot</b></p>"
        f"<p>{tags}</p>"
    )

def api(base, tok, meth, path, fields=None, file_field=None, file_path=None, timeout=45):
    url = base.rstrip("/") + "/uapi" + path
    hdr = {"Authorization": "Bearer " + tok, "Accept": "application/json"}
    data = None
    if file_field and file_path:
        b = "----" + uuid.uuid4().hex
        parts = []
        for k, v in (fields or {}).items():
            parts.append(f"--{b}\r\nContent-Disposition: form-data; name=\"{k}\"\r\n\r\n{v}\r\n".encode())
        mt = mimetypes.guess_type(file_path)[0] or "application/octet-stream"
        fn = os.path.basename(file_path)
        with open(file_path, "rb") as f:
            fb = f.read()
        parts.append(f"--{b}\r\nContent-Disposition: form-data; name=\"{file_field}\"; filename=\"{fn}\"\r\n"
                     f"Content-Type: {mt}\r\n\r\n".encode() + fb + b"\r\n".encode())
        parts.append(f"--{b}--\r\n".encode())
        data = b"".join(parts)
        hdr["Content-Type"] = "multipart/form-data; boundary=" + b
    else:
        data = urllib.parse.urlencode(fields or {}).encode()
        hdr["Content-Type"] = "application/x-www-form-urlencoded"
    r = urllib.request.Request(url, data=data, headers=hdr, method=meth)
    with urllib.request.urlopen(r, timeout=timeout) as resp:
        body = resp.read().decode("utf-8", "ignore")
    try:
        return resp.status if hasattr(resp, "status") else 200, json.loads(body)
    except Exception:
        return 0, {"raw": body[:300]}

def pick_cat(base, tok, mod):
    st, j = api(base, tok, "GET", f"/{mod}/category")
    cats = j if isinstance(j, list) else j.get("entries") or j.get("categories") or []
    out = []
    for c in cats:
        if isinstance(c, dict) and ("id" in c):
            out.append((int(c["id"]), str(c.get("name", ""))))
    for cid, name in out:
        if any(k in name.lower() for k in CAT_HINT[mod]):
            return cid, name, out
    return (out[0][0], out[0][1], out) if out else (None, "", out)

def existing_titles(base, tok, mod):
    try:
        st, j = api(base, tok, "GET", f"/{mod}")
        items = j if isinstance(j, list) else j.get("entries") or j.get("items") or []
        res = set()
        for it in items:
            if isinstance(it, dict):
                res.add(str(it.get("title", "")).strip().lower())
        return res
    except Exception:
        return set()

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--base", default="https://x99999.ru")
    ap.add_argument("--token", default=TOKEN_MCP)
    ap.add_argument("--only", type=int, default=0, help="только один номер продукта")
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args()
    cats = {}
    for m in MODULES:
        if a.dry_run:
            cats[m] = None
            print(f"[{m}] DRY: категория будет определена при реальном запуске")
            continue
        cid, cname, allc = pick_cat(a.base, a.token, m)
        cats[m] = cid
        print(f"[{m}] категория: {cid} «{cname}» (всего: {len(allc)})")
        time.sleep(1)
    done = 0
    for num, price, title, short, _kw, tags in PRODUCTS:
        if a.only and num != a.only:
            continue
        photo = os.path.join(PHOTO_DIR, f"prod_{num}.png")
        if not os.path.isfile(photo):
            photo = None
        for m in MODULES:
            skip = False
            if not a.dry_run:
                skip = title.strip().lower() in existing_titles(a.base, a.token, m)
            if skip:
                print(f"#{num} [{m}] — уже есть, пропущен")
                continue
            fields = {
                "title": title, "category": cats.get(m) or 1,
                "description": short, "message": html_msg(num, price, title, short, tags),
                "message_type": "html", "description_type": "plain",
                "includehtml_msg": 1, "pending": 0,
            }
            ff = {"board": "cover", "load": "screenshot", "dir": "screenshot"}[m]
            if a.dry_run:
                print(f"#{num} [{m}] DRY: «{title[:60]}…» фото={bool(photo)} поле={ff}")
                continue
            try:
                st, j = api(a.base, a.token, "POST", f"/{m}", fields,
                            file_field=ff, file_path=photo)
                ok = (st == 200 or st == 201) and not (isinstance(j, dict) and j.get("error"))
                print(f"#{num} [{m}] HTTP {st} {'OK' if ok else 'ERR ' + json.dumps(j, ensure_ascii=False)[:160]}")
                if ok:
                    done += 1
            except Exception as e:
                print(f"#{num} [{m}] FAIL {str(e)[:160]}")
            time.sleep(2)
    print(f"ГОТОВО: новых записей {done}")

if __name__ == "__main__":
    main()
