# -*- coding: utf-8 -*-
"""v19.4.13 — «фотопул Тройки». Из архивов юзера (10 фото-персон + иконки):
1) relay_work/img_pool/ вшит в архив: 10 персон + 8 иконок категорий.
2) _pool_assign_all(): каждому товару каталога БЕЗ своего фото — обложка по
   категории (компьютер→ИИ, дом→Дом и дача, машина→Автопутешествия и т.д.,
   лица→Семья/Здоровье). Новинки АВТО-ФАБРИКИ теперь выходят на сайт и VK
   С ФОТО автоматически. Свои фото товаров никогда не перезаписываются.
3) Запуск: при старте + после каждой партии MAKE (до RUN, чтобы сайт и VK
   публиковали уже с фото).
"""
import os
import shutil
import zipfile

SRC_ZIP = "/home/z/my-project/download/relay_v19_4_12_ВСЁ-В-ОДНОМ.zip"
DST = "/tmp/v19413"
if os.path.exists(DST):
    shutil.rmtree(DST)
os.makedirs(DST)
with zipfile.ZipFile(SRC_ZIP) as z:
    z.extractall(DST)
APP = os.path.join(DST, "app")


def load(name):
    return open(os.path.join(APP, name), encoding="utf-8").read()


def save(name, s):
    open(os.path.join(APP, name), "w", encoding="utf-8").write(s)


class Patcher:
    def __init__(self, name):
        self.name = name
        self.s = load(name)

    def rep(self, old, new, tag, count=1):
        assert old in self.s, f"{self.name}: НЕ НАЙДЕН анкор: " + tag
        assert self.s.count(old) == count, f"{self.name}: анкор неуникален: " + tag
        self.s = self.s.replace(old, new)
        print("patch:", self.name, "·", tag, "OK")

    def done(self):
        save(self.name, self.s)


r = Patcher("relay_standalone.py")

r.rep('"text": "#relay> 🎛 РЕЛЕЙ v19.4.12 запущен · пульт активен. "',
      '"text": "#relay> 🎛 РЕЛЕЙ v19.4.13 запущен · пульт активен. "', "версия в старте")
r.rep('"🎛 ПУЛЬТ «ТРОЙКА» v19.4.12 готов. Жми кнопку внизу — или пиши слово "',
      '"🎛 ПУЛЬТ «ТРОЙКА» v19.4.13 готов. Жми кнопку внизу — или пиши слово "',
      "версия в пульте")
r.rep('"text": "#relay> 💡 пульт жив · v19.4.12 · "',
      '"text": "#relay> 💡 пульт жив · v19.4.13 · "', "версия в пульсе")

