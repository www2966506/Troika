#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Сборка патча v16:
1) Вся техпереписка релея -> в личку админа (admin_chat_id из БД), канал магазина молчит.
2) Личные команды #relay боту (@www5xxx_mk_bot) -> релей (мост в tgbot).
3) VK-ссылки (группа + канал VK) в шаблоны объявлений.
4) VERIFY v16: проверка фото, ссылок (бот/MAX/VK) и SEO-title, одним сообщением.
Результат: /home/z/my-project/download/relay_v16.zip
"""
import os, shutil, zipfile

SRC = "/home/z/my-project/scripts/v15_build/app"
DST = "/home/z/my-project/scripts/v16_build/app"
ZIP = "/home/z/my-project/download/relay_v16.zip"

os.makedirs(DST, exist_ok=True)
shutil.copy(os.path.join(SRC, "relay_standalone.py"), os.path.join(DST, "relay_standalone.py"))
shutil.copy(os.path.join(SRC, "tgbot.py"), os.path.join(DST, "tgbot.py"))

rep_relay = []

# --- R1: _send -> личка админа ---
rep_relay.append((
'''def _send(text):
    """Отправка в канал; при любом сбое (сеть/HTTP/429) — в очередь."""
    ok, _err = _tg_post("sendMessage", {"chat_id": CHANNEL, "text": text[:3900]})
    if ok:
        return True''',
'''def _admin_chat():
    """v16: ID админа (пульт) из БД — вся техпереписка релея идёт в личку,
    канал магазина остаётся только для продуктовых постов."""
    try:
        d = _db()
        v = d.get_setting("admin_chat_id") if d else None
        return int(v) if v else None
    except Exception:
        return None


def _send(text):
    """Отправка техпереписки: личка админа; при сбое — канал; при полном сбое — очередь."""
    chat = _admin_chat() or CHANNEL
    ok, _err = _tg_post("sendMessage", {"chat_id": chat, "text": text[:3900]})
    if not ok and chat != CHANNEL:
        ok, _err = _tg_post("sendMessage", {"chat_id": CHANNEL, "text": text[:3900]})
    if ok:
        return True'''))

# --- R2: константы VK ---
rep_relay.append((
'''MAX_URL = "https://max.ru/join/XAKkUYvdFyb1VR7u7LEcqLEmrFtEmVt7AfUa-_izNhs"
MAX_NAME = "«Полезные гайды | Тройка»"''',
'''MAX_URL = "https://max.ru/join/XAKkUYvdFyb1VR7u7LEcqLEmrFtEmVt7AfUa-_izNhs"
MAX_NAME = "«Полезные гайды | Тройка»"
VK_URL = "https://vk.ru/club243065024"
VK_CHANNEL_URL = "https://vk.ru/im/channels/-243145473"'''))

# --- R3: VK в полном шаблоне объявления ---
rep_relay.append((
'''        f"<p>🛒 <strong>Все гайды магазина:</strong> <a href=\\"{BOT_SHOP}\\">страница магазина «Тройка»</a><br>"
        f"📢 <strong>Канал с новинками:</strong> <a href=\\"{MAX_URL}\\">{MAX_NAME}</a> (MAX)</p>"
    )''',
'''        f"<p>🛒 <strong>Все гайды магазина:</strong> <a href=\\"{BOT_SHOP}\\">страница магазина «Тройка»</a><br>"
        f"📢 <strong>Канал с новинками:</strong> <a href=\\"{MAX_URL}\\">{MAX_NAME}</a> (MAX)<br>"
        f"👥 <strong>Мы во ВКонтакте:</strong> <a href=\\"{VK_URL}\\">группа «Тройки»</a> • "
        f"<a href=\\"{VK_CHANNEL_URL}\\">VK-канал новинок</a></p>"
    )'''))

# --- R4: VK в кратком описании (dir) ---
rep_relay.append((
'''        f"<p>📲 Получить: <a href=\\"{deep}\\">страница продукта в боте «Тройки»</a><br>"
        f"🛒 Все гайды: <a href=\\"{BOT_SHOP}\\">магазин «Тройка»</a><br>"
        f"📢 Канал новинок: <a href=\\"{MAX_URL}\\">{MAX_NAME}</a> (MAX)</p>"
    )''',
'''        f"<p>📲 Получить: <a href=\\"{deep}\\">страница продукта в боте «Тройки»</a><br>"
        f"🛒 Все гайды: <a href=\\"{BOT_SHOP}\\">магазин «Тройка»</a><br>"
        f"📢 Канал новинок: <a href=\\"{MAX_URL}\\">{MAX_NAME}</a> (MAX)<br>"
        f"👥 ВКонтакте: <a href=\\"{VK_URL}\\">группа «Тройки»</a> • "
        f"<a href=\\"{VK_CHANNEL_URL}\\">VK-канал новинок</a></p>"
    )'''))

# --- R5: VERIFY v16 ---
OLD_VERIFY = '''def _verify():
    with _lock:
        rp = os.path.join(WORK, "results.json")
        if not os.path.exists(rp):
            _send("#relay> нет результатов")
            return
        results = json.load(open(rp, encoding="utf-8"))
        lines = []
        for section, items in results.items():
            okc = 0
            for num, res in sorted(items.items(), key=lambda kv: int(kv[0])):
                url = res.get("url")
                if not url:
                    lines.append(f"[{section}] №{num}: нет URL (ошибка при создании)")
                    continue
                if not url.startswith("http"):
                    url = BASE + url
                try:
                    r = requests.get(url, timeout=40, headers=UA)
                    hh = r.text
                    has_link = f"t.me/www5xxx_mk_75_bot?start=buy_{num}" in hh
                    flag = "OK" if (r.status_code == 200 and has_link) else "ПРОБЛЕМА"
                    okc += flag == "OK"
                    lines.append(f"[{section}] №{num}: {flag} HTTP {r.status_code} "
                                 f"ссылка={'есть' if has_link else 'НЕТ'}")
                except Exception as e:
                    lines.append(f"[{section}] №{num}: недоступен {str(e)[:70]}")
            lines.insert(0, f"=== {section}: чисто {okc}/{len(items)}")
        for i in range(0, len(lines), 50):
            _send("\\n".join(lines[i:i + 50]))'''

NEW_VERIFY = '''def _verify():
    """v16: глубокая проверка страниц — HTTP, фото, ссылки (бот/MAX/VK), SEO-title.
    Одно компактное сообщение: чистые товары не перечисляем, только проблемы."""
    with _lock:
        rp = os.path.join(WORK, "results.json")
        if not os.path.exists(rp):
            _send("#relay> нет результатов")
            return
        results = json.load(open(rp, encoding="utf-8"))
        tasks = {}
        try:
            for t in json.load(open(os.path.join(WORK, "tasks.json"), encoding="utf-8")):
                tasks[str(t.get("id"))] = str(t.get("title") or "")
        except Exception:
            pass
        lines, tot, okc = [], 0, 0
        sec_stat = {}
        for section, items in results.items():
            sok = 0
            for num, res in sorted(items.items(), key=lambda kv: int(kv[0])):
                tot += 1
                url = res.get("url")
                if not url:
                    lines.append(f"[{section}] №{num}: ✖ не создался (нет URL)")
                    continue
                if not url.startswith("http"):
                    url = BASE + url
                try:
                    r = requests.get(url, timeout=40, headers=UA)
                    hh = r.text
                    low = hh.lower()
                    miss = []
                    if r.status_code != 200:
                        miss.append(f"HTTP {r.status_code}")
                    if "<img" not in low:
                        miss.append("фото")
                    if f"t.me/www5xxx_mk_75_bot?start=buy_{num}" not in hh:
                        miss.append("ссылка-бот")
                    if "max.ru/join" not in low:
                        miss.append("MAX")
                    if "vk.ru/club243065024" not in low and "vk.com/club243065024" not in low:
                        miss.append("VK")
                    ttl0 = ""
                    m = re.findall(r"<title[^>]*>(.*?)</title>", hh, re.I | re.S)
                    if m:
                        ttl0 = re.sub(r"\\s+", " ", m[0]).strip().lower()
                    t18 = tasks.get(str(num), "")[:18].strip().lower()
                    if t18 and t18 not in ttl0:
                        miss.append("SEO-title")
                    if miss:
                        lines.append(f"[{section}] №{num}: ⚠ нет → " + ", ".join(miss))
                    else:
                        okc += 1
                        sok += 1
                except Exception as e:
                    lines.append(f"[{section}] №{num}: ✖ недоступен {str(e)[:60]}")
            sec_stat[section] = f"{sok}/{len(items)}"
        head = ("✅ VERIFY: чисто " + str(okc) + "/" + str(tot) + " (" +
                ", ".join(k + " " + v for k, v in sec_stat.items()) + ")")
        msg = head if not lines else head + "\\n" + "\\n".join(lines)
        for i in range(0, len(msg), 3800):
            _send(msg[i:i + 3800])'''

rep_relay.append((OLD_VERIFY, NEW_VERIFY))

# --- R6: пометка в help ---
rep_relay.append((
'''  #relay SITEPROBE            — диагностика входа на сайт (что видит бот)''',
'''  #relay SITEPROBE            — диагностика входа на сайт (ответ в личку админа)
  (v16: вся техпереписка релея — в личку админа; канал магазина молчит)'''))

rep_tgbot = []

# --- T1: личные команды #relay -> релей ---
rep_tgbot.append((
'''    parts = text.split(maxsplit=1)
    cmd = parts[0].lower().split("@")[0]
    arg = parts[1].strip() if len(parts) > 1 else ""

    if text.startswith("/start pay_"):''',
'''    # v16: команды #relay из лички админа -> релей (мост)
    if text.startswith("#relay"):
        try:
            import relay_standalone
            relay_standalone._proc_channel_post(0, text, None)
        except Exception as e:  # noqa: BLE001 — команда не должна валить пульт
            db.log(AGENT, f"Ошибка личной команды релею: {str(e)[:160]}", "warn")
        return

    parts = text.split(maxsplit=1)
    cmd = parts[0].lower().split("@")[0]
    arg = parts[1].strip() if len(parts) > 1 else ""

    if text.startswith("/start pay_"):'''))


INSTR = '''ПАТЧ v16 — установка (2 минуты)
================================
Что делает:
1. Вся техническая переписка релея (RUN, VERIFY, капчи, диагностика) идёт
   В ЛИЧКУ АДМИНА (пульт — бот @www5xxx_mk_bot). Канал магазина больше
   технический спам не получает — только продуктовые посты.
2. Команды #relay теперь можно слать И в личку бота, И в канал (как раньше).
3. В шаблоны объявлений добавлены ссылки VK (группа + VK-канал).
4. VERIFY стал глубоким: проверяет на каждой странице фото, живые ссылки
   (бот/MAX/VK) и SEO-title, и присылает ОДНО компактное сообщение.

Установка:
1. Открой zip, внутри папка app/ с двумя файлами:
   relay_standalone.py и tgbot.py
2. В панели bot-hosting: Файлы -> app/ -> замени оба файла содержимым из zip.
3. Перезапусти приложение (как обычно).
4. Проверка: отправь боту в ЛИЧКУ сообщение "#relay PING" —
   ответ должен прийти тебе в личку, а не в канал.

Дальше (после установки):
- #relay SITEPROBE  — диагностика входа (ответ в личку; перешли результат напарнику)
- #relay RUN        — публикация board+load под админом, без капч
- #relay VERIFY     — глубокая проверка страниц
'''

def apply(path, reps, name):
    src = open(path, encoding="utf-8").read()
    for i, (old, new) in enumerate(reps):
        n = src.count(old)
        if n != 1:
            raise SystemExit(f"[{name}] замена {i+1}: найдено {n} вхождений (нужно 1) — стоп")
        src = src.replace(old, new)
    open(path, "w", encoding="utf-8").write(src)
    print(f"[{name}] ok, {len(reps)} замен")

import py_compile
r = os.path.join(DST, "relay_standalone.py")
t = os.path.join(DST, "tgbot.py")
apply(r, rep_relay, "relay")
apply(t, rep_tgbot, "tgbot")
py_compile.compile(r, doraise=True)
py_compile.compile(t, doraise=True)
print("синтаксис обоих файлов: OK")

os.makedirs(os.path.dirname(ZIP), exist_ok=True)
if os.path.exists(ZIP):
    os.remove(ZIP)
with zipfile.ZipFile(ZIP, "w", zipfile.ZIP_DEFLATED) as z:
    z.write(r, "app/relay_standalone.py")
    z.write(t, "app/tgbot.py")
    z.writestr("ИНСТРУКЦИЯ-v16.txt", INSTR)
print("zip:", ZIP, os.path.getsize(ZIP), "байт")
