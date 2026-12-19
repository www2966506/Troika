# -*- coding: utf-8 -*-
"""v19.4.10 «ВСЁ-В-ОДНОМ»: витрина и БД всегда совпадают, самолечение при
клике покупателя, LLM-заливка контента безконтентным товарам.

Диагноз по коду (11.12):
· Витрина консультанта читает tasks.json, а покупки — БД (tgbot._buyer_manual_start
  → db.product_by_id → «Этот продукт сейчас не в продаже»). Любое расхождение
  витрина↔БД ломает продажи при живой витрине.
· Восстановленные товары без content_json навсегда «Файл ещё готовится».

v19.4.10:
  1) SYNC: мастер-каталог tasks.json/seed выравнивает БД (добавить недостающее,
     поднять статус, поправить цену/название/файл) — на старте и командой.
  2) Самолечение: если покупатель кликнул buy_<num>, а товара нет — SYNC
     выполняется прямо в момент клика, затем повторный поиск.
  3) FILL: главы 5-7 для товаров без контента через LLM (как Фабрика),
     затем печать PDF нового дизайна; автозапуск после восстановления.
"""
import os
import shutil
import zipfile

SRC_ZIP = "/home/z/my-project/download/relay_v19_4_9_ВСЁ-В-ОДНОМ.zip"
DST = "/tmp/v19410"
if os.path.exists(DST):
    shutil.rmtree(DST)
os.makedirs(DST)
with zipfile.ZipFile(SRC_ZIP) as z:
    z.extractall(DST)
print("база 4.9 распакована; troika.db в ней:", os.path.exists(os.path.join(DST, "troika.db")))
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


# ================= relay_standalone.py =================
r = Patcher("relay_standalone.py")

r.rep('"text": "#relay> 🎛 РЕЛЕЙ v19.4.9 запущен · пульт активен. "',
      '"text": "#relay> 🎛 РЕЛЕЙ v19.4.10 запущен · пульт активен. "', "версия в старте")
r.rep('"🎛 ПУЛЬТ «ТРОЙКА» v19.4.9 готов. Жми кнопку внизу — или пиши слово "',
      '"🎛 ПУЛЬТ «ТРОЙКА» v19.4.10 готов. Жми кнопку внизу — или пиши слово "',
      "версия в пульте")
r.rep('"text": "#relay> 💡 пульт жив · v19.4.9 · "',
      '"text": "#relay> 💡 пульт жив · v19.4.10 · "', "версия в пульсе")

# --- 1) quiet-режим у восстановления ---
r.rep('''def _restore_products_from_tasks():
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
    if not items:''',
      '''def _load_tasks_items():
    """v19.4.10: общий загрузчик мастер-каталога: relay_work/tasks.json →
    вшитый tasks_seed.json. Возвращает (items, имя_источника)."""
    for src in (os.path.join(WORK, "tasks.json"), os.path.join(WORK, "tasks_seed.json")):
        try:
            raw = json.load(open(src, encoding="utf-8"))
        except Exception:
            continue
        items = raw.get("products") if isinstance(raw, dict) else raw
        if items:
            return items, os.path.basename(src)
    return [], ""


def _restore_products_from_tasks(quiet=False):
    """v19.4.9: поднять витрину, если таблица товаров ПУСТА (инцидент 11.12:
    установка «с заменой» затёрла БД). Источники: relay_work/tasks.json
    (уцелевший на хостинге) → вшитый tasks_seed.json (товары 33–52)."""
    d = _db()
    try:
        if d.products():
            if not quiet:
                _send("#relay> RESTORE: в БД уже есть товары — восстановление не нужно.")
            return 0
    except Exception as e:  # noqa: BLE001
        if not quiet:
            _send("#relay> RESTORE: БД недоступна: " + str(e)[:90])
        return 0
    items, used = _load_tasks_items()
    if not items:''',
      "RESTORE: quiet + общий загрузчик каталога")

