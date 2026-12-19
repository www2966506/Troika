# -*- coding: utf-8 -*-
"""Патч v19.4.15 «личное вмешательство»: объявления на сайте с ссылками и уникальными обложками.

Чинит (скрины от 15.12, x99999.ru board/load/dir):
  1. В текст КАЖДОГО объявления — блок ссылок: витрина x99999.ru/load/, бот покупок,
     канал новинок, контакты (раньше текст был без единой ссылки).
  2. Каталог сайтов (dir): поле URL теперь заполняется витриной — раньше было ПУСТО,
     отсюда site-shot «Invalid query /» и мёртвая кнопка «Перейти на сайт».
  3. ФОТО: каждому товару генерируется УНИКАЛЬНАЯ обложка (PIL, кэш cover_<num>.png);
     раньше все без фото получали одну и ту же картинку из img/ (последнюю по времени).
  4. FIXLINKS был сломан полностью (NameError: url) — починен; теперь ремонт обновляет
     ТЕКСТ и ФОТО у уже размещённых материалов (флаг repaired_415).
  5. Категория доски: «Цифровые товары/Услуги» вместо «Хозяйственные товары».
"""
import re
import sys

P = "/tmp/v19414/app/relay_standalone.py"
src = open(P, encoding="utf-8").read()
n0 = len(src)
log = []


def rep(old, new, tag="\u0437\u0430\u043c\u0435\u043d\u0430"):
    global src
    if src.count(old) < 1:
        log.append(f"❌ {tag}: якорь не найден")
        return
    src = src.replace(old, new, 1)
    log.append(f"✅ {tag}")


# ---------- 1) константа витрины + генератор обложек (перед _map_fields) ----------
rep(
'''def _map_fields(section, h, p):
    """v3: собираем data строго по полям, реально присутствующим в форме.''',
'''_VITRINA = "https://x99999.ru/load/"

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
    """v19.4.15: УНИКАЛЬНАЯ обложка объявления (PIL), кэш relay_work/img/cover_<num>.png.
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
    title = re.sub(r"\\s+", " ", str(p.get("title") or "Цифровой гайд")).strip()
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
    d.text((W0 // 2, y - 6), "— цифровой гайд —", font=f_sml, fill=(235, 238, 245), anchor="ma")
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
    d.text((W0 // 2, H0 - 62), "Магазин гайдов «ТРОЙКА» · x99999.ru",
           font=f_sml, fill=(255, 255, 255), anchor="ma")
    im.save(out)
    return out


def _link_block(p):
    """v19.4.15: ссылочный блок в тексте КАЖДОГО объявления (витрина, бот, канал, контакты)."""
    buy = p.get("buy_link") or "https://t.me/www5xxx_mk_75_bot"
    return ("\\n\\n🔗 Все гайды «Тройки» (витрина): https://x99999.ru/load/"
            "\\n🤖 Заказ и мгновенная выдача файла: " + buy +
            "\\n💬 Канал новинок: https://t.me/poleznye_gaidy"
            "\\n☎️ +7 953 588-51-05 · x99999@ya.ru · Константин")


def _map_fields(section, h, p):
    """v3: собираем data строго по полям, реально присутствующим в форме.''', 'вставка: витрина+обложки+_link_block')

# ---------- 2) тексты board/load/dir с ссылочным блоком ----------
rep(
'''    if section == "board":
        setf("title", p.get("title", ""))
        setf("brief", p.get("brief", ""))
        setf("description", p.get("brief", ""))
        setf("message", p.get("board_message", p.get("brief", "")))
    elif section == "load":
        setf("title", p.get("load_title", p.get("title", "")))
        setf("brief", p.get("brief", ""))
        setf("description", p.get("brief", ""))
        setf("message", p.get("load_desc", p.get("board_message", p.get("brief", ""))))
    else:
        setf("title", p.get("dir_title", p.get("title", "")))
        setf("message", p.get("dir_desc", p.get("brief", "")))
        setf("description", p.get("brief", ""))''',
'''    lb = _link_block(p)
    if section == "board":
        setf("title", p.get("title", ""))
        setf("brief", p.get("brief", ""))
        setf("description", p.get("brief", ""))
        msg_b = p.get("board_message", p.get("brief", ""))
        # v19.4.15: полное объявление ВСЕГДА с витриной, ботом и каналом
        if "x99999.ru/load" not in (msg_b or ""):
            msg_b = (msg_b or "") + lb
        setf("message", msg_b)
    elif section == "load":
        setf("title", p.get("load_title", p.get("title", "")))
        setf("brief", p.get("brief", ""))
        setf("description", p.get("brief", ""))
        msg_l = p.get("load_desc", p.get("board_message", p.get("brief", "")))
        if "x99999.ru/load" not in (msg_l or ""):
            msg_l = (msg_l or "") + lb
        setf("message", msg_l)
    else:
        setf("title", p.get("dir_title", p.get("title", "")))
        msg_d = p.get("dir_desc", p.get("brief", ""))
        if "x99999.ru/load" not in (msg_d or ""):
            msg_d = (msg_d or "") + lb
        setf("message", msg_d)
        setf("description", p.get("brief", "") + lb)  # и краткое в списке — с витриной''')

# ---------- 3) поле «сайт» для dir: больше имён + витрина ----------
rep(
'''    for key in ("asite", "author_site"):
        setf(key, shop)''',
'''    site_val = _VITRINA if section == "dir" else shop
    for key in ("asite", "author_site", "site", "web", "web_site", "website",
                "homepage", "sait", "user_site", "ssite"):
        setf(key, site_val)''')

