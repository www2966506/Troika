#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Фикс двойного ## в _vk_tags релея + пересборка relay_v18.zip."""
import os, zipfile, py_compile

SRC = "/home/z/my-project/scripts/v17_build/relay_standalone.py"
ZIP = "/home/z/my-project/download/relay_v18.zip"

src = open(SRC, encoding="utf-8").read()
old = '" ".join("#" + w for w in t.split())'
new = '" ".join("#" + w.lstrip("#") for w in t.split())'
assert src.count(old) == 1, "анкор не найден"
src = src.replace(old, new)
open(SRC, "w", encoding="utf-8").write(src)
py_compile.compile(SRC, doraise=True)

z = zipfile.ZipFile(ZIP)
instr = z.read("ИНСТРУКЦИЯ-v18.txt").decode("utf-8")
z.close()
with zipfile.ZipFile(ZIP, "w", zipfile.ZIP_DEFLATED) as zf:
    zf.write(SRC, "app/relay_standalone.py")
    zf.writestr("ИНСТРУКЦИЯ-v18.txt", instr)
print("фикс применён, zip:", os.path.getsize(ZIP), "байт")