r.rep('''    if not items:
        _send("#relay> RESTORE: tasks.json не найден — пришли его командами T64 "
              "и скажи #relay RESTORE")
        return 0''',
      '''    if not items:
        if not quiet:
            _send("#relay> RESTORE: tasks.json не найден — пришли его командами T64 "
                  "и скажи #relay RESTORE")
        return 0''',
      "RESTORE: тихий поиск каталога")

# --- 2) SYNC + FILL после _restore_products_from_tasks, до _startup_recover ---
r.rep('''def _startup_recover():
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
      '''def _sync_products_from_tasks(quiet=False):
    """v19.4.10: витрина и БД совпадают ВСЕГДА. Мастер-каталог (tasks.json /
    seed) выравнивает БД: добавляет недостающие товары (id = num, published),
    поднимает «не в продаже», правит цену/название, привязывает файл PDF.
    Гарантия: каждый buy_<num> витрины находит товар."""
    d = _db()
    items, used = _load_tasks_items()
    if not items:
        if not quiet:
            _send("#relay> SYNC: каталог tasks.json не найден — пришли его (T64).")
        return (0, 0, 0)
    added = fixed = 0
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
        cur = d.product_by_id(pid)
        if not cur:
            fp = _match_existing_pdf(d, title)
            d.add_product_raw({"title": title, "description": desc, "price_rub": price,
                               "status": "published", "file_path": fp}, pid)
            added += 1
            continue
        upd = {}
        if str(cur.get("title") or "").strip() != title:
            upd["title"] = title
        try:
            if abs(float(cur.get("price_rub") or 0) - price) > 0.5:
                upd["price_rub"] = price
        except Exception:
            pass
        if cur.get("status") not in ("published", "approved"):
            upd["status"] = "published"
        if not (cur.get("file_path") or "").strip():
            fp = _match_existing_pdf(d, title)
            if fp:
                upd["file_path"] = fp
        if upd:
            d.update_product(pid, **upd)
            fixed += 1
    if added or fixed:
        d.log("Менеджер", f"Синхронизация витрины ({used}): добавлено {added}, "
              f"поправлено {fixed}.")
        _send(f"#relay> 🧭 SYNC витрины ({used}): добавлено {added}, поправлено {fixed} — "
              "все buy-ссылки витрины работают.")
    elif not quiet:
        _send("#relay> 🧭 SYNC: витрина и БД совпадают, расхождений нет.")
    return (added, fixed, len(items))


def _llm_chapters_for(p):
    """v19.4.10: главы товара через LLM (как у Фабрики: chapters[].title/text)."""
    import llm as llmmod  # noqa: PLC0415
    brief = (p.get("description") or "").strip()[:700]
    low = (p.get("title") or "").lower()
    kind = ("чек-лист" if "чек-лист" in low else "планер" if "планер" in low
            else "шаблон" if "шаблон" in low else "гайд")
    data = llmmod.chat_json([{"role": "user", "content":
        f"Напиши полный текст PDF-продукта ({kind}) на русском языке.\\n"
        f"Название: {p.get('title')}\\nСуть: {brief}\\nЦена: {p.get('price_rub')} ₽\\n\\n"
        "Требования: 5-7 глав по 250-400 слов; конкретные шаги, примеры и цифры "
        "вместо общих фраз; таблицы-заготовки и поля для заполнения — списками; "
        "маркированные списки начинай с '- '; без воды, клише, медицинских "
        "диагнозов и финансовых гарантий. Тон — уверенный друг-практик.\\n"
        "Верни строго JSON: {\\"chapters\\":[{\\"title\\":\\"...\\",\\"text\\":\\"параграфы "
        "через пустую строку, списки с '- '\\"}]}"
    }], temperature=0.6)
    return data.get("chapters") or []


