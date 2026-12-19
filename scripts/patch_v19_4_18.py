# -*- coding: utf-8 -*-
"""Патч v19.4.18 — три жалобы юзера от 16.12:

1) «Бот отправляет на страницу Полезные материалы, гайды отчёт» — УТЕЧКА
   техпереписки в публичный канал: _send/_send_photo/_send_doc при
   отсутствии пульта падали в фолбэк CHANNEL. Теперь техсообщения НИКОГДА
   не выходят в канал: пульт → admin_chat_id → очередь outbox. Плюс дедуп
   тяжёлых команд (двойное «ГОТОВО: новых 9» в 08:13 и 08:14).

2) «В магазине Полезные гайды (наша тройка) не публикуются новые продукты» —
   магазин/витрина читают relay_work/tasks.json, который замирал, если MAKE
   не сходился. Добавлен #relay SHOPSYNC: контроль качества застрявших
   черновиков + дозапись ВСЕХ одобренных в tasks.json + сброс кэша папок +
   честный отчёт по полкам. Авторазморозка в авто-фабрике и MAKE.

3) «Переделать все старые файлы как переделанный образец» — #relay PDF FORCE:
   accountant._ensure_fresh_pdf(force=True) пересобирает КАЖДЫЙ PDF БД новым
   генератором (разные дизайны premium/elegant/workbook, обложки-фото,
   живые ссылки), а не только битые/мелкие.
"""
P = "/tmp/v19418/app/relay_standalone.py"
src = open(P, encoding="utf-8").read()
n0 = len(src)
log = []


def rep(old, new, tag=""):
    global src
    if src.count(old) < 1:
        log.append(f"❌ {tag}: якорь не найден")
        return
    src = src.replace(old, new, 1)
    log.append(f"✅ {tag}")


# ---------- 1) глобалы дедупа ----------
rep(
'''_post_lock = threading.Lock()   # v15: команды приходят и из tgbot, и из скрейпа — нужен мьютекс''',
'''_post_lock = threading.Lock()   # v15: команды приходят и из tgbot, и из скрейпа — нужен мьютекс
_CMD_SEEN = {}   # v19.4.18: дедуп тяжёлых команд (tgbot-мост + скрейп давали двойные «ГОТОВО»)
_HEAVY_CMDS = {"run", "api", "make", "fixlinks", "verify", "pdf", "shopsync",
               "sync", "seed", "vitall", "vitrina", "uapi", "scout", "adv",
               "trends", "vk", "fill", "content", "master", "vkpage"}''',
"глобалы дедупа")

# ---------- 2) _send: без фолбэка в публичный канал ----------
rep(
'''def _send(text):
    """Отправка техпереписки: пульт (личка) → админ из БД → канал; при полном сбое — очередь."""
    chat = _PULT_CHAT.get("id") or _admin_chat() or CHANNEL
    ok, _err = _tg_post("sendMessage", {"chat_id": chat, "text": text[:3900]})
    if not ok and chat != CHANNEL:
        ok, _err = _tg_post("sendMessage", {"chat_id": CHANNEL, "text": text[:3900]})
    if ok:
        return True
    try:
        with _outbox_lock:
            ob = _outbox_load()
            ob.append([time.strftime("%H:%M:%S"), text[:2000]])
            open(_OUTBOX, "w", encoding="utf-8").write(
                json.dumps(ob[-40:], ensure_ascii=False))
    except Exception:
        pass
    return False''',
'''def _outbox_queue(text):
    """v19.4.18: техсообщение в очередь outbox — доставим, когда пульт
    привяжут (кнопка в личке бота). В публичный канал НЕ попадает."""
    try:
        with _outbox_lock:
            ob = _outbox_load()
            ob.append([time.strftime("%H:%M:%S"), str(text)[:2000]])
            open(_OUTBOX, "w", encoding="utf-8").write(
                json.dumps(ob[-40:], ensure_ascii=False))
    except Exception:
        pass


def _send(text):
    """v19.4.18: техпереписка НИКОГДА не выходит в публичный канал (жалоба
    юзера: «[API load] ГОТОВО...» выходил в канал новинок). Маршрут:
    пульт (личка) → админ из БД → очередь outbox. Продуктовые посты канала
    публикуются отдельными функциями, их это не касается."""
    chat = _PULT_CHAT.get("id") or _admin_chat()
    if not chat:
        _outbox_queue(text)
        return False
    ok, _err = _tg_post("sendMessage", {"chat_id": chat, "text": text[:3900]})
    if not ok:
        _outbox_queue(text)
        return False
    return True''',
"_send без канала")

