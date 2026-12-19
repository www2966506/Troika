#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Дедупликация хука построчно (параграфы разделены одним \\n) + rezip."""
import os, zipfile, py_compile

SRC = "/home/z/my-project/scripts/v17_build/relay_standalone.py"
ZIP = "/home/z/my-project/download/relay_v18.zip"

src = open(SRC, encoding="utf-8").read()
old = '''    pp = body.split("\\n\\n")
    if len(pp) >= 2:
        a = re.sub(r"\\s+", " ", pp[0]).strip()
        b = re.sub(r"\\s+", " ", pp[1]).strip()
        if a and b.startswith(a):
            body = "\\n\\n".join(pp[1:])'''
new = '''    ls = body.split("\\n")
    if len(ls) >= 2 and ls[0].strip() and \\
            ls[1].strip().startswith(ls[0].strip()):
        body = "\\n".join(ls[1:])'''
assert src.count(old) == 1, "анкор не найден: " + str(src.count(old))
src = src.replace(old, new)
open(SRC, "w", encoding="utf-8").write(src)
py_compile.compile(SRC, doraise=True)

z = zipfile.ZipFile(ZIP)
instr = z.read("ИНСТРУКЦИЯ-v18.txt").decode("utf-8")
z.close()
with zipfile.ZipFile(ZIP, "w", zipfile.ZIP_DEFLATED) as zf:
    zf.write(SRC, "app/relay_standalone.py")
    zf.writestr("ИНСТРУКЦИЯ-v18.txt", instr)
print("построчная дедупликация, zip:", os.path.getsize(ZIP), "байт")
