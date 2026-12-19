# -*- coding: utf-8 -*-
"""v19.4.11: кнопки пульта (ВИТРИНА/КОНСУЛЬТАНТЫ), VKRECOVER — воскресение
товаров №33–125 из старых постов стены VK, консультант читает tg_token2,
автоцепочка старта: restore → sync → vkrecover → fill → pdf.

Скрины 12.12 утро: хостинг ещё на 4.8 (кнопка ОКУПАЕТ старой раскладки),
закреп канала ведёт buy_125 → «не в продаже»; VK STATUS post_id None у
№33–52; у vitrina-кнопки TypeError (multiple values for send_fn);
SHOPAI игнорирует файл tg_token2."""
import os
import shutil
import zipfile

SRC_ZIP = "/home/z/my-project/download/relay_v19_4_10_ВСЁ-В-ОДНОМ.zip"
DST = "/tmp/v19411"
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


# ================= relay_standalone.py =================
r = Patcher("relay_standalone.py")

r.rep('"text": "#relay> 🎛 РЕЛЕЙ v19.4.10 запущен · пульт активен. "',
      '"text": "#relay> 🎛 РЕЛЕЙ v19.4.11 запущен · пульт активен. "', "версия в старте")
r.rep('"🎛 ПУЛЬТ «ТРОЙКА» v19.4.10 готов. Жми кнопку внизу — или пиши слово "',
      '"🎛 ПУЛЬТ «ТРОЙКА» v19.4.11 готов. Жми кнопку внизу — или пиши слово "',
      "версия в пульте")
r.rep('"text": "#relay> 💡 пульт жив · v19.4.10 · "',
      '"text": "#relay> 💡 пульт жив · v19.4.11 · "', "версия в пульсе")

# --- 1) кнопка ВИТРИНА: TypeError (позиционный True конфликтует с send_fn) ---
r.rep('''    elif cmd == "vitrina":
        if shop_ai:
            threading.Thread(target=_bg, args=(shop_ai.post_vitrina,
                                              _vk_token(), True),
                             kwargs={"send_fn": _send}, daemon=True).start()''',
      '''    elif cmd == "vitrina":
        if shop_ai:
            _send("#relay> 🏪 Публикую витрину в клуб и канал — отчёт придёт "
                  "сюда (до ~40 с).")
            threading.Thread(target=_bg, args=(shop_ai.post_vitrina,
                                              _vk_token()),
                             kwargs={"send_fn": _send,
                                     "include_channel": True},
                             daemon=True).start()''',
      "кнопка ВИТРИНА: фикс TypeError + мгновенный ответ")

# --- 2) кнопка КОНСУЛЬТАНТЫ: мгновенный ответ + токен из файла ---
r.rep('''    elif cmd == "shopai":
        if shop_ai:
            m = re.match(r"([A-Za-z0-9_\\-:]{20,})\\s*$", rest[len("shopai"):].strip())
            threading.Thread(target=_bg, args=(shop_ai.shop_start,),
                             kwargs={"send_fn": _send, "workdir": WORK,
                                     "tg2_token": (m.group(1) if m else "")},
                             daemon=True).start()''',
      '''    elif cmd == "shopai":
        if shop_ai:
            m = re.match(r"([A-Za-z0-9_\\-:]{20,})\\s*$", rest[len("shopai"):].strip())
            _send("#relay> 💬 Запускаю консультантов — отчёт придёт сюда.")
            threading.Thread(target=_bg, args=(shop_ai.shop_start,),
                             kwargs={"send_fn": _send, "workdir": WORK,
                                     "tg2_token": (m.group(1) if m
                                                   else _tg2_file_token())},
                             daemon=True).start()''',
      "кнопка КОНСУЛЬТАНТЫ: ack + токен из файла")

# --- 3) хелпер токена tg2 из файла (перед _load_tasks_items) ---
r.rep('''def _load_tasks_items():''',
      '''def _tg2_file_token():
    """v19.4.11: токен TG-консультанта из relay_work/tg_token2 (файл уже в
    архиве) — кнопка КОНСУЛЬТАНТЫ работает без передачи токена в чат."""
    try:
        return open(os.path.join(WORK, "tg_token2"),
                    encoding="utf-8").read().strip()
    except Exception:
        return ""


def _load_tasks_items():''',
      "хелпер _tg2_file_token")