# ---------- 3) _flush_outbox: доставка только админу ----------
rep(
'''        rest = []
        sent_any = False
        for item in ob[-20:]:
            ts, txt = item
            ok, _err = _tg_post("sendMessage",
                                {"chat_id": CHANNEL, "text": txt[:3900]})''',
'''        rest = []
        sent_any = False
        chat = _PULT_CHAT.get("id") or _admin_chat()
        if not chat:
            return          # v19.4.18: некуда доставлять — ждём привязки пульта
        for item in ob[-20:]:
            ts, txt = item
            ok, _err = _tg_post("sendMessage",
                                {"chat_id": chat, "text": txt[:3900]})''',
"_flush_outbox без канала")

# ---------- 4) _send_photo: только админу ----------
rep(
'''def _send_photo(path, caption=""):
    """v17: фото и капчи — сначала в ЛИЧКУ админа (техпереписка только там),
    при сбое — канал."""
    chat = _admin_chat() or CHANNEL
    try:
        with open(path, "rb") as f:
            r = requests.post(f"https://api.telegram.org/bot{TOKEN}/sendPhoto",
                              data={"chat_id": chat, "caption": caption[:900]},
                              files={"photo": (os.path.basename(path), f)}, timeout=120)
            okj = True
            try:
                okj = bool(r.json().get("ok"))
            except Exception:
                okj = False
            if not okj and chat != CHANNEL:
                f.seek(0)
                requests.post(f"https://api.telegram.org/bot{TOKEN}/sendPhoto",
                              data={"chat_id": CHANNEL, "caption": caption[:900]},
                              files={"photo": (os.path.basename(path), f)}, timeout=120)
    except Exception as e:
        _send(f"#relay> фото не ушло: {str(e)[:120]}")''',
'''def _send_photo(path, caption=""):
    """v19.4.18: фото и капчи — ТОЛЬКО в пульт/личку админа; в публичный канал
    техфото не утекают. Некуда слать — подпись уходит в очередь outbox."""
    chat = _PULT_CHAT.get("id") or _admin_chat()
    if not chat:
        _outbox_queue("[фото] " + (caption or os.path.basename(path)))
        return
    try:
        with open(path, "rb") as f:
            r = requests.post(f"https://api.telegram.org/bot{TOKEN}/sendPhoto",
                              data={"chat_id": chat, "caption": caption[:900]},
                              files={"photo": (os.path.basename(path), f)}, timeout=120)
            try:
                okj = bool(r.json().get("ok"))
            except Exception:
                okj = False
            if not okj:
                _outbox_queue("[фото не ушло] " + (caption or ""))
    except Exception as e:
        _outbox_queue("[фото не ушло] " + (caption or "") + " " + str(e)[:80])''',
"_send_photo без канала")

# ---------- 5) _send_doc: только админу ----------
rep(
'''def _send_doc(path, caption=""):
    """v17: файл (tasks.json / results.json) — в личку админа."""
    chat = _admin_chat() or CHANNEL''',
'''def _send_doc(path, caption=""):
    """v19.4.18: файл (tasks.json / results.json) — только в пульт/личку админа."""
    chat = _PULT_CHAT.get("id") or _admin_chat()
    if not chat:
        _outbox_queue("[файл] " + (caption or os.path.basename(path)))
        return''',
"_send_doc без канала")

