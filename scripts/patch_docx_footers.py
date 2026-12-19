# -*- coding: utf-8 -*-
"""Пост-обработка docx: instrText футеров (ROMAN/arabic) + удаление пустых pgNumType."""
import re
import shutil
import zipfile

SRC = "/home/z/my-project/download/Регламент-публикаций-ТРОЙКА.docx"
TMP = "/tmp/docx_patch"
shutil.rmtree(TMP, ignore_errors=True)
with zipfile.ZipFile(SRC) as z:
    names = z.namelist()
    z.extractall(TMP)

doc = open(f"{TMP}/word/document.xml", encoding="utf-8").read()

# 1) порядок секций и их footerReference rIds
sectprs = re.findall(r"<w:sectPr[^>]*>.*?</w:sectPr>", doc, re.S)
print("секций (sectPr):", len(sectprs))
rids = []  # (sect_idx, rId)
for i, sp in enumerate(sectprs):
    m = re.search(r'<w:footerReference[^>]*w:type="default"[^>]*r:id="([^"]+)"', sp)
    rids.append((i, m.group(1) if m else None))
print("footerReference по секциям:", rids)

# 2) rId → файл футера
rels = open(f"{TMP}/word/_rels/document.xml.rels", encoding="utf-8").read()
def rid_to_file(rid):
    m = re.search(r'Id="%s"[^>]*Target="([^"]+)"' % rid, rels)
    return "word/" + m.group(1) if m else None

# секция 0 = обложка (без футера), 1 = содержание (ROMAN), 2 = тело (arabic)
fmt_by_sect = {1: r"PAGE \* ROMAN \* MERGEFORMAT", 2: r"PAGE \* arabic \* MERGEFORMAT"}
for idx, rid in rids:
    if not rid or idx not in fmt_by_sect:
        continue
    fp = rid_to_file(rid)
    if not fp:
        continue
    xml = open(f"{TMP}/{fp}", encoding="utf-8").read()
    before = xml
    xml = re.sub(r'(<w:instrText[^>]*>)([^<]*PAGE[^<]*)(</w:instrText>)',
                 lambda m: m.group(1) + fmt_by_sect[idx] + m.group(3), xml)
    open(f"{TMP}/{fp}", "w", encoding="utf-8").write(xml)
    print(f"секция {idx}: {fp} — instrText заменён "
          f"({'да' if xml != before else 'НЕ НАЙДЕН PAGE'})")

# 3) пустые <w:pgNumType/> прочь
n0 = doc.count("<w:pgNumType/>")
doc = doc.replace("<w:pgNumType/>", "")
open(f"{TMP}/word/document.xml", "w", encoding="utf-8").write(doc)
print("удалено пустых pgNumType:", n0)

# 4) пересборка
import os
if os.path.exists(SRC):
    os.remove(SRC)
with zipfile.ZipFile(SRC, "w", zipfile.ZIP_DEFLATED) as z:
    for root, _dirs, files in os.walk(TMP):
        for f in files:
            p = os.path.join(root, f)
            z.write(p, os.path.relpath(p, TMP))
print("OK:", SRC, os.path.getsize(SRC), "bytes")
