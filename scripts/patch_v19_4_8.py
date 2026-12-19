# -*- coding: utf-8 -*-
"""v19.4.8 «ВСЁ-В-ОДНОМ»: починка пульта и выдачи + мастер-список площадок.

Диагноз 11.12 (эксперимент юзера + код):
  1) /start «пропадал»: опрос Telegram и тяжёлые циклы РЕКЛАМЩИКА жили в одном
     потоке — команда ждала очереди дольше 20 минут и отбрасывалась фильтром
     «свежести». РЕШЕНИЕ: непрерывный опрос Telegram в ОТДЕЛЬНОМ потоке.
  2) Покупатель получал ПДФ старого примитивного дизайна (41,5 КБ, утечка
     «Скаут → Фабрика → Менеджер») — файлы на хостинге старые. РЕШЕНИЕ: перед
     выдачей файл пересобирается новой дизайн-системой из content_json в БД;
     команда #relay PDF пересобирает всё; при старте — автопрогон.
  3) REPORT писал «board: 0 записей ✅» даже при ошибке API. РЕШЕНИЕ: честные
     статусы + проверка публичной страницы глазами покупателя.
  4) Площадки одни и те же. РЕШЕНИЕ: мастер-список проверенных досок вшивается
     в реестр, режим MASTER ON — работники размещают СТРОГО по списку.
"""
import os
import shutil
import zipfile

SRC_ZIP = "/home/z/my-project/download/relay_v19_4_7_ВСЁ-В-ОДНОМ.zip"
DST = "/tmp/v1948"
if os.path.exists(DST):
    shutil.rmtree(DST)
os.makedirs(DST)
with zipfile.ZipFile(SRC_ZIP) as z:
    z.extractall(DST)
APP = os.path.join(DST, "app")


def load(name):
    return open(os.path.join(APP, name), encoding="utf-8").read()


def save(name, s):
    open(os.path.join(APP, name), "w", encoding="utf-8").write(s)


class Patcher:
    def __init__(self, name):
        self.name = name
        self.s = load(name)

    def rep(self, old, new, tag):
        assert old in self.s, f"{self.name}: НЕ НАЙДЕН анкор: " + tag
        assert self.s.count(old) == 1, f"{self.name}: анкор неуникален: " + tag
        self.s = self.s.replace(old, new)
        print("patch:", self.name, "·", tag, "OK")

    def done(self):
        save(self.name, self.s)


# ================= relay_standalone.py =================
r = Patcher("relay_standalone.py")

# 1) отдельный поток ввода Telegram
r.rep('''            if _enabled():
                _poll_updates()   # v19.4.7 ФИКС: официальный вход getUpdates —
                                  # до сих пор эта функция не вызывалась нигде,
                                  # поэтому пульт не видел команды (25 шт висело)
                _poll_once()''',
      '''            if _enabled():
                _tg_input_kick()  # v19.4.8: опрос Telegram в ОТДЕЛЬНОМ потоке —
                                  # тяжёлые циклы ADV/SCOUT больше не задерживают
                                  # команды пульта (раньше /start ждал очереди
                                  # 20+ минут и отбрасывался фильтром свежести)
                _poll_once()''',
      "вход Telegram вынесен из очереди циклов")

r.rep('''def _poll_updates():''',
      '''_TG_INPUT = {"thr": None}


def _tg_input_loop():
    """v19.4.8: непрерывный опрос Telegram (личка/канал/кнопки) в своём потоке.
    Любой сбой пишется в loop_log, пауза — и дальше; поток не умирает."""
    while True:
        try:
            if _enabled():
                _poll_updates()
        except BaseException as e:  # noqa: BLE001 — поток ввода неубиваемый
            try:
                with open(os.path.join(WORK, "loop_log.txt"), "a", encoding="utf-8") as f:
                    f.write(time.strftime("%d.%m %H:%M:%S") + " tg_input: "
                            + repr(e)[:220] + "\\n")
            except Exception:
                pass
        time.sleep(1.0)


def _tg_input_kick():
    """Запустить поток ввода Telegram один раз (idempotent)."""
    t = _TG_INPUT.get("thr")
    if t is not None and t.is_alive():
        return
    thr = threading.Thread(target=_tg_input_loop, daemon=True, name="tg-input")
    _TG_INPUT["thr"] = thr
    thr.start()


def _poll_updates():''',
      "поток ввода Telegram")