# ---------- 6) дедуп в _handle ----------
rep(
'''def _handle(text):
    parts = text.split(maxsplit=1)
    rest = parts[1] if len(parts) > 1 else ""
    head = rest.split(maxsplit=2)
    cmd = head[0].lower() if head else ""''',
'''def _handle(text):
    parts = text.split(maxsplit=1)
    rest = parts[1] if len(parts) > 1 else ""
    head = rest.split(maxsplit=2)
    cmd = head[0].lower() if head else ""
    # v19.4.18: тяжёлая команда, повторённая раньше 5 мин (двойной вход
    # tgbot-мост + скрейп или повторный пост) — второй раз НЕ запускается:
    # раньше это давало два одинаковых «ГОТОВО» и двойной RUN
    if cmd in _HEAVY_CMDS:
        key = " ".join((text or "").split())
        now = time.time()
        if now - _CMD_SEEN.get(key, 0) < 300:
            return
        _CMD_SEEN[key] = now''',
"дедуп в _handle")

# ---------- 7) PDF FORCE ----------
rep(
'''def _pdf_regen_all(arg=""):
    """v19.4.8: пересборка PDF в новом дизайне. 'pdf' — все товары БД,
    'pdf 33 52' — диапазон. Идемпотентно: свежие файлы не трогаем."""
    try:
        import accountant as _acc
    except Exception as e:  # noqa: BLE001
        _send("#relay> PDF: модуль кассира недоступен: " + str(e)[:100])
        return
    a = (arg or "").split()
    lo = int(a[0]) if a and a[0].isdigit() else None
    hi = int(a[1]) if len(a) > 1 and a[1].isdigit() else None''',
'''def _pdf_regen_all(arg=""):
    """v19.4.18: пересборка PDF в новом дизайне. 'pdf' — только битые/мелкие
    файлы (идемпотентно), 'pdf force' — ВСЕ товары БД ПРИНУДИТЕЛЬНО (юзер:
    «переделать все старые файлы как образец»: разные дизайны
    premium/elegant/workbook, обложки-фото, живые ссылки, консультант),
    'pdf 33 52' — диапазон."""
    try:
        import accountant as _acc
    except Exception as e:  # noqa: BLE001
        _send("#relay> PDF: модуль кассира недоступен: " + str(e)[:100])
        return
    a = (arg or "").split()
    force = any(x.lower() in ("force", "все", "all") for x in a)
    nums = [int(x) for x in a if x.isdigit()]
    lo = nums[0] if nums else None
    hi = nums[1] if len(nums) > 1 else None''',
"_pdf_regen_all force")

rep(
'''        try:
            fp = _acc._ensure_fresh_pdf(p, quiet=True)''',
'''        try:
            fp = _acc._ensure_fresh_pdf(p, quiet=True, force=force)''',
"вызов с force")

rep(
'''    _send(f"#relay> 📄 PDF: пересобрано {n_ok}, без контента в БД {n_skip}, "
          f"с ошибкой {n_fail}. Дизайн новый, обложка — по категории.")''',
'''    _send(f"#relay> 📄 PDF{' FORCE: пересобраны ВСЕ файлы' if force else ''}: "
          f"пересобрано {n_ok}, без контента в БД {n_skip}, с ошибкой {n_fail}. "
          f"Дизайн новый (у каждого товара свой), обложка — по категории."
          + ("" if force or n_ok else
             " Файлы уже были в новом дизайне — для полной переработки: #relay PDF FORCE"))''',
"отчёт PDF FORCE")

# ---------- 8) accountant: параметр force ----------
ACC = "/tmp/v19418/app/accountant.py"
acc = open(ACC, encoding="utf-8").read()
acc0 = len(acc)


def arep(old, new, tag=""):
    global acc
    if acc.count(old) < 1:
        log.append(f"❌ accountant {tag}: якорь не найден")
        return
    acc = acc.replace(old, new, 1)
    log.append(f"✅ accountant {tag}")


