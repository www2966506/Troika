# -*- coding: utf-8 -*-
"""v19.4.12 — «конвейер снова автономный». Правки по 7 проблемам юзера (15.12):

P1/P3/P7: АВТО-ФАБРИКА — темы ТРЕНДОВ → товары → канал → каталог → сайт → витрина
          без ручного MAKE (SEEDRUN больше не замораживает фабрику на 999 ч).
P2:       само-ремонт PDF — старые файлы ~41 КБ пересобираются в новом дизайне
          каждые 6 ч по 8 шт, безконтентным LLM пишет главы.
P4:       витрина строится из ЖИВОГО каталога (tasks.json) — все товары по
          папкам-категориям, автообновление после каждой партии (shop_ai.py).
P5:       KeyError 'url' (seed-реестр без url) больше не роняет РЕКЛАМЩИКА;
          avelango NoneType.group (форма без method=) исправлен; попытки
          регистрации считаются (online24 не долбится вечно); лимиты 2/12 → 3/30;
          реестр досок расширен проверенными doska.ru/farpost.ru/board.ru.
P6:       дневной лимит производства 2 → 8, MAKE-батч по умолчанию 4.
"""
import json
import os
import shutil
import zipfile

SRC_ZIP = "/home/z/my-project/download/relay_v19_4_11_ВСЁ-В-ОДНОМ.zip"
DST = "/tmp/v19412"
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

r.rep('"text": "#relay> 🎛 РЕЛЕЙ v19.4.11 запущен · пульт активен. "',
      '"text": "#relay> 🎛 РЕЛЕЙ v19.4.12 запущен · пульт активен. "', "версия в старте")
r.rep('"🎛 ПУЛЬТ «ТРОЙКА» v19.4.11 готов. Жми кнопку внизу — или пиши слово "',
      '"🎛 ПУЛЬТ «ТРОЙКА» v19.4.12 готов. Жми кнопку внизу — или пиши слово "',
      "версия в пульте")
r.rep('"text": "#relay> 💡 пульт жив · v19.4.11 · "',
      '"text": "#relay> 💡 пульт жив · v19.4.12 · "', "версия в пульсе")

# --- P4/P5a: форма без method= не роняет парсер (avelango NoneType.group) ---
r.rep('''            "method": (mm.group(1) or "get").lower(),''',
      '''            # v19.4.12: у форм бывает нет method= — раньше NoneType.group
            # браковал товар («№39: 'NoneType' object has no attribute 'group'»)
            "method": ((mm.group(1) if mm else "get") or "get").lower(),''',
      "формы: method-фолбэк")

# --- P5b: _try_register — фолбэк url из домена ---
r.rep('''    url = site.get("reg_url") or ""
    if not url:
        for path in COMMON_REG_PATHS:
            cand = _abs_url(site["url"], path)
            rr = _get(cand, s)''',
      '''    url = site.get("reg_url") or ""
    if not url:
        # v19.4.12: у площадок из seed-реестра поля url нет — фолбэк на домен.
        # Раньше KeyError 'url' ронял ВЕСЬ цикл РЕКЛАМЩИКА каждые 2 часа.
        base = site.get("url") or f"https://{domain}/"
        for path in COMMON_REG_PATHS:
            cand = _abs_url(base, path)
            rr = _get(cand, s)''',
      "регистрация: url-фолбэк")

# --- P5c: seed-реестр — проставить url существующим и новым ---
r.rep('''    for dom, st in seed.items():
        if dom in sites:
            sites[dom]["source"] = "master"
            continue
        s = dict(st)
        s["source"] = "master"''',
      '''    for dom, st in seed.items():
        if dom in sites:
            sites[dom]["source"] = "master"
            sites[dom].setdefault("url", f"https://{dom}/")  # v19.4.12
            continue
        s = dict(st)
        s.setdefault("url", f"https://{dom}/")  # v19.4.12: без url падала регистрация
        s["source"] = "master"''',
      "seed-реестр: url у площадок")

# --- P5d: блок регистрации в цикле — изоляция сбоев + счёт попыток ---
r.rep('''            site = sites[domain]
            s = _req_session()
            if site["status"] == "needs_reg":
                _send(f"#relay> [{domain}] пробую регистрацию…")
                if not _try_register(s, domain, site, cfg):
                    _sc_save("sites", sites)
                    _send(f"#relay> [{domain}] регистрация не удалась: {site['notes']}")
                    continue
                _sc_save("sites", sites)
                _send(f"#relay> [{domain}] аккаунт создан ✅")
                st2 = _classify_site(domain, cfg)  # найти форму добавления после входа
                if st2.get("add_url"):
                    site.update(st2)
                _sc_save("sites", sites)''',
      '''            site = sites[domain]
            s = _req_session()
            if site.get("status") == "needs_reg":
                _send(f"#relay> [{domain}] пробую регистрацию…")
                # v19.4.12: попытки регистрации считаются в дневном лимите —
                # иначе «вечно регистрирующийся» сайт (online24.ru) долбился
                # каждые 2 часа без остановки. Сбой регистрации больше НЕ
                # роняет весь цикл — площадка пропускается, цикл продолжается.
                _bump_att(domain)
                try:
                    reg_ok = _try_register(s, domain, site, cfg)
                except Exception as rex:
                    reg_ok = False
                    site["notes"] = ("сбой регистрации: " + str(rex)[:110])[:140]
                if not reg_ok:
                    _sc_save("sites", sites)
                    _send(f"#relay> [{domain}] регистрация не удалась: {site['notes']}")
                    continue
                _sc_save("sites", sites)
                _send(f"#relay> [{domain}] аккаунт создан ✅")
                try:
                    st2 = _classify_site(domain, cfg)  # форма добавления после входа
                except Exception as cex:
                    st2 = {}
                    _sc_log(f"{domain}: классификация после регистрации: {str(cex)[:110]}")
                if st2.get("add_url"):
                    site.update(st2)
                _sc_save("sites", sites)''',
      "цикл ADV: регистрация изолирована")