# ---------- 4) канонический udata: dir получает site/url витрины ----------
rep(
'''    udata = {"category": str(cat), "title": str(title),
             "description": str(brief), "brief": str(brief),
             "message": str(msg), "pending": "0", "comments": "0", "ontop": "0",
             "description_type": "html", "message_type": "html",
             "html_message": "1", "html_brief": "1"}''',
'''    udata = {"category": str(cat), "title": str(title),
             "description": str(brief), "brief": str(brief),
             "message": str(msg), "pending": "0", "comments": "0", "ontop": "0",
             "description_type": "html", "message_type": "html",
             "html_message": "1", "html_brief": "1"}
    if section == "dir":
        # v19.4.15: каталог сайтов БЕЗ url давал site-shot «Invalid query /»
        # и мёртвую кнопку «Перейти на сайт» — теперь URL всегда ведёт в витрину
        udata["site"] = _VITRINA
        udata.setdefault("url", _VITRINA)''')

# ---------- 5) фото: уникальная обложка в цепочке _img_path ----------
rep(
'''def _img_path(num):
    """Фото товара gaid_NN: ищем .jpg / .jpeg / .png (на хостинге лежат png)."""
    idir = os.path.join(WORK, "img")
    for ext in (".jpg", ".jpeg", ".png"):
        p = os.path.join(idir, f"gaid_{num}{ext}")
        if os.path.exists(p):
            return p
    return None''',
'''def _img_path(num, p=None):
    """Фото объявления: gaid_NN.* → УНИКАЛЬНАЯ обложка cover_NN.png (v19.4.15) → None.
    Раньше товары без своего фото получали ОДНУ картинку из img/ (последнюю по времени)."""
    idir = os.path.join(WORK, "img")
    for ext in (".jpg", ".jpeg", ".png"):
        pth = os.path.join(idir, f"gaid_{num}{ext}")
        if os.path.exists(pth):
            return pth
    cov = _cover_png(num, p)
    if cov and os.path.exists(cov):
        return cov
    return None''')

# ---------- 6) _img_path вызовы с продуктом ----------
src = src.replace('ipath = _img_path(p.get("num")) or os.path.join(WORK, "img", p.get("image", ""))',
                  'ipath = _img_path(p.get("num"), p) or os.path.join(WORK, "img", p.get("image", ""))')
log.append("✅ вызовы _img_path с p (2 шт)")

# ---------- 7) _uapi_update: правка с ФОТО ----------
rep(
'''    path = res.get("path") or "/uapi/" + section
    try:
        st, j, txt = _uapi_call("POST", path, data=data)''',
'''    path = res.get("path") or "/uapi/" + section
    files = {}
    try:    # v19.4.15: правка обновляет и фото (уникальная обложка)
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
        st, j, txt = _uapi_call("POST", path, data=data, files=files or None)''')

# ---------- 8) FIXLINKS: починка NameError + причина «ссылки+обложка» ----------
rep(
'''            _urlnote = ""
            if not url:
                u = _resolve_by_search(num, section)''',
'''            _urlnote = ""
            url = res.get("url") or ""
            _was_foreign = bool(url) and ("//" in url and "x99999.ru" not in url)
            if not url:
                u = _resolve_by_search(num, section)''')

rep(
'''            if section == "dir" and not res.get("fixed_dir"):
                reasons.append("кнопка «Перейти на сайт» → магазин")''',
'''            if section == "dir" and not res.get("fixed_dir"):
                reasons.append("кнопка «Перейти на сайт» → магазин")
            if not res.get("repaired_415"):
                reasons.append("ссылки витрины+уникальная обложка (19.4.15)")''')

rep(
'''            if r2.get("ok"):
                if section == "dir":
                    res["fixed_dir"] = 1''',
'''            if r2.get("ok"):
                if section == "dir":
                    res["fixed_dir"] = 1
                res["repaired_415"] = 1''')

# ---------- 9) категории: цифровые/услуги вместо хозяйственных ----------
rep(
'''    want = {"board": ("товар", "вещ", "разн", "прода"),
            "load": ("прода", "товар", "магаз"),
            "dir": ("магаз", "товар", "потре", "интернет")}.get(section, ())
    first = None''',
'''    want = {"board": ("цифров", "программ", "электрон", "обучен", "курс", "книг",
                      "услуг", "бизнес", "интернет", "прода", "разн", "товар"),
            "load": ("гайд", "цифров", "книг", "программ", "магаз", "прода", "товар"),
            "dir": ("интернет", "бизнес", "реклам", "магаз", "услуг", "потре")}.get(section, ())
    avoid = ("хозяйств", "животн", "одежд", "продукт", "строй", "мебел", "бижут")
    best = None
    first = None''')

rep(
'''        if first is None:
            first = val
        if any(w in txt for w in want):
            return val
    return first''',
'''        if first is None:
            first = val
        hit = any(w in txt for w in want)
        bad = any(w in txt for w in avoid)
        if hit and not bad:
            return val
        if hit and best is None:
            best = val
    return best or first''')

# ---------- 10) версия ----------
cnt = src.count("v19.4.14")
src = src.replace("v19.4.14", "v19.4.15")
log.append(f"✅ версия: заменено {cnt} вхождений v19.4.14 → v19.4.15")

open(P, "w", encoding="utf-8").write(src)
print(f"размер: {n0} → {len(src)} байт")
print("\\n".join(log))

rp = "/tmp/v19414/run.py"
rs = open(rp, encoding="utf-8").read()
n2 = rs.count("v19.4.14")
open(rp, "w", encoding="utf-8").write(rs.replace("v19.4.14", "v19.4.15"))
print(f"run.py: {n2} замен версии")
