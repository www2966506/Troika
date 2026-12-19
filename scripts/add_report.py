# -*- coding: utf-8 -*-
"""Патч релея: команда REPORT (полный отчёт публикаций и ресурсов) + строка в help."""
P = "/tmp/v1942/app/relay_standalone.py"
t = open(P, encoding="utf-8").read()

FN = '''

def _report_text():
    """v19.4.4: ПОЛНЫЙ отчёт — где опубликовано, где не прошло, что молчит,
    какие ресурсы найдены Скаутом и в каком они состоянии."""
    cfg = _scfg()
    sites = _sc_load("sites", {})
    placements = _sc_load("placements", {})
    accounts = _sc_load("accounts", {})
    lines = ["#relay> 📊 ПОЛНЫЙ ОТЧЁТ " + time.strftime("%d.%m.%Y %H:%M")]

    # VK
    lines.append("— VK —")
    try:
        g = _vk_call("groups.getById", group_id=VK_GROUP_ID, fields="members_count,status")
        gi = (g.get("groups") or [{}])[0] if isinstance(g, dict) else {}
        lines.append(f"Клуб club{VK_GROUP_ID}: участников {gi.get('members_count', '?')}; "
                     f"статус: «{(gi.get('status') or 'пусто')[:50]}»")
    except Exception as e:
        lines.append("Клуб: недоступен (" + str(e)[:60] + ")")
    lines.append("Ключ VK: " + ("есть ✅" if _vk_token() else "НЕТ ❌ — #relay VKSET"))
    try:
        vk_on = "✅" if (shop_ai._threads_started.get("vk") and not shop_ai._stop.get("vk")) else "❌"
        tg_on = "✅" if (shop_ai._threads_started.get("tg2") and not shop_ai._stop.get("tg2")) else "❌"
        lines.append(f"ИИ-консультанты: VK-личка {vk_on} · TG-бот {tg_on} "
                     "(SHOPAI — запустить, SHOPSTOP — остановить)")
    except Exception:
        lines.append("ИИ-консультанты: модуль shop_ai не загружен")
    lines.append("Токены: канал TG " + ("есть" if os.path.exists(os.path.join(WORK, "tg_token")) else "НЕТ") +
                 " · консультант TG " + ("есть" if os.path.exists(os.path.join(WORK, "tg_token2")) else "НЕТ"))

    # Сайт — живая проверка
    lines.append("— САЙТ x99999.ru (живая проверка) —")
    tok_site = _uapi_token() or getattr(shop_ai, "UAPI_DEFAULT_TOKEN", "")
    for mod in ("board", "load", "dir"):
        try:
            ents = shop_ai._uapi_req(shop_ai.BASE, tok_site, "GET", "/" + mod)
            lst = ents if isinstance(ents, list) else ents.get("entries") or []
            lines.append(f"{mod}: {len(lst)} записей ✅")
        except Exception as e:
            lines.append(f"{mod}: МОЛЧИТ ❌ ({str(e)[:70]})")

    # Публикации на площадках
    rows = []
    for dom, items in placements.items():
        for num, it in items.items():
            rows.append((str(it.get("date") or ""), dom, num, it))
    rows.sort(key=lambda r: r[0], reverse=True)
    ok_pl = sum(1 for _, _, _, it in rows if it.get("ok"))
    lines.append(f"— ПЛОЩАДКИ: публикации — успешно {ok_pl} из {len(rows)} —")
    for date, dom, num, it in rows[:6]:
        if it.get("ok"):
            lines.append(f"✅ {dom} №{num} ({date}) {(it.get('url') or '-')[:60]}")
        else:
            lines.append(f"💀 {dom} №{num} ({date}) — {(it.get('err') or '-')[:60]}")
    if not rows:
        lines.append("Пока пусто — запустите #relay ADV (или автопилот AUTO ON)")

    # Реестр ресурсов Скаута
    lines.append(f"— РЕСУРСЫ СКАУТА: найдено {len(sites)}, аккаунтов {len(accounts)} —")
    if sites:
        by = {}
        for d, st in sites.items():
            by.setdefault(st.get("status", "?"), []).append(d)
        names = {"ready": "✅ готовы к размещению", "new": "🆕 найдены недавно",
                 "needs_reg": "🔑 нужна регистрация", "needs_email": "📧 ждут письма с почты",
                 "captcha": "🧩 капча (в разработке)", "reg_fail": "⚠️ регистрация не удалась",
                 "no_form": "🚫 форма не найдена", "unclear": "❓ не похожи на доску",
                 "dead": "💀 мёртвые", "skip": "⛔ стоп-лист"}
        order = ["ready", "new", "needs_reg", "needs_email", "captcha", "reg_fail",
                 "no_form", "unclear", "dead", "skip"]
        lines.append(" · ".join(f"{names.get(st, st)}: {len(by[st])}" for st in order if st in by))

    # Общее состояние
    c = _counters()
    lines.append(f"— СОСТОЯНИЕ — публикаций сегодня: {c.get('total', 0)} "
                 f"(лимиты {cfg['per_site_day']}/сайт, {cfg['total_day']}/день); "
                 f"автопилот: {'ВКЛ' if cfg.get('auto') else 'ВЫКЛ'}; "
                 f"замок: {'ЗАНЯТ' if _lock.locked() else 'свободен'}")
    lines.append(f"Фото-пакет: {_images_count()} шт. · tasks.json: "
                 f"{'есть' if os.path.exists(os.path.join(WORK, 'tasks.json')) else 'НЕТ'} · "
                 f"сайт (локально): {_site_counts()}")
    log = os.path.join(SC_DIR, "scout_log.txt")
    if os.path.exists(log):
        tail = open(log, encoding="utf-8").read().strip().split("\\n")[-2:]
        lines.append("Журнал: " + " | ".join(tail))
    lines.append("Детали: #relay SITES · PLACED · STATE · VKSTATUS")
    return "\\n".join(lines)

'''
anchor_fn = "# ---------------- цикл и автопилот ----------------"
assert anchor_fn in t, "якорь функции не найден"
t = t.replace(anchor_fn, FN + anchor_fn, 1)

anchor_cmd = '''    elif cmd == "status":
        try:
            _send(_state_report())
        except Exception:
            pass
'''
new_cmd = anchor_cmd + '''    elif cmd == "report":
        try:
            _send(_report_text())
        except Exception as e:
            _send(f"#relay> ошибка отчёта: {str(e)[:160]}")
'''
assert anchor_cmd in t, "якорь команды не найден"
t = t.replace(anchor_cmd, new_cmd, 1)

anchor_help = '"STATE — полный статус\\n"'
assert anchor_help in t, "якорь help не найден"
t = t.replace(anchor_help, '"STATE — полный статус\\n"\n            "REPORT — ПОЛНЫЙ отчёт: VK, сайт, консультанты, площадки, публикации\\n"', 1)

open(P, "w", encoding="utf-8").write(t)
print("патч применён: _report_text + dispatch report + help")
