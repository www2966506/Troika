# -*- coding: utf-8 -*-
"""Тесты v19.4.13 — фотопул «Тройки»."""
import glob
import json
import os
import shutil
import sys
import tempfile

APP = "/tmp/v19413/app"
sys.path.insert(0, APP)

ok, fail = [], []


def check(name, cond):
    (ok if cond else fail).append(name)
    print(("✅" if cond else "❌"), name)


import relay_standalone as relay  # noqa: E402

# ---------- стенд: tmp WORK с пулом и каталогом ----------
tmpw = tempfile.mkdtemp()
shutil.copytree("/tmp/v19413/relay_work/img_pool", os.path.join(tmpw, "img_pool"))
imgdir = os.path.join(tmpw, "img")
os.makedirs(imgdir)
relay.WORK = tmpw
relay._send = lambda m: None
relay._sc_log = lambda line: None

TASKS = {"products": [
    {"num": 40, "price": 690, "title": "Промпты для ИИ: от идеи до готового текста"},
    {"num": 95, "price": 390, "title": "Семейный бюджет за 30 дней"},
    {"num": 126, "price": 290, "title": "Английский для поездки: разговорник"},
    {"num": 127, "price": 290, "title": "Уборка квартиры за 60 минут"},
    {"num": 128, "price": 390, "title": "Автопутешествие по России на выходные"},
    {"num": 130, "price": 350, "title": "Чек-лист редиски на балконе"},
]}
with open(os.path.join(tmpw, "tasks.json"), "w", encoding="utf-8") as f:
    json.dump(TASKS, f, ensure_ascii=False)

# товар 33 со СВОИМ фото — не должен быть тронут
own = os.path.join(imgdir, "gaid_33.jpg")
with open(own, "wb") as f:
    f.write(b"\xff\xd8own-photo-bytes")

# ---------- 1) раздача по всем ----------
n = relay._pool_assign_all(quiet=True)
print("DEBUG relay.__file__ =", getattr(relay, "__file__", "?"))
print("DEBUG WORK =", relay.WORK, "| n =", n,
      "| img:", sorted(os.listdir(imgdir)))
check("раздача: назначено 6 (товары 33 нет в каталоге)", n == 6)
from PIL import Image  # noqa: E402

def img_ok(p):
    return os.path.exists(p) and Image.open(p).size == (120, 120)

check("№40 (ИИ): обложка есть, 120x120", img_ok(os.path.join(imgdir, "gaid_40.jpg")))
check("№95 (бюджет): обложка", img_ok(os.path.join(imgdir, "gaid_95.jpg")))
check("№127 (уборка/дом): обложка", img_ok(os.path.join(imgdir, "gaid_127.jpg")))
check("№128 (авто): обложка", img_ok(os.path.join(imgdir, "gaid_128.jpg")))

# ---------- 2) правильность выбора файла пула ----------
def src_of(num):
    """Какой пул-файл стал обложкой: JPEG-кодирование детерминировано в PIL,
    поэтому сравниваем байты файла с байтами перекодированных кандидатов."""
    with open(os.path.join(imgdir, f"gaid_{num}.jpg"), "rb") as f:
        target = f.read()
    import io
    for cand in glob.glob(os.path.join(tmpw, "img_pool", "*.png")):
        c = Image.open(cand)
        if c.mode in ("RGBA", "LA", "P"):
            c = c.convert("RGBA")
            bg = Image.new("RGB", c.size, (255, 255, 255))
            bg.paste(c, mask=c.split()[-1])
            c = bg
        else:
            c = c.convert("RGB")
        buf = io.BytesIO()
        c.save(buf, "JPEG", quality=88)
        if buf.getvalue() == target:
            return os.path.basename(cand)
    return None

check("№40 → компьютерная иконка (ai)", src_of(40) == "cat_ai.png")
check("№126 → карандаш (edu)", src_of(126) == "cat_edu.png")
check("№127 → дом (home)", src_of(127) == "cat_home.png")
check("№128 → машина (road)", src_of(128) == "cat_road.png")
check("№95 → молния (money)", src_of(95) == "cat_money.png")
check("№130 → блокнот (other)", src_of(130) == "cat_other.png")

# ---------- 3) своё фото не перезаписывается ----------
created = relay._pool_assign(33, "Что угодно", quiet=True)
check("№33 со своим фото: False", created is False)
with open(own, "rb") as f:
    check("№33: файл не изменён", f.read() == b"\xff\xd8own-photo-bytes")

# ---------- 4) повторная раздача: все закрыты ----------
n2 = relay._pool_assign_all(quiet=True)
check("повторная раздача: 0 (идемпотентно)", n2 == 0)

# ---------- 5) семейная тема → лицо (персона) ----------
tasks2 = dict(TASKS)
TASKS["products"].append({"num": 141, "price": 490,
                          "title": "Домашние задания без слёз: помочь ребёнку"})
with open(os.path.join(tmpw, "tasks.json"), "w", encoding="utf-8") as f:
    json.dump(TASKS, f, ensure_ascii=False)
import shop_ai  # noqa: E402
shop_ai._catalog_cache["mtime"] = None  # сброс кэша: файл переписан в ту же секунду
# как в проде: _pool_assign_all передаёт title из каталога
relay._pool_assign(141, "Домашние задания без слёз: помочь ребёнку", quiet=True)
check("№141 (семья) → обложка-персона persona_02", src_of(141) == "persona_02_middle_aged_woman.png")

# ---------- 6) белый фон вместо прозрачности ----------
im = Image.open(os.path.join(imgdir, "gaid_40.jpg"))
px = im.convert("RGB").getpixel((2, 2))
check("углы круга залиты белым (нет чёрных углов)", px[0] > 240 and px[1] > 240 and px[2] > 240)

# ---------- 7) wiring и версия ----------
src = open(os.path.join(APP, "relay_standalone.py"), encoding="utf-8").read()
check("старт: фотопул вызывается", " фотопул — товарам без своих фото" in src)
check("MAKE: фотопул до RUN", "новинкам без фото — обложки из фотопула" in src)
check("версия 4.13", "v19.4.13" in src)
runpy = open("/tmp/v19413/run.py", encoding="utf-8").read()
check("run.py: версия 4.13", "v19.4.13" in runpy)

# ---------- 8) пул в архиве ----------
import zipfile  # noqa: E402
z = zipfile.ZipFile("/home/z/my-project/download/relay_v19_4_13_ВСЁ-В-ОДНОМ.zip")
pool = [n for n in z.namelist() if "/img_pool/" in n]
check("архив: 18 файлов фотопула", len(pool) == 18)
check("архив: persona и cat-иконки", any("persona_01" in n for n in pool)
      and any("cat_ai" in n for n in pool))
check("архив: целостность", z.testzip() is None)
check("архив: без troika.db", "troika.db" not in z.namelist())

print()
print(f"ИТОГО: {len(ok)} OK, {len(fail)} FAIL")
if fail:
    print("ПРОВАЛЫ:", fail)
    sys.exit(1)