def _fill_contentless(quiet=False):
    """v19.4.10: залить контент (главы) товарам с пустым content_json, затем
    печать PDF нового дизайна. Автозапуск на старте + команда #relay FILL."""
    import llm as llmmod  # noqa: PLC0415
    d = _db()
    # v19.4.10-fix: пустой контент — это не только "" но и "[]" (так пишет
    # add_product_raw при восстановлении). Сверяемся через content_of.
    targets = [p for p in d.products()
               if not (d.content_of(p) or [])
               and p.get("status") in ("published", "approved")]
    if not targets:
        if not quiet:
            _send("#relay> ✍️ FILL: товаров без контента нет — все с главами.")
        return 0
    if not llmmod.available():
        if not quiet:
            _send("#relay> ✍️ FILL: LLM недоступен (нет ключа или песочница) — "
                  "контент не залит.")
        return 0
    _send(f"#relay> ✍️ ЗАЛИВКА КОНТЕНТА: товаров без глав {len(targets)} — пишу "
          "главы (5-7 на товар), это несколько минут. Отчёт пришлю.")
    ok = fail = 0
    for i, p in enumerate(targets, 1):
        try:
            chapters = _llm_chapters_for(p)
            if len(chapters) >= 3:
                d.update_product(p["id"],
                                 content_json=json.dumps(chapters, ensure_ascii=False))
                ok += 1
            else:
                fail += 1
        except llmmod.LLMError as e:  # noqa: PERF203 — прерываем цикл, повтор при старте
            d.log("Фабрика", f"Заливка контента прервана: модель недоступна "
                  f"({str(e)[:100]}). Продолжится при следующем старте или #relay FILL.",
                  "warn")
            break
        except Exception as e:  # noqa: BLE001
            fail += 1
        if i % 5 == 0:
            _send(f"#relay> ✍️ заливка: {i}/{len(targets)} готово…")
    d.log("Фабрика", f"Контент залит: {ok}, с ошибкой {fail} (было без контента "
          f"{len(targets)}).")
    _send(f"#relay> ✅ КОНТЕНТ ЗАЛИТ: {ok} из {len(targets)} (ошибок {fail}). "
          "Печатаю PDF в новом дизайне — отчёт следом.")
    try:
        _pdf_regen_all("")
    except Exception:  # noqa: BLE001
        pass
    return ok


