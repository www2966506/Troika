# -*- coding: utf-8 -*-
"""v19.5.3: БОТ-МАГАЗИН НА СТАРОМ АДРЕСЕ (@www5xxx_mk_bot).

История: витрина магазина жила на @www5xxx_mk_bot (VK-посты, сайт, v16-v17),
потом бот переехал на @www5xxx_mk_75_bot, а старый адрес умер («Chat not
found» — проверено getChat 19.12). Клиенты со старых постов VK/сайта попадают
в никуда.

Решение: третий поллер в релее — ОТДЕЛЬНЫЙ бот-магазин. Токен задаётся
командой `SHOPBOT <токен>` (бот с юзернеймом @www5xxx_mk_bot создаёт/
переименовывает владелец в @BotFather — API менять юзернеймы не умеет).
  - Покупатели магазина получают ответы И файлы от бота-магазина;
  - Админ получает подтверждения оплат от бота-пульта (как сейчас);
  - Все buy-ссылки (BOT_SHOP, publisher) автоматически строятся от
    юзернейма бота-магазина, когда он подключён;
  - Пульт-бот продолжает принимать своих покупателей (мост не тронут)."""
import io, re, py_compile, sys

RS = sys.argv[1] if len(sys.argv) > 1 else "/home/container/app/relay_standalone.py"
TG = sys.argv[3] if len(sys.argv) > 3 else "/home/container/app/tgbot.py"
PUB = sys.argv[4] if len(sys.argv) > 4 else "/home/container/app/publisher.py"
RUN = sys.argv[2] if len(sys.argv) > 2 else "/home/container/run.py"

report = []


def patch(path, fn, label):
    src = io.open(path, encoding="utf-8").read()
    orig = src
    new = fn(src)
    if new is None:
        report.append(f"  !! {label}: ШАБЛОН НЕ НАЙДЕН — файл не тронут")
        return False
    if new == orig:
        report.append(f"  • {label}: уже пропатчен")
        return True
    io.open(path + ".bak_1953", "w", encoding="utf-8").write(orig)
    io.open(path, "w", encoding="utf-8").write(new)
    report.append(f"  ✓ {path} — {label} (бэкап .bak_1953)")
    return True


def sub_once(src, old, new, label):
    n = src.count(old)
    if n != 1:
        report.append(f"  !! {label}: ожидал 1 вхождение, нашёл {n}")
        return None
    return src.replace(old, new)


# ---------------- tgbot.py ----------------

TG_TOK_BLOCK = '''

# ---------------- v19.5.3: режим бота-магазина ----------------
# Поток-поллер бота-магазина ставит _SHOPCTX.token — ответы покупателям
# уходят от бота-магазина; уведомления админу идут от бота-пульта.
_SHOPCTX = threading.local()


def _tok(chat_id=None):
    """Токен бота-отправителя: покупателю бота-магазина — токен магазина,
    админу — токен бота-пульта, остальным — пульт/покупок (как раньше)."""
    ctx = getattr(_SHOPCTX, "token", None)
    if ctx:
        try:
            if chat_id and int(chat_id) == int(db.get_setting("admin_chat_id") or 0):
                return db.get_setting("tg_bot_token")
        except Exception:  # noqa: BLE001
            pass
        return ctx
    return db.get_setting("tg_bot_token")

'''


