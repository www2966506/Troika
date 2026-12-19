#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""v19.1 — VK-работник (ежедневные посты новинок на стену club243065024):
- автопилот: раз в auto_vk_h часов (по умолчанию 12) публикует auto_vk_n (2)
  ещё не публиковавшихся продуктов на стену VK (дедупликация vk_results.json);
- команда #relay VKDAILY [часы] [штук] — настройка/выключение;
- косметика: PONG теперь честно говорит v19.1.
"""
import os, zipfile, py_compile

SRC = "/home/z/my-project/scripts/v17_build/relay_standalone.py"
ZIP = "/home/z/my-project/download/relay_v19_1.zip"
INSTR = """v19.1 (поверх v19) — «VK-работник»:

НОВОЕ:
- VK-работник: раз в 12 ч сам публикует 2 новинки на стену
  https://vk.ru/club243065024 (SEO-текст, фото, ссылка на бот).
  Дедупликация: то, что уже на стене, повторно не выходит.
- Команда: #relay VKDAILY [часы] [штук]  (пример: #relay VKDAILY 12 2;
  #relay VKDAILY 0 — выключить; без аргументов — показать статус).
- PONG теперь показывает v19.1.

УСТАНОВКА: панель bot-hosting.net → проект troika → файлы → заменить
app/relay_standalone.py содержимым архива → Рестарт → #relay PING.

ПОСЛЕ УСТАНОВКИ (один раз):
1) #relay VKSET <новый VK-ключ сообщества>  (свежий ключ выдан 05.12)
2) #relay DUMP — бот пришлёт tasks.json/results.json в личку
   (файлы перслать агенту для полной публикации каталога).
3) #relay VKRUN — ручной запуск публикации ВСЕХ новинок сразу (без ожидания).

Автопилот: SCOUT 4 ч · ADV 2 ч · TRENDS 6 ч · VK-работник 12 ч · отчёт 20:05.
"""

src = open(SRC, encoding="utf-8").read()
reps = []

# ---------- R1: таймеры автопилота ----------
reps.append((
'''_auto = {"scout": 0.0, "adv": 0.0, "trends": 0.0,
         "poll_errs": 0, "day": ""}   # время последних автозапусков (v19 + watchdog)''',
'''_auto = {"scout": 0.0, "adv": 0.0, "trends": 0.0, "vk": 0.0,
         "poll_errs": 0, "day": ""}   # время последних автозапусков (v19.1 + watchdog)'''))

# ---------- R2: конфиг ----------
reps.append((
'''    "auto_scout_h": 4,      # период разведки в автопилоте (круглосуточный скан интернета)
    "auto_adv_h": 2,        # период размещений в автопилоте''',
'''    "auto_scout_h": 4,      # период разведки в автопилоте (круглосуточный скан интернета)
    "auto_adv_h": 2,        # период размещений в автопилоте
    "auto_vk_h": 12,        # v19.1: период VK-работника (стена club243065024)
    "auto_vk_n": 2,         # v19.1: сколько новинок за цикл VK-работника'''))

# ---------- R3: ветка VK в автопилоте ----------
reps.append((
'''                    # v19: тренды в автопилоте — раз в ~6 ч (не чаще СКАУТа)
                    if now - _auto["trends"] >= max(cfg.get("auto_scout_h", 4), 6) * 3600:
                        _auto["trends"] = now
                        threading.Thread(target=_bg, args=(_trends_cycle,), daemon=True).start()''',
'''                    # v19: тренды в автопилоте — раз в ~6 ч (не чаще СКАУТа)
                    if now - _auto["trends"] >= max(cfg.get("auto_scout_h", 4), 6) * 3600:
                        _auto["trends"] = now
                        threading.Thread(target=_bg, args=(_trends_cycle,), daemon=True).start()
                    # v19.1: VK-работник — новинки на стену сообщества
                    if now - _auto.get("vk", 0.0) >= max(cfg.get("auto_vk_h", 12), 1) * 3600:
                        _auto["vk"] = now
                        threading.Thread(target=_bg, args=(_vk_auto_cycle,), daemon=True).start()'''))

# ---------- R4: функции VK-работника ----------
reps.append((
'''def _cmd_vkstatus():''',
'''def _vk_auto_cycle():
    """v19.1: VK-работник — до auto_vk_n продуктов на стену club243065024.
    Дедупликация по vk_results.json; пауза 65 с между постами."""
    try:
        if not _vk_token():
            return
        tasks = {}
        j = json.load(open(os.path.join(WORK, "tasks.json"), encoding="utf-8"))
        ps = j.get("products") if isinstance(j, dict) else j
        tasks = {int(p["num"]): p for p in ps
                 if str(p.get("num", "")).isdigit()}
        if not tasks:
            return
        vkres = _vk_results()
        todo = [n for n in sorted(tasks)
                if not vkres.get(str(n), {}).get("ok")]
        n_max = max(int(_scfg().get("auto_vk_n", 2)), 1)
        todo = todo[:n_max]
        if not todo:
            return
        posted = 0
        for i, num in enumerate(todo):
            p = tasks[num]
            rdir = (_site_results().get("dir", {}) or {}).get(str(num)) or {}
            text = _vk_post_text(p, rdir.get("url") or "")
            att = _vk_upload_photo(num)
            kw = {"attachments": att} if att else {}
            r = _vk_call("wall.post", owner_id=VK_GROUP, from_group=1,
                         message=text[:15000], **kw)
            if isinstance(r, dict) and r.get("post_id"):
                vkres[str(num)] = {"ok": 1, "post_id": r["post_id"],
                                   "att": att or ""}
                posted += 1
            else:
                vkres[str(num)] = {"ok": 0, "err": str(r)[:150]}
            _vk_results_save(vkres)
            if i + 1 < len(todo):
                time.sleep(65)
        if posted:
            total = sum(1 for v in vkres.values()
                        if isinstance(v, dict) and v.get("ok"))
            _send("#relay> 📣 VK-работник: опубликовано " + str(posted) +
                  " новинок в https://vk.ru/club243065024 (всего на стене: " +
                  str(total) + "). Настройка: #relay VKDAILY часы штук")
    except Exception as e:
        _sc_log("vk_auto_cycle: " + str(e)[:120])


def _cmd_vkdaily(rest):
    """v19.1: #relay VKDAILY [часы] [штук] — VK-работник."""
    p = rest.split()
    cfg = _scfg()
    try:
        if p:
            cfg["auto_vk_h"] = max(int(p[0]), 0)
            if len(p) >= 2:
                cfg["auto_vk_n"] = min(max(int(p[1]), 1), 10)
            _sc_save("config", cfg)
    except Exception:
        pass
    h, n = cfg.get("auto_vk_h", 12), cfg.get("auto_vk_n", 2)
    if h <= 0:
        _send("#relay> VK-работник: ВЫКЛЮЧЕН (включить: #relay VKDAILY 12 2)")
    else:
        _send(f"#relay> VK-работник: {n} новинок раз в {h} ч на стену "
              f"club{VK_GROUP_ID} (дедупликация по vk_results). "
              f"Все сразу: #relay VKRUN")


