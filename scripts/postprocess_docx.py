# -*- coding: utf-8 -*-
"""Пост-обработка docx: форматные переключатели PAGE в футерах (ROMAN/arabic) + чистка pgNumType."""
import re
import shutil
import zipfile

SRC = "/home/z/my-project/download/ТРОЙКА-план-роста.docx"
TMP = "/tmp/growth_docx"

shutil.rmtree(TMP, ignore_errors=True)
with zipfile.ZipFile(SRC) as z:
    z.extractall(TMP)

# 1) document.xml: убрать пустые pgNumType (секция обложки) и найти секции
doc_p = TMP + "/word/document.xml"
doc = open(doc_p, encoding="utf-8").read()
doc = doc.replace("<w:pgNumType/>", "")
open(doc_p, "w", encoding="utf-8").write(doc)

# 2) футеры: два разных (roman для секции 2, arabic для секции 3).
# docx-js создаёт footer1.xml, footer2.xml... Определим по реляциям секций: секция 2
# ссылается на свой footerN, секция 3 — на свой. Проще: римская секция идёт раньше.
import os
import glob

footers = sorted(glob.glob(TMP + "/word/footer*.xml"))
print("футеры:", [os.path.basename(f) for f in footers])
# Порядок секций в document.xml: найдём r:id футеров по порядку упоминаний
rels = open(TMP + "/word/_rels/document.xml.rels", encoding="utf-8").read()
rid_to_file = dict(re.findall(r'Id="(rId\d+)"[^>]*Target="(footer\d+\.xml)"', rels))
seq = re.findall(r'<w:footerReference w:type="default" r:id="(rId\d+)"/>', doc)
files_in_order = [rid_to_file[r] for r in seq if r in rid_to_file]
print("порядок:", files_in_order)
fmts = ["ROMAN", "arabic"]  # секция 2 → roman, секция 3 → arabic
for f, fmt in zip(files_in_order, fmts):
    p = TMP + "/word/" + f
    xml = open(p, encoding="utf-8").read()
    xml, n = re.subn(r'(<w:instrText[^>]*>)\s*PAGE\s*(</w:instrText>)',
                     r'\1 PAGE \\* ' + fmt + r' \\* MERGEFORMAT \2', xml)
    open(p, "w", encoding="utf-8").write(xml)
    print(f, "→", fmt, "патчей:", n)

# 3) запаковка
out = SRC
new = "/tmp/growth_out.docx"
with zipfile.ZipFile(new, "w", zipfile.ZIP_DEFLATED) as z:
    for root, _, files in os.walk(TMP):
        for fn in files:
            p = os.path.join(root, fn)
            z.write(p, os.path.relpath(p, TMP))
shutil.move(new, out)
print("пост-обработка завершена:", out)