# --- P5e: лимиты по умолчанию 2/12 → 3/30, целей 8 → 12 ---
r.rep('''    "per_site_day": 2,      # публикаций на одну площадку в день
    "total_day": 12,        # публикаций всего в день по всем площадкам''',
      '''    "per_site_day": 3,      # v19.4.12 публикаций на площадку в день (было 2)
    "total_day": 30,        # v19.4.12 публикаций всего в день (было 12)''',
      "DEFAULT_CFG: лимиты выше")
r.rep('''        targets = targets[:8]''',
      '''        targets = targets[:12]  # v19.4.12: больше площадок за цикл''',
      "целей за цикл 12")

r.rep('''def _scfg():
    cfg = dict(DEFAULT_CFG)
    cfg.update(_sc_load("config", {}))
    if not cfg.get("ad_phone"):''',
      '''def _scfg():
    cfg = dict(DEFAULT_CFG)
    cfg.update(_sc_load("config", {}))
    # v19.4.12: разовая миграция старых сохранённых лимитов (2/12 и 2/20) на
    # новые 3/30. Значения админа выше новых минимумов не трогаются.
    try:
        psd, td = int(cfg.get("per_site_day", 0)), int(cfg.get("total_day", 0))
        if 0 < psd < 3 and 0 < td <= 20:
            cfg["per_site_day"] = DEFAULT_CFG["per_site_day"]
            cfg["total_day"] = DEFAULT_CFG["total_day"]
            _sc_save("config", cfg)
            _sc_log(f"лимиты подняты: {psd}/{td} → {cfg['per_site_day']}/{cfg['total_day']} (v19.4.12)")
    except Exception:
        pass
    if not cfg.get("ad_phone"):''',
      "миграция лимитов в _scfg")

r.done()

# --- P7a: SEEDRUN больше не замораживает автопилот фабрики ---
r = Patcher("relay_standalone.py") if False else r  # продолжаем тот же патчер
r.rep('''        # заморозка автопилота, чтобы фабрика не перехватила партию между SEEDRUN и MAKE
        d.set_setting("factory_interval_h", "999")
        d.set_setting("scout_interval_h", "999")
        _send(f"#relay> 🌱 SEEDRUN: возможностей добавлено {ok}, дублей пропущено {dup}. "
              f"Автопилот фабрики заморожен до MAKE. Дальше: #relay MAKE <сколько>")''',
      '''        # v19.4.12: заморозка автопилота УБРАНА — она оставляла фабрику на
        # паузе навсегда (factory_interval_h=999), и товары переставали
        # выходить без ручного MAKE. Конвейер теперь крутится сам.
        _send(f"#relay> 🌱 SEEDRUN: возможностей добавлено {ok}, дублей пропущено {dup}. "
              f"АВТО-ФАБРИКА произведёт их сама (пачками до 4) и опубликует.")''',
      "SEEDRUN: без заморозки фабрики")

# --- P7b: ТРЕНДЫ — «запустится сам» вместо «пришли MAKE 2» ---
r.rep('''        msg += (f"\\n✅ Новых тем для Фабрики: {added} — уже в очереди на производство."
                "\\nЗапуск производства: #relay MAKE 2")''',
      '''        msg += (f"\\n✅ Новых тем для Фабрики: {added} — АВТО-ФАБРИКА произведёт их "
                "сама (канал → каталог → сайт → витрина) в ближайший цикл."
                "\\nРучной запуск, если хочется сразу: #relay MAKE 4")''',
      "ТРЕНДЫ: автозапуск вместо MAKE 2")

r.rep('''lines.append(f"🏭 тем в очереди Фабрики: {nnew} — запуск: #relay MAKE 2")''',
      '''lines.append(f"🏭 тем в очереди Фабрики: {nnew} — АВТО-ФАБРИКА сделает сама (или #relay MAKE 4)")''',
      "STATE: автозапуск вместо MAKE 2")

# --- P7c: MAKE без аргумента = партия 4 ---
r.rep('''    elif cmd == "make":
        p = rest.split()
        n = int(p[1]) if len(p) >= 2 and p[1].isdigit() else 1
        threading.Thread(target=_bg, args=(_cmd_make, n), daemon=True).start()''',
      '''    elif cmd == "make":
        p = rest.split()
        n = int(p[1]) if len(p) >= 2 and p[1].isdigit() else 4  # v19.4.12: партия 4
        threading.Thread(target=_bg, args=(_cmd_make, n), daemon=True).start()''',
      "MAKE: партия по умолчанию 4")