# 2) версия в пульте/пульсе/журнале/баннере/старте
r.rep('"🎛 ПУЛЬТ «ТРОЙКА» v19.4.7 готов. Жми кнопку внизу — или пиши слово "',
      '"🎛 ПУЛЬТ «ТРОЙКА» v19.4.8 готов. Жми кнопку внизу — или пиши слово "',
      "версия в пульте")
r.rep('"text": "#relay> 💡 пульт жив · v19.4.7 · "',
      '"text": "#relay> 💡 пульт жив · v19.4.8 · "',
      "версия в пульсе")
r.rep('"text": "#relay> 🎛 РЕЛЕЙ v19.4.7 запущен · пульт активен. "',
      '"text": "#relay> 🎛 РЕЛЕЙ v19.4.8 запущен · пульт активен. "',
      "версия в старте")

# 3) REPORT: честная проверка сайта + публичная страница глазами покупателя
r.rep('''    for mod in ("board", "load", "dir"):
        try:
            ents = shop_ai._uapi_req(shop_ai.BASE, tok_site, "GET", "/" + mod)
            lst = ents if isinstance(ents, list) else ents.get("entries") or []
            lines.append(f"{mod}: {len(lst)} записей ✅")
        except Exception as e:
            lines.append(f"{mod}: МОЛЧИТ ❌ ({str(e)[:70]})")''',
      '''    for mod in ("board", "load", "dir"):
        try:
            ents = shop_ai._uapi_req(shop_ai.BASE, tok_site, "GET", "/" + mod)
            if isinstance(ents, dict) and ents.get("error"):
                lines.append(f"{mod}: ОШИБКА API ❌ ({str(ents.get('error'))[:60]})")
                continue
            lst = ents if isinstance(ents, list) else ents.get("entries") or []
            if lst:
                lines.append(f"{mod}: {len(lst)} записей ✅")
            else:
                lines.append(f"{mod}: 0 записей ⚠️ ПУСТО — покупатель каталога не видит!")
        except Exception as e:
            lines.append(f"{mod}: МОЛЧИТ ❌ ({str(e)[:70]})")
    try:    # v19.4.8: публичная страница глазами покупателя
        rr = requests.get("https://x99999.ru/load/", timeout=25, headers=UA)
        n_pub = len(re.findall(r'href=["\\'][^"\\']*/load/[^"\\']+["\\']', rr.text))
        if rr.status_code == 200 and n_pub:
            lines.append(f"Публичная /load/: HTTP {rr.status_code}, карточек видно {n_pub} ✅")
        else:
            lines.append(f"Публичная /load/: HTTP {rr.status_code}, карточек {n_pub} ⚠️ "
                         "— САЙТ ДЛЯ ПОКУПАТЕЛЕЙ НЕ ПОЛНОЦЕННЫЙ!")
    except Exception as e:
        lines.append("Публичная /load/: НЕ ОТВЕЧАЕТ ❌ (" + str(e)[:60] + ") — "
                     "покупатели не видят каталог, продажи под угрозой!")''',
      "REPORT: сайт без лжи")

