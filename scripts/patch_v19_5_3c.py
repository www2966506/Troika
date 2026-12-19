# -*- coding: utf-8 -*-
"""v19.5.3c: при подключении бот-магазина buy-ссылки (BOT_SHOP) обновляются
сразу (без перезапуска): поллер магазина дёргает _refresh_bot_shop()."""
import io, py_compile, sys

RS = sys.argv[1] if len(sys.argv) > 1 else "/home/container/app/relay_standalone.py"

OLD = ('            except Exception:  # noqa: BLE001\n'
       '                pass\n'
       '            _send(f"#relay> 🏪 МАГАЗИН-БОТ в строю: @{uname} — витрина "')
NEW = ('            except Exception:  # noqa: BLE001\n'
       '                pass\n'
       '            try:\n'
       '                _refresh_bot_shop()  # v19.5.3c: buy-ссылки сразу на адрес магазина\n'
       '            except Exception:  # noqa: BLE001\n'
       '                pass\n'
       '            _send(f"#relay> 🏪 МАГАЗИН-БОТ в строю: @{uname} — витрина "')

src = io.open(RS, encoding="utf-8").read()
n = src.count(OLD)
if "v19.5.3c" in src and src.count(OLD) == 0:
    print("  • уже пропатчен")
    sys.exit(0)
if n != 1:
    print(f"  !! ожидал 1 вхождение, нашёл {n}")
    sys.exit(1)
io.open(RS + ".bak_1953c", "w", encoding="utf-8").write(src)
io.open(RS, "w", encoding="utf-8").write(src.replace(OLD, NEW))
py_compile.compile(RS, doraise=True)
print("  ✓ v19.5.3c применён:", RS)