# --- P7d/P1/P2: новые функции конвейера + новый _cmd_make ---
r.rep('''def _cmd_make(n):
    with _lock:
        d = _db()
        if not d:
            _send("#relay> ❌ MAKE: БД бота недоступна")
            return
        import factory as F
        import manager as M
        import publisher as P
        d.set_setting("daily_product_limit", str(n + 2))
        made = 0
        _send(f"#relay> 🏭 MAKE: начинаю производство {n} гайдов (лимит поднят)…")
        for i in range(n):
            if _abort.is_set():
                _send("#relay> ⏹ MAKE остановлен")
                break
            try:
                made += F.run(1)
            except Exception as e:
                _send(f"#relay> MAKE: шаг {i + 1} ошибка: {str(e)[:120]}")
            if (i + 1) % 3 == 0:
                _send(f"#relay> 🏭 MAKE: произведено {made}/{n}…")
        # v14: CJK-фильтр — гайды с китайскими/японскими иероглифами в тексте
        # отклоняем ДО контроля качества и публикации (был выпуск постов вида
        # «ритуалы,合理安排 время» и PDF с квадратиками вместо букв)
        cjk = re.compile(r"[\\u3040-\\u30ff\\u3400-\\u4dbf\\u4e00-\\u9fff\\uf900-\\ufaff]")
        bad_cjk = 0
        try:
            for p in d.products(status="draft"):
                blob = str(p.get("title") or "") + " " + " ".join(
                    str(c) for c in (d.content_of(p) or []))
                if cjk.search(blob):
                    d.update_product(p["id"], status="rejected", quality_score=0)
                    bad_cjk += 1
        except Exception as e:
            _send(f"#relay> MAKE: CJK-фильтр не сработал: {str(e)[:120]}")
        if bad_cjk:
            _send(f"#relay> 🧹 MAKE: отклонено {bad_cjk} гайд(ов) с иероглифами (до публикации)")
        approved = M.run()
        keep = d.get_setting("prd_limit_user") or "2"
        d.set_setting("daily_product_limit", keep)
        d.set_setting("factory_interval_h", "4")
        d.set_setting("scout_interval_h", "8")
        published = 0
        try:
            published = P.run()
        except Exception as e:
            _send(f"#relay> публикация в канал: ошибка {str(e)[:120]}")
        _send(f"#relay> 🏁 MAKE готов: произведено {made}, прошло контроль качества {approved}, "
              f"в канал вышло {published}. Дальше: #relay SYNC, фото, #relay RUN")''',
      '''def _tasks_append_new():
    """v19.4.12: новинки Фабрики (БД) попадают в мастер-каталог tasks.json.
    Раньше каталог был заморожен на товарах №33–94: новые товары доезжали
    только до канала, а сайт (RUN), VK-работник и РЕКЛАМЩИК их не видели."""
    d = _db()
    if not d:
        return 0
    fp = os.path.join(WORK, "tasks.json")
    raw = {}
    try:
        j = json.load(open(fp, encoding="utf-8"))
        raw = j if isinstance(j, dict) else {"products": j}
    except Exception:
        raw = {"products": []}
    items = raw.get("products") or []
    have = set()
    for it in items:
        try:
            have.add(int(it.get("num") or it.get("id") or 0))
        except Exception:
            pass
    add = 0
    for p in d.products(status="approved") + d.products(status="published"):
        try:
            pid = int(p["id"])
        except Exception:
            continue
        if pid in have:
            continue
        title = str(p.get("title") or "").strip() or f"Гайд №{pid}"
        desc = str(p.get("description") or "").strip()
        post = re.sub(r"<[^>]+>", " ", str(p.get("tg_post") or "")).strip()
        body = (post or desc)[:750]
        items.append({
            "num": pid,
            "price": int(p.get("price_rub") or 390),
            "buy_link": f"https://t.me/www5xxx_mk_75_bot?start=buy_{pid}",
            "title": title,
            "load_title": f"{title} (PDF-гайд)",
            "dir_title": f"{title} — магазин «Тройка»",
            "brief": desc[:900],
            "board_message": body,
            "load_desc": body,
        })
        have.add(pid)
        add += 1
    if add:
        raw["products"] = items
        tmp = fp + ".tmp"
        json.dump(raw, open(tmp, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
        os.replace(tmp, fp)
        try:
            d.log("Менеджер", f"Каталог дополнен новинками Фабрики: +{add} (всего {len(items)}).")
        except Exception:
            pass
    return add


def _auto_factory():
    """v19.4.12: АВТО-ФАБРИКА (ответ на «зачем мне MAKE 2 вручную»). Раз в
    auto_fab_h (по умолчанию 2 ч): если в очереди есть возможности без товара —
    партия до auto_fab_batch (4) по полному конвейеру. Очередь пуста — работает
    тихо, пульт не спамим. Ручной MAKE остаётся для внеплановых партий."""
    try:
        d = _db()
        if not d:
            return
        try:
            used = {int(p["opportunity_id"]) for p in d.products()
                    if p.get("opportunity_id") is not None}
        except Exception:
            used = set()
        todo = []
        for o in d.opportunities("new"):
            try:
                if int(o.get("id", 0)) in used:
                    continue
            except Exception:
                pass
            todo.append(o)
        if not todo:
            return
        try:
            batch = min(len(todo), max(int(_scfg().get("auto_fab_batch", 4)), 1))
        except Exception:
            batch = min(len(todo), 4)
        if _lock.acquire(timeout=3):
            try:
                _abort.clear()
                _make_batch(batch, auto=True)
            finally:
                _lock.release()
    except Exception as e:  # noqa: BLE001
        _sc_log("auto_factory: " + str(e)[:140])


def db_prd_limit():
    """v19.4.12: дневной лимит производства по умолчанию 8 (было 2 — просилка
    юзера «увеличить лимит выпуска фабрики»). Пользовательский prd_limit_user
    старше 1 учитывается."""
    try:
        d = _db()
        keep = str(d.get_setting("prd_limit_user") or "").strip()
        if keep.isdigit() and int(keep) >= 1:
            return keep
    except Exception:
        pass
    return "8"


def _make_batch(n, auto=False):
    """Тело MAKE без захвата _lock (её берёт обёртка/авто-фабрика).
    v19.4.12: полный конвейер: производство → CJK-фильтр → контроль качества →
    канал → каталог новинок → сайт (RUN) → витрина. Больше никаких
    «Дальше: #relay SYNC, фото, #relay RUN» руками."""
    d = _db()
    if not d:
        _send("#relay> ❌ MAKE: БД бота недоступна")
        return
    import factory as F
    import manager as M
    import publisher as P
    who = "АВТО-ФАБРИКА" if auto else "MAKE"
    d.set_setting("daily_product_limit", str(int(n) + 8))
    made = 0
    _send(f"#relay> 🏭 {who}: начинаю производство {n} гайдов (лимит поднят)…")
    for i in range(int(n)):
        if _abort.is_set():
            _send("#relay> ⏹ производство остановлено")
            break
        try:
            made += F.run(1)
        except Exception as e:
            _send(f"#relay> {who}: шаг {i + 1} ошибка: {str(e)[:120]}")
        if (i + 1) % 3 == 0:
            _send(f"#relay> 🏭 {who}: произведено {made}/{n}…")
    # v14: CJK-фильтр — гайды с иероглифами отклоняем ДО контроля качества
    cjk = re.compile(r"[\\u3040-\\u30ff\\u3400-\\u4dbf\\u4e00-\\u9fff\\uf900-\\ufaff]")
    bad_cjk = 0
    try:
        for p in d.products(status="draft"):
            blob = str(p.get("title") or "") + " " + " ".join(
                str(c) for c in (d.content_of(p) or []))
            if cjk.search(blob):
                d.update_product(p["id"], status="rejected", quality_score=0)
                bad_cjk += 1
    except Exception as e:
        _send(f"#relay> {who}: CJK-фильтр не сработал: {str(e)[:120]}")
    if bad_cjk:
        _send(f"#relay> 🧹 {who}: отклонено {bad_cjk} гайд(ов) с иероглифами (до публикации)")
    approved = M.run()
    d.set_setting("daily_product_limit", db_prd_limit())
    d.set_setting("factory_interval_h", "4")
    d.set_setting("scout_interval_h", "8")
    published = 0
    try:
        published = P.run()
    except Exception as e:
        _send(f"#relay> публикация в канал: ошибка {str(e)[:120]}")
    added = 0
    try:
        added = _tasks_append_new()
    except Exception as e:
        _send(f"#relay> каталог новинок: ошибка {str(e)[:120]}")
    ran_site = "сайт: новых записей нет"
    if added:
        prods = _products()
        nums = sorted(prods)
        if nums:
            lo, hi = min(nums), max(nums)
            threading.Thread(target=_bg, args=(_run_api, ["board", "load", "dir"], lo, hi, prods),
                             daemon=True).start()
            ran_site = f"сайт: RUN №{lo}–№{hi} запущен (отчёт следом)"
    _send(f"#relay> 🏁 {who} готов: произведено {made}, контроль качества {approved}, "
          f"в канал вышло {published}, новинок в каталоге {added}. {ran_site}.")
    if made and _scfg().get("auto_vitrina", True):
        # v19.4.12: витрина с папками обновляется сама после каждой партии
        try:
            import shop_ai
            threading.Thread(target=_bg, args=(shop_ai.post_vitrina, _vk_token()),
                             kwargs={"send_fn": _send, "include_channel": True},
                             daemon=True).start()
        except Exception:
            pass


def _pdf_selfheal():
    """v19.4.12: само-ремонт материалов (P2). Старые PDF (~41 КБ, старый
    дизайн) пересобираем в новом дизайне по 8 за проход; товарам без глав
    LLM пишет контент. Фоново каждые 6 ч — модель не перегружаем."""
    d = _db()
    if not d:
        return
    try:
        import accountant as _acc
    except Exception:
        return
    targets = []
    for p in d.products():
        try:
            if p.get("status") not in ("published", "approved"):
                continue
            fp = (p.get("file_path") or "").strip()
            path = d.resolve_path(fp) if fp else ""
            small = True
            if path and os.path.exists(path):
                small = os.path.getsize(path) < _PDF_MIN_OK
            content = bool(d.content_of(p) or [])
            if small or not content:
                targets.append((p, small, content))
        except Exception:
            continue
    if not targets:
        return
    fixed = filled = 0
    for p, small, content in targets[:8]:
        if not content:
            try:
                chapters = _llm_chapters_for(p)
                if len(chapters) >= 3:
                    d.update_product(p["id"],
                                     content_json=json.dumps(chapters, ensure_ascii=False))
                    filled += 1
                    p = d.product_by_id(p["id"]) or p
                    content = True
            except Exception:
                time.sleep(3)
                continue
        if small and content:
            try:
                if _acc._ensure_fresh_pdf(p, quiet=True):
                    fixed += 1
            except Exception:
                pass
        time.sleep(2)
    rest = max(len(targets) - 8, 0)
    if fixed or filled:
        d.log("Кассир", f"Само-ремонт материалов: PDF нового дизайна {fixed}, "
              f"глав залито {filled}" + (f", в очереди ещё {rest}." if rest else "."))
        _send(f"#relay> 📄 САМО-РЕМОНТ: пересобрано PDF {fixed}, залито глав {filled}"
              + (f". В очереди ещё {rest} — продолжу через 6 ч." if rest
                 else ". Материалы в новом дизайне."))


def _cmd_make(n):
    with _lock:
        _abort.clear()
        _make_batch(n, auto=False)''',
      "новые функции конвейера + _cmd_make")

