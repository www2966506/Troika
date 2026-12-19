# -*- coding: utf-8 -*-
"""Синхронизация pkg-копии relay_standalone.py с сохранением вшитого токена."""
import py_compile
import re

DEV = "/home/z/my-project/scripts/site_ads/relay_standalone.py"
PKG = "/home/z/my-project/scripts/site_ads/relay_pkg/app/relay_standalone.py"

dev = open(DEV, encoding="utf-8").read()
old = open(PKG, encoding="utf-8").read()
m = re.search(r'TOKEN = "([^"]+)"', old)
assert m and not m.group(1).startswith("@@"), "в pkg-копии нет живого токена"
new = dev.replace('TOKEN = "@@TOKEN@@"', f'TOKEN = "{m.group(1)}"')
assert new != dev, "замена токена не сработала"
open(PKG, "w", encoding="utf-8").write(new)
py_compile.compile(PKG, doraise=True)
py_compile.compile(DEV, doraise=True)
print("pkg-копия синхронизирована, оба файла компилируются (токен не печатается)")
