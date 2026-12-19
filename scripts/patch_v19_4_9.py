# -*- coding: utf-8 -*-
"""v19.4.9: база больше НЕ в архиве + автоподъём витрины из tasks.json.

Инцидент 11.12: инструкция «распаковать с заменой» + troika.db (пустая копия
из архива) в составе v19.4.8 затёрли живую БД хостинга → каталог пуст
(«PDF: пересобрано 0», «Этот продукт сейчас не в продаже»).

v19.4.9:
  1) troika.db ИЗЪЯТ из архива навсегда (установки больше не трогают БД).
  2) Автовосстановление: при пустой таблице товаров витрина поднимается из
     relay_work/tasks.json (уцелел на хостинге) или вшитого tasks_seed.json
     (товары 33–52), id = номера buy_<num>, статусы published.
  3) file_path: уцелевшие на хостинге PDF привязываются по совпадению имён —
     выдача работает сразу; товары без файла ждут Фабрику (#relay MAKE).
  4) Команда #relay RESTORE — ручной повтор подъёма.
"""
import os
import shutil
import zipfile

SRC_ZIP = "/home/z/my-project/download/relay_v19_4_8_ВСЁ-В-ОДНОМ.zip"
DST = "/tmp/v1949"
if os.path.exists(DST):
    shutil.rmtree(DST)
os.makedirs(DST)
with zipfile.ZipFile(SRC_ZIP) as z:
    z.extractall(DST)
# ГЛАВНЫЙ ФИКС: базы в архиве больше нет
db_path = os.path.join(DST, "troika.db")
if os.path.exists(db_path):
    os.remove(db_path)
    print("patch: troika.db изъят из пакета OK")
APP = os.path.join(DST, "app")


def load(name):
    return open(os.path.join(APP, name), encoding="utf-8").read()


def save(name, s):
    open(os.path.join(APP, name), "w", encoding="utf-8").write(s)


class Patcher:
    def __init__(self, name):
        self.name = name
        self.s = load(name)

    def rep(self, old, new, tag):
        assert old in self.s, f"{self.name}: НЕ НАЙДЕН анкор: " + tag
        assert self.s.count(old) == 1, f"{self.name}: анкор неуникален: " + tag
        self.s = self.s.replace(old, new)
        print("patch:", self.name, "·", tag, "OK")

    def done(self):
        save(self.name, self.s)


# ================= db.py: вставка товара с явным id =================
d = Patcher("db.py")
d.rep('''def product_by_id(pid: int) -> dict | None:''',
      '''def add_product_raw(p: dict, pid: int) -> int:
    """v19.4.9: вставка товара с ЯВНЫМ id (восстановление витрины: ссылки
    buy_<num> обязаны указывать на товар с id = num)."""
    c = _get_conn()
    with _lock:
        cur = c.execute(
            "INSERT OR IGNORE INTO products (id, created_at, opportunity_id, title,"
            " subtitle, description, price_rub, content_json, file_path, tg_post,"
            " status, quality_score, manager_notes, refine_count)"
            " VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,0)",
            (
                int(pid), now(), p.get("opportunity_id"), p.get("title", ""),
                p.get("subtitle", ""), p.get("description", ""),
                int(p.get("price_rub", 390)),
                json.dumps(p.get("content", []), ensure_ascii=False),
                p.get("file_path", ""), p.get("tg_post", ""),
                p.get("status", "published"), p.get("quality_score"),
                p.get("manager_notes", ""),
            ),
        )
        c.commit()
        return cur.lastrowid or 0


def product_by_id(pid: int) -> dict | None:''',
      "db: add_product_raw (id = num)")
d.done()

# ================= relay_standalone.py =================
r = Patcher("relay_standalone.py")

r.rep('"text": "#relay> 🎛 РЕЛЕЙ v19.4.8 запущен · пульт активен. "',
      '"text": "#relay> 🎛 РЕЛЕЙ v19.4.9 запущен · пульт активен. "',
      "версия в старте")
r.rep('"🎛 ПУЛЬТ «ТРОЙКА» v19.4.8 готов. Жми кнопку внизу — или пиши слово "',
      '"🎛 ПУЛЬТ «ТРОЙКА» v19.4.9 готов. Жми кнопку внизу — или пиши слово "',
      "версия в пульте")
r.rep('"text": "#relay> 💡 пульт жив · v19.4.8 · "',
      '"text": "#relay> 💡 пульт жив · v19.4.9 · "',
      "версия в пульсе")

