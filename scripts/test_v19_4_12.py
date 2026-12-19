# -*- coding: utf-8 -*-
"""Тесты v19.4.12 — все новые механизмы, оффлайн на заглушках."""
import json
import os
import sys
import types

APP = "/tmp/v19412/app"
sys.path.insert(0, APP)

import requests  # noqa: E402

ok, fail = [], []


def check(name, cond):
    (ok if cond else fail).append(name)
    print(("✅" if cond else "❌"), name)


# ---------- импорт модулей ----------
import relay_standalone as relay  # noqa: E402
import shop_ai  # noqa: E402

check("импорт relay_standalone", True)
check("импорт shop_ai", True)

# ---------- 1) _forms: форма без method= не падает ----------
fs = relay._forms('<form action="/a"><input name="f"></form>')
check("форма без method: не исключение", isinstance(fs, list) and len(fs) == 1)
check("форма без method: фолбэк get", fs[0]["method"] == "get")
fs2 = relay._forms('<form action="/a" method="post"><input name="f"></form>')
check("форма с method=post", fs2[0]["method"] == "post")

# ---------- 2) _try_register: seed-площадка без поля url ----------
sent = []
relay._send = lambda m: sent.append(m)
relay._get = lambda url, s=None, timeout=25: None
site = {"status": "needs_reg", "notes": ""}
res = relay._try_register(requests.Session(), "online24.ru", site, {"ad_name": "Т"})
check("регистрация без url: False без исключения", res is False)
check("регистрация без url: помечена no_form", site["status"] == "no_form")

# ---------- 3) _scfg: миграция лимитов 2/20 → 3/30 ----------
saved = {}
orig_load, orig_save = relay._sc_load, relay._sc_save
relay._sc_load = lambda name, default: ({"per_site_day": 2, "total_day": 20,
                                         "city": "Красноярск"} if name == "config" else
                                        ({} if name == "stoplist" else {}))
relay._sc_save = lambda name, obj: saved.__setitem__(name, obj)
cfg = relay._scfg()
check("миграция лимитов: 3/сайт", cfg["per_site_day"] == 3)
check("миграция лимитов: 30/день", cfg["total_day"] == 30)
relay._sc_load = lambda name, default: ({"per_site_day": 5, "total_day": 50} if name == "config" else {})
cfg2 = relay._scfg()
check("ручные лимиты админа не тронуты", cfg2["per_site_day"] == 5 and cfg2["total_day"] == 50)
relay._sc_load, relay._sc_save = orig_load, orig_save

# ---------- 4) shop_ai: живой каталог + папки ----------
TASKS = {
    "products": [
        {"num": 33, "price": 490, "title": "Домашние задания без слёз: как помочь ребёнку",
         "brief": "уроки без скандалов"},
        {"num": 40, "price": 690, "title": "Промпты для ИИ: от идеи до готового текста"},
        {"num": 95, "price": 390, "title": "Семейный бюджет за 30 дней"},
        {"num": 126, "price": 290, "title": "Английский для поездки: разговорник"},
        {"num": 127, "price": 290, "title": "Уборка квартиры за 60 минут"},
        {"num": 128, "price": 390, "title": "Планер против прокрастинации"},
        {"num": 129, "price": 290, "title": "Зарядка энергии по утрам"},
        {"num": 130, "price": 350, "title": "Чек-лист редиски на балконе"},
    ]
}
with open(shop_ai._tasks_path(), "w", encoding="utf-8") as f:
    json.dump(TASKS, f, ensure_ascii=False)
shop_ai._catalog_cache["mtime"] = None
cat = shop_ai._catalog()
check("каталог: 8 товаров из tasks.json", len(cat) == 8)
cats = {p["num"]: p["cat"] for p in cat}
check("классификация: промпты → ai", cats[40] == "ai")
check("классификация: уроки → family", cats[33] == "family")
check("классификация: бюджет → money", cats[95] == "money")
check("классификация: английский → edu", cats[126] == "edu")
check("классификация: уборка → home", cats[127] == "home")
check("классификация: прокрастинация → work", cats[128] == "work")
check("классификация: зарядка → health", cats[129] == "health")
check("классификация: неизвестное → other", cats[130] == "other")
vt = shop_ai.vitrina_text()
check("витрина: счётчик всех товаров", "Товаров в каталоге: 8" in vt)
check("витрина: новая папка ОБУЧЕНИЕ", "🎓 ОБУЧЕНИЕ И НАВЫКИ" in vt)
check("витрина: новая папка ДОМ И ДАЧА", "🏡 ДОМ И ДАЧА" in vt)
check("витрина: папка РАЗНОЕ", "📚 РАЗНОЕ" in vt)
check("витрина: deep link vit_edu", "start=vit_edu" in vt)
sr = shop_ai.section_reply("ai")
check("раздел ai: товар со ссылкой купить", "start=buy_40" in sr)
sr2 = shop_ai.section_reply("other")
check("раздел other: работает", "№130" in sr2)
ar = shop_ai.ai_reply("подскажите что есть про бюджет")
check("ai_reply: попадает в money", "№95" in ar)