# 4) мастер-список площадок: фильтр целей РЕКЛАМЩИКА
r.rep('''        targets = sorted(
            [d for d, st in sites.items()
             if st.get("status") in ("ready", "needs_reg") and d not in stop
             and not (st.get("cool_until") and _parse_ts(st["cool_until"]) > now0)],
            key=lambda d: -sites[d].get("score", 0))
        targets = targets[:8]''',
      '''        targets = sorted(
            [d for d, st in sites.items()
             if st.get("status") in ("ready", "needs_reg") and d not in stop
             and not (st.get("cool_until") and _parse_ts(st["cool_until"]) > now0)],
            key=lambda d: -sites[d].get("score", 0))
        # v19.4.8: MASTER ON — работники размещают СТРОГО по мастер-списку
        # (домены «source: master» из проверенного реестра + домены, разрешённые
        # админом командой ALLOW). СКАУТ новых досок предлагает, но не публикует.
        if _scfg().get("master_list_only", True):
            _ma = set(_sc_load("master_allow", []))
            drop = [d for d in targets if sites[d].get("source") != "master" and d not in _ma]
            for d in drop:
                sites.setdefault(d, {}).setdefault("notes", "")
                sites[d]["notes"] = ("ожидает проверки мастера (MASTER ON) — "
                                     + str(sites[d].get("notes") or ""))[:140]
            targets = [d for d in targets if d not in drop]
        targets = targets[:8]''',
      "ADV строго по мастер-списку")

# 5) конфиг-флаг + команда MASTER + ALLOW расширен
r.rep('''    "contact_email": "x99999@ya.ru",  # почта в тексте объявлений
}''',
      '''    "contact_email": "x99999@ya.ru",  # почта в тексте объявлений
    "master_list_only": True,  # v19.4.8: TRUE — размещения строго по мастер-списку
}''',
      "флаг master_list_only")

r.rep('''    elif cmd == "allow":
        p = rest.split()
        if len(p) >= 2:
            _stoplist_remove(p[1].lower())
            _send(f"#relay> домен {p[1].lower()} убран из стоп-листа")''',
      '''    elif cmd == "allow":
        p = rest.split()
        if len(p) >= 2:
            _stoplist_remove(p[1].lower())
            _ma = _sc_load("master_allow", [])
            if p[1].lower() not in _ma:
                _ma.append(p[1].lower())
                _sc_save("master_allow", _ma)
            _send(f"#relay> домен {p[1].lower()} убран из стоп-листа и разрешён "
                  "в мастер-режиме (ALLOW)")
    elif cmd == "master":
        # v19.4.8: MASTER ON|OFF — строгий режим площадок (по умолчанию ON)
        p = rest.split()
        v = (p[1].lower() if len(p) > 1 else "on")
        saved = _sc_load("config", {})
        if v in ("off", "no", "выкл"):
            saved["master_list_only"] = False
            _sc_save("config", saved)
            _send("#relay> 📋 MASTER OFF — работники могут размещать на любых "
                  "найденных площадках (старый режим)")
        else:
            saved["master_list_only"] = True
            _sc_save("config", saved)
            _send("#relay> 📋 MASTER ON — размещения СТРОГО по мастер-списку "
                  "(проверенные домены «source: master» + разрешённые ALLOW). "
                  "Список: #relay SITES")''',
      "команды MASTER и ALLOW")

# 6) seed мастер-списка при старте + автопрогон PDF
r.rep('''def start():
    _unpack_img_zip()
    _load_last_id()''',
      '''def _seed_board_registry():
    """v19.4.8: вшить проверенный мастер-список площадок в реестр Скаута.
    Существующие статусы хоста НЕ перезаписываются — добавляются только новые
    домены, у своих проставляется метка source=master."""
    src = os.path.join(WORK, "board_registry_seed.json")
    if not os.path.exists(src):
        return
    try:
        seed = json.load(open(src, encoding="utf-8"))
    except Exception as e:  # noqa: BLE001
        print("seed registry broken:", e)
        return
    sites = _sc_load("sites", {})
    add = 0
    for dom, st in seed.items():
        if dom in sites:
            sites[dom]["source"] = "master"
            continue
        s = dict(st)
        s["source"] = "master"
        s["added"] = "11.12.2026 мастер-список"
        sites[dom] = s
        add += 1
    _sc_save("sites", sites)
    try:    # v19.4.8: доступ к БД через ленивый _db() (в реле нет прямого import db)
        d = _db()
        d.log("Рекламщик", f"Мастер-список площадок: новых {add}, всего в реестре {len(sites)}.")
    except Exception:
        pass
    if add:
        _send(f"#relay> 📋 Мастер-список площадок: добавлено {add} проверенных, "
              f"всего в реестре {len(sites)}. Режим MASTER ON — строго по списку.")


def start():
    _unpack_img_zip()
    _load_last_id()
    try:    # v19.4.8: мастер-список площадок до старта конвейера
        _seed_board_registry()
    except Exception as e:  # noqa: BLE001
        print("seed registry off:", e)
    try:    # v19.4.8: автопрогон PDF нового дизайна по всем товарам БД
        threading.Thread(target=_pdf_startup_regen, daemon=True).start()
    except Exception as e:  # noqa: BLE001
        print("pdf autoregen off:", e)''',
      "seed реестра + автопрогон PDF при старте")