# восстановление витрины: функции вместо одиночного PDF-прогона
r.rep('''def _pdf_startup_regen():
    """v19.4.8: через 45 с после старта пересобрать PDF всех товаров БД в новом
    дизайне (однократно; файлы меньше 100 КБ считаются старой вёрсткой)."""
    time.sleep(45)
    try:
        _pdf_regen_all("")
    except Exception as e:  # noqa: BLE001
        try:
            d = _db()
            d.log("Фабрика", "Автопрогон PDF не удался: " + str(e)[:120], "warn")
        except Exception:
            pass''',
      '''def _slug_words(s):
    return set(re.findall(r"[0-9a-zа-яё]+", (s or "").lower()))


def _match_existing_pdf(d, title):
    """v19.4.9: найти уцелевший на хостинге PDF для восстановленного товара
    (имена файлов строились из заголовков) — выдача заработает сразу."""
    try:
        files = [f for f in os.listdir(d.PRODUCTS_DIR) if f.lower().endswith(".pdf")]
    except Exception:
        return ""
    if not files:
        return ""
    tw = _slug_words(title)
    best, score = "", 0
    for f in files:
        common = len(tw & _slug_words(os.path.splitext(f)[0].replace("-", " ").replace("_", " ")))
        if common > score:
            best, score = f, common
    return f"products/{best}" if best and score >= 2 else ""


def _restore_products_from_tasks():
    """v19.4.9: поднять витрину, если таблица товаров ПУСТА (инцидент 11.12:
    установка «с заменой» затёрла БД). Источники: relay_work/tasks.json
    (уцелевший на хостинге) → вшитый tasks_seed.json (товары 33–52)."""
    d = _db()
    try:
        if d.products():
            _send("#relay> RESTORE: в БД уже есть товары — восстановление не нужно.")
            return 0
    except Exception as e:  # noqa: BLE001
        _send("#relay> RESTORE: БД недоступна: " + str(e)[:90])
        return 0
    items, used = [], ""
    for src in (os.path.join(WORK, "tasks.json"), os.path.join(WORK, "tasks_seed.json")):
        try:
            raw = json.load(open(src, encoding="utf-8"))
        except Exception:
            continue
        items = raw.get("products") if isinstance(raw, dict) else raw
        if items:
            used = os.path.basename(src)
            break
    if not items:
        _send("#relay> RESTORE: tasks.json не найден — пришли его командами T64 "
              "и скажи #relay RESTORE")
        return 0
    add = 0
    with_file = 0
    for it in items:
        try:
            pid = int(it.get("num") or it.get("id") or 0)
        except Exception:
            continue
        title = str(it.get("title") or "").strip()
        if pid <= 0 or not title:
            continue
        desc = str(it.get("brief") or it.get("load_desc") or it.get("description") or "").strip()
        try:
            price = int(it.get("price") or it.get("price_rub") or 390)
        except Exception:
            price = 390
        fp = _match_existing_pdf(d, title)
        if fp:
            with_file += 1
        d.add_product_raw({"title": title, "description": desc, "price_rub": price,
                           "status": "published", "file_path": fp}, pid)
        add += 1
    d.log("Менеджер", f"Витрина восстановлена из {used}: товаров {add}, "
          f"с файлами PDF {with_file}.")
    _send(f"#relay> 🛠 ВИТРИНА ПОДНЯТА из {used}: товаров {add}, с файлами {with_file}. "
          "Покупки работают. Товарам без файла — контент: #relay MAKE 20 (Фабрика) "
          "или пришли tasks.json с контентом (T64).")
    return add


def _startup_recover():
    """v19.4.9: через 30 с после старта — подъём витрины при пустой БД + PDF-прогон."""
    time.sleep(30)
    try:
        _restore_products_from_tasks()
    except Exception as e:  # noqa: BLE001
        try:
            d = _db()
            d.log("Менеджер", "Автовосстановление не удалось: " + str(e)[:120], "warn")
        except Exception:
            pass
    try:
        _pdf_regen_all("")
    except Exception:  # noqa: BLE001
        pass''',
      "восстановление витрины + старт-прогон")

r.rep('''    try:    # v19.4.8: автопрогон PDF нового дизайна по всем товарам БД
        threading.Thread(target=_pdf_startup_regen, daemon=True).start()''',
      '''    try:    # v19.4.9: автоподъём витрины (если БД пуста) + PDF-прогон
        threading.Thread(target=_startup_recover, daemon=True).start()''',
      "старт-хук на восстановление")