def fix_tgbot(src):
    # 1) блок режима магазина после импортов
    anchor = "import db\nimport publisher\n"
    if "_SHOPCTX = threading.local()" not in src:
        src = sub_once(src, anchor, anchor + TG_TOK_BLOCK.rstrip("\n") + "\n", "tgbot: блок _SHOPCTX/_tok")
        if src is None:
            return None
    # 2) токен-строки внутри конкретных функций (кроме легаси start())
    def in_funcs(s):
        lines = s.splitlines(keepends=True)
        cur = None
        targets = {"_shop_send", "_shop_folder_page", "_remove_kb", "_send"}
        hit = {}
        for ln in lines:
            m = re.match(r"def (\w+)\(", ln)
            if m:
                cur = m.group(1)
            if cur in targets and ln.strip() == 'token = db.get_setting("tg_bot_token")':
                indent = ln[:len(ln) - len(ln.lstrip())]
                ln = indent + "token = _tok(chat_id)  # v19.5.3: бот-магазин\n"
                hit[cur] = hit.get(cur, 0) + 1
            yield ln, hit
    lines = list(in_funcs(src))
    src = "".join(l for l, _ in lines)
    hit = lines[-1][1] if lines else {}
    for f in ("_shop_send", "_shop_folder_page", "_remove_kb", "_send"):
        if hit.get(f) != 1:
            report.append(f"  !! tgbot: {f}: замен token = {hit.get(f)} (ожидал 1)")
            return None
    # 3) _answer_callback: токен получателя колбэка
    src = sub_once(
        src,
        'def _answer_callback(query_id: str):',
        'def _answer_callback(query_id: str):', "tgbot: anchor _answer_callback")
    if src is None:
        return None
    def fix_answer(s):
        lines = s.splitlines(keepends=True)
        cur = None
        out = []
        ok = 0
        for ln in lines:
            m = re.match(r"def (\w+)\(", ln)
            if m:
                cur = m.group(1)
            if cur == "_answer_callback" and ln.strip() == 'token = db.get_setting("tg_bot_token")':
                indent = ln[:len(ln) - len(ln.lstrip())]
                ln = (indent + 'token = (getattr(_SHOPCTX, "token", None) '
                      'or db.get_setting("tg_bot_token"))  # v19.5.3\n')
                ok += 1
            out.append(ln)
        return "".join(out) if ok == 1 else None
    s2 = fix_answer(src)
    if s2 is None:
        report.append("  !! tgbot: _answer_callback: не нашёл/не заменил токен")
        return None
    src = s2
    # 4) force_shop в _handle_private
    src = sub_once(src,
                   "def _handle_private(chat_id: int, text: str):",
                   "def _handle_private(chat_id: int, text: str, force_shop: bool = False):",
                   "tgbot: сигнатура _handle_private")
    if src is None:
        return None
    src = sub_once(src,
                   "    if not _is_admin(chat_id):\n        # покупатель пришёл сам по себе",
                   "    if force_shop or not _is_admin(chat_id):  # v19.5.3: бот-магазин — все покупатели\n        # покупатель пришёл сам по себе",
                   "tgbot: force_shop-гейт")
    if src is None:
        return None
    # 5) версия в шапке
    src = src.replace('v19.5.1: покупателям в личке магазина',
                      'v19.5.3: поддержка отдельного бота-магазина (SHOPBOT); '
                      'v19.5.1: покупателям в личке магазина')
    return src


# ---------------- relay_standalone.py ----------------