r.rep('''def _tg_input_loop():''',
      '''def _pdf_startup_regen():
    """v19.4.8: через 45 с после старта пересобрать PDF всех товаров БД в новом
    дизайне (однократно; файлы меньше 100 КБ считаются старой вёрсткой)."""
    time.sleep(45)
    try:
        _pdf_regen_all("")
    except Exception as e:  # noqa: BLE001
        try:
            d = _db()
            d.log("Фабрика", "Автопрогон PDF не удался: " + str(e)[:120], "warn")
        except Exception:
            pass


def _tg_input_loop():''',
      "отложка автопрогона PDF")

r.rep('''def _poll_updates():''',
      '''_PDF_MIN_OK = 100 * 1024   # старый примитив ~41 КБ; новый дизайн — заметно больше


def _clean_pdf_title(t):
    for a, b in (("Гайд «", ""), ("Чек-лист «", ""), ("Шаблон «", ""),
                 ("Трекер «", ""), ("Планер ", "Планер "), ("»", "")):
        t = (t or "").replace(a, b)
    return (t or "").strip()


def _pdf_style_num(num):
    """Карта стилей 09.12 (утверждена юзером); вне карты pdf.py решает сам."""
    try:
        num = int(num)
    except Exception:
        return None
    if num in (36, 38, 40, 41, 42, 46, 48, 50, 52):
        return "premium"
    if num in (34, 35, 37, 43, 51):
        return "elegant"
    if num in (33, 39, 45, 47, 49):
        return "workbook"
    return None


def _pdf_regen_all(arg=""):
    """v19.4.8: пересборка PDF в новом дизайне. 'pdf' — все товары БД,
    'pdf 33 52' — диапазон. Идемпотентно: свежие файлы не трогаем."""
    try:
        import accountant as _acc
    except Exception as e:  # noqa: BLE001
        _send("#relay> PDF: модуль кассира недоступен: " + str(e)[:100])
        return
    a = (arg or "").split()
    lo = int(a[0]) if a and a[0].isdigit() else None
    hi = int(a[1]) if len(a) > 1 and a[1].isdigit() else None
    n_ok = n_skip = n_fail = 0
    d = _db()
    for p in d.products():
        try:
            pid = int(p.get("id"))
        except Exception:
            continue
        if lo is not None and pid < lo:
            continue
        if hi is not None and pid > hi:
            continue
        if not (p.get("content_json") or "").strip():
            n_skip += 1
            continue
        try:
            fp = _acc._ensure_fresh_pdf(p, quiet=True)
            path = db.resolve_path(fp) if fp else ""
            if path and os.path.exists(path) and os.path.getsize(path) >= _PDF_MIN_OK:
                n_ok += 1
            else:
                n_fail += 1
        except Exception:  # noqa: BLE001
            n_fail += 1
    _send(f"#relay> 📄 PDF: пересобрано {n_ok}, без контента в БД {n_skip}, "
          f"с ошибкой {n_fail}. Дизайн новый, обложка — по категории.")


def _poll_updates():''',
      "команда PDF (реестр функций)")

r.rep('''    elif cmd == "master":''',
      '''    elif cmd == "pdf":
        threading.Thread(target=_bg, args=(_pdf_regen_all, rest.strip()),
                         daemon=True).start()
        _send("#relay> 📄 Пересборка PDF запущена (новый дизайн, обложки по "
              "категории) — отчёт придёт сюда.")
    elif cmd == "master":''',
      "диспетчер команды PDF")