# --- 1) фотопул: функции после _img_path ---
r.rep('''def _img_path(num):
    """Фото товара gaid_NN: ищем .jpg / .jpeg / .png (на хостинге лежат png)."""
    idir = os.path.join(WORK, "img")
    for ext in (".jpg", ".jpeg", ".png"):
        p = os.path.join(idir, f"gaid_{num}{ext}")
        if os.path.exists(p):
            return p
    return None''',
      '''def _img_path(num):
    """Фото товара gaid_NN: ищем .jpg / .jpeg / .png (на хостинге лежат png)."""
    idir = os.path.join(WORK, "img")
    for ext in (".jpg", ".jpeg", ".png"):
        p = os.path.join(idir, f"gaid_{num}{ext}")
        if os.path.exists(p):
            return p
    return None


def _pool_dir():
    return os.path.join(WORK, "img_pool")


# v19.4.13: фотопул «Тройки» — обложка по категории, если у товара нет своего фото
POOL_MAP = {
    "ai":      "cat_ai.png",      # компьютер — ПРОМПТЫ И НЕЙРОСЕТИ
    "family":  "persona_02_middle_aged_woman.png",  # лицо — СЕМЬЯ И ДЕТИ
    "edu":     "cat_edu.png",     # карандаш — ОБУЧЕНИЕ И НАВЫКИ
    "money":   "cat_money.png",   # молния — ФИНАНСЫ И БЮДЖЕТ
    "work":    "cat_work.png",    # рукопожатие — РАБОТА И БИЗНЕС
    "home":    "cat_home.png",    # дом — ДОМ И ДАЧА
    "kitchen": "cat_kitchen.png", # книга — КУХНЯ И МЕНЮ
    "road":    "cat_road.png",    # машина — АВТОПУТЕШЕСТВИЯ
    "health":  "persona_05_young_woman.png",  # лицо — ЗДОРОВЫЙ БЫТ
    "other":   "cat_other.png",   # блокнот — РАЗНОЕ
}


def _pool_assign(num, title="", quiet=True):
    """Одному товару без фото — обложка из фотопула по категории товара.
    Круглые аватары и иконки с прозрачными углами кладём на белый фон (JPEG).
    Возвращает True, если файл создан. Свои фото не перезаписываются."""
    if _img_path(num):
        return False
    pdir = _pool_dir()
    cat = None
    try:
        import shop_ai as _sa  # noqa: PLC0415
        for p in _sa._catalog():
            if int(p["num"]) == int(num):
                cat = p["cat"]
                break
        if cat is None and title:
            cat = _sa._classify_cat(title)
    except Exception:
        pass
    cat = cat or "other"
    cand = os.path.join(pdir, POOL_MAP.get(cat) or POOL_MAP["other"])
    if not os.path.exists(cand):
        try:
            lst = sorted(f for f in os.listdir(pdir) if f.endswith(".png"))
        except Exception:
            lst = []
        if not lst:
            return False
        cand = os.path.join(pdir, lst[0])
    idir = os.path.join(WORK, "img")
    os.makedirs(idir, exist_ok=True)
    dst = os.path.join(idir, f"gaid_{num}.jpg")
    try:
        from PIL import Image  # noqa: PLC0415
        im = Image.open(cand)
        if im.mode in ("RGBA", "LA", "P"):
            im = im.convert("RGBA")
            bg = Image.new("RGB", im.size, (255, 255, 255))
            bg.paste(im, mask=im.split()[-1])
            im = bg
        else:
            im = im.convert("RGB")
        im.save(dst, "JPEG", quality=88)
    except Exception as e:  # noqa: BLE001 — Pillow нет: копируем как есть
        _sc_log(f"фотопул №{num}: {str(e)[:90]} — копирую PNG без конвертации")
        shutil.copyfile(cand, os.path.join(idir, f"gaid_{num}.png"))
    if not quiet:
        _send(f"#relay> 📷 Фотопул: товар №{num} получил обложку ({cat}).")
    return True


def _pool_assign_all(quiet=True):
    """Раздать обложки из фотопула всем товарам каталога без своего фото.
    Вызывается на старте и после каждой партии MAKE (до RUN — чтобы сайт и
    VK публиковали уже с фото). Возвращает число назначенных."""
    try:
        items, _used = _load_tasks_items()  # v19.4.13-fix: функция возвращает КОРТЕЖ
    except Exception:
        items = []
    if not items:
        return 0
    n = 0
    for it in items:
        try:
            num = int(it.get("num") or it.get("id") or 0)
        except Exception:
            continue
        if num <= 0:
            continue
        try:
            if _pool_assign(num, str(it.get("title") or ""), quiet=quiet):
                n += 1
        except Exception:
            continue
    if n:
        try:
            d = _db()
            d.log("Публикатор", f"Фотопул: обложки назначены {n} товарам без фото "
                  f"(лица и иконки «Тройки»).")
        except Exception:
            pass
    return n''',
      "фотопул: функции")

# --- 2) старт: раздать фото безконтентным (после PDF-прогона) ---
r.rep('''    try:
        _fill_contentless(quiet=True)
    except Exception:  # noqa: BLE001
        pass
    try:
        _pdf_regen_all("")
    except Exception:  # noqa: BLE001
        pass''',
      '''    try:
        _fill_contentless(quiet=True)
    except Exception:  # noqa: BLE001
        pass
    try:
        _pdf_regen_all("")
    except Exception:  # noqa: BLE001
        pass
    try:    # v19.4.13: фотопул — товарам без своих фото раздаём обложки
        _pool_assign_all(quiet=True)
    except Exception:  # noqa: BLE001
        pass''',
      "старт: раздача фотопула")

# --- 3) MAKE: фото до RUN ---
r.rep('''    ran_site = "сайт: новых записей нет"
    if added:
        prods = _products()''',
      '''    ran_site = "сайт: новых записей нет"
    if added:
        try:    # v19.4.13: новинкам без фото — обложки из фотопула (до RUN)
            nph = _pool_assign_all(quiet=True)
            if nph:
                _send(f"#relay> 📷 Фотопул: обложки назначены {nph} новинкам "
                      "(лица и иконки «Тройки»).")
        except Exception:  # noqa: BLE001
            pass
        prods = _products()''',
      "MAKE: фотопул до RUN")

r.done()

# ================= photopool: файлы юзера → relay_work/img_pool =================
POOL = os.path.join(DST, "relay_work", "img_pool")
os.makedirs(POOL, exist_ok=True)
COPY = {
    # иконки категорий (синяя кайма — фирменный стиль обложек)
    "icon_11_computer_blue.png": "cat_ai.png",
    "icon_16_pencil_blue.png": "cat_edu.png",
    "icon_14_lightning_blue.png": "cat_money.png",
    "icon_20_handshake_blue.png": "cat_work.png",
    "icon_15_house_blue.png": "cat_home.png",
    "icon_12_notebook_blue.png": "cat_kitchen.png",
    "icon_13_car_blue.png": "cat_road.png",
    "icon_17_notepad_blue.png": "cat_other.png",
}
# все 10 персон — пул лиц (family/health берутся напрямую, остальные — резерв);
# переименовываем photo_icon_* → persona_* (на них ссылается POOL_MAP)
PERSONA_RENAME = {
    "photo_icon_01_middle_aged_man_120x120.png": "persona_01_middle_aged_man.png",
    "photo_icon_02_middle_aged_woman_120x120.png": "persona_02_middle_aged_woman.png",
    "photo_icon_03_teen_boy_120x120.png": "persona_03_teen_boy.png",
    "photo_icon_04_teen_girl_120x120.png": "persona_04_teen_girl.png",
    "photo_icon_05_young_woman_120x120.png": "persona_05_young_woman.png",
    "photo_icon_06_young_man_120x120.png": "persona_06_young_man.png",
    "photo_icon_07_business_man_120x120.png": "persona_07_business_man.png",
    "photo_icon_08_business_woman_120x120.png": "persona_08_business_woman.png",
    "photo_icon_09_senior_man_120x120.png": "persona_09_senior_man.png",
    "photo_icon_10_senior_woman_120x120.png": "persona_10_senior_woman.png",
}
COPY.update(PERSONA_RENAME)
n_pool = 0
for src, dst in COPY.items():
    for base in ("/tmp/klopov_photo", "/tmp/klopov_icons"):
        p = os.path.join(base, src)
        if os.path.exists(p):
            shutil.copyfile(p, os.path.join(POOL, dst))
            n_pool += 1
            break