r.done()

# ================= _loop_body: АВТО-ФАБРИКА + САМО-РЕМОНТ PDF =================
r.rep('''                    # v19.1: VK-работник — новинки на стену сообщества
                    if now - _auto.get("vk", 0.0) >= max(cfg.get("auto_vk_h", 12), 1) * 3600:
                        _auto["vk"] = now
                        threading.Thread(target=_bg, args=(_vk_auto_cycle,), daemon=True).start()''',
      '''                    # v19.1: VK-работник — новинки на стену сообщества
                    if now - _auto.get("vk", 0.0) >= max(cfg.get("auto_vk_h", 12), 1) * 3600:
                        _auto["vk"] = now
                        threading.Thread(target=_bg, args=(_vk_auto_cycle,), daemon=True).start()
                    # v19.4.12: АВТО-ФАБРИКА — темы ТРЕНДОВ превращаются в товары
                    # и публикуются (канал → каталог → сайт → витрина) БЕЗ ручного
                    # MAKE. Ручной MAKE остаётся резервом.
                    if now - _auto.get("fab", 0.0) >= max(cfg.get("auto_fab_h", 2), 1) * 3600:
                        _auto["fab"] = now
                        threading.Thread(target=_bg, args=(_auto_factory,), daemon=True).start()
                    # v19.4.12: само-ремонт материалов — старые PDF (~41 КБ, старый
                    # дизайн) пересобираем в новом, безконтентным пишем главы
                    if now - _auto.get("pdfheal", 0.0) >= 6 * 3600:
                        _auto["pdfheal"] = now
                        threading.Thread(target=_bg, args=(_pdf_selfheal,), daemon=True).start()''',
      "автоцикл: АВТО-ФАБРИКА + само-ремонт PDF")