r.done()

# ================= run.py (версии в шапке/баннере/журнале) =================
q = Patcher("../run.py")
q.rep('"""ТРОЙКА · v19.4.7 «ВСЁ-В-ОДНОМ» — единственный правильный запуск.',
      '"""ТРОЙКА · v19.4.8 «ВСЁ-В-ОДНОМ» — единственный правильный запуск.',
      "шапка run.py")
q.rep('РЕЛЕЙ v19.4.7 (неубиваемый опрос: пульт в личке бота + мост на магазин).',
      'РЕЛЕЙ v19.4.8 (мгновенный пульт: ввод Telegram в отдельном потоке; мост на магазин).',
      "описание run.py")
q.rep('db.log("Система", "Запуск v19.4.7: панель + конвейер + релей (неубиваемый пульт).")',
      'db.log("Система", "Запуск v19.4.8: мгновенный пульт + PDF нового дизайна + мастер-список площадок.")',
      "версия в журнале")
q.rep('print("  Т Р О Й К А  ·  v19.4.7 «ВСЁ-В-ОДНОМ»")',
      'print("  Т Р О Й К А  ·  v19.4.8 «ВСЁ-В-ОДНОМ»")',
      "баннер run.py")
q.done()

# ================= accountant.py =================
a = Patcher("accountant.py")
a.rep('''import db
import publisher''',
      '''import os

import db
import publisher''',
      "import os в кассире")
a.rep('''def try_deliver(sale: dict):''',
      '''_PDF_MIN_OK = 100 * 1024   # v19.4.8: порог «старой вёрстки» (старые файлы ~41 КБ)


def _ensure_fresh_pdf(p: dict, quiet: bool = False):
    """v19.4.8: файл для покупателя — ВСЕГДА нового дизайна. Если файла нет или
    он мал (старая примитивная вёрстка), пересобираем из content_json в БД
    через новую дизайн-систему (app/pdf.py). Возвращает file_path (обновив БД)."""
    try:
        import pdf as pdfmod  # noqa: PLC0415 — новая типография
    except Exception:
        return p.get("file_path")
    fp = (p.get("file_path") or "").strip()
    if not fp:
        try:
            os.makedirs(db.PRODUCTS_DIR, exist_ok=True)
        except Exception:
            pass
        fp = f"products/prod_{p.get('id')}.pdf"
    path = db.resolve_path(fp)
    need = True
    if os.path.exists(path):
        try:
            need = os.path.getsize(path) < _PDF_MIN_OK
        except Exception:
            need = True
    if not need:
        return fp
    content = db.content_of(p) or []
    if not content:
        if not quiet:
            db.log("Кассир", f"PDF №{p.get('id')}: в БД нет content_json — файл не тронут.", "warn")
        return fp
    try:
        prod = {"num": p.get("id"), "title": _clean_title(p.get("title")),
                "subtitle": p.get("subtitle") or "",
                "description": p.get("description") or "", "content": content}
        st = _style_num(p.get("id"))
        if st:
            prod["style"] = st
        d = os.path.dirname(path)
        if d:
            os.makedirs(d, exist_ok=True)
        pdfmod.build(prod, path)
        if (p.get("file_path") or "").strip() != fp:
            db.update_product(p.get("id"), file_path=fp)
        db.log("Кассир", f"PDF №{p.get('id')} пересобран в новом дизайне "
               f"({os.path.getsize(path) // 1024} КБ).")
    except Exception as e:  # noqa: BLE001 — старый файл остаётся рабочим
        db.log("Кассир", f"PDF №{p.get('id')} не пересобран: {str(e)[:130]}", "warn")
    return fp


def _clean_title(t):
    for aa, bb in (("Гайд «", ""), ("Чек-лист «", ""), ("Шаблон «", ""),
                   ("Трекер «", ""), ("Планер ", "Планер "), ("»", "")):
        t = (t or "").replace(aa, bb)
    return (t or "").strip()


def _style_num(num):
    """Карта стилей 09.12: premium/elegant/workbook по номеру товара."""
    try:
        num = int(num)
    except Exception:
        return None
    if num in (36, 38, 40, 41, 42, 46, 48, 50, 52):
        return "premium"
    if num in (34, 35, 37, 43, 51):
        return "elegant"
    if num in (33, 39, 45, 47, 49):
        return "workbook"
    return None


def try_deliver(sale: dict):''',
      "кассир: _ensure_fresh_pdf")

