# -*- coding: utf-8 -*-
"""Тест v5.5: _unpack_img_zip — распаковка upload_images.zip в relay_work/img."""
import json
import os
import sys
import tempfile
import zipfile

sys.path.insert(0, "/home/z/my-project/scripts/site_ads/relay_pkg/app")
import relay_standalone as R  # noqa: E402

ok = 0
fails = []


def check(name, cond):
    global ok
    if cond:
        ok += 1
        print("OK  ", name)
    else:
        fails.append(name)
        print("FAIL", name)


tmp = tempfile.mkdtemp()
R.WORK = tmp
sent = []
R._send = sent.append

# 1. Нет zip — тихий выход, ничего не сломано
R._unpack_img_zip()
check("нет zip — ничего не произошло", not os.path.exists(os.path.join(tmp, "img")) or
      len([f for f in os.listdir(os.path.join(tmp, "img")) if f.endswith((".jpg", ".jpeg", ".png"))]) == 0)

# 2. Zip с двумя фото — распаковка и переименование в .done
idir = os.path.join(tmp, "img")
os.makedirs(idir, exist_ok=True)
zp = os.path.join(tmp, "upload_images.zip")
with zipfile.ZipFile(zp, "w") as z:
    z.writestr("gaid_33.jpg", b"\xff\xd8 fake jpg 33")
    z.writestr("gaid_34.jpg", b"\xff\xd8 fake jpg 34")
    z.writestr("subdir/readme.txt", b"skip me")  # не-файлы игнорируются
R._unpack_img_zip()
imgs = sorted(f for f in os.listdir(idir) if f.endswith(".jpg"))
check("оба фото распакованы", imgs == ["gaid_33.jpg", "gaid_34.jpg"])
check("содержимое файла на месте",
      open(os.path.join(idir, "gaid_33.jpg"), "rb").read() == b"\xff\xd8 fake jpg 33")
check("zip переименован в .done", os.path.exists(zp + ".done") and not os.path.exists(zp))
check("сообщение в канал отправлено", any("фото-пакет" in x for x in sent))
check("не-файлы не попали в img", "readme.txt" not in imgs)

# 3. Битый zip — не падает, сообщает об ошибке
bad = os.path.join(tmp, "upload_images.zip")
open(bad, "w").write("это не zip")
sent.clear()
R._unpack_img_zip()
check("битый zip: сообщение об ошибке", any("ошибка распаковки" in x for x in sent))
check("битый zip: не удалён", os.path.exists(bad))

print(f"\nИтог: {ok} OK, {len(fails)} FAIL {fails if fails else ''}")
sys.exit(1 if fails else 0)