SHOPBOT_BLOCK = '''

# ---------------- v19.5.3: бот-магазин на старом адресе ----------------
_SHOPBOT = {"thr": None, "tok": ""}


def _shop_bot_loop(tok):
    """Поллер ОТДЕЛЬНОГО бота-магазина (адрес @www5xxx_mk_bot): /start,
    папки витрины, «Я оплатил», выдача файлов — всё от имени магазина."""
    import tgbot as _tgb  # noqa: PLC0415
    _tgb._SHOPCTX.token = tok
    off = 0
    try:
        me = _tgb.requests.get(f"https://api.telegram.org/bot{tok}/getMe",
                               timeout=15).json()
        uname = ((me.get("result") or {}).get("username") or "").strip()
        if uname:
            try:
                d0 = _db()
                if d0:
                    d0.set_setting("shop_username", uname)
            except Exception:  # noqa: BLE001
                pass
            _send(f"#relay> 🏪 МАГАЗИН-БОТ в строю: @{uname} — витрина "
                  "«ГОТОВЫЙ СТАРТ» на этом адресе, папки и оплата работают.")
            try:
                d0 = _db()
                if d0:
                    d0.log("Магазин", f"Бот-магазин @{uname} подключён (витрина с папками).")
            except Exception:  # noqa: BLE001
                pass
    except Exception:  # noqa: BLE001
        pass
    while True:
        try:
            d0 = _db()
            if not d0 or d0.get_setting("tg_token_shop") != tok:
                _tgb._SHOPCTX.token = None
                break
            r = _tgb.requests.get(
                f"https://api.telegram.org/bot{tok}/getUpdates",
                params={"timeout": 25, "offset": off}, timeout=35).json()
            for upd in (r.get("result") or []):
                off = max(off, upd.get("update_id", off) + 1)
                cq = upd.get("callback_query")
                msg = upd.get("message") or upd.get("edited_message") or {}
                chat = msg.get("chat") or {}
                if cq:
                    m2 = cq.get("message") or {}
                    cid = ((m2.get("chat") or {}).get("id")) or 0
                else:
                    cid = chat.get("id") or 0
                if cid:
                    try:
                        d0 = _db()
                        if d0:
                            d0.set_setting(f"delivery_via_{cid}", "shop")
                    except Exception:  # noqa: BLE001
                        pass
                if cq:
                    _tgb._handle_callback(int(cid), (cq.get("message") or {}).get("message_id"),
                                          cq.get("data", ""), cq.get("from") or {})
                elif chat.get("type") == "private" and (msg.get("text") or "").strip():
                    _tgb._handle_private(int(chat["id"]), msg["text"].strip(),
                                         force_shop=True)
        except BaseException as e:  # noqa: BLE001 — цикл неубиваемый
            try:
                with open(os.path.join(WORK, "loop_log.txt"), "a",
                          encoding="utf-8") as f:
                    f.write(time.strftime("%d.%m %H:%M:%S") + " shop_bot: "
                            + repr(e)[:200] + "\\n")
            except Exception:  # noqa: BLE001
                pass
            time.sleep(5)


def _start_shop_bot():
    """v19.5.3: включить бот-магазин, если задан токен (db tg_token_shop
    или файл relay_work/tg_token_shop). Идемпотентно; при смене токена
    старый поток завершается сам."""
    tok = ""
    try:
        d0 = _db()
        tok = (d0.get_setting("tg_token_shop") or "").strip() if d0 else ""
    except Exception:  # noqa: BLE001
        tok = ""
    if not tok:
        try:
            tok = open(os.path.join(WORK, "tg_token_shop"),
                       encoding="utf-8").read().strip()
        except Exception:  # noqa: BLE001
            return False
    if not tok:
        return False
    alive = _SHOPBOT["thr"] is not None and _SHOPBOT["thr"].is_alive()
    if alive and _SHOPBOT["tok"] == tok:
        return False
    th = threading.Thread(target=_shop_bot_loop, args=(tok,),
                          daemon=True, name="shop-bot")
    _SHOPBOT["thr"] = th
    _SHOPBOT["tok"] = tok
    th.start()
    return True


def _cmd_shopbot(rest):
    """SHOPBOT <токен> | SHOPBOT GO | SHOPBOT OFF | SHOPBOT — управление."""
    arg = (rest or "").strip()
    d0 = None
    try:
        d0 = _db()
    except Exception:  # noqa: BLE001
        pass
    if not arg:
        tok = (d0.get_setting("tg_token_shop") if d0 else "") or ""
        alive = _SHOPBOT["thr"] is not None and _SHOPBOT["thr"].is_alive()
        if tok:
            _send("#relay> 🏪 бот-магазин: токен задан, поток "
                  + ("работает ✅" if alive else "не запущен — скажи SHOPBOT GO") + ".")
        else:
            _send("#relay> 🏪 бот-магазин не подключён. Создай/переименуй бота "
                  "@www5xxx_mk_bot в @BotFather и пришли токен: SHOPBOT <токен>.")
        return
    if arg.upper() in ("OFF", "ВЫКЛ", "СТОП"):
        if d0:
            d0.set_setting("tg_token_shop", "")
        _send("#relay> 🏪 бот-магазин выключен: токен очищен, поток завершится сам.")
        return
    if arg.upper() == "GO":
        ok = _start_shop_bot()
        _send("#relay> 🏪 бот-магазин: " + ("запущен ✅" if ok
               else "поток уже работает или токена нет."))
        return
    if not re.match(r"^\\d{6,10}:[A-Za-z0-9_-]{30,}$", arg):
        _send("#relay> 🏪 это не похоже на токен (формат 1234567890:AA…). "
              "Токен бери в @BotFather → /mybots → API Token.")
        return
    if d0:
        d0.set_setting("tg_token_shop", arg)
    _start_shop_bot()
    _send("#relay> 🏪 токен бота-магазина принят, поток запущен — отчёт придёт следом.")

'''