a.rep('''    try:
        publisher.send_document_to(int(chat_id), db.resolve_path(p["file_path"]),''',
      '''    try:
        try:    # v19.4.8: выдаём покупателю файл только нового дизайна
            _ensure_fresh_pdf(p)
        except Exception:
            pass
        publisher.send_document_to(int(chat_id), db.resolve_path(p["file_path"]),''',
      "выдача через свежий PDF")

a.done()

# ================= tgbot.py =================
t = Patcher("tgbot.py")
t.rep('''    if not p.get("file_path"):
        _send(chat_id, "Файл ещё готовится — загляните через пару минут.")
        return''',
      '''    try:    # v19.4.8: файл печатается сразу и в новом дизайне
        import accountant as _acc
        p["file_path"] = _acc._ensure_fresh_pdf(p) or p.get("file_path")
    except Exception:
        pass
    if not p.get("file_path"):
        _send(chat_id, "Файл ещё готовится — загляните через пару минут.")
        return''',
      "покупка: мгновенная печать нового дизайна")
t.done()

# ================= pdf.py: НОВАЯ ТИПОГРАФИЯ (дизайн-система 09.12) =================
# В zip v19.4.7 лежала СТАРАЯ примитивная вёрстка (150 строк, утечка футера
# «Скаут → Фабрика → Менеджер») — покупатель получал именно её. Ставим новую
# дизайн-систему (premium/elegant/workbook, фото-обложки, иконки).
shutil.copy("/home/z/my-project/troika-agent/app/pdf.py",
            os.path.join(APP, "pdf.py"))
print("patch: pdf.py · заменён на дизайн-систему 09.12 OK")
d = Patcher("pdf.py")
d.rep('''    if not os.path.exists(src):
        src = ""
        for cand in sorted(os.listdir(COVERS_DIR)) if os.path.isdir(COVERS_DIR) else []:
            src = os.path.join(COVERS_DIR, cand)
            break''',
      '''    if not os.path.exists(src):
        # v19.4.8: без личного фото — обложка по номеру товара (стабильно для
        # каждого товара, разные товары получают разные фото из пула)
        try:
            pool = sorted(c for c in os.listdir(COVERS_DIR)
                          if c.startswith("prod_") and c.endswith(".png"))
        except Exception:
            pool = []
        if pool and product.get("num"):
            try:
                src = os.path.join(COVERS_DIR, pool[int(product["num"]) % len(pool)])
            except Exception:
                src = ""
        elif pool:
            src = os.path.join(COVERS_DIR, pool[0])''',
      "обложка-фолбэк по номеру товара")
d.done()

# Pillow нужен новой типографии (фото/иконки PNG)
req_path = os.path.join(DST, "requirements.txt")
req = open(req_path, encoding="utf-8").read()
if "Pillow" not in req:
    open(req_path, "a", encoding="utf-8").write("Pillow>=10\n")
    print("patch: requirements.txt · +Pillow OK")

# ================= assets + реестр + шрифты =================
for sub in ("covers", "icons", "fonts"):
    os.makedirs(os.path.join(DST, "assets", sub), exist_ok=True)
src_agent = "/home/z/my-project/troika-agent/assets"
n_cov = n_ico = n_fnt = 0
for f in os.listdir(os.path.join(src_agent, "covers")):
    if f.startswith("prod_") and f.endswith(".png"):
        shutil.copy(os.path.join(src_agent, "covers", f),
                    os.path.join(DST, "assets", "covers", f))
        n_cov += 1
for f in os.listdir(os.path.join(src_agent, "icons")):
    shutil.copy(os.path.join(src_agent, "icons", f),
                os.path.join(DST, "assets", "icons", f))
    n_ico += 1