def _cmd_vkstatus():'''))

# ---------- R5: диспетчер команд ----------
reps.append((
'''    elif cmd == "status":
        try:
            _send(_state_report())''',
'''    elif cmd == "vkdaily":
        _cmd_vkdaily(rest)
    elif cmd == "status":
        try:
            _send(_state_report())'''))

# ---------- R6: косметика PONG ----------
reps.append((
'''_send(f"#relay> PONG 🟢 {time.strftime('%H:%M:%S')} · v3.8 отправка через бот-пульт (fallback — свой токен) "''',
'''_send(f"#relay> PONG 🟢 {time.strftime('%H:%M:%S')} · v19.1 VK-работник · отправка через бот-пульт (fallback — свой токен) "'''))

# ---------- R7: HELP ----------
reps.append((
'''  #relay AUTO ON|OFF          — автопилот: SCOUT раз в 4 ч, ADV раз в 2 ч
  #relay HELP                 — список команд''',
'''  #relay AUTO ON|OFF          — автопилот: SCOUT раз в 4 ч, ADV раз в 2 ч
  #relay VKDAILY [ч] [шт]     — v19.1: VK-работник, новинки на стену VK (12 2)
  #relay HELP                 — список команд'''))

# ---------- R8: суточный отчёт — строка VK ----------
reps.append((
'''                     f"ВКЛ (СКАУТ {cfg.get('auto_scout_h')} ч · "
                     f"РЕКЛАМЩИК {cfg.get('auto_adv_h')} ч · ТРЕНДЫ 6 ч)"''',
'''                     f"ВКЛ (СКАУТ {cfg.get('auto_scout_h')} ч · "
                     f"РЕКЛАМЩИК {cfg.get('auto_adv_h')} ч · ТРЕНДЫ 6 ч · "
                     f"VK {cfg.get('auto_vk_h', 12)} ч)"'''))

for i, (old, new) in enumerate(reps, 1):
    c = src.count(old)
    assert c == 1, f"анкор R{i} найден {c} раз (нужно 1)"
    src = src.replace(old, new)

open(SRC, "w", encoding="utf-8").write(src)
py_compile.compile(SRC, doraise=True)

with zipfile.ZipFile(ZIP, "w", zipfile.ZIP_DEFLATED) as zf:
    zf.write(SRC, "app/relay_standalone.py")
    zf.writestr("ИНСТРУКЦИЯ-v19.1.txt", INSTR)
print(f"v19.1 собран: {len(reps)} правок, {os.path.getsize(ZIP)} байт → {ZIP}")