# --- 4) VKRECOVER: воскресение товаров из стены VK ---
r.rep('''def _startup_recover():''',
      '''def _vk_recover_from_wall(quiet=False):
    """v19.4.11: воскресить товары из старых постов стены VK (club243065024).
    Инцидент 11.12 стёр БД, а посты стены остались: в тексте каждого есть
    buy_<num> и цена. Добавляем ОТСУТСТВУЮЩИЕ товары (id = num, published,
    PDF — по совпадению имени файла) и закрываем пропуски трекера стены
    (post_id None у №33–52), чтобы VKRUN не плодил дубли."""
    d = _db()
    r = _vk_call("wall.get", owner_id=VK_GROUP, count=100, filter="owner")
    items = []
    if isinstance(r, dict) and r.get("response"):
        items = (r["response"].get("items") or [])[:100]
    if not items:
        if not quiet:
            _send("#relay> 🛬 VKRECOVER: стену прочитать не удалось — "
                  + str(r)[:140] + ". Нужен валидный vk_token: #relay VKSET <ключ>")
        return 0
    add = 0
    seen = {}
    for it in items:
        txt = str(it.get("text") or "")
        m = re.search(r"buy[_=-](\\d+)", txt)
        if not m:
            continue
        num = int(m.group(1))
        seen[num] = int(it.get("id") or 0)
        if d.product_by_id(num):
            continue
        title = ""
        pm = re.search(r"[«\\"]([^»\\"]{8,180})[»\\"]", txt)
        if pm:
            title = pm.group(1).strip()
        if not title:
            head = [ln.strip() for ln in txt.splitlines() if ln.strip()]
            title = (head[0] if head else "")[:180]
        title = re.sub(r"^[🛍💰📦🎁\\W]+", "", title).strip()
        if not title:
            title = "Гайд №" + str(num)
        pr = re.search(r"(\\d{2,5})\\s*₽", txt)
        price = int(pr.group(1)) if pr else 390
        desc = re.sub(r"\\s+", " ", txt)[:300]
        d.add_product_raw({"title": title[:220], "description": desc,
                           "price_rub": price, "status": "published",
                           "file_path": _match_existing_pdf(d, title)}, num)
        add += 1
    vkres = _vk_results()
    closed = 0
    for num, pid in seen.items():
        cur = vkres.get(str(num)) or {}
        if pid and not cur.get("ok"):
            vkres[str(num)] = {"ok": 1, "post_id": pid,
                               "att": cur.get("att", "")}
            closed += 1
    _vk_results_save(vkres)
    if add or closed:
        d.log("Менеджер", f"VKRECOVER: стена прочитана ({len(items)} постов): "
              f"воскресили товаров {add}, трекер стены дополнен {closed}.")
        _send(f"#relay> 🛬 VKRECOVER: стена club{VK_GROUP_ID} прочитана "
              f"({len(items)} постов): воскресили товаров {add}, закрыли "
              f"пропуски трекера {closed}. Контент и PDF нового дизайна "
              "подтянутся автоматически.")
    elif not quiet:
        _send("#relay> 🛬 VKRECOVER: новых товаров на стене нет — всё в базе.")
    return add


def _startup_recover():''',
      "VKRECOVER функция")

# --- 5) автозапуск VKRECOVER в стартовой цепочке ---
r.rep('''    try:
        _sync_products_from_tasks(quiet=True)
    except Exception:  # noqa: BLE001
        pass
    try:
        _fill_contentless(quiet=True)''',
      '''    try:
        _sync_products_from_tasks(quiet=True)
    except Exception:  # noqa: BLE001
        pass
    try:
        _vk_recover_from_wall(quiet=True)
    except Exception:  # noqa: BLE001
        pass
    try:
        _fill_contentless(quiet=True)''',
      "старт: restore → sync → vkrecover → fill → pdf")

# --- 6) команда #relay VKRECOVER ---
r.rep('''    elif cmd == "fill":''',
      '''    elif cmd == "vkrecover":
        threading.Thread(target=_bg, args=(_vk_recover_from_wall,),
                         daemon=True).start()
        _send("#relay> 🛬 VKRECOVER запущен: читаю стену club" + VK_GROUP_ID +
              ", воскресаю товары из старых постов — отчёт придёт сюда.")
    elif cmd == "fill":''',
      "команда VKRECOVER")

# --- 7) старые кнопки раскладки 4.8: ОКУПАЕТ отвечает (деньги в ОТЧЁТЕ) ---
r.rep('''    "КОМАНДЫ": "help", "HELP": "help",''',
      '''    "ОКУПАЕТ": "report", "ОКУПАЕМОСТЬ": "report",
    "КОМАНДЫ": "help", "HELP": "help",''',
      "кнопка ОКУПАЕТ старой раскладки → ОТЧЁТ")