r.done()

# ================= shop_ai.py: витрина из ЖИВОГО каталога (P4) =================
sh = Patcher("shop_ai.py")

sh.rep('''# ---------- каталог (честные данные из tasks.json / digiseller) ----------
CATALOG = [
    {"num": 33, "price": 490, "cat": "family", "title": "Домашние задания без слёз: как помочь ребёнку без скандалов"},
    {"num": 34, "price": 390, "cat": "family", "title": "5 идей для идеальных выходных с детьми: путешествия по России"},
    {"num": 35, "price": 290, "cat": "road",   "title": "Автопутешествие по России на выходные: ваш идеальный маршрут"},
    {"num": 36, "price": 590, "cat": "money",  "title": "Бюджет на месяц: пошаговый план без стресса"},
    {"num": 37, "price": 290, "cat": "road",   "title": "Автопутешествие по России: чек-лист для новичка"},
    {"num": 38, "price": 390, "cat": "money",  "title": "Семейный бюджет на 30 дней: планер контроля финансов"},
    {"num": 39, "price": 490, "cat": "kitchen","title": "Меню на неделю для занятых: 7 простых рецептов"},
    {"num": 40, "price": 690, "cat": "ai",     "title": "Промпты для ИИ: от идеи до готового текста"},
    {"num": 41, "price": 590, "cat": "ai",     "title": "Переводчик-супермен: 50+ промптов для точных переводов"},
]
CAT_META = [
    ("ai",      "🤖 ПРОМПТЫ И НЕЙРОСЕТИ"),
    ("family",  "👨‍👩‍👧 СЕМЬЯ И ДЕТИ"),
    ("road",    "🚗 АВТОПУТЕШЕСТВИЯ"),
    ("money",   "💰 ФИНАНСЫ И БЮДЖЕТ"),
    ("kitchen", "🍳 КУХНЯ И МЕНЮ"),
]
MORE = ("📦 Ещё 28 товаров «Тройки» — полный каталог: x99999.ru/load/\\n")
CONSULTANT_BOT = "t.me/x99999_mk_ai_75_bot"''',
      '''# ---------- каталог (честные данные из tasks.json / digiseller) ----------
# v19.4.12: CATALOG ниже — только запасной фолбэк. Живой каталог читаем из
# relay_work/tasks.json (там ВСЕ товары Фабрики: старые и новинки), раскладываем
# по папкам-категориям. Витрина, разделы и консультант показывают всё.
CATALOG = [
    {"num": 33, "price": 490, "cat": "family", "title": "Домашние задания без слёз: как помочь ребёнку без скандалов"},
    {"num": 34, "price": 390, "cat": "family", "title": "5 идей для идеальных выходных с детьми: путешествия по России"},
    {"num": 35, "price": 290, "cat": "road",   "title": "Автопутешествие по России на выходные: ваш идеальный маршрут"},
    {"num": 36, "price": 590, "cat": "money",  "title": "Бюджет на месяц: пошаговый план без стресса"},
    {"num": 37, "price": 290, "cat": "road",   "title": "Автопутешествие по России: чек-лист для новичка"},
    {"num": 38, "price": 390, "cat": "money",  "title": "Семейный бюджет на 30 дней: планер контроля финансов"},
    {"num": 39, "price": 490, "cat": "kitchen","title": "Меню на неделю для занятых: 7 простых рецептов"},
    {"num": 40, "price": 690, "cat": "ai",     "title": "Промпты для ИИ: от идеи до готового текста"},
    {"num": 41, "price": 590, "cat": "ai",     "title": "Переводчик-супермен: 50+ промптов для точных переводов"},
]
CAT_META = [
    ("ai",      "🤖 ПРОМПТЫ И НЕЙРОСЕТИ"),
    ("family",  "👨‍👩‍👧 СЕМЬЯ И ДЕТИ"),
    ("edu",     "🎓 ОБУЧЕНИЕ И НАВЫКИ"),
    ("money",   "💰 ФИНАНСЫ И БЮДЖЕТ"),
    ("work",    "💼 РАБОТА И БИЗНЕС"),
    ("home",    "🏡 ДОМ И ДАЧА"),
    ("kitchen", "🍳 КУХНЯ И МЕНЮ"),
    ("road",    "🚗 АВТОПУТЕШЕСТВИЯ"),
    ("health",  "🌿 ЗДОРОВЫЙ БЫТ"),
]
CONSULTANT_BOT = "t.me/x99999_mk_ai_75_bot"
BUY_BOT = "https://t.me/www5xxx_mk_75_bot?start="

CAT_KEYS = {
    "ai": ("промпт", "нейросет", " gpt", "chatgpt", "midjourney", "дипсик",
           "расшифровк"),
    "family": ("ребен", "ребён", "семь", "дет", "родител", "урок", "воспитан",
               "подростк", "малыш", "бабушк", "дедушк"),
    "edu": ("обучен", "учёб", "учеб", "язык", "английск", "экзамен", "школ",
            "студент", "конспект", "курсов", "грамот"),
    "money": ("бюджет", "финанс", "деньг", "денег", "эконом", "накопл", "налог",
              "скидк", "долг", "субсид", "планер контроля"),
    "work": ("работ", "резюме", "карьер", "бизнес", "фриланс", "продаж", "продуктив",
             "тайм", "прокрастин", "лидер", "переговор"),
    "home": ("дом ", "дома", "дач", "ремонт", "уборк", "бытов", "интерьер", "огород",
             "сад", "квартир", "переезд", "хранен", "комфорт"),
    "kitchen": ("меню", "рецепт", "кухн", "готов", "блюд", "еда", "питан", "заготов"),
    "road": ("авто", "путешеств", "маршрут", "дорог", "поезд", "отпуск", "выходн",
             "поход", "туризм", "чемодан"),
    "health": ("здоров", "спорт", "фитнес", "сон ", "зарядк", "привычк", "энергия",
               "бодрост", "осанк"),
}

# «ИИ» считается только отдельным словом: подстрока «ии » ловила хвосты
# слов «прокрастинации», «энергии» и относила их к «Промптам и нейросетям»
AI_WORD = re.compile(r"(?<![а-яёa-z])ии(?![а-яёa-z])")


def _ai_word(t):
    return bool(AI_WORD.search(t))


def _tasks_path():
    here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    return os.path.join(here, "relay_work", "tasks.json")


_catalog_cache = {"mtime": None, "items": []}


def _classify_cat(title, brief=""):
    t = (str(title or "") + " " + str(brief or "")).lower()
    best, hits = "other", 0
    for key, words in CAT_KEYS.items():
        n = sum(1 for w in words if w in t)
        if key == "ai" and _ai_word(t):
            n += 1
        if n > hits:
            best, hits = key, n
    return best


def _catalog():
    """v19.4.12: живой каталог из relay_work/tasks.json + классификация по папкам.
    Кэш по mtime: пересобирается только когда файл изменился (после MAKE)."""
    path = _tasks_path()
    try:
        mt = os.stat(path).st_mtime
    except OSError:
        mt = None
    if mt is not None and _catalog_cache["mtime"] == mt and _catalog_cache["items"]:
        return _catalog_cache["items"]
    items = []
    try:
        raw = json.load(open(path, encoding="utf-8"))
        ps = raw.get("products") if isinstance(raw, dict) else raw
        for p in (ps or []):
            num = str(p.get("num") or p.get("id") or "").strip()
            title = str(p.get("title") or "").strip()
            if not num.isdigit() or not title:
                continue
            try:
                price = int(p.get("price") or p.get("price_rub") or 390)
            except Exception:
                price = 390
            items.append({"num": int(num), "price": price, "title": title[:120],
                          "cat": _classify_cat(title, p.get("brief") or p.get("load_desc") or ""),
                          "buy_link": BUY_BOT + f"buy_{num}"})
    except Exception:
        pass
    if not items:
        items = [dict(p, buy_link=buy_link(p["num"])) for p in CATALOG]
    items.sort(key=lambda x: x["num"])
    _catalog_cache["mtime"], _catalog_cache["items"] = mt, items
    return items


def _folders(items=None):
    """Папки в порядке CAT_META; непопавшие — «📚 РАЗНОЕ» в конце."""
    items = items if items is not None else _catalog()
    out = []
    for key, head in CAT_META:
        its = [p for p in items if p["cat"] == key]
        if its:
            out.append((key, head, its))
    rest = [p for p in items if p["cat"] == "other"]
    if rest:
        out.append(("other", "📚 РАЗНОЕ", rest))
    return out''',
      "shop_ai: живой каталог + категории")

