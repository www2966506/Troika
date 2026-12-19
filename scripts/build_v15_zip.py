"""Собрать troika-relay-v15.zip: app/tgbot.py + app/relay_standalone.py + инструкция."""
import os
import zipfile

SRC = "/home/z/my-project/scripts/v15_build"
OUT = "/home/z/my-project/download/troika-relay-v15.zip"

files = [
    ("app/tgbot.py", os.path.join(SRC, "app", "tgbot.py")),
    ("app/relay_standalone.py", os.path.join(SRC, "app", "relay_standalone.py")),
    ("ИНСТРУКЦИЯ-v15.txt", os.path.join(SRC, "ИНСТРУКЦИЯ-v15.txt")),
]

with zipfile.ZipFile(OUT, "w", zipfile.ZIP_DEFLATED) as z:
    for arc, path in files:
        z.write(path, arc)

with zipfile.ZipFile(OUT) as z:
    assert z.testzip() is None
    tg = z.read("app/tgbot.py").decode("utf-8")
    rl = z.read("app/relay_standalone.py").decode("utf-8")
    assert '"channel_post","edited_channel_post"' in tg.replace("\n", "").replace(" ", "")
    assert "_relay_channel_post" in tg and "def _relay_channel_post" in tg
    assert "_post_lock" in rl and "v3.8" in rl and "+7 953 ***-**-05" in rl
    for i in z.infolist():
        print(f"{i.filename}  {i.file_size} B")
print("OK:", OUT, os.path.getsize(OUT), "bytes")