arep(
'''def _ensure_fresh_pdf(p: dict, quiet: bool = False):
    """v19.4.8: файл для покупателя — ВСЕГДА нового дизайна. Если файла нет или
    он мал (старая примитивная вёрстка), пересобираем из content_json в БД
    через новую дизайн-систему (app/pdf.py). Возвращает file_path (обновив БД)."""''',
'''def _ensure_fresh_pdf(p: dict, quiet: bool = False, force: bool = False):
    """v19.4.8+18: файл для покупателя — ВСЕГДА нового дизайна. Если файла нет
    или он мал (старая примитивная вёрстка), пересобираем из content_json в БД
    через новую дизайн-систему (app/pdf.py). force=True — пересобрать ДАЖЕ
    хороший большой файл (массовая переработка старых продуктов, #relay PDF
    FORCE). Возвращает file_path (обновив БД)."""''',
"сигнатура force")

arep(
'''    need = True
    if os.path.exists(path):
        try:
            need = os.path.getsize(path) < _PDF_MIN_OK
        except Exception:
            need = True
    if not need:
        return fp''',
'''    need = True
    if os.path.exists(path):
        try:
            need = os.path.getsize(path) < _PDF_MIN_OK
        except Exception:
            need = True
    if force:
        need = True    # v19.4.18: переработка старых файлов под новый стандарт
    if not need:
        return fp''',
"need с force")

open(ACC, "w", encoding="utf-8").write(acc)
log.append(f"✅ accountant: {acc0} → {len(acc)} байт")

# ---------- 9) SHOPSYNC: функция после _tasks_append_new ----------
rep(
'''        try:
            d.log("Менеджер", f"Каталог дополнен новинками Фабрики: +{add} (всего {len(items)}).")
        except Exception:
            pass
    return add''',
'''        try:
            d.log("Менеджер", f"Каталог дополнен новинками Фабрики: +{add} (всего {len(items)}).")
        except Exception:
            pass
    return add


def _shop_sync():
    """v19.4.18: СИНХРОНИЗАЦИЯ МАГАЗИНА из БД (жалоба юзера: «в магазине
    «Полезные гайды (наша тройка)» с 10 декабря не выкладываются новые
    продукты»). Магазин и витрина читают relay_work/tasks.json — он замирал,
    если партия MAKE не сходилась до конца. Теперь: застрявшие draft-товары
    прогоняем через контроль качества, ВСЕ одобренные/опубликованные
    дописываем в tasks.json, кэш папок сбрасываем — магазин оживает сразу.
    Отчёт честный, по каждой полке."""
    d = _db()
    if not d:
        _send("#relay> SHOPSYNC: БД недоступна")
        return
    import manager as M
    import shop_ai
    approved = 0
    try:
        approved = M.run() or 0
    except Exception as e:  # noqa: BLE001
        _send(f"#relay> SHOPSYNC: контроль качества пропущен: {str(e)[:110]}")
    added = _tasks_append_new()
    try:    # кэш каталога — сброс, чтобы папки бота перечитались немедленно
        shop_ai._catalog_cache["mtime"], shop_ai._catalog_cache["items"] = None, []
    except Exception:  # noqa: BLE001
        pass
    cnt = {}
    for st in ("draft", "refining", "approved", "published", "rejected"):
        try:
            cnt[st] = len(d.products(status=st))
        except Exception:  # noqa: BLE001
            cnt[st] = 0
    items = shop_ai._catalog() or []
    folders = shop_ai._folders(items) or []
    on_sale = cnt.get("approved", 0) + cnt.get("published", 0)
    msg = (f"#relay> 🛍 SHOPSYNC готов: контроль качества прошло {approved}, "
           f"в каталог магазина добавлено +{added}.\n"
           f"Теперь в магазине: {len(items)} товаров в {len(folders)} папках.\n"
           f"БД: в продаже {on_sale} (approved {cnt.get('approved', 0)} + "
           f"published {cnt.get('published', 0)}), черновики {cnt.get('draft', 0)}, "
           f"доработка {cnt.get('refining', 0)}, отклонено {cnt.get('rejected', 0)}.")
    if cnt.get("draft", 0):
        msg += (f"\\nЕщё {cnt['draft']} черновиков ждут контроля — попадут в "
                "магазин после одобрения (авто или #relay MAKE 1).")
    _send(msg)
    try:
        d.log("Менеджер", f"SHOPSYNC: контроль {approved}, каталог +{added}, "
              f"в магазине {len(items)} товаров / {len(folders)} папок.")
    except Exception:  # noqa: BLE001
        pass''',
"_shop_sync")

