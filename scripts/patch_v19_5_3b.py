# -*- coding: utf-8 -*-
"""v19.5.3b: уточнение маршрутизации бота-магазина.
Баг (тест 3): админ, гуляющий по витрине бота-магазина, получал ответы
пультовым токеном (бот не может писать в чат, который не стартовал).
Фикс: поток магазина помнит «текущий чат» (_SHOPCTX.chat) — ответ АБОНЕНТУ
магазина (любому, включая админа) уходит токеном магазина; уведомления
админу из чужих чатов (оплата и т.п.) — токеном пульта, как раньше."""
import io, py_compile, sys

TG = sys.argv[1] if len(sys.argv) > 1 else "/home/container/app/tgbot.py"
RS = sys.argv[2] if len(sys.argv) > 2 else "/home/container/app/relay_standalone.py"


def patch(path, subs, label):
    src = io.open(path, encoding="utf-8").read()
    orig = src
    for old, new, want in subs:
        n = src.count(old)
        if n != want:
            print(f"  !! {label}: {old[:50]!r} — нашёл {n}, ожидал {want}")
            return False
        src = src.replace(old, new)
    if src != orig:
        io.open(path + ".bak_1953b", "w", encoding="utf-8").write(orig)
        io.open(path, "w", encoding="utf-8").write(src)
        print(f"  ✓ {path} — {label} (бэкап .bak_1953b)")
    else:
        print(f"  • {path} — {label}: уже пропатчен")
    return True


OLD_TOK = (
    'def _tok(chat_id=None):\n'
    '    """Токен бота-отправителя: покупателю бота-магазина — токен магазина,\n'
    '    админу — токен бота-пульта, остальным — пульт/покупок (как раньше)."""\n'
    '    ctx = getattr(_SHOPCTX, "token", None)\n'
    '    if ctx:\n'
    '        try:\n'
    '            if chat_id and int(chat_id) == int(db.get_setting("admin_chat_id") or 0):\n'
    '                return db.get_setting("tg_bot_token")\n'
    '        except Exception:  # noqa: BLE001\n'
    '            pass\n'
    '        return ctx\n'
    '    return db.get_setting("tg_bot_token")\n'
)
NEW_TOK = (
    'def _tok(chat_id=None):\n'
    '    """Токен бота-отправителя. В режиме магазина: ответ АБОНЕНТУ магазина\n'
    '    (текущий чат потока) — токен магазина; уведомление админу из чужого\n'
    '    чата — токен бота-пульта; вне режима магазина — пульт/покупок."""\n'
    '    ctx = getattr(_SHOPCTX, "token", None)\n'
    '    if ctx:\n'
    '        try:\n'
    '            is_admin = chat_id and int(chat_id) == int(\n'
    '                db.get_setting("admin_chat_id") or 0)\n'
    '            cur_chat = getattr(_SHOPCTX, "chat", None)\n'
    '            if is_admin and int(chat_id) != int(cur_chat or 0):\n'
    '                return db.get_setting("tg_bot_token")\n'
    '        except Exception:  # noqa: BLE001\n'
    '            pass\n'
    '        return ctx\n'
    '    return db.get_setting("tg_bot_token")\n'
)

OLD_LOOP = '                if cid:\n                    try:'
NEW_LOOP = ('                _tgb._SHOPCTX.chat = cid or None  # v19.5.3b: чат абонента\n'
            '                if cid:\n                    try:')

ok = True
ok &= patch(TG, [(OLD_TOK, NEW_TOK, 1)], "tgbot: _tok учитывает чат абонента")
ok &= patch(RS, [(OLD_LOOP, NEW_LOOP, 1)], "relay: поллер ставит _SHOPCTX.chat")

for f in (TG, RS):
    try:
        py_compile.compile(f, doraise=True)
        print(f"  ✓ py_compile OK: {f}")
    except Exception as e:  # noqa: BLE001
        print(f"  ⛔ КОМПИЛЯЦИЯ СЛОМАНА: {e}")
        ok = False

print("\nИТОГ:", "ПАТЧ 1953b ПРИМЕНЁН" if ok else "ЕСТЬ ОШИБКИ")
sys.exit(0 if ok else 1)