r.rep('''    elif cmd == "pdf":''',
      '''    elif cmd == "restore":
        threading.Thread(target=_bg, args=(_restore_products_from_tasks,),
                         daemon=True).start()
        _send("#relay> 🛠 Подъём витрины запущен: товары из tasks.json, "
              "id = номерам buy_<num>, отчёт придёт сюда.")
    elif cmd == "pdf":''',
      "диспетчер RESTORE")

r.done()

# ================= run.py: версии =================
q = Patcher("../run.py")
q.rep('"""ТРОЙКА · v19.4.8 «ВСЁ-В-ОДНОМ» — единственный правильный запуск.',
      '"""ТРОЙКА · v19.4.9 «ВСЁ-В-ОДНОМ» — единственный правильный запуск.',
      "шапка run.py")
q.rep('РЕЛЕЙ v19.4.8 (мгновенный пульт: ввод Telegram в отдельном потоке; мост на магазин).',
      'РЕЛЕЙ v19.4.9 (мгновенный пульт; автоподъём витрины при пустой БД; мост магазина).',
      "описание run.py")
q.rep('db.log("Система", "Запуск v19.4.8: мгновенный пульт + PDF нового дизайна + мастер-список площадок.")',
      'db.log("Система", "Запуск v19.4.9: база не в архиве + автоподъём витрины + мгновенный пульт.")',
      "версия в журнале")
q.rep('print("  Т Р О Й К А  ·  v19.4.8 «ВСЁ-В-ОДНОМ»")',
      'print("  Т Р О Й К А  ·  v19.4.9 «ВСЁ-В-ОДНОМ»")',
      "баннер run.py")
q.done()

# ================= seed 33–52 + инструкция =================
os.makedirs(os.path.join(DST, "relay_work"), exist_ok=True)
shutil.copy("/home/z/my-project/upload/tasks.json",
            os.path.join(DST, "relay_work", "tasks_seed.json"))
print("seed 33–52 (20 карточек) положен в relay_work/tasks_seed.json")

open(os.path.join(DST, "ИНСТРУКЦИЯ-УСТАНОВКА.txt"), "w", encoding="utf-8").write(
"""УСТАНОВКА v19.4.9 «ВСЁ-В-ОДНОМ» (11.12.2026) — 3 действия
=========================================================
1) Залить этот zip в корень приложения на bot-hosting (там, где run.py)
2) Распаковать С ЗАМЕНОЙ файлов — БАЗУ ДАННЫХ ЭТО НЕ ЗАТРЁТ: troika.db
   в архиве больше НЕТ, существующая база остаётся как есть
3) Перезапустить приложение
   (рекомендуется раз: pip3 install -r requirements.txt — Pillow для
    фото-обложек в PDF)

Что нового v19.4.9 (починка инцидента 11.12):
· Архив больше не содержит troika.db — установка не может стереть
  каталог/продажи (причина «этот продукт не в продаже» утром 11.12).
· АВТОПОДЪЁМ ВИТРИНЫ: если таблица товаров пуста, через ~30 с после
  старта товары восстанавливаются из relay_work/tasks.json (или вшитого
  tasks_seed.json 33–52): id = номерам buy_<num>, статусы «в продаже».
· Уцелевшие файлы PDF на хостинге привязываются к товарам по именам —
  выдача покупателям работает сразу.
· Товарам без файла: #relay MAKE 20 — Фабрика создаст новые с полным
  контентом и PDF нового дизайна; либо пришли tasks.json с контентом
  (T64) и #relay RESTORE.
· Пульт мгновенный (v19.4.8), мастер-список площадок MASTER ON (v19.4.8).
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
                bad.append((p, str(e)[:120]))
for root, dirs, files in os.walk(DST):
    if "__pycache__" in dirs:
        shutil.rmtree(os.path.join(root, "__pycache__"), ignore_errors=True)
if bad:
    for p, e in bad:
        print("КОМПИЛЯЦИЯ ПАЛА:", p, e)
    raise SystemExit(1)
print("компиляция: все .py ок")

# ================= zip =================
OUT = "/home/z/my-project/download/relay_v19_4_9_ВСЁ-В-ОДНОМ.zip"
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
print(f"OK: {OUT} {os.path.getsize(OUT)/1024/1024:.1f} МБ, файлов {len(names)}")
print("troika.db в архиве:", "troika.db" in names, "(должно быть False)")
print("tasks_seed.json в архиве:", "relay_work/tasks_seed.json" in names)