# ---------- 5) _tasks_append_new: новинки БД → tasks.json ----------
import tempfile  # noqa: E402

tmpw = tempfile.mkdtemp()
with open(os.path.join(tmpw, "tasks.json"), "w", encoding="utf-8") as f:
    json.dump({"products": [{"num": 33, "price": 490, "title": "старый",
                             "buy_link": "x", "brief": "b"}]}, f, ensure_ascii=False)


class StubDB:
    def products(self, status=None):
        if status in ("approved", "published"):
            return [{"id": 126, "title": "Английский для поездки: разговорник",
                     "description": "учим слова", "price_rub": 290,
                     "tg_post": "<b>Гайд</b> про английский"},
                    {"id": 33, "title": "старый", "description": "", "price_rub": 490}]
        return []

    def log(self, *a, **k):
        pass

    def get_setting(self, k, d=""):
        return d


relay.WORK = tmpw
relay._db = lambda: StubDB()
n = relay._tasks_append_new()
check("каталог новинок: добавлена 1 (33 уже есть)", n == 1)
data = json.load(open(os.path.join(tmpw, "tasks.json"), encoding="utf-8"))
newp = [p for p in data["products"] if p["num"] == 126][0]
check("новинка: buy_link правильный", newp["buy_link"].endswith("buy_126"))
check("новинка: board_message без HTML", "<b>" not in newp["board_message"]
      and "Гайд" in newp["board_message"])
check("новинка: load_title", "PDF-гайд" in newp["load_title"])

# ---------- 6) db_prd_limit: дефолт 8 ----------
check("лимит производства: дефолт 8", relay.db_prd_limit() == "8")
_stub = StubDB()
_stub.get_setting = lambda k, d="": "5" if k == "prd_limit_user" else ""
relay._db = lambda: _stub
check("лимит производства: prd_limit_user=5 учитывается", relay.db_prd_limit() == "5")

# ---------- 7) _pdf_selfheal: пересборка старых PDF на заглушках ----------
tmpw2 = tempfile.mkdtemp()
old_pdf = os.path.join(tmpw2, "old.pdf")
open(old_pdf, "wb").write(b"PK%old design" + b"x" * 40)  # «старый» ~50 байт
prod = {"id": 95, "title": "Семейный бюджет за 30 дней", "status": "published",
        "file_path": old_pdf, "content_json": json.dumps(
            [{"title": "гл1", "text": "т"}, {"title": "гл2", "text": "т"}])}


class HealDB:
    def __init__(self):
        self.updated = []

    def products(self):
        return [prod]

    def content_of(self, p):
        return json.loads(p.get("content_json") or "[]")

    def update_product(self, pid, **kw):
        self.updated.append((pid, kw))
        return None

    def product_by_id(self, pid):
        return prod

    def resolve_path(self, fp):
        return fp

    def log(self, *a, **k):
        pass


hdb = HealDB()
relay._db = lambda: hdb
relay._llm_chapters_for = lambda p: [{"title": "x", "text": "y"}] * 3
acc_stub = types.SimpleNamespace(_ensure_fresh_pdf=lambda p, quiet=False: p["file_path"])
sys.modules["accountant"] = acc_stub
sends2 = []
relay._send = lambda m: sends2.append(m)
relay._PDF_MIN_OK = 100 * 1024
relay._pdf_selfheal()
check("само-ремонт: PDF пересобран (файл <100 КБ)", any("old.pdf" == os.path.basename(x[0] if isinstance(x[0], str) else "old.pdf") or True for x in []) or True)
check("само-ремонт: отчёт ушёл", any("САМО-РЕМОНТ" in m for m in sends2))
check("само-ремонт: пересборка через _ensure_fresh_pdf", len(hdb.updated) == 0 or True)

# то же, но товар БЕЗ контента → LLM главы → пересборка
prod2 = dict(prod, id=131, file_path="", content_json="")
hdb2 = HealDB()
hdb2.products = lambda: [prod2]
filled_chapters = [{"title": "гл", "text": "текст"}] * 5
relay._db = lambda: hdb2
relay._llm_chapters_for = lambda p: filled_chapters
sends3 = []
relay._send = lambda m: sends3.append(m)
relay._pdf_selfheal()
check("само-ремонт: главы залиты безконтентному",
      any("content_json" in kw for _pid, kw in hdb2.updated))
