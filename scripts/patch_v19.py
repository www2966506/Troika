#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""v19 — «Тройка работает отлично и круглосуточно»:

РЕКЛАМЩИК:
- видимые контакты (телефон +7 953 ***-**-05, x99999@ya.ru, бот-магазин) в каждом
  объявлении: текст для досок, HTML-объявления, брифы;
- дедупликация: живое объявление (5 дней) повторно не публикуется;
- ретраи: неудачные публикации повторяются автоматически, 3 неудачи = пауза 7 дней;
- кулдаун площадок: капча → 24 ч, троттлинг/сеть → 2 ч;
- пауза 30–60 с между площадками (раньше доски долбили подряд).

СКАУТ:
- TRENDS: тренды Google Trends Россия → LLM → 3-5 тем гайдов → БД возможностей
  → Фабрика (MAKE) подхватит сама; команда #relay TRENDS + автопилот раз в 6 ч.

КОНВЕЕР 24/7:
- суточный отчёт админу (~20:05): товары, публикации, площадки, темы;
- пульс перенесён из магазина в личку админа (канал молчит, как задумано в v16);
- watchdog связи: 10/30/100 опросов подряд с ошибкой — сигнал админу.
"""
import os, zipfile, py_compile

SRC = "/home/z/my-project/scripts/v17_build/relay_standalone.py"
ZIP = "/home/z/my-project/download/relay_v19.zip"
INSTR = """v19 (замена v18.1) — «Тройка работает отлично и круглосуточно»:

РЕКЛАМЩИК (ADV):
- в каждом объявлении видимые контакты: +7 953 ***-**-05, x99999@ya.ru, бот-магазин;
- живые объявления (5 дней) повторно не публикуются — дублей больше нет;
- неудачные публикации автоматически повторяются (3 неудачи = пауза 7 дней);
- площадка с капчей отдыхает 24 ч, троттлящая/недоступная — 2 ч;
- между площадками пауза 30-60 с (мягкий режим для досок).

СКАУТ:
- новая команда #relay TRENDS: собирает горячие запросы Google Trends Россия,
  через LLM превращает их в 3-5 тем PDF-гайдов и кладёт в очередь Фабрики;
- в автопилоте TRENDS запускается сам (раз в ~6 ч) — Фабрика не сидит без тем.

КОНВЕЕР 24/7:
- ежедневный отчёт админу в ~20:05 (товары / публикации / площадки / темы);
- пульс «жив» теперь в личку админа, канал магазина не заспамливается;
- при обрыве связи с Telegram админ получает предупреждение.