print(f"фотопул: {n_pool} файлов в relay_work/img_pool")
assert n_pool == 18, f"ожидал 18 файлов пула, собрано {n_pool}"

# ================= run.py: версия =================
rp = os.path.join(DST, "run.py")
rs = open(rp, encoding="utf-8").read()
assert "v19.4.12" in rs, "run.py: нет вхождения версии"
rs = rs.replace("v19.4.12", "v19.4.13")
open(rp, "w", encoding="utf-8").write(rs)
print("patch: run.py · версия OK")

# ================= инструкция =================
open(os.path.join(DST, "ИНСТРУКЦИЯ-УСТАНОВКА.txt"), "w", encoding="utf-8").write(
"""УСТАНОВКА v19.4.13 «ВСЁ-В-ОДНОМ» (15.12.2026) — 3 действия
==========================================================
1) Залить этот zip в корень приложения на bot-hosting (там, где run.py)
2) Распаковать С ЗАМЕНОЙ файлов — базу это НЕ трогает (troika.db в архиве нет)
3) Перезапустить приложение

Что делает v19.4.13 (сверх 4.12) — фотопул «Тройки»:
· В архив вшит пул обложек relay_work/img_pool: 10 фото-персон (аватары
  с синей каймой) + 8 иконок категорий (компьютер, карандаш, молния,
  рукопожатие, дом, книга, машина, блокнот — фирменная синяя кайма).
· Каждому товару каталога БЕЗ своего фото автоматически назначается обложка
  по категории: ИИ→компьютер, Семья→лицо, Дом→дом, Авто→машина и т.д.
· Новинки АВТО-ФАБРИКИ теперь выходят на сайт x99999.ru и на стену VK
  С ФОТО — сразу, без ручной загрузки картинок.
· Свои фото товаров никогда не перезаписываются: пул закрывает только дырки.
· Раздача: при старте релея + после каждой партии MAKE (до публикации).

Лица для аватаров (лежат в фотопуле, ставятся вручную в 1 клик):
· persona_01_middle_aged_man.png  — аватар бота-консультанта
  @x99999_mk_ai_75_bot (BotFather → /setuserpic)
· persona_07_business_man.png     — аватар VK-сообщества «Полезные гайды»
· persona_02_middle_aged_woman.png — вариант для канала «Полезные материалы»
Цифры 1–10 (бейджи) — материал для постов «ТОП-10» и инструкций в канале.
""")

# ================= компиляция =================
import py_compile
bad = []
for root, _dirs, files in os.walk(DST):
    for f in files:
        if f.endswith(".py"):
            p = os.path.join(root, f)
            try:
                py_compile.compile(p, doraise=True)
            except Exception as e:  # noqa: BLE001
                bad.append((p, str(e)[:140]))
for root, dirs, files in os.walk(DST):
    if "__pycache__" in dirs:
        shutil.rmtree(os.path.join(root, "__pycache__"), ignore_errors=True)
if bad:
    for p, e in bad:
        print("КОМПИЛЯЦИЯ ПАЛА:", p, e)
    raise SystemExit(1)
print("компиляция: все .py ок")

# ================= zip =================
OUT = "/home/z/my-project/download/relay_v19_4_13_ВСЁ-В-ОДНОМ.zip"
if os.path.exists(OUT):
    os.remove(OUT)
with zipfile.ZipFile(OUT, "w", zipfile.ZIP_DEFLATED) as z:
    for root, dirs, files in os.walk(DST):
        dirs[:] = [x for x in dirs if x != "__pycache__"]
        for f in files:
            p = os.path.join(root, f)
            z.write(p, os.path.relpath(p, DST))
with zipfile.ZipFile(OUT) as z:
    names = z.namelist()
pool_in_zip = [n for n in names if "/img_pool/" in n]
print(f"OK: {OUT} {os.path.getsize(OUT) / 1024 / 1024:.1f} МБ, файлов {len(names)}, "
      f"фотопул {len(pool_in_zip)} шт")
print("troika.db в архиве:", "troika.db" in names, "(должно быть False)")
