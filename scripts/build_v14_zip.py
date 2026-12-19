"""Собрать troika-relay-v14.zip: app/relay_standalone.py + инструкция."""
import os
import zipfile

SRC = "/home/z/my-project/scripts/v14_build"
OUT = "/home/z/my-project/download/troika-relay-v14.zip"

files = [
    ("app/relay_standalone.py", os.path.join(SRC, "app", "relay_standalone.py")),
    ("ИНСТРУКЦИЯ-v14.txt", os.path.join(SRC, "ИНСТРУКЦИЯ-v14.txt")),
]

with zipfile.ZipFile(OUT, "w", zipfile.ZIP_DEFLATED) as z:
    for arc, path in files:
        z.write(path, arc)

# проверка
with zipfile.ZipFile(OUT) as z:
    bad = z.testzip()
    assert bad is None, f"битый файл в архиве: {bad}"
    for i in z.infolist():
        print(f"{i.filename}  {i.file_size} B")
print("OK:", OUT, os.path.getsize(OUT), "bytes")