for f in ("DejaVuSans.ttf", "DejaVuSans-Bold.ttf", "DejaVuSerif.ttf",
          "DejaVuSerif-Bold.ttf"):
    sp = f"/usr/share/fonts/truetype/dejavu/{f}"
    if os.path.exists(sp):
        shutil.copy(sp, os.path.join(DST, "assets", "fonts", f))
        n_fnt += 1
print(f"assets: обложек {n_cov}, иконок {n_ico}, шрифтов {n_fnt}")

# мастер-список площадок в relay_work/
os.makedirs(os.path.join(DST, "relay_work"), exist_ok=True)
shutil.copy("/home/z/my-project/scripts/board_registry_seed.json",
            os.path.join(DST, "relay_work", "board_registry_seed.json"))
print("seed-реестр площадок положен в relay_work/")

# инструкция-установка v19.4.8
open(os.path.join(DST, "ИНСТРУКЦИЯ-УСТАНОВКА.txt"), "w", encoding="utf-8").write(
"""УСТАНОВКА v19.4.8 «ВСЁ-В-ОДНОМ» (11.12.2026) — 3 действия
=========================================================
1) Залить этот zip в корень приложения на bot-hosting (там, где run.py)
2) Распаковать С ЗАМЕНОЙ файлов
3) Перезапустить приложение
   (рекомендуется раз: pip3 install -r requirements.txt — добавилась
    Pillow, чтобы PDF печатались с фото-обложками; без неё PDF тоже
    собираются, но обложка цветной плашкой)

Что нового v19.4.8:
· ПУЛЬТ МГНОВЕННЫЙ: опрос Telegram в отдельном потоке — /start и кнопки
  отвечают за секунды даже во время размещений (раньше команды терялись).
· ВЫДАЧА НОВОГО ДИЗАЙНА: покупателю всегда уходит PDF новой дизайн-системы
  (файлы старой вёрстки пересобираются автоматически; при старте — прогон
  по всем товарам; вручную: #relay PDF [от до]).
· ОТЧЁТ честный: сайт проверяется как глазами покупателя; пустые разделы
  и недоступный сайт теперь alarm, а не ✅.
· ПЛОЩАДКИ: вшит проверенный мастер-список досок; режим MASTER ON —
  работники размещают СТРОГО по списку (#relay MASTER OFF — старый режим,
  #relay SITES — список, #relay ALLOW <домен> — разрешить свою).
""")

# ================= компиляция =================
import py_compile
bad = []
for root, _dirs, files in os.walk(DST):
    for f in files:
        if f.endswith(".py"):
            p = os.path.join(root, f)
            try:
                py_compile.compile(p, doraise=True)
            except Exception as e:  # noqa: BLE001
                bad.append((p, str(e)[:120]))
for root, dirs, files in os.walk(DST):
    if "__pycache__" in dirs:
        shutil.rmtree(os.path.join(root, "__pycache__"), ignore_errors=True)
if bad:
    for p, e in bad:
        print("КОМПИЛЯЦИЯ ПАЛА:", p, e)
    raise SystemExit(1)
print("компиляция: все .py ок")

# ================= zip =================
OUT = "/home/z/my-project/download/relay_v19_4_8_ВСЁ-В-ОДНОМ.zip"
if os.path.exists(OUT):
    os.remove(OUT)
with zipfile.ZipFile(OUT, "w", zipfile.ZIP_DEFLATED) as z:
    for root, dirs, files in os.walk(DST):
        dirs[:] = [x for x in dirs if x != "__pycache__"]
        for f in files:
            p = os.path.join(root, f)
            z.write(p, os.path.relpath(p, DST))
with zipfile.ZipFile(OUT) as z:
    names = z.namelist()
print(f"OK: {OUT} {os.path.getsize(OUT)/1024/1024:.1f} МБ, файлов {len(names)}")
print("seed-реестр в архиве:", "relay_work/board_registry_seed.json" in names)
print("обложки в архиве:", sum(1 for x in names if x.startswith("assets/covers/")))