def fix_relay(src):
    # блок после _proc_private (перед «отправка в канал»)
    anchor = "\n\n# ---------------- отправка в канал ----------------"
    if "_SHOPBOT" not in src:
        src = sub_once(src, anchor, SHOPBOT_BLOCK.rstrip("\n") + anchor,
                       "relay: блок бот-магазина")
        if src is None:
            return None
    # диспетчер команды
    old_dispatch = ('    elif cmd == "shopsync":\n'
                    '        threading.Thread(target=_bg, args=(_shop_sync,), daemon=True).start()\n'
                    '        _send("#relay> 🛍 Синхронизация магазина запущена — отчёт придёт "\n'
                    '              "сюда. Кнопка пульта: 🛍 СИНК.")\n')
    new_dispatch = (old_dispatch
                    + '    elif cmd == "shopbot":\n'
                    + '        _cmd_shopbot(rest)  # v19.5.3\n')
    src = sub_once(src, old_dispatch, new_dispatch, "relay: диспетчер shopbot")
    if src is None:
        return None
    # кнопка/слово пульта
    old_btn = '    "СИНК": "shopsync", "SHOPSYNC": "shopsync", "СИНК МАГАЗИН": "shopsync",\n'
    new_btn = (old_btn
               + '    "МАГАЗИН БОТ": "shopbot", "SHOPBOT": "shopbot",  # v19.5.3\n')
    src = sub_once(src, old_btn, new_btn, "relay: BTN2CMD")
    if src is None:
        return None
    # BOT_SHOP — предпочитаем юзернейм бота-магазина
    old_shop = ('        if me.get("ok") and me["result"].get("username"):\n'
                '            BOT_SHOP = "https://t.me/" + me["result"]["username"]\n')
    new_shop = ('        if me.get("ok") and me["result"].get("username"):\n'
                '            shopu = ""\n'
                '            try:    # v19.5.3: если подключён бот-магазин — адрес его\n'
                '                d0 = _db()\n'
                '                shopu = (d0.get_setting("shop_username") or "").strip() if d0 else ""\n'
                '            except Exception:  # noqa: BLE001\n'
                '                shopu = ""\n'
                '            BOT_SHOP = "https://t.me/" + (shopu or me["result"]["username"])\n')
    src = sub_once(src, old_shop, new_shop, "relay: BOT_SHOP")
    if src is None:
        return None
    # версия
    src = sub_once(src, "ПУЛЬТ «ГОТОВЫЙ СТАРТ» v19.5.2 готов",
                   "ПУЛЬТ «ГОТОВЫЙ СТАРТ» v19.5.3 готов", "relay: версия")
    return src


def fix_publisher(src):
    # выдача файла: покупателю бота-магазина — от бота-магазина
    old_doc = ('def send_document_to(chat_id: int, file_path: str, caption: str = ""):\n'
               '    token = db.get_setting("tg_bot_token")\n')
    new_doc = ('def send_document_to(chat_id: int, file_path: str, caption: str = ""):\n'
               '    token = db.get_setting("tg_bot_token")\n'
               '    try:    # v19.5.3: покупатель бота-магазина получает файл от магазина\n'
               '        if str(db.get_setting(f"delivery_via_{chat_id}", "")) == "shop":\n'
               '            token = db.get_setting("tg_token_shop") or token\n'
               '    except Exception:  # noqa: BLE001\n'
               '        pass\n')
    src = sub_once(src, old_doc, new_doc, "publisher: send_document_to")
    if src is None:
        return None
    # ссылки покупок — от юзернейма магазина
    m = re.search(r"_BOT_USERNAME = _tg\(\"getMe\"\)\.get\(\"username\", \"\"\)", src)
    if not m:
        report.append("  !! publisher: строка getMe для _BOT_USERNAME не найдена")
        return None
    src = src.replace(
        '_BOT_USERNAME = _tg("getMe").get("username", "")',
        '_BOT_USERNAME = ((db.get_setting("shop_username") or "").strip()  # v19.5.3\n'
        '                         or _tg("getMe").get("username", ""))')
    return src


def fix_run(src):
    src = src.replace("v19.5.2", "v19.5.3")
    anchor = ('    try:\n'
              '        import relay_standalone\n'
              '        relay_standalone.start()\n'
              '    except Exception as e:  # noqa: BLE001\n'
              '        print("relay off:", e)\n')
    if "_start_shop_bot()" not in src:
        src = sub_once(src, anchor, anchor
                       + '\n    try:                      # v19.5.3: бот-магазин на старом адресе\n'
                       + '        relay_standalone._start_shop_bot()\n'
                       + '    except Exception as e:\n'
                       + '        print("shop bot off:", e)\n',
                       "run: старт бот-магазина")
        if src is None:
            return None
    return src


ok = True
ok &= patch(TG, fix_tgbot, "tgbot: режим бота-магазина")
ok &= patch(RS, fix_relay, "relay: поллер + команда SHOPBOT + BOT_SHOP")
ok &= patch(PUB, fix_publisher, "publisher: выдача/ссылки от магазина")
ok &= patch(RUN, fix_run, "run: версия + старт")

for f in (TG, RS, PUB, RUN):
    try:
        py_compile.compile(f, doraise=True)
        report.append(f"  ✓ py_compile OK: {f}")
    except Exception as e:  # noqa: BLE001
        report.append(f"  ⛔ КОМПИЛЯЦИЯ СЛОМАНА: {e}")
        ok = False

print("\n".join(report))
print("\nИТОГ:", "ПАТЧ v19.5.3 ПРИМЕНЁН" if ok else "ЕСТЬ ОШИБКИ — смотреть выше")
sys.exit(0 if ok else 1)