sh.rep('''def vitrina_text(channel_mode=False):
    """Каждый раздел — ЖИВАЯ ссылка на консультанта (deep link vit_<key>):
    человек нажимает — бот присылает список раздела с ссылками на покупку."""
    out = ["🏪 ВИТРИНА МАГАЗИНА «ТРОЙКА» 🏪",
           "👇 НАЖМИ на строку раздела — бот пришлёт его со ссылками «Купить»:",
           ""]
    for key, head in CAT_META:
        items = [p for p in CATALOG if p["cat"] == key]
        if not items:
            continue
        out.append(head)
        out.append(f"➡️ {CONSULTANT_BOT}?start=vit_{key}")
        for p in items:
            out.append(f"  ▫️ {p['title']} — {p['price']} ₽")
        out.append("")
    out.append(MORE.rstrip())
    out.append("🛒 Купить любой товар за 2 минуты: бот покупок @www5xxx_mk_75_bot")
    out.append("💬 Спросить ИИ-консультанта о товарах: @x99999_mk_ai_75_bot")
    out.append("🌐 Каталог и описания: x99999.ru/load/")
    out.append("📢 Новинки — в этом канале (подключай уведомления 🔔)")
    return "\\n".join(out)''',
      '''def vitrina_text(channel_mode=False):
    """v19.4.12: витрина из ЖИВОГО каталога — ВСЕ товары, разложенные по
    папкам-категориям (как в боте). Каждый раздел — ЖИВАЯ ссылка на
    консультанта (deep link vit_<key>): нажал — бот прислал раздел со
    ссылками «Купить». Обновляется сама после каждой партии Фабрики."""
    items = _catalog()
    out = ["🏪 ВИТРИНА МАГАЗИНА «ТРОЙКА» 🏪",
           f"📚 Товаров в каталоге: {len(items)} — разложены по папкам:",
           "👇 НАЖМИ на строку раздела — бот пришлёт его со ссылками «Купить»:",
           ""]
    for key, head, its in _folders(items):
        out.append(head)
        out.append(f"➡️ {CONSULTANT_BOT}?start=vit_{key}")
        for p in its[:10]:
            out.append(f"  ▫️ {p['title']} — {p['price']} ₽")
        if len(its) > 10:
            out.append(f"  …и ещё {len(its) - 10} — жми ссылку раздела")
        out.append("")
    out.append(f"🛒 Купить любой из {len(items)} товаров за 2 минуты: "
               "бот покупок @www5xxx_mk_75_bot")
    out.append("💬 Спросить ИИ-консультанта о товарах: @x99999_mk_ai_75_bot")
    out.append("🌐 Каталог и описания: x99999.ru/load/")
    out.append("📢 Новинки — в этом канале (подключай уведомления 🔔)")
    return "\\n".join(out)''',
      "vitrina_text: живой каталог")

