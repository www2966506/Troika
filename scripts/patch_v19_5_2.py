# -*- coding: utf-8 -*-
"""v19.5.2: МАГАЗИН «ГОТОВЫЙ СТАРТ» ОТКРЫТ С УЛИЦЫ.
Диагноз (симуляция 19.12.2026): покупатель (не-админ) присылал /start,
папку «💻 В ИНТЕРНЕТЕ», «💳 КАК КУПИТЬ» или любое слово — бот молчал:
мост на магазин срабатывал только для deep-links buy_/pay_. Клиент, пришедший
сам, не получал ничего — магазин был закрыт для входа.

Фикс: в _proc_private любое сообщение «чужого» (покупателя) уходит мостом в
магазин (_shop_route: витрина с папками, карточки, оплата). Пульт админа и
глубокие ссылки не тронуты. Колбэки (страницы, «ОФОРМИТЬ», «Я оплатил») и
раньше были открыты всем — только текстовый вход был сломан."""
import io, re, py_compile, sys

RS = sys.argv[1] if len(sys.argv) > 1 else "/home/container/app/relay_standalone.py"
RUN = sys.argv[2] if len(sys.argv) > 2 else "/home/container/run.py"

OLD_GATE = "    c = None if alien else _pult_cmd(txt)\n"
NEW_GATE = (
    "    if alien:\n"
    "        # v19.5.2: МАГАЗИН ОТКРЫТ С УЛИЦЫ — любое сообщение покупателя\n"
    "        # ведёт в витрину (папки/карточки/оплата). Раньше чужой /start\n"
    "        # падал в тишину: мост работал только на deep-links buy_/pay_.\n"
    "        _bridge_private(msg)\n"
    "        return\n"
    "    c = _pult_cmd(txt)\n"
)

RE_TAIL = re.compile(r"^    if not alien:\n        _bridge_private\(msg\)[^\n]*\n", re.M)
NEW_TAIL = ("    _bridge_private(msg)      # админ: /status, /setphone, /run… — "
            "старому боту (мост)\n")

OLD_WELCOME = "ПУЛЬТ «ГОТОВЫЙ СТАРТ» v19.5.1 готов"
NEW_WELCOME = "ПУЛЬТ «ГОТОВЫЙ СТАРТ» v19.5.2 готов"


def patch(path, fn, label):
    src = io.open(path, encoding="utf-8").read()
    orig = src
    new = fn(src)
    if new is None:
        print(f"  !! {label}: шаблон не найден — ФАЙЛ НЕ ТРОНУТ")
        return False
    if new == orig:
        print(f"  • {label}: уже пропатчен")
        return True
    io.open(path + ".bak_1952", "w", encoding="utf-8").write(orig)
    io.open(path, "w", encoding="utf-8").write(new)
    print(f"  ✓ {path} — {label} (бэкап .bak_1952)")
    return True


def fix_rs(src):
    n_gate = src.count(OLD_GATE)
    if n_gate != 1:
        print(f"  !! gate: ожидал 1 вхождение, нашёл {n_gate}")
        return None
    src = src.replace(OLD_GATE, NEW_GATE)
    src, n_tail = RE_TAIL.subn(NEW_TAIL, src)
    if n_tail != 1:
        print(f"  !! tail: ожидал 1 вхождение, нашёл {n_tail}")
        return None
    if OLD_WELCOME not in src:
        print("  !! welcome-строка не найдена")
        return None
    return src.replace(OLD_WELCOME, NEW_WELCOME)


def fix_run(src):
    n = src.count("v19.5.1")
    if n < 3:
        print(f"  !! run.py: ожидал ≥3 вхождений v19.5.1, нашёл {n}")
        return None
    return src.replace("v19.5.1", "v19.5.2")


ok = True
ok &= patch(RS, fix_rs, "мост покупателя → магазин")
ok &= patch(RUN, fix_run, "баннер версии → v19.5.2")

for f in (RS, RUN):
    try:
        py_compile.compile(f, doraise=True)
        print(f"  ✓ py_compile OK: {f}")
    except Exception as e:  # noqa: BLE001
        print(f"  ⛔ КОМПИЛЯЦИЯ СЛОМАНА: {e}")
        ok = False

print("\nИТОГ:", "ПАЧТ ПРИМЕНЁН" if ok else "ЕСТЬ ОШИБКИ — смотреть выше")
sys.exit(0 if ok else 1)
