# -*- coding: utf-8 -*-
"""Пост-обработка docx: PAGE → PAGE \\* arabic \\* MERGEFORMAT в футерах; удаление пустых <w:pgNumType/>."""
import re
import shutil
import sys
import zipfile

SRC = "/home/z/my-project/download/Скаут-развёдка_Тройки.docx"
TMP = SRC + ".tmp"

with zipfile.ZipFile(SRC, "r") as zin:
    names = zin.namelist()
    data = {n: zin.read(n) for n in names}

changed = 0
for n in names:
    if re.match(r"word/footer\d+\.xml", n):
        xml = data[n].decode("utf-8")
        new = re.sub(r"(<w:instrText[^>]*>)\s*PAGE\s*(</w:instrText>)",
                     r"\1 PAGE \\* arabic \\* MERGEFORMAT \2", xml)
        if new != xml:
            data[n] = new.encode("utf-8")
            changed += 1
doc_xml = data["word/document.xml"].decode("utf-8")
n_before = doc_xml.count("<w:pgNumType/>")
doc_xml = doc_xml.replace("<w:pgNumType/>", "")
data["word/document.xml"] = doc_xml.encode("utf-8")

with zipfile.ZipFile(TMP, "w", zipfile.ZIP_DEFLATED) as zout:
    for n in names:
        zout.writestr(n, data[n])
shutil.move(TMP, SRC)
print(f"footer patch: {changed} файл(ов); удалено пустых pgNumType: {n_before}")