sh.rep('''def section_reply(key):
    """Список одного раздела со ссылками на покупку (deep link vit_<key>)."""
    items = [p for p in CATALOG if p["cat"] == key]
    if not items:
        return "Привет! Я консультант магазина «Тройка» 🏪\\n" + vitrina_text()
    lines = [CAT_NAMES.get(key, "Раздел"), ""]
    for p in items:
        lines.append(f"▫️ №{p['num']} {p['title']} — {p['price']} ₽")
        lines.append(f"   🛒 Купить: {buy_link(p['num'])}")
    lines.append("")
    lines.append("🌐 Полный каталог: " + BASE + "/load/")
    lines.append("Другие разделы — напишите слово «витрина».")
    return "\\n".join(lines)''',
      '''def section_reply(key):
    """v19.4.12: раздел из ЖИВОГО каталога — все товары папки со ссылками."""
    items = [p for p in _catalog() if p["cat"] == key]
    if not items:
        return "Привет! Я консультант магазина «Тройка» 🏪\\n" + vitrina_text()
    lines = [CAT_NAMES.get(key, "📚 РАЗНОЕ"), ""]
    for p in items[:25]:
        lines.append(f"▫️ №{p['num']} {p['title']} — {p['price']} ₽")
        lines.append(f"   🛒 Купить: {p['buy_link']}")
    if len(items) > 25:
        lines.append(f"…и ещё {len(items) - 25} — полный каталог: " + BASE + "/load/")
    lines.append("")
    lines.append("🌐 Полный каталог: " + BASE + "/load/")
    lines.append("Другие разделы — напишите слово «витрина».")
    return "\\n".join(lines)''',
      "section_reply: живой каталог")

sh.rep('''                 "; ".join(f"№{p['num']} «{p['title']}» {p['price']}₽" for p in CATALOG) +''',
      '''                 "; ".join(f"№{p['num']} «{p['title']}» {p['price']}₽"
                           for p in _catalog()[:40]) +''',
      "консультант: каталог живой")

sh.rep('''    keys = {"ai": ("промпт", "нейросет", "ии", "перевод"),
            "family": ("ребен", "ребён", "семь", "дет", "урок", "выходн"),
            "road": ("авто", "путешеств", "маршрут", "поезд", "дорог"),
            "money": ("бюджет", "финанс", "деньг", "отложит"),
            "kitchen": ("меню", "рецепт", "кухн", "готов", "еда")}
    hits = [k for k, ws in keys.items() if any(w in t for w in ws)]
    if hits:
        sel = [p for p in CATALOG if p["cat"] in hits]''',
      '''    keys = CAT_KEYS  # v19.4.12: все 9 папок, единый словарь с классификатором
    hits = [k for k, ws in keys.items()
            if any(w in t for w in ws) or (k == "ai" and _ai_word(t))]
    if hits:
        # v19.4.12: подбор из ЖИВОГО каталога, а не из статических 9 товаров
        sel = [p for p in _catalog() if p["cat"] in hits]''',
      "ai_reply: все категории + живой подбор")

sh.done()