# --- 8) хелп: VKRECOVER в списке команд ---
r.rep('''    return ("#relay> КОМАНДЫ v2.0\\n"''',
      '''    return ("#relay> КОМАНДЫ v2.1\\n"''',
      "заголовок помощи")
r.rep('''            "PLACED — все публикации со ссылками\\n"''',
      '''            "PLACED — все публикации со ссылками\\n"
            "VKRECOVER — воскресить товары из старых постов стены VK\\n"
            "VKRUN [от] [до] — посты товаров на стену VK\\n"''',
      "помощь: строка VKRECOVER/VKRUN")

# --- 9) КЛЮЧЕВОЙ ФИКС: _bg принимает kwargs (диспетчер передаёт send_fn и
# др. — раньше поток умирал с TypeError, кнопки молчали) ---
r.rep('''def _bg(fn, *a):
    """Безопасный запуск задачи: любое падение видно в канале."""
    try:
        fn(*a)
    except Exception:''',
      '''def _bg(fn, *a, **k):
    """Безопасный запуск задачи: любое падение видно в канале.
    v19.4.11: принимает kwargs — диспетчер передаёт send_fn/workdir/…,
    раньше поток умирал с TypeError и кнопки молчали."""
    try:
        fn(*a, **k)
    except Exception:''',
      "_bg: проброс kwargs")

# --- 10) эмодзи в описании из стены → битые глифы в PDF; чистим ---
r.rep('''        desc = re.sub(r"\\s+", " ", txt)[:300]''',
      '''        desc = re.sub(r"\\s+", " ",
                      re.sub(r"[\\U0001F000-\\U0001FAFF\\u2600-\\u27BF\\uFE0F]",
                             "", txt))[:300]''',
      "VKRECOVER: описания без эмодзи")

r.done()

# ================= shop_ai.py: shop_start читает tg_token2 сам =================
sh = Patcher("shop_ai.py")
sh.rep('''    tok = ""
    if workdir:
        try:
            tok = open(os.path.join(workdir, "vk_token"), encoding="utf-8").read().strip()
        except Exception:
            tok = ""
    rep = []''',
      '''    tok = ""
    if workdir:
        try:
            tok = open(os.path.join(workdir, "vk_token"), encoding="utf-8").read().strip()
        except Exception:
            tok = ""
    if not tg2_token and workdir:
        # v19.4.11: токен TG-консультанта берём из файла — кнопка работает без чата
        try:
            tg2_token = open(os.path.join(workdir, "tg_token2"),
                             encoding="utf-8").read().strip()
        except Exception:
            tg2_token = ""
    rep = []''',
      "shop_start: tg2 из файла")
sh.done()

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

# ================= инструкция =================
open(os.path.join(DST, "ИНСТРУКЦИЯ-УСТАНОВКА.txt"), "w", encoding="utf-8").write(
"""УСТАНОВКА v19.4.11 «ВСЁ-В-ОДНОМ» (12.12.2026) — 3 действия
=========================================================
1) Залить этот zip в корень приложения на bot-hosting (там, где run.py)
2) Распаковать С ЗАМЕНОЙ файлов — базу это НЕ трогает (troika.db в архиве нет)
3) Перезапустить приложение

Что делает v19.4.11 (сверх 4.9–4.10):
· VKRECOVER: читает старые посты стены VK (club243065024) и ВОСКРЕШАЕТ все
  товары, которых нет в базе — включая №95–125 из закрепа канала («Семейный
  бюджет за 30 дней» и другие). Старые ссылки buy_<номер> снова работают.
  Автоматом после старта + команда #relay VKRECOVER.
· FILL: всем товарам без глав пишет главы и печатает PDF НОВОГО дизайна
  (обложка, «ЦИФРОВОЙ ГАЙД», 300+ КБ) — вместо старых файлов 40 КБ.
· Кнопки пульта: ВИТРИНА и КОНСУЛЬТАНТЫ снова отвечают (были баги), ОКУПАЕТ
  старой раскладки показывает отчёт, консультант берёт токен из файла.
· SYNC: витрина (tasks.json 33–52) и база всегда совпадают; самолечение при
  клике покупателя; #relay SYNC / RESTORE / PDF / FILL / VKRECOVER / VKRUN.

После старта в личку придут отчёты: SYNC → VKRECOVER → заливка контента →
PDF. Затем проверь: закреп канала buy_125, кнопки ВИТРИНА и КОНСУЛЬТАНТЫ,
и контрольную покупку buy_36.
""")

# ================= zip =================
OUT = "/home/z/my-project/download/relay_v19_4_11_ВСЁ-В-ОДНОМ.zip"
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
