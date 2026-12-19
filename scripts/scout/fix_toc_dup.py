# -*- coding: utf-8 -*-
"""Точечное исправление оглавления:
1) в шапке поля TOC (p0) вписать кэшированный номер страницы «1» в PAGEREF первой записи;
2) удалить дубль первой записи (плейсхолдер «1. Резюме1» без hyperlink/fldChar)."""
import re
import shutil
import zipfile

SRC = "/home/z/my-project/download/Скаут-развёдка_Тройки.docx"
TMP = SRC + ".tmp"

with zipfile.ZipFile(SRC, "r") as zin:
    names = zin.namelist()
    data = {n: zin.read(n) for n in names}

xml = data["word/document.xml"].decode("utf-8")
paras = re.findall(r"<w:p\b.*?</w:p>", xml, re.S)
toc_paras = [p for p in paras if re.search(r'w:val="TOC[12]"', p)]
assert len(toc_paras) == 17, f"ожидали 17 TOC-абзацев, нашли {len(toc_paras)}"
p0, p1 = toc_paras[0], toc_paras[1]

# 1) вписать кэш номера страницы в PAGEREF первой записи (p0)
assert "PAGEREF _Toc1" in p0 and "w:hyperlink" in p0
fixed_p0 = p0.replace(
    '<w:fldChar w:fldCharType="separate"/><w:fldChar w:fldCharType="end"/>',
    '<w:fldChar w:fldCharType="separate"/></w:r>'
    '<w:r><w:t>1</w:t></w:r>'
    '<w:r><w:fldChar w:fldCharType="end"/>',
    1)
assert fixed_p0 != p0, "не нашли PAGEREF-запятую для вставки номера"
xml = xml.replace(p0, fixed_p0, 1)

# 2) удалить дубль p1
assert "w:hyperlink" not in p1 and "fldChar" not in p1 and "PAGEREF" not in p1
assert "".join(re.findall(r"<w:t[^>]*>([^<]*)</w:t>", p1)).strip().startswith("1. Резюме")
xml = xml.replace(p1, "", 1)

data["word/document.xml"] = xml.encode("utf-8")
with zipfile.ZipFile(TMP, "w", zipfile.ZIP_DEFLATED) as zout:
    for n in names:
        zout.writestr(n, data[n])
shutil.move(TMP, SRC)
print("исправлено: кэш номера в первой записи вписан, дубль удалён")