# ================= llm.py: выдержка пауз при 429 =================
ll = Patcher("llm.py")
ll.rep('''    last_err = None
    for attempt in range(2):
        try:
            r = requests.post(url, json=payload, headers=_headers(), timeout=timeout)
            if r.status_code == 429:
                time.sleep(8)
                last_err = f"HTTP 429 (лимит запросов): {r.text[:200]}"
                continue''',
      '''    last_err = None
    # v19.4.12: перегрузка модели (HTTP 429 «该模型当前访问量过大») раньше
    # убивала темы ТРЕНДОВ и партии Фабрики — был 1 повтор через 8 с. Теперь
    # до 4 попыток со ступенчатой паузой (Retry-After → 15/40/90 с).
    backoff = (15, 40, 90)
    for attempt in range(4):
        try:
            r = requests.post(url, json=payload, headers=_headers(), timeout=timeout)
            if r.status_code == 429:
                wait = backoff[min(attempt, len(backoff) - 1)]
                try:
                    wait = int(r.headers.get("Retry-After") or wait)
                except Exception:
                    pass
                time.sleep(min(wait, 120))
                last_err = f"HTTP 429 (лимит запросов): {r.text[:200]}"
                continue''',
      "llm: backoff 429")
ll.done()

# ================= factory.py: дневной лимит 2 → 8 =================
fc = Patcher("factory.py")
fc.rep('''    limit_daily = int(db.num("daily_product_limit", 2))''',
      '''    # v19.4.12: дневной лимит производства поднят 2 → 8 (просилка юзера)
    limit_daily = int(db.num("daily_product_limit", 8))''',
      "фабрика: лимит 8/день")
fc.done()

# ================= seed-реестр досок: url у всех + 3 новые проверенные =================
SEED = os.path.join(DST, "relay_work", "board_registry_seed.json")
seed = json.load(open(SEED, encoding="utf-8"))
NEW_SITES = {
    "doska.ru": {"status": "new", "score": 30, "notes": "проверка мастера 15.12: живая, есть признаки формы подачи — разведает СКАУТ/ADV"},
    "farpost.ru": {"status": "new", "score": 30, "notes": "проверка мастера 15.12: живая (Фарпост), признаки формы подачи — разведает СКАУТ/ADV"},
    "board.ru": {"status": "new", "score": 26, "notes": "проверка мастера 15.12: живая, признаки формы подачи — разведает СКАУТ/ADV"},
}
added_sites = 0
for dom, st in seed.items():
    if not st.get("url"):
        st["url"] = f"https://{dom}/"
for dom, st in NEW_SITES.items():
    if dom not in seed:
        st["url"] = f"https://{dom}/"
        seed[dom] = st
        added_sites += 1
json.dump(seed, open(SEED, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print(f"seed-реестр: url у всех {len(seed)}, новых {added_sites}")

# ================= run.py: версия =================
rp = os.path.join(DST, "run.py")
rs = open(rp, encoding="utf-8").read()
assert "v19.4.10" in rs, "run.py: нет вхождения версии"
rs = rs.replace("v19.4.10", "v19.4.12")
open(rp, "w", encoding="utf-8").write(rs)
print("patch: run.py · версия OK")

# ================= инструкция =================
open(os.path.join(DST, "ИНСТРУКЦИЯ-УСТАНОВКА.txt"), "w", encoding="utf-8").write(
"""УСТАНОВКА v19.4.12 «ВСЁ-В-ОДНОМ» (15.12.2026) — 3 действия
==========================================================
1) Залить этот zip в корень приложения на bot-hosting (там, где run.py)
2) Распаковать С ЗАМЕНОЙ файлов — базу это НЕ трогает (troika.db в архиве нет)
3) Перезапустить приложение

Что делает v19.4.12 (сверх 4.9–4.11) — по всем 7 пунктам жалобы 15.12:
· АВТО-ФАБРИКА: темы из ТРЕНДОВ превращаются в товары и публикуются сами
  (канал → каталог → сайт → витрина), БЕЗ ручной команды MAKE 2. MAKE остаётся
  для внеплановых партий (партия по умолчанию 4).
· Новинки больше не теряются: после партии каталог tasks.json дополняется
  сам, сайт x99999.ru публикует сам, VK-работник и РЕКЛАМЩИК их видят.
· Само-ремонт материалов: старые PDF (~41 КБ, старый дизайн) пересобираются
  в новом дизайне по 8 шт каждые 6 ч; товарам без глав LLM пишет контент.
· Витрина-папки: строится из ЖИВОГО каталога — ВСЕ товары разложены по
  папкам (Промпты и нейросети, Семья и дети, Обучение, Финансы, Работа,
  Дом и дача, Кухня, Автопутешествия, Здоровый быт, Разное). После каждой
  партии витрина сама обновляется в клубе и канале. Разделы vit_* показывают
  все товары папки со ссылками «Купить».
· РЕКЛАМЩИК починен: сбой одной площадки больше не убивает цикл (было
  «СБОЙ _adv_cycle KeyError url» каждые 2 часа), парсер форм не падает на
  формах без method= (avelango), «вечно регистрирующиеся» сайты учитываются
  в лимите (online24 не долбится), дневные лимиты подняты 2/12 → 3/30,
  в реестр добавлены проверенные doska.ru, farpost.ru, board.ru.
· Фабрика: дневной лимит выпуска поднят 2 → 8 гайдов/день.
· LLM: при перегрузке (HTTP 429) выдерживает паузы и повторяет до 4 раз —
  темы ТРЕНДОВ и партии больше не теряются.

После старта: СКАУТ/ТРЕНДЫ/АВТО-ФАБРИКА идут сами. Проверь через пару часов:
новые товары в канале → на сайте → витрина обновилась. Команды прежние.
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
OUT = "/home/z/my-project/download/relay_v19_4_12_ВСЁ-В-ОДНОМ.zip"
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
print(f"OK: {OUT} {os.path.getsize(OUT) / 1024 / 1024:.1f} МБ, файлов {len(names)}")
print("troika.db в архиве:", "troika.db" in names, "(должно быть False)")