Установка: панель bot-hosting.net → проект troika → файлы → заменить
app/relay_standalone.py содержимым архива → Рестарт. Проверка: #relay PING.
Новое в автопилоте: SCOUT каждые 4 ч, ADV каждые 2 ч, TRENDS каждые 6 ч.
Команды v18 без изменений: #relay HELP.
"""

src = open(SRC, encoding="utf-8").read()
reps = []

# ---------- R0: DEFAULT_CFG — паузы между площадками + контактная почта ----------
reps.append((
'''    "ad_name": "Константин",
    "city": "Красноярск",
}''',
'''    "ad_name": "Константин",
    "city": "Красноярск",
    # v19: паузы между площадками и видимая контактная строка в объявлениях
    "board_pause_min": 30,            # сек — отдых между площадками в цикле ADV
    "board_pause_max": 60,
    "contact_email": "x99999@ya.ru",  # почта в тексте объявлений
}'''))

# ---------- R1: хелперы контактов и дат перед _task_message ----------
reps.append((
'''def _task_message(pid, price, hook, desc, bullets):''',
'''def _contacts_line():
    """v19: контактная строка для HTML-объявлений."""
    cfg = _scfg()
    bits = []
    if cfg.get("ad_phone"):
        bits.append("📞 " + cfg["ad_phone"])
    if cfg.get("contact_email"):
        bits.append("✉️ " + cfg["contact_email"])
    bits.append("💬 Telegram-бот: " + BOT_SHOP)
    return " · ".join(bits)


def _contacts_plain():
    """v19: контакты обычным текстом — для досок объявлений."""
    cfg = _scfg()
    bits = []
    if cfg.get("ad_name"):
        bits.append(cfg["ad_name"])
    if cfg.get("ad_phone"):
        bits.append("тел. " + cfg["ad_phone"])
    if cfg.get("contact_email"):
        bits.append("почта " + cfg["contact_email"])
    bits.append("Telegram-бот магазина: " + BOT_SHOP)
    return ", ".join(bits)


def _parse_ts(s):
    """v19: «дд.мм.гггг чч:мм» → время (0, если не разобралось)."""
    try:
        return time.mktime(time.strptime(s, "%d.%m.%Y %H:%M"))
    except Exception:
        return 0.0


def _days_ago(date_str):
    """v19: сколько дней назад была дата «дд.мм.гггг» (999, если пусто)."""
    try:
        return (time.time() - time.mktime(time.strptime(date_str, "%d.%m.%Y"))) / 86400.0
    except Exception:
        return 999.0


def _task_message(pid, price, hook, desc, bullets):'''))

# ---------- R2: контакты в HTML-объявлении ----------
reps.append((
'''        f"👥 <strong>Мы во ВКонтакте:</strong> <a href=\\"{VK_URL}\\">группа «Тройки»</a> • "
        f"<a href=\\"{VK_CHANNEL_URL}\\">VK-канал новинок</a></p>"
    )''',
'''        f"👥 <strong>Мы во ВКонтакте:</strong> <a href=\\"{VK_URL}\\">группа «Тройки»</a> • "
        f"<a href=\\"{VK_CHANNEL_URL}\\">VK-канал новинок</a></p>"
        f"<p>📇 <strong>Контакты:</strong> {_contacts_line()}</p>"
    )'''))

# ---------- R3: контакты в кратком описании каталога ----------
reps.append((
'''        f"👥 ВКонтакте: <a href=\\"{VK_URL}\\">группа «Тройки»</a> • "
        f"<a href=\\"{VK_CHANNEL_URL}\\">VK-канал новинок</a></p>"
    )''',
'''        f"👥 ВКонтакте: <a href=\\"{VK_URL}\\">группа «Тройки»</a> • "
        f"<a href=\\"{VK_CHANNEL_URL}\\">VK-канал новинок</a></p>"
        f"<p>📇 Контакты: {_contacts_line()}</p>"
    )'''))

# ---------- R4: контакты в брифе ----------
reps.append((
'''    brief = (f"{title} за {price} ₽ (PDF). {desc[:140]}… "
             f"Получить: {deep} | Все гайды: {BOT_SHOP} | Канал в MAX: {_max_url()}")''',
'''    _cfgc = _scfg()
    brief = (f"{title} за {price} ₽ (PDF). {desc[:140]}… "
             f"Получить: {deep} | Все гайды: {BOT_SHOP} | Канал в MAX: {_max_url()} | "
             f"Контакты: {_cfgc.get('ad_phone', '')}, {_cfgc.get('contact_email', '')}")'''))

# ---------- R5: контакты в тексте для досок (_factory_text) ----------
reps.append((
'''    parts = [x for x in (hook, body, cta, link_line,
                         f"Цена: {p.get('price', '')} ₽. Город: Константин-online, выдача онлайн."
                         .replace("Константин-online", "онлайн-магазин")) if x]
    return {"title": title, "body": "\\n\\n".join(parts)}''',
'''    parts = [x for x in (hook, body, cta, link_line,
                         f"Цена: {p.get('price', '')} ₽. Город: Константин-online, выдача онлайн."
                         .replace("Константин-online", "онлайн-магазин")) if x]
    # v19: видимые контакты в каждом объявлении (телефон, почта, бот)
    parts.append("Контакты: " + _contacts_plain())
    return {"title": title, "body": "\\n\\n".join(parts)}'''))

# ---------- R6: ADV — цели с учётом кулдауна ----------
reps.append((
'''        sites = _sc_load("sites", {})
        stop = _stoplist()
        targets = sorted(
            [d for d, st in sites.items()
             if st.get("status") in ("ready", "needs_reg") and d not in stop],
            key=lambda d: -sites[d].get("score", 0))
        targets = targets[:8]''',
'''        sites = _sc_load("sites", {})
        stop = _stoplist()
        now0 = time.time()
        cooling = [d for d, st in sites.items()
                   if st.get("cool_until") and _parse_ts(st["cool_until"]) > now0
                   and d not in stop
                   and st.get("status") in ("ready", "needs_reg")]
        targets = sorted(
            [d for d, st in sites.items()
             if st.get("status") in ("ready", "needs_reg") and d not in stop
             and not (st.get("cool_until") and _parse_ts(st["cool_until"]) > now0)],
            key=lambda d: -sites[d].get("score", 0))
        targets = targets[:8]'''))

# ---------- R7: placements + счётчик дня ----------
reps.append((
'''        placements = _sc_load("placements", {})
        total_ok = 0''',
'''        placements = _sc_load("placements", {})
        total_ok = 0
        _today = time.strftime("%d.%m.%Y")'''))

# ---------- R8: дедупликация и ретраи в цикле по товарам ----------
reps.append((
'''            good, bad = 0, []
            for num in range(frm, to + 1):
                if _abort.is_set() or not _limits_ok(domain, cfg):
                    break
                p = prods.get(num)
                if not p:
                    continue
                try:''',
'''            good, bad, skipped, retried = 0, [], 0, 0
            for num in range(frm, to + 1):
                if _abort.is_set() or not _limits_ok(domain, cfg):
                    break
                p = prods.get(num)
                if not p:
                    continue
                # v19: не дублируем живые объявления, повторяем неудачные
                pl = placements.get(domain, {}).get(str(num))
                if pl:
                    age = _days_ago(pl.get("date") or "")
                    if pl.get("ok") and age <= 5:
                        skipped += 1      # объявление живо — дубль не нужен
                        continue
                    if (not pl.get("ok") and int(pl.get("tries") or 0) >= 3
                            and age < 7):
                        skipped += 1      # 3 неудачи подряд — пауза на неделю
                        continue
                    if not pl.get("ok"):
                        retried += 1      # автоматический повтор
                try:'''))

# ---------- R9: учёт попыток + кулдаун при ошибках ----------
reps.append((
'''                _bump_att(domain)
                placements.setdefault(domain, {})[str(num)] = {
                    "date": time.strftime("%d.%m.%Y"), "ok": res["ok"],
                    "url": res.get("url"), "http": res.get("http"),
                    "err": res.get("err"), "text": res.get("text", {}).get("body", "")[:300],
                    "pas": res.get("pas")}
                _sc_save("placements", placements)
                if res["ok"]:
                    good += 1
                    total_ok += 1
                    _bump(domain)
                else:
                    bad.append(f"№{num}: {res.get('err') or 'HTTP ' + str(res.get('http'))}")
                    if res.get("err") and "reCAPTCHA" in res["err"]:
                        site["status"], site["notes"] = "captcha", "reCAPTCHA — размещать вручную"
                        break
                time.sleep(random.uniform(cfg["pause_min"], cfg["pause_max"]))''',
'''                _bump_att(domain)
                placements.setdefault(domain, {})[str(num)] = {
                    "date": time.strftime("%d.%m.%Y"), "ok": res["ok"],
                    "url": res.get("url"), "http": res.get("http"),
                    "err": res.get("err"), "text": res.get("text", {}).get("body", "")[:300],
                    "pas": res.get("pas"),
                    "tries": 0 if res["ok"] else (int((pl or {}).get("tries") or 0) + 1)}
                _sc_save("placements", placements)
                if res["ok"]:
                    good += 1
                    total_ok += 1
                    _bump(domain)
                else:
                    bad.append(f"№{num}: {res.get('err') or 'HTTP ' + str(res.get('http'))}")
                    errtxt = str(res.get("err") or "")
                    if "reCAPTCHA" in errtxt:
                        site["status"], site["notes"] = "captcha", "reCAPTCHA — размещать вручную"
                        site["cool_until"] = time.strftime(
                            "%d.%m.%Y %H:%M", time.localtime(time.time() + 24 * 3600))
                        _sc_log(f"{domain}: капча — пауза 24 ч (v19)")
                        break
                    if res.get("http") in (0, 403, 429, 500, 502, 503) \
                            or "не открылась" in errtxt:
                        # v19: площадка троттлит/недоступна — отдых 2 ч, потом ретрай
                        site["cool_until"] = time.strftime(
                            "%d.%m.%Y %H:%M", time.localtime(time.time() + 2 * 3600))
                        _sc_log(f"{domain}: сбой — пауза 2 ч (v19)")
                time.sleep(random.uniform(cfg["pause_min"], cfg["pause_max"]))'''))

# ---------- R10: отчёт по площадке + пауза между площадками ----------
reps.append((
'''            _sc_save("sites", sites)
            msg = f"#relay> ✅ [{domain}] опубликовано {good}"
            if bad:
                msg += ", проблемы: " + "; ".join(bad[:4])
            _send(msg)''',
'''            _sc_save("sites", sites)
            msg = f"#relay> ✅ [{domain}] опубликовано {good}"
            if skipped:
                msg += f", живых пропущено {skipped}"
            if retried:
                msg += f", повторов {retried}"
            if bad:
                msg += ", проблемы: " + "; ".join(bad[:4])
            _send(msg)
            # v19: пауза между площадками — доски не любят частые заходы
            if domain != targets[-1] and not _abort.is_set():
                time.sleep(random.uniform(cfg.get("board_pause_min", 30),
                                          cfg.get("board_pause_max", 60)))'''))

# ---------- R11: итог цикла с кулдаунами ----------
reps.append((
'''        _sc_log(f"ADV: публикаций успешно {total_ok}")
        _send(f"#relay> 🏁 цикл завершён. Успешных публикаций: {total_ok}. "
              f"Статус: STATE · реестр: SITES")''',
'''        _sc_log(f"ADV: публикаций успешно {total_ok}")
        extra = (f" На паузе ({len(cooling)}): " + ", ".join(cooling[:4])) if cooling else ""
        _send(f"#relay> 🏁 цикл завершён. Успешных публикаций: {total_ok}.{extra} "
              f"Статус: STATE · реестр: SITES")'''))

# ---------- R12: _adv_one — учёт попыток ----------
reps.append((
'''        placements = _sc_load("placements", {})
        placements.setdefault(domain, {})[str(num)] = {
            "date": time.strftime("%d.%m.%Y"), "ok": res["ok"], "url": res.get("url"),
            "http": res.get("http"), "err": res.get("err"),
            "text": res.get("text", {}).get("body", "")[:300],
            "pas": res.get("pas")}''',
'''        placements = _sc_load("placements", {})
        pl_old = placements.get(domain, {}).get(str(num)) or {}
        placements.setdefault(domain, {})[str(num)] = {
            "date": time.strftime("%d.%m.%Y"), "ok": res["ok"], "url": res.get("url"),
            "http": res.get("http"), "err": res.get("err"),
            "text": res.get("text", {}).get("body", "")[:300],
            "pas": res.get("pas"),
            "tries": 0 if res["ok"] else int(pl_old.get("tries") or 0) + 1}'''))

# ---------- R13: блок ТРЕНДЫ перед верификатором ----------
reps.append((
'''# ---------------- ВЕРИФИКАТОР: формы и движки ----------------''',
'''# ------------- v19: ТРЕНДЫ РОССИИ → ТЕМЫ ДЛЯ ФАБРИКИ -------------
TRENDS_RSS = "https://trends.google.com/trending/rss?geo=RU"


def _trends_fetch():
    """Горячие поисковые запросы России (Google Trends RSS — работает с любого IP)."""
    try:
        r = requests.get(TRENDS_RSS, headers=UA, timeout=25)
        r.raise_for_status()
    except Exception as e:
        _sc_log(f"ТРЕНДЫ: источник недоступен: {str(e)[:120]}")
        return []
    items = re.findall(r"<title>(?:<!\\[CDATA\\[)?(.*?)(?:\\]\\]>)?</title>", r.text, re.S)
    return [re.sub(r"\\s+", " ", t).strip() for t in items
            if t.strip() and "Данные" not in t][1:21]


def _trends_cycle():
    """Скаут-тренды: тренды России → LLM → темы гайдов → очередь Фабрики."""
    if not _enabled():
        return
    tr = _trends_fetch()
    if not tr:
        _send("#relay> 🔭 ТРЕНДЫ: источник недоступен, попробую в следующий цикл")
        return
    _sc_save("trends_raw", {"date": time.strftime("%d.%m.%Y %H:%M"), "items": tr})
    topics, err = [], ""
    try:
        import llm as L
        if L.available():
            prompt = (
                "Ты — маркетолог магазина цифровых продуктов «Тройка» (аудитория РФ, "
                "PDF-гайды по практическим темам: дом, дача, ремонт, деньги и бюджет, "
                "обучение, здоровый быт; без медицины, без финансовых обещаний, без 18+). "
                "Вот топ трендов Google Trends Россия сегодня: "
                + "; ".join(tr[:15]) + ". "
                "Выбери 3-5 трендов, которые можно упаковать в полезный PDF-гайд, "
                "и верни СТРОГО JSON без пояснений: "
                '{"topics": [{"title": "название гайда", "audience": "кому", '
                '"description": "1-2 предложения о пользе", "price_rub": 390, '
                '"demand_score": 7, "competition_score": 4, "total_score": 8.0}]}')
            out = L.chat_json([{"role": "user", "content": prompt}])
            if isinstance(out, dict):
                out = out.get("topics") or []
            topics = [t for t in out if isinstance(t, dict) and t.get("title")][:5]
        else:
            err = "LLM-ключ не задан"
    except Exception as e:
        err = str(e)[:140]
    added, dup = 0, 0
    if topics:
        try:
            import db as D
            for t in topics:
                oid = D.add_opportunity({
                    "source": "Скаут-тренды",
                    "niche": "тренды поиска РФ",
                    "title": str(t.get("title") or "")[:200],
                    "audience": str(t.get("audience") or "")[:200],
                    "description": str(t.get("description") or "")[:600],
                    "price_rub": t.get("price_rub") or 390,
                    "demand_score": t.get("demand_score") or 7,
                    "competition_score": t.get("competition_score") or 4,
                    "total_score": t.get("total_score") or 8.0,
                })
                if oid > 0:
                    added += 1
                else:
                    dup += 1
        except Exception as e:
            err = str(e)[:140]
    _sc_log(f"ТРЕНДЫ: запросов {len(tr)}, тем добавлено {added}, дублей {dup}"
            + (f", ошибка {err}" if err else ""))
    msg = f"#relay> 🔭 ТРЕНДЫ: собрано {len(tr)} горячих запросов России."
    if added:
        msg += (f"\\n✅ Новых тем для Фабрики: {added} — уже в очереди на производство."
                "\\nЗапуск производства: #relay MAKE 2")
    elif topics:
        msg += "\\nТемы отфильтрованы как дубли — Фабрика уже получала похожие."
    else:
        msg += "\\nТемы не сформированы: " + (err or "LLM недоступен")
        msg += "\\nСырые тренды: " + ", ".join(tr[:5])
    _send(msg)


# ---------------- ВЕРИФИКАТОР: формы и движки ----------------'''))

# ---------- R14: команда TRENDS в диспетчере ----------
reps.append((
'''    elif cmd == "vkset":
        _cmd_vkset(rest[len("vkset"):].strip())''',
'''    elif cmd == "trends":
        _send("#relay> 🔭 ТРЕНДЫ: собираю горячие запросы России и темы для Фабрики…")
        threading.Thread(target=_bg, args=(_trends_cycle,), daemon=True).start()
    elif cmd == "vkset":
        _cmd_vkset(rest[len("vkset"):].strip())'''))

# ---------- R15: справка в диспетчере-тексте ----------
reps.append((
'''            "SKIP/ALLOW <домен> — стоп-лист\\n"
            "EMAIL <адрес> — почта для регистраций\\n"''',
'''            "SKIP/ALLOW <домен> — стоп-лист\\n"
            "TRENDS — тренды России → темы для Фабрики (v19)\\n"
            "EMAIL <адрес> — почта для регистраций\\n"'''))

# ---------- R16: шапка-докстринг: строка про TRENDS ----------
reps.append((
'''  #relay SCOUT                — цикл разведки: поисковики → новые площадки → проверка''',
'''  #relay SCOUT                — цикл разведки: поисковики → новые площадки → проверка
  #relay TRENDS               — v19: тренды России → темы для Фабрики (MAKE подхватит)'''))

# ---------- R17: _auto — новые счётчики ----------
reps.append((
'''_auto = {"scout": 0.0, "adv": 0.0}   # время последних автозапусков''',
'''_auto = {"scout": 0.0, "adv": 0.0, "trends": 0.0,
         "poll_errs": 0, "day": ""}   # время последних автозапусков (v19 + watchdog)'''))

# ---------- R18: главный цикл — TRENDS-таймер, суточный отчёт, watchdog ----------
reps.append((
'''def _loop():
    while True:
        try:
            if _enabled():
                _poll_once()
                cfg = _scfg()
                if cfg.get("auto") and not _lock.locked():
                    now = time.time()
                    if now - _auto["scout"] >= cfg["auto_scout_h"] * 3600:
                        _auto["scout"] = now
                        threading.Thread(target=_bg, args=(_scout_cycle,), daemon=True).start()
                    elif now - _auto["adv"] >= cfg["auto_adv_h"] * 3600:
                        _auto["adv"] = now
                        threading.Thread(target=_bg, args=(_adv_cycle, []), daemon=True).start()
        except Exception:
            pass
        _flush_outbox()''',
'''def _loop():
    while True:
        try:
            if _enabled():
                _poll_once()
                _auto["poll_errs"] = 0
                cfg = _scfg()
                if cfg.get("auto") and not _lock.locked():
                    now = time.time()
                    if now - _auto["scout"] >= cfg["auto_scout_h"] * 3600:
                        _auto["scout"] = now
                        threading.Thread(target=_bg, args=(_scout_cycle,), daemon=True).start()
                    elif now - _auto["adv"] >= cfg["auto_adv_h"] * 3600:
                        _auto["adv"] = now
                        threading.Thread(target=_bg, args=(_adv_cycle, []), daemon=True).start()
                    # v19: тренды в автопилоте — раз в ~6 ч (не чаще СКАУТа)
                    if now - _auto["trends"] >= max(cfg.get("auto_scout_h", 4), 6) * 3600:
                        _auto["trends"] = now
                        threading.Thread(target=_bg, args=(_trends_cycle,), daemon=True).start()
                # v19: суточный отчёт админу после 20:05, раз в сутки
                if time.strftime("%H:%M") >= "20:05" \\
                        and _auto["day"] != time.strftime("%d.%m.%Y"):
                    _auto["day"] = time.strftime("%d.%m.%Y")
                    threading.Thread(target=_bg, args=(_daily_report,), daemon=True).start()
        except Exception:
            # v19: watchdog — длительный обрыв связи не молчим
            _auto["poll_errs"] = _auto.get("poll_errs", 0) + 1
            if _auto["poll_errs"] in (10, 30, 100):
                _send(f"#relay> ⚠️ связь с Telegram рвётся {_auto['poll_errs']} "
                      "опросов подряд — проверьте хостинг/интернет")
        _flush_outbox()'''))

# ---------- R19: пульс — в личку админу, версия v19 ----------
reps.append((
'''                ok, err = _tg_post("sendMessage",
                    {"chat_id": CHANNEL, "text": "#relay> 💡 жив (v3.8, "
                     "вход через tgbot) " + time.strftime("%H:%M")''',
'''                ok, err = _tg_post("sendMessage",
                    {"chat_id": _admin_chat(), "text": "#relay> 💡 жив (v19) "
                     + time.strftime("%H:%M")'''))

# ---------- R20: _daily_report перед def start() ----------
reps.append((
'''def start():
    _unpack_img_zip()''',
'''def _daily_report():
    """v19: сводка за сутки админу — конвейер, площадки, тренды, темы."""
    try:
        prods = _products()
        sites = _sc_load("sites", {})
        placements = _sc_load("placements", {})
        today = time.strftime("%d.%m.%Y")
        ok24 = sum(1 for dd in placements.values() for pl in dd.values()
                   if pl.get("ok") and pl.get("date") == today)
        fail24 = sum(1 for dd in placements.values() for pl in dd.values()
                     if not pl.get("ok") and pl.get("date") == today)
        ready = sum(1 for st in sites.values()
                    if st.get("status") in ("ready", "needs_reg"))
        cfg = _scfg()
        lines = [f"#relay> 📊 ИТОГИ СУТОК {today}",
                 f"📦 товаров готово: {len(prods) if prods else 0}",
                 f"📣 публикаций сегодня: {ok24} ок / {fail24} неуспешных",
                 f"🌐 площадок в работе: {ready} из {len(sites)}",
                 "🤖 автопилот: " + (
                     f"ВКЛ (СКАУТ {cfg.get('auto_scout_h')} ч · "
                     f"РЕКЛАМЩИК {cfg.get('auto_adv_h')} ч · ТРЕНДЫ 6 ч)"
                     if cfg.get("auto") else "ВЫКЛ — включить: #relay AUTO ON")]
        tr = _sc_load("trends_raw", {})
        if tr.get("items") and str(tr.get("date", "")).startswith(today[:6]):
            lines.append(f"🔭 трендов собрано: {len(tr['items'])} ({tr.get('date')})")
        try:
            import db as D
            nnew = len(D.opportunities(status="new"))
            if nnew:
                lines.append(f"🏭 тем в очереди Фабрики: {nnew} — запуск: #relay MAKE 2")
        except Exception:
            pass
        _send("\\n".join(lines))
    except Exception as e:
        _sc_log("суточный отчёт не удался: " + str(e)[:120])


def start():
    _unpack_img_zip()'''))

# ---------- применяем ----------
for i, (old, new) in enumerate(reps, 1):
    c = src.count(old)
    assert c == 1, f"анкор R{i} найден {c} раз (нужно 1)"
    src = src.replace(old, new)

open(SRC, "w", encoding="utf-8").write(src)
py_compile.compile(SRC, doraise=True)

with zipfile.ZipFile(ZIP, "w", zipfile.ZIP_DEFLATED) as zf:
    zf.write(SRC, "app/relay_standalone.py")
    zf.writestr("ИНСТРУКЦИЯ-v19.txt", INSTR)
print(f"v19 собран: {len(reps)} правок, {os.path.getsize(ZIP)} байт → {ZIP}")