def _startup_recover():
    """v19.4.10: через 30 с после старта — подъём витрины (если БД пуста),
    синхронизация витрина↔БД, заливка контента безконтентным, PDF-прогон."""
    time.sleep(30)
    try:
        _restore_products_from_tasks(quiet=True)
    except Exception as e:  # noqa: BLE001
        try:
            d = _db()
            d.log("Менеджер", "Автовосстановление не удалось: " + str(e)[:120], "warn")
        except Exception:
            pass
    try:
        _sync_products_from_tasks(quiet=True)
    except Exception:  # noqa: BLE001
        pass
    try:
        _fill_contentless(quiet=True)
    except Exception:  # noqa: BLE001
        pass
    try:
        _pdf_regen_all("")
    except Exception:  # noqa: BLE001
        pass''',
      "SYNC + FILL + новый старт-прогон")

# --- 3) диспетчер: FILL и SYNC ---
r.rep('''    elif cmd == "restore":
        threading.Thread(target=_bg, args=(_restore_products_from_tasks,),
                         daemon=True).start()
        _send("#relay> 🛠 Подъём витрины запущен: товары из tasks.json, "
              "id = номерам buy_<num>, отчёт придёт сюда.")''',
      '''    elif cmd == "restore":
        threading.Thread(target=_bg, args=(_restore_products_from_tasks,),
                         daemon=True).start()
        _send("#relay> 🛠 Подъём витрины запущен: товары из tasks.json, "
              "id = номерам buy_<num>, отчёт придёт сюда.")
    elif cmd == "sync":
        threading.Thread(target=_bg, args=(_sync_products_from_tasks,),
                         daemon=True).start()
        _send("#relay> 🧭 Синхронизация витрины с БД запущена — отчёт придёт сюда.")
    elif cmd == "fill":
        threading.Thread(target=_bg, args=(_fill_contentless,),
                         daemon=True).start()
        _send("#relay> ✍️ Заливка контента запущена: главы для товаров без "
              "контента + PDF нового дизайна — отчёт придёт сюда.")''',
      "команды SYNC и FILL")

r.done()

# ================= tgbot.py: самолечение при клике покупателя =================
t = Patcher("tgbot.py")
t.rep('''    p = db.product_by_id(product_id)
    if not p or p["status"] not in ("published", "approved"):
        _send(chat_id, "Этот продукт сейчас не в продаже — посмотрите витрину в канале.")
        return''',
      '''    p = db.product_by_id(product_id)
    if not p or p["status"] not in ("published", "approved"):
        try:    # v19.4.10: самолечение — витрина обязана совпадать с БД
            import relay_standalone as rs  # noqa: PLC0415
            rs._sync_products_from_tasks(quiet=True)
        except Exception:
            pass
        p = db.product_by_id(product_id)
    if not p or p["status"] not in ("published", "approved"):
        _send(chat_id, "Этот продукт сейчас не в продаже — посмотрите витрину в канале.")
        return''',
      "самолечение buy_<num>")
t.done()

# ================= run.py: версии =================
q = Patcher("../run.py")
q.rep('"""ТРОЙКА · v19.4.9 «ВСЁ-В-ОДНОМ» — единственный правильный запуск.',
      '"""ТРОЙКА · v19.4.10 «ВСЁ-В-ОДНОМ» — единственный правильный запуск.', "шапка run.py")
q.rep('РЕЛЕЙ v19.4.9 (мгновенный пульт; автоподъём витрины при пустой БД; мост магазина).',
      'РЕЛЕЙ v19.4.10 (мгновенный пульт; витрина↔БД всегда совпадают; заливка контента).',
      "описание run.py")
q.rep('db.log("Система", "Запуск v19.4.9: база не в архиве + автоподъём витрины + мгновенный пульт.")',
      'db.log("Система", "Запуск v19.4.10: SYNC витрины, самолечение покупок, заливка контента.")',
      "версия в журнале")
q.rep('print("  Т Р О Й К А  ·  v19.4.9 «ВСЁ-В-ОДНОМ»")',
      'print("  Т Р О Й К А  ·  v19.4.10 «ВСЁ-В-ОДНОМ»")', "баннер run.py")
q.done()

# ================= инструкция =================
open(os.path.join(DST, "ИНСТРУКЦИЯ-УСТАНОВКА.txt"), "w", encoding="utf-8").write(
"""УСТАНОВКА v19.4.10 «ВСЁ-В-ОДНОМ» (11.12.2026) — 3 действия
=========================================================
1) Залить этот zip в корень приложения на bot-hosting (там, где run.py)
2) Распаковать С ЗАМЕНОЙ файлов — базу это НЕ трогает (troika.db в архиве
   нет и больше не будет)
3) Перезапустить приложение

Что делает v19.4.10 (сверх 4.9):
· SYNC: витрина (tasks.json / вшитый список 33–52) и база совпадают ВСЕГДА —
  каждый buy_<num> из канала и от консультанта находит товар в БД. Именно
  расхождение витрина↔база давало «этот продукт сейчас не в продаже».
· Самолечение: даже если БД снова окажется пустой или разъедется — первый же
  клик покупателя по buy-ссылке сам выравнивает каталог, и покупка идёт дальше.
· FILL: товарам без глав бот сам пишет главы (5-7 разделов) и печатает PDF
  нового дизайна — больше нет вечного «Файл ещё готовится» у восстановленных
  товаров. Автоматически после старта + команда #relay FILL.
· #relay SYNC — ручная синхронизация; #relay RESTORE — подъём пустой БД;
  #relay PDF — перераспечатка всех PDF (как раньше).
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
OUT = "/home/z/my-project/download/relay_v19_4_10_ВСЁ-В-ОДНОМ.zip"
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