# ---------- 10) dispatch shopsync ----------
rep(
'''    elif cmd == "pdf":
        threading.Thread(target=_bg, args=(_pdf_regen_all, rest.strip()),
                         daemon=True).start()
        _send("#relay> 📄 Пересборка PDF запущена (новый дизайн, обложки по "
              "категории) — отчёт придёт сюда.")''',
'''    elif cmd == "pdf":
        threading.Thread(target=_bg, args=(_pdf_regen_all, rest.strip()),
                         daemon=True).start()
        _send("#relay> 📄 Пересборка PDF запущена (новый дизайн, обложки по "
              "категории) — отчёт придёт сюда.")
    elif cmd == "shopsync":
        threading.Thread(target=_bg, args=(_shop_sync,), daemon=True).start()
        _send("#relay> 🛍 Синхронизация магазина запущена — отчёт придёт "
              "сюда. Кнопка пульта: 🛍 СИНК.")''',
"dispatch shopsync")

# ---------- 11) кнопка пульта ----------
rep(
'''    ["❓ КОМАНДЫ", "⏹ СТОП"],''',
'''    ["🛍 СИНК", "❓ КОМАНДЫ", "⏹ СТОП"],''',
"кнопка пульта СИНК")

rep(
'''    "СКАУТ": "scout", "SCOUT": "scout",''',
'''    "СКАУТ": "scout", "SCOUT": "scout",
    "СИНК": "shopsync", "SHOPSYNC": "shopsync", "СИНК МАГАЗИН": "shopsync",''',
"BTN2CMD shopsync")

# ---------- 12) авторазморозка каталога в авто-фабрике ----------
rep(
'''            todo.append(o)
        if not todo:
            return''',
'''            todo.append(o)
        if not todo:
            # v19.4.18: даже без новых тем — синк магазина (могли доодобриться
            # черновики), чтобы каталог не замирал, как с 10 декабря
            try:
                if _tasks_append_new():
                    import shop_ai
                    shop_ai._catalog_cache["mtime"], \\
                        shop_ai._catalog_cache["items"] = None, []
                    _send("#relay> 🛍 Каталог магазина пополнен из БД (авто).")
            except Exception:  # noqa: BLE001
                pass
            return''',
"авто-фабрика синк")

# ---------- 13) MAKE: кэш папок сброс после дозаписи ----------
rep(
'''    added = 0
    try:
        added = _tasks_append_new()
    except Exception as e:
        _send(f"#relay> каталог новинок: ошибка {str(e)[:120]}")''',
'''    added = 0
    try:
        added = _tasks_append_new()
        try:    # v19.4.18: папки магазина перечитываются сразу после партии
            import shop_ai
            shop_ai._catalog_cache["mtime"], \\
                shop_ai._catalog_cache["items"] = None, []
        except Exception:  # noqa: BLE001
            pass
    except Exception as e:
        _send(f"#relay> каталог новинок: ошибка {str(e)[:120]}")''',
"MAKE кэш-сброс")

# ---------- 14) версия ----------
cnt = src.count("v19.4.17")
src = src.replace("v19.4.17", "v19.4.18")
log.append(f"✅ версия: {cnt} вхождений → v19.4.18")
acc = open(ACC, encoding="utf-8").read()
ca = acc.count("v19.4.8+18")
open(ACC, "w", encoding="utf-8").write(acc)

open(P, "w", encoding="utf-8").write(src)
print(f"relay_standalone: {n0} → {len(src)} байт")
print("|".join(log))

rp = "/tmp/v19418/run.py"
rs2 = open(rp, encoding="utf-8").read()
n2 = rs2.count("v19.4.17")
open(rp, "w", encoding="utf-8").write(rs2.replace("v19.4.17", "v19.4.18"))
print(f"run.py: {n2} замен → v19.4.18")