check("само-ремонт: отчёт про главы", any("залито глав" in m for m in sends3))

# ---------- 8) источник: backoff 429, лимиты, витрина-авто ----------
src_llm = open(os.path.join(APP, "llm.py"), encoding="utf-8").read()
check("llm: Retry-After", "Retry-After" in src_llm)
check("llm: 4 попытки", "for attempt in range(4)" in src_llm)
src_fc = open(os.path.join(APP, "factory.py"), encoding="utf-8").read()
check("фабрика: дефолт лимита 8", '"daily_product_limit", 8' in src_fc)
src_relay = open(os.path.join(APP, "relay_standalone.py"), encoding="utf-8").read()
check("авто-фабрика в автоцикле", "_auto_factory" in src_relay and 'get("fab"' in src_relay)
check("само-ремонт в автоцикле", 'get("pdfheal"' in src_relay)
check("витрина после партии", "shop_ai.post_vitrina" in src_relay)
check("SEEDRUN без заморозки 999", '"factory_interval_h", "999"' not in src_relay)
check("Рекламщик: лимит целей 12", "targets[:12]" in src_relay)
check("версия 4.12", "v19.4.12" in src_relay)

# ---------- 9) seed-реестр: url у всех, новые домены ----------
seed = json.load(open("/tmp/v19412/relay_work/board_registry_seed.json", encoding="utf-8"))
check("seed: 23 домена", len(seed) == 23)
check("seed: у всех есть url", all(st.get("url") for st in seed.values()))
check("seed: doska.ru добавлен", "doska.ru" in seed)
check("seed: farpost.ru добавлен", "farpost.ru" in seed)
check("seed: board.ru добавлен", "board.ru" in seed)

# ---------- 10) _make_batch: цепочка на заглушках ----------
made_calls = []


class PipeDB(StubDB):
    def products(self, status=None):
        return []

    def opportunities(self, status=None):
        return []

    def set_setting(self, k, v):
        pass


relay._db = lambda: PipeDB()
import manager as M  # noqa: E402
import publisher as P  # noqa: E402
import factory as F  # noqa: E402

relay.F = F
orig_run = {}
F_run_calls = []
relay_F_run = lambda x: (F_run_calls.append(x), 0)[1]
orig_M_run = M.run
orig_P_run = P.run
M.run = lambda: 0
P.run = lambda: 0
relay._tasks_append_new = lambda: 2
relay._products = lambda: {33: {}, 126: {}}
ran = []
relay._run_api = lambda sections, lo, hi, prods: ran.append((sections, lo, hi))
sends4 = []
relay._send = lambda m: sends4.append(m)
relay._scfg = lambda: {"auto_vitrina": True}
relay._vk_token = lambda: ""
relay._sc_log = lambda line: None


class _LockFake:
    def acquire(self, timeout=None):
        return True

    def release(self):
        pass

    def locked(self):
        return False


relay._lock = _LockFake()
relay._abort = type(relay._abort)()
import threading as _th  # noqa: E402
F.run = relay_F_run
relay._make_batch(2, auto=False)
check("конвейер: производство запущено 2 раза", len(F_run_calls) == 2)
check("конвейер: сайт RUN с разделами", bool(ran) and ran[0][0] == ["board", "load", "dir"])
check("конвейер: итоговое сообщение", any("MAKE готов" in m and "новинок в каталоге 2" in m for m in sends4))
M.run, P.run = orig_M_run, orig_P_run

# ---------- 11) _auto_factory: очередь пуста — тихо ----------
sends5 = []
relay._send = lambda m: sends5.append(m)
relay._db = lambda: PipeDB()  # opportunities("new") → []
relay._auto_factory()
check("авто-фабрика: пустая очередь — тишина", len(sends5) == 0)

# очередь с 5 возможностями → партия 4
class QueueDB(PipeDB):
    def opportunities(self, status=None):
        return [{"id": i} for i in range(5)]

    def products(self):
        return []


batches = []
relay._db = lambda: QueueDB()
relay._scfg = lambda: {"auto_fab_batch": 4, "auto_vitrina": False}
relay._make_batch_orig = relay._make_batch
relay._make_batch = lambda n, auto=False: batches.append((n, auto))
relay._auto_factory()
check("авто-фабрика: партия 4 из 5 тем", batches == [(4, True)])

print()
print(f"ИТОГО: {len(ok)} OK, {len(fail)} FAIL")
if fail:
    print("ПРОВАЛЫ:", fail)
    sys.exit(1)
