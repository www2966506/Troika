#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Патч v16.1 поверх v16:
A) _site_auth_list: правильная пара (TFT999@ya.ru / 8Kn0R2H3SH) — первая.
B) _site_login: пауза 6 сек между попытками (флуд-контроль uCoz).
C) _site_probe: тестировать ВСЕ комбинации, а не первые две.
Результат: /home/z/my-project/download/relay_v16_1.zip
"""
import os, zipfile, py_compile

APP = "/home/z/my-project/scripts/v16_build/app"
ZIP = "/home/z/my-project/download/relay_v16_1.zip"

rep_relay = []

rep_relay.append((
'''    return [{"user": SITE_USER, "pwd": SITE_PASS},
            {"user": SITE_USER, "pwd": "8Kn0R2H3SH"},
            {"user": "TFT999@ya.ru", "pwd": SITE_PASS},
            {"user": "TFT999@ya.ru", "pwd": "8Kn0R2H3SH"}]''',
'''    return [{"user": "TFT999@ya.ru", "pwd": "8Kn0R2H3SH"},
            {"user": SITE_USER, "pwd": "8Kn0R2H3SH"},
            {"user": "TFT999@ya.ru", "pwd": SITE_PASS},
            {"user": SITE_USER, "pwd": SITE_PASS}]'''))

rep_relay.append((
'''        except Exception as e:
            errs.append(f"{user}: {str(e)[:90]}")
    return None, "; ".join(errs[:8])


def _site_probe():''',
'''        except Exception as e:
            errs.append(f"{user}: {str(e)[:90]}")
        time.sleep(6)  # v16.1: пауза против флуд-контроля uCoz
    return None, "; ".join(errs[:8])


def _site_probe():'''))

rep_relay.append((
'''                for cred in _site_auth_list()[:2]:''',
'''                for cred in _site_auth_list():'''))

INSTR = '''ПАТЧ v16.1 (поверх v16) — установка
====================================
1. Починка входа: первой проверяется правильная пара
   TFT999@ya.ru / 8Kn0R2H3SH (раньше первой шла пара с админ-паролем),
   между попытками пауза 6 сек (обход флуд-контроля uCoz).
2. SITEPROBE теперь тестирует все 4 комбинации логин/пароль.

Установка: в панели bot-hosting -> Файлы -> app/ -> заменить ТОЛЬКО
relay_standalone.py файлом из zip (tgbot.py не менялся).
Перезапустить приложение.

Проверка: #relay SITEPROBE в личке бота — ответ придёт в личку;
в выводе ищи строку «ЭТОТ ВАРИАНТ РАБОТАЕТ» — если появилась,
сразу отправляй #relay RUN.
'''

r_path = os.path.join(APP, "relay_standalone.py")
src = open(r_path, encoding="utf-8").read()
for i, (old, new) in enumerate(rep_relay):
    n = src.count(old)
    if n != 1:
        raise SystemExit(f"замена {i+1}: найдено {n} вхождений (нужно 1) — стоп")
    src = src.replace(old, new)
open(r_path, "w", encoding="utf-8").write(src)
py_compile.compile(r_path, doraise=True)
print("relay v16.1: ok, синтаксис OK")

if os.path.exists(ZIP):
    os.remove(ZIP)
with zipfile.ZipFile(ZIP, "w", zipfile.ZIP_DEFLATED) as z:
    z.write(r_path, "app/relay_standalone.py")
    z.writestr("ИНСТРУКЦИЯ-v16.1.txt", INSTR)
print("zip:", ZIP, os.path.getsize(ZIP), "байт")
