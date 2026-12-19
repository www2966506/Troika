# -*- coding: utf-8 -*-
"""ТРОЙКА · Автономный релей публикаций v2.0 — конвейер РЕКЛАМЩИКА внутри программы.

Конвейер: СКАУТ → ВЕРИФИКАТОР → ФАБРИКА → РЕКЛАМЩИК → АДМИНИСТРАТОР
  СКАУТ       — УНИВЕРСАЛЬНЫЙ: сканирует поисковики (Bing/Mojeek/Mail.ru/Яндекс/
                DDG-lite/Yahoo — перебирает, пока не наберёт кандидатов) и каталог
                досок doski.ru; берёт в работу ЛЮБЫЕ сайты, где можно публиковать
                объявления (доски, каталоги, порталы — как x99999.ru), а не только
                специализированные доски. Ведёт реестр площадок.
  ВЕРИФИКАТОР — заходит на каждый найденный сайт, ищет форму «добавить объявление»,
                определяет движок (uCoz/Osclass/WordPress/Joomla/DLE), проверяет
                разрешены ли ссылки и есть ли капча.
  ФАБРИКА     — собирает уникальный текст объявления под каждую пару «сайт×товар»
                из реальных полей tasks.json (заголовок/крючок/текст/цена/ссылка).
  РЕКЛАМЩИК   — регистрируется на площадке (если можно без подтверждения почты),
                заполняет форму объявления, прикрепляет фото gaid_NN.jpg (multipart),
                публикует и запоминает URL объявления.
  АДМИНИСТРАТОР — лимиты на день, стоп-лист, капчи выносит админу (никогда не
                обходятся), отчёты в канал, автопилот по расписанию.

Команды канала (пишутся в канал продаж, начинаются с "#relay "):
  #relay PING                 — проверка связи (ответ "#relay> PONG")
  #relay NETTEST              — доступность сайта с этого сервера
  #relay T64 <n>/<всего> <куски-base64> — приём tasks.json частями
  #relay IMG <num>            — (в подписи фото) принять фото товара №num
  #relay RUN [board|load|dir] [от] [до] — разместить товары на x99999.ru (готовое пропускается)
  #relay APISET <токен>       — v17: ключ uAPI (Сайт -> uAPI) -> публикация без входа/капч
  #relay APISTATUS            — v17: проверка API-эндпоинтов
  #relay DUMP                 — v17: выслать tasks.json/results.json в личку
  #relay VERIFY               — проверить размещённые страницы x99999.ru (как в v1)
  #relay SITESTATUS           — сколько товаров на сайте в board/load/dir
  #relay SITEPROBE            — диагностика входа на сайт (ответ в личку админа)
  (v16: вся техпереписка релея — в личку админа; канал магазина молчит)
  #relay COOKIE …            — v16.2: куки из браузера → вход без пароля
  #relay AUTH логин|пароль   — v16.2: записать пары входа (site_auth.json)
  #relay CODE <что> <код>     — ответ на капчу: <что> = board/load/dir ИЛИ dom:<домен>
  #relay STOP                 — остановить текущую задачу
  --- новые v2 ---
  #relay SCOUT                — цикл разведки: поисковики → новые площадки → проверка
  #relay TRENDS               — v19: тренды России → темы для Фабрики (MAKE подхватит)
  #relay SITES                — реестр площадок со статусами
  #relay FACTORY              — показать образцы сгенерированных текстов (3 шт.)
  #relay GOODS               — список товаров из tasks.json (номера и названия)
  #relay ADV [от] [до]        — цикл рекламщика на готовых площадках
  #relay ADVONE <домен> <№>   — пробное размещение одного товара на одной площадке
  #relay ADDSITE <url> …     — добавить доску(и) в реестр вручную и проверить (до 5)
  #relay STATE                — полный статус: площадки, аккаунты, лимиты, итоги
  #relay LIMIT <на_сайт> <всего> — лимиты публикаций в день
  #relay LIMITPRD <n>        — сколько гайдов в день делает автопилот фабрики
  #relay EMAIL <адрес>       — почта для регистраций (dot-alias под каждый домен)
  #relay PHONE <номер>       — телефон для полей «телефон» на досках (по умолчанию задан)
  #relay SKIP <домен>         — добавить домен в стоп-лист (никогда не трогаем)
  #relay ALLOW <домен>        — убрать из стоп-листа и вернуть в работу
  #relay AUTO ON|OFF          — автопилот: SCOUT раз в 4 ч, ADV раз в 2 ч
  #relay VKDAILY [ч] [шт]     — v19.1: VK-работник, новинки на стену VK (12 2)
  #relay VKPAGE               — v19.2: оформить VK-сообщество и заполнить Маркет
  #relay HELP                 — список команд

Безопасность: капчи не обходятся никогда; лимиты публикаций по умолчанию 2/сайт
в день и 12/день всего; паузы между публикациями 20–40 с; реклама только
собственных товаров магазина, тексты честные (из tasks.json).
"""
import base64
import hashlib
import html as htmllib
import json
import os
import random
import re
import threading
import time
import traceback
import urllib.parse
import zipfile

import requests

TOKEN = "ТОКЕН-ТЕЛЕГРАМ-БОТА-СКРЫТ"
CHANNEL = "@poleznye_gaidy"
_OUTBOX = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                       "..", "relay_work", "outbox.json")
_outbox_lock = threading.Lock()
_poll_busy = threading.Lock()
_post_lock = threading.Lock()   # v15: команды приходят и из tgbot, и из скрейпа — нужен мьютекс
BASE = "https://x99999.ru"
SITE_USER = "z6857392"
SITE_PASS = "UcQ18KHn6a"
WORK = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "relay_work")
os.makedirs(WORK, exist_ok=True)

_lock = threading.Lock()
_abort = threading.Event()
_code_wait = {}      # section|dom:domain -> threading.Event
_codes = {}          # section|dom:domain -> код капчи
_t64_parts = {}      # n/total -> список частей
_last_id = 0
_auto = {"scout": 0.0, "adv": 0.0, "trends": 0.0, "vk": 0.0,
         "poll_errs": 0, "day": ""}   # время последних автозапусков (v19.1 + watchdog)
UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/126.0",
      "Accept-Language": "ru-RU,ru;q=0.9",
      "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8"}


# ---------------- отправка в канал ----------------
def _tg_post(method, payload):
    """POST к Bot API с проверкой тела; возвращает (ok, error_code).
    Токен отправки берём из БД (бот-пульт) — у него живая исходящая связь;
    при сбое пробуем собственный TOKEN. Вход (getUpdates) остаётся на своём
    токене, поэтому конфликтов двух потребителей нет."""
    toks = []
    try:
        d = _db()
        t = d.get_setting("tg_bot_token") if d else None
        if t:
            toks.append(t)
    except Exception:
        pass
    if TOKEN not in toks:
        toks.append(TOKEN)
    err = None
    for t in toks:
        try:
            r = requests.post(f"https://api.telegram.org/bot{t}/{method}",
                              json=payload, timeout=25)
            d2 = r.json()
            if d2.get("ok"):
                return True, None
            err = d2.get("error_code")
        except Exception:
            err = None
    return False, err


def _admin_chat():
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
        return True
    try:
        with _outbox_lock:
            ob = _outbox_load()
            ob.append([time.strftime("%H:%M:%S"), text[:2000]])
            open(_OUTBOX, "w", encoding="utf-8").write(
                json.dumps(ob[-40:], ensure_ascii=False))
    except Exception:
        pass
    return False


def _outbox_load():
    try:
        return json.load(open(_OUTBOX, encoding="utf-8"))
    except Exception:
        return []


def _flush_outbox():
    """Повторная отправка недоставленных сообщений (вызывается из _loop)."""
    try:
        with _outbox_lock:
            ob = _outbox_load()
            if not ob:
                return
            rest = []
            sent_any = False
            for item in ob[-20:]:
                ts, txt = item
                ok, _err = _tg_post("sendMessage",
                                    {"chat_id": CHANNEL, "text": txt[:3900]})
                if ok:
                    sent_any = True
                else:
                    rest.append(item)
            if sent_any or len(rest) != len(ob):
                open(_OUTBOX, "w", encoding="utf-8").write(
                    json.dumps(rest[-40:], ensure_ascii=False))
    except Exception:
        pass



def _send_photo(path, caption=""):
    """v17: фото и капчи — сначала в ЛИЧКУ админа (техпереписка только там),
    при сбое — канал."""
    chat = _admin_chat() or CHANNEL
    try:
        with open(path, "rb") as f:
            r = requests.post(f"https://api.telegram.org/bot{TOKEN}/sendPhoto",
                              data={"chat_id": chat, "caption": caption[:900]},
                              files={"photo": (os.path.basename(path), f)}, timeout=120)
            okj = True
            try:
                okj = bool(r.json().get("ok"))
            except Exception:
                okj = False
            if not okj and chat != CHANNEL:
                f.seek(0)
                requests.post(f"https://api.telegram.org/bot{TOKEN}/sendPhoto",
                              data={"chat_id": CHANNEL, "caption": caption[:900]},
                              files={"photo": (os.path.basename(path), f)}, timeout=120)
    except Exception as e:
        _send(f"#relay> фото не ушло: {str(e)[:120]}")


def _send_doc(path, caption=""):
    """v17: файл (tasks.json / results.json) — в личку админа."""
    chat = _admin_chat() or CHANNEL
    try:
        with open(path, "rb") as f:
            requests.post(f"https://api.telegram.org/bot{TOKEN}/sendDocument",
                          data={"chat_id": chat, "caption": caption[:900]},
                          files={"document": (os.path.basename(path), f)}, timeout=180)
    except Exception as e:
        _send(f"#relay> файл не ушёл: {str(e)[:120]}")


# ---------------- чтение канала через t.me/s/ ----------------
def _load_last_id():
    global _last_id
    p = os.path.join(WORK, "last_id.txt")
    if os.path.exists(p):
        try:
            _last_id = int(open(p).read().strip() or 0)
        except Exception:
            _last_id = 0
    if _last_id == 0:
        posts = _fetch_page()
        if posts:
            _last_id = max(i for i, _, _ in posts)
            _save_last_id()


def _save_last_id():
    open(os.path.join(WORK, "last_id.txt"), "w").write(str(_last_id))


def _fetch_page():
    """Возвращает [(msg_id, text, photo_url)] последних постов канала."""
    try:
        r = requests.get(f"https://t.me/s/{CHANNEL.lstrip('@')}", timeout=30, headers=UA)
        raw = r.text
    except Exception:
        return []
    out = []
    pos = [m.start() for m in re.finditer(r'data-post="[^"]*/(\d+)"', raw)]
    for i, p in enumerate(pos):
        end = pos[i + 1] if i + 1 < len(pos) else min(len(raw), p + 12000)
        mid_m = re.match(r'data-post="[^"]*/(\d+)"', raw[p:p + 40])
        mid = int(mid_m.group(1))
        blk = raw[p:end]
        tm = re.search(r'class="tgme_widget_message_text[^"]*"[^>]*>(.*?)</div>', blk, re.S)
        text = ""
        if tm:
            t = re.sub(r"<br\s*/?>", "\n", tm.group(1))
            t = re.sub(r"<[^>]+>", "", t)
            text = htmllib.unescape(t).strip()
        pm = re.search(r"background-image:url\('([^']+)'", blk)
        if not pm:
            pm = re.search(r'<img[^>]*class="tgme_widget_message_photo[^>]*src="([^"]+)"', blk)
        photo = htmllib.unescape(pm.group(1).replace("&amp;", "&")) if pm else ""
        out.append((mid, text, photo))
    return out


def _poll_once():
    """Обработка новых постов: текст-команды + фото с подписями.
    Мьютекс: при нескольких циклах _loop обрабатывает только один."""
    global _last_id
    if not _poll_busy.acquire(False):
        return
    try:
        _poll_once_inner()
    finally:
        _poll_busy.release()


def _poll_once_inner():
    # v15: основной вход команд — через tgbot (_relay_channel_post, опрос 1 с).
    # Скрейп публичной страницы канала остаётся резервным: если tgbot почему-то
    # не передал пост, релей найдёт команду сам. Дедуп по _last_id + _post_lock.
    posts = _fetch_page()
    if not posts:
        return
    for mid, text, photo in sorted(posts):
        if mid <= _last_id:
            continue
        _last_id = mid
        _save_last_id()
        cap_m = re.search(r"#relay IMG (\d+)", text or "")
        if cap_m and photo:
            p = _accept_photo(mid, photo)
            num = cap_m.group(1)
            if p:
                src = os.path.join(WORK, "img", f"photo_{mid}.jpg")
                dst = os.path.join(WORK, "img", f"gaid_{num}.jpg")
                os.replace(src, dst)
                _send(f"#relay> фото для товара №{num} принято ✅")
            continue
        if not text or text.startswith("#relay>"):
            continue
        if text.startswith("#relay "):
            try:
                _handle(text)
            except Exception as e:
                _send(f"#relay> ошибка команды: {str(e)[:160]}")


def _bg(fn, *a):
    """Безопасный запуск задачи: любое падение видно в канале."""
    try:
        fn(*a)
    except Exception:
        ls = traceback.format_exc().strip().splitlines()
        _send(f"#relay> ⚠️ СБОЙ задачи {getattr(fn, '__name__', '?')}: "
              + " | ".join(ls[-2:])[:420])


def _handle(text):
    parts = text.split(maxsplit=1)
    rest = parts[1] if len(parts) > 1 else ""
    head = rest.split(maxsplit=2)
    cmd = head[0].lower() if head else ""

    if cmd == "ping":
        _send(f"#relay> PONG 🟢 {time.strftime('%H:%M:%S')} · v19.3 VK-работник · отправка через бот-пульт (fallback — свой токен) "
              f"(вход команд: tgbot → релей + резервный скрейп канала; доски + сайт x99999.ru)")
    elif cmd == "nettest":
        threading.Thread(target=_bg, args=(_nettest,), daemon=True).start()
    elif cmd == "t64":
        m = re.match(r"(\d+)/(\d+)\s+(\S+)", rest[len("t64"):].strip())
        if not m:
            _send("#relay> формат: #relay T64 <n>/<всего> <данные>")
            return
        n, total, chunk = int(m.group(1)), int(m.group(2)), m.group(3)
        _t64_parts.setdefault(total, {})[n] = chunk
        if len(_t64_parts[total]) == total:
            b64 = "".join(_t64_parts[total][i] for i in range(1, total + 1))
            try:
                data = base64.b64decode(b64)
                open(os.path.join(WORK, "tasks.json"), "wb").write(data)
                tasks = json.loads(data)
                _send(f"#relay> TASKS получены: {len(tasks['products'])} товаров ✅")
            except Exception as e:
                _send(f"#relay> ошибка сборки tasks.json: {str(e)[:150]}")
            _t64_parts.clear()
        else:
            _send(f"#relay> часть {n}/{total} принята")
    elif cmd == "img":
        return  # фото принимаются в _poll_once по подписи сообщения
    elif cmd == "run":
        if _lock.locked():
            _send("#relay> задача уже выполняется")
            return
        threading.Thread(target=_bg, args=(_run, head[1:]), daemon=True).start()
    elif cmd == "verify":
        if _lock.locked():
            _send("#relay> задача уже выполняется")
            return
        threading.Thread(target=_bg, args=(_verify,), daemon=True).start()
    elif cmd == "code":
        p = rest.split()
        if len(p) >= 3:
            sec, code = p[1].lower(), p[2]
            _codes[sec] = code
            ev = _code_wait.get(sec)
            if ev:
                ev.set()
            _send(f"#relay> код для «{sec}» принят")
    elif cmd == "cookie":
        body = rest[len("cookie"):].strip()
        if not body:
            _send("#relay> пришли куки строкой или построчно (имя=значение): "
                  "F12 → Хранилище → Куки → https://x99999.ru → ПКМ → «Копировать всё»")
            return
        kvs = []
        for line in body.splitlines():
            if "=" not in line and "\t" in line:
                cols = line.split("\t")
                if len(cols) >= 2 and cols[0].strip() and cols[1].strip():
                    kvs.append([cols[0].strip(), cols[1].strip()])
                continue
            for kv in line.replace(";", "; ").split(";"):
                kv = kv.strip()
                if "=" in kv:
                    k, v = kv.split("=", 1)
                    k, v = k.strip(), v.strip().strip('"').strip("'")
                    if k and v:
                        kvs.append([k, v])
        if not kvs:
            _send("#relay> не нашёл ни одной пары имя=значение — пришли в виде имя=значение")
            return
        json.dump(kvs, open(os.path.join(WORK, "site_cookies.json"), "w",
                            encoding="utf-8"), ensure_ascii=False)
        _send(f"#relay> ✅ куки сохранены ({len(kvs)} шт), проверяю сессию…")
        threading.Thread(target=_bg, args=(_cookie_probe,), daemon=True).start()
    elif cmd == "auth":
        body = rest[len("auth"):].strip()
        pairs = []
        for tok in body.replace(";", " ").replace(",", " ").split():
            if "|" in tok:
                u, p = tok.split("|", 1)
                if u and p:
                    pairs.append({"user": u.strip(), "pwd": p.strip()})
        if pairs:
            json.dump(pairs, open(os.path.join(WORK, "site_auth.json"), "w",
                                  encoding="utf-8"), ensure_ascii=False)
            _send(f"#relay> ✅ пары входа записаны: {len(pairs)} шт. "
                  f"Проверка: #relay SITEPROBE")
        else:
            _send("#relay> формат: #relay AUTH логин|пароль логин2|пароль2")
    elif cmd == "apiset":
        body = rest[len("apiset"):].strip()
        if not body:
            _send("#relay> формат: #relay APISET <токен> "
                  "(панель: Сайт -> uAPI -> Создать ключ, от имени Аббат)")
            return
        json.dump({"token": body.split()[0],
                   "created": time.strftime("%Y-%m-%d %H:%M")},
                  open(os.path.join(WORK, "uapi_keys.json"), "w", encoding="utf-8"),
                  ensure_ascii=False)
        _send("#relay> ✅ API-токен сохранён, проверяю эндпоинты…")
        threading.Thread(target=_bg, args=(_apiset_probe,), daemon=True).start()
    elif cmd == "apitest":
        threading.Thread(target=_bg, args=(_apitest,), daemon=True).start()
    elif cmd == "apistatus":
        threading.Thread(target=_bg, args=(_apiset_probe,), daemon=True).start()
    elif cmd == "dump":
        for fn in ("tasks.json", "results.json"):
            fp = os.path.join(WORK, fn)
            if os.path.exists(fp):
                _send_doc(fp, "#relay> " + fn)
        _send("#relay> 📤 файлы в личке: tasks.json — карточки товаров, "
              "results.json — статус размещения")
    elif cmd == "maxset":
        body = rest[len("maxset"):].strip()
        if not body:
            _send("#relay> формат: #relay MAXSET <полная ссылка max.ru/join/…>")
            return
        json.dump({"url": body.split()[0],
                   "created": time.strftime("%d.%m.%Y")},
                  open(os.path.join(WORK, "max_url.json"), "w",
                       encoding="utf-8"), ensure_ascii=False)
        _send("#relay> ✅ ссылка MAX сохранена: " + body.split()[0] +
              "\nДалее: #relay FIXLINKS (отчёт) → #relay FIXLINKS GO (правки)")
    elif cmd == "fixlinks":
        body = rest[len("fixlinks"):].strip().upper()
        threading.Thread(target=_bg,
                         args=(lambda: _fixlinks(body == "GO"),),
                         daemon=True).start()
    elif cmd == "sitestatus":
        nums = _site_nums()
        res = _site_results()
        parts, pending = [], []
        for section in ("board", "load", "dir"):
            items = res.get(section, {})
            okc = sum(1 for n in nums if (items.get(str(n)) or {}).get("ok"))
            parts.append(f"{section} {okc}/{len(nums)}")
            pending += [f"№{n}" for n in nums if not (items.get(str(n)) or {}).get("ok")]
        msg = "#relay> 🖥 САЙТ x99999.ru: " + (", ".join(parts) if parts else "нет данных")
        if nums and pending:
            msg += "\nНе размещены: " + ", ".join(pending[:24]) + \
                   (" …" if len(pending) > 24 else "")
        elif nums:
            msg += "\nВсе " + str(3 * len(nums)) + " размещены ✅"
        msg += "\nЗапуск: #relay RUN · проверка страниц: #relay VERIFY"
        _send(msg)
    elif cmd == "siteprobe":
        threading.Thread(target=_bg, args=(_site_probe,), daemon=True).start()
    elif cmd == "stop":
        _abort.set()
        _send("#relay> останавливаю…")
    elif cmd == "logintest":
        threading.Thread(target=_bg, args=(_logintest,), daemon=True).start()
    # ---------- команды v2 ----------
    elif cmd == "help":
        _send(_help_text())
    elif cmd == "scout":
        if _lock.locked():
            _send("#relay> задача уже выполняется")
            return
        threading.Thread(target=_bg, args=(_scout_cycle,), daemon=True).start()
        _send("#relay> 🔭 СКАУТ: запускаю разведку поисковиков…")
    elif cmd == "sites":
        try:
            _send(_sites_report())
        except Exception as e:
            _send(f"#relay> ошибка: {str(e)[:160]}")
    elif cmd == "factory":
        try:
            _send(_factory_preview())
        except Exception as e:
            _send(f"#relay> ошибка: {str(e)[:160]}")
    elif cmd == "adv":
        if _lock.locked():
            _send("#relay> задача уже выполняется")
            return
        args = head[1:]
        threading.Thread(target=_bg, args=(_adv_cycle, args), daemon=True).start()
    elif cmd == "advone":
        p = rest.split()
        if len(p) < 3:
            _send("#relay> формат: #relay ADVONE <домен> <№товара>")
            return
        if _lock.locked():
            _send("#relay> задача уже выполняется")
            return
        threading.Thread(target=_bg, args=(_adv_one, p[1].lower(), int(p[2])), daemon=True).start()
    elif cmd == "addsite":
        p = rest.split()
        urls = [x for x in p[1:6] if "." in x]
        if not urls:
            _send("#relay> формат: #relay ADDSITE <url1> <url2> … (до 5 сайтов за раз)")
            return
        if _lock.locked():
            _send("#relay> задача уже выполняется")
            return
        _send(f"#relay> ✋ принял {len(urls)} адрес(ов), проверяю каждый. "
              f"Промежуточные ответы будут в этом канале; это занимает 2–10 минут.")
        threading.Thread(target=_bg, args=(_add_sites, urls), daemon=True).start()
    elif cmd == "goods":
        _send(_goods_report())
    elif cmd == "state":
        try:
            _send(_state_report())
        except Exception as e:
            _send(f"#relay> ошибка: {str(e)[:160]}")
    elif cmd == "placed":
        try:
            _send(_placed_report())
        except Exception as e:
            _send(f"#relay> ошибка: {str(e)[:160]}")
    elif cmd == "limit":
        p = rest.split()
        if len(p) >= 3 and p[1].isdigit() and p[2].isdigit():
            cfg = _scfg()
            cfg["per_site_day"], cfg["total_day"] = int(p[1]), int(p[2])
            _sc_save("config", cfg)
            _send(f"#relay> лимиты: {cfg['per_site_day']}/сайт в день, {cfg['total_day']}/день всего")
        else:
            _send("#relay> формат: #relay LIMIT <на_сайт> <всего>")
    elif cmd == "limitprd":
        # v14: постоянный дневной лимит производства гайдов (автопилот фабрики)
        p = rest.split()
        if p and p[0].isdigit() and int(p[0]) > 0:
            nlim = int(p[0])
            dlim = _db()
            if dlim:
                dlim.set_setting("daily_product_limit", str(nlim))
                dlim.set_setting("prd_limit_user", str(nlim))
                _send(f"#relay> 🏭 дневной лимит фабрики: {nlim} гайдов/день "
                      f"(сохранён, MAKE делает партию поверх лимита)")
        else:
            _send("#relay> формат: #relay LIMITPRD <сколько_гайдов_в_день>")
    elif cmd == "skip":
        p = rest.split()
        if len(p) >= 2:
            _stoplist_add(p[1].lower())
            _send(f"#relay> домен {p[1].lower()} добавлен в стоп-лист")
    elif cmd == "allow":
        p = rest.split()
        if len(p) >= 2:
            _stoplist_remove(p[1].lower())
            _send(f"#relay> домен {p[1].lower()} убран из стоп-листа")
    elif cmd == "email":
        p = rest.split()
        if len(p) >= 2 and "@" in p[1]:
            cfg = _scfg()
            cfg["email_base"] = p[1].strip()
            _sc_save("config", cfg)
            _send(f"#relay> почта для регистраций: {cfg['email_base']} "
                  f"(метки +домен падают в один инбокс)")
        else:
            _send("#relay> формат: #relay EMAIL <ваш@адрес>")
    elif cmd == "phone":
        p = rest.split()
        if len(p) >= 2 and re.sub(r"\D", "", p[1]):
            cfg = _scfg()
            cfg["ad_phone"] = p[1].strip()
            _sc_save("config", cfg)
            _send(f"#relay> телефон для полей «телефон» на досках: {cfg['ad_phone']}")
        else:
            _send("#relay> формат: #relay PHONE +7ХХХХХХХХХХ (пусто = поля телефона не заполнять)")
    elif cmd == "auto":
        p = rest.split()
        cfg = _scfg()
        if len(p) >= 2 and p[1].lower() in ("on", "off"):
            cfg["auto"] = (p[1].lower() == "on")
            _sc_save("config", cfg)
            _send(f"#relay> автопилот {'ВКЛЮЧЁН 🤖 (SCOUT каждые %s ч, ADV каждые %s ч)' % (cfg['auto_scout_h'], cfg['auto_adv_h']) if cfg['auto'] else 'ВЫКЛЮЧЕН'}")
        else:
            _send(f"#relay> автопилот сейчас: {'ВКЛЮЧЁН' if cfg.get('auto') else 'ВЫКЛЮЧЕН'}")
    elif cmd == "vkpage":
        _send("#relay> 🎨 VKPAGE: оформляю сообщество и заполняю Маркет "
              "(несколько минут, отчёт пришлю в личку)")
        threading.Thread(target=_bg, args=(_cmd_vkpage,), daemon=True).start()
    elif cmd == "vkdaily":
        _cmd_vkdaily(rest)
    elif cmd == "status":
        try:
            _send(_state_report())
        except Exception:
            pass
    elif cmd == "form":
        p = rest.split()
        if len(p) >= 2 and p[1].lower() in ("board", "load", "dir"):
            threading.Thread(target=_bg, args=(_form_dump, p[1].lower()), daemon=True).start()
        else:
            _send("#relay> формат: #relay FORM <board|load|dir>")
    elif cmd == "sync":
        threading.Thread(target=_bg,
                         args=(_cmd_sync,
                               rest[len("sync"):].strip().lower() == "all"),
                         daemon=True).start()
    elif cmd == "trends":
        _send("#relay> 🔭 ТРЕНДЫ: собираю горячие запросы России и темы для Фабрики…")
        threading.Thread(target=_bg, args=(_trends_cycle,), daemon=True).start()
    elif cmd == "vkset":
        _cmd_vkset(rest[len("vkset"):].strip())
    elif cmd == "vkrun":
        p = rest[len("vkrun"):].split()
        a = int(p[0]) if p and p[0].isdigit() else None
        b = int(p[1]) if len(p) > 1 and p[1].isdigit() else None
        threading.Thread(target=_bg, args=(_cmd_vkrun, a, b),
                         daemon=True).start()
    elif cmd == "vkstop":
        _VK_STOP["flag"] = True
        _send("#relay> ⏹ VKRUN: остановка после текущего поста…")
    elif cmd == "vkstatus":
        threading.Thread(target=_bg, args=(_cmd_vkstatus,),
                         daemon=True).start()
    elif cmd == "vkpreview":
        p = rest[len("vkpreview"):].split()
        if p and p[0].isdigit():
            _vk_preview(int(p[0]))
        else:
            _send("#relay> формат: #relay VKPREVIEW <номер>")
    elif cmd == "vkseed":
        m = re.match(r"(\d+)(?:-(\d+))?\s*$", rest[len("vkseed"):].strip())
        if not m:
            _send("#relay> формат: #relay VKSEED 33-94 "
                  "(пометить диапазон как уже опубликованный на стене VK)")
            return
        a, b = int(m.group(1)), int(m.group(2) or m.group(1))
        vkres = _vk_results()
        n = 0
        for num in range(a, b + 1):
            if not vkres.get(str(num), {}).get("ok"):
                vkres[str(num)] = {"ok": 1, "post_id": None,
                                   "att": "", "note": "seed: был на стене"}
                n += 1
        _vk_results_save(vkres)
        _send("#relay> ✅ VKSEED: помечено " + str(n) + " продуктов (" +
              str(a) + "-" + str(b) + ") как уже на стене. "
              "Контроль: #relay VKSTATUS")
    elif cmd == "seed":
        m = re.match(r"(\d+)/(\d+)\s+(\S+)", rest[len("seed"):].strip())
        if not m:
            _send("#relay> формат (как T64): #relay SEED <n>/<всего> <данные b64>")
        else:
            _seed_save(m)
    elif cmd == "seedrun":
        threading.Thread(target=_bg, args=(_seedrun,), daemon=True).start()
    elif cmd == "make":
        p = rest.split()
        n = int(p[1]) if len(p) >= 2 and p[1].isdigit() else 1
        threading.Thread(target=_bg, args=(_cmd_make, n), daemon=True).start()


def _help_text():
    return ("#relay> КОМАНДЫ v2.0\n"
            "Старые: PING · NETTEST · T64 n/всего … · IMG (подпись фото) · "
            "RUN [board|load|dir] [от] [до] · VERIFY · LOGINTEST · CODE <что> <код> · STOP\n"
            "Конвейер рекламщика:\n"
            "SCOUT — разведка поисковиков, поиск площадок\n"
            "SITES — реестр площадок\n"
            "FACTORY — образцы текстов\n"
            "ADV [от] [до] — размещение на готовых площадках\n"
            "ADVONE <домен> <№> — пробное размещение\n"
            "ADDSITE <url> … — добавить доски вручную (до 5)\n"
            "GOODS — список товаров tasks.json\n"
            "STATE — полный статус\n"
            "PLACED — все публикации со ссылками\n"
            "LIMIT <на_сайт> <всего> — дневные лимиты\n"
            "LIMITPRD <n> — гайдов в день делает фабрика\n"
            "SKIP/ALLOW <домен> — стоп-лист\n"
            "TRENDS — тренды России → темы для Фабрики (v19)\n"
            "EMAIL <адрес> — почта для регистраций\n"
            "PHONE <номер> — телефон для полей «телефон» на досках\n"
            "AUTO ON|OFF — автопилот\n"
            "Ответ на капчу площадки: CODE dom:<домен> <цифры>")


def _nettest():
    try:
        t0 = time.time()
        r = requests.get(BASE + "/", timeout=25, headers=UA)
        _send(f"#relay> NETTEST: HTTP {r.status_code} за {time.time()-t0:.1f} с, "
              f"{len(r.text)} байт — путь открыт ✅")
    except Exception as e:
        _send(f"#relay> NETTEST: сайт недоступен: {str(e)[:160]} ❌")


# ---------------- сайт x99999.ru (v1 + автозапуск v2.1.1) ----------------
def _site_auth_list():
    """Варианты входа: site_auth.json + базовый набор. v16.3: файл ДОПОЛНЯЕТ
    список, а не заменяет — раньше из-за файла «Аббат» не тестировался вовсе."""
    p = os.path.join(WORK, "site_auth.json")
    base = [{"user": "Аббат", "pwd": SITE_PASS},
            {"user": "Аббат", "pwd": "8Kn0R2H3SH"},
            {"user": "tft999@ya.ru", "pwd": SITE_PASS},
            {"user": "tft999@ya.ru", "pwd": "8Kn0R2H3SH"},
            {"user": "TFT999@ya.ru", "pwd": SITE_PASS},
            {"user": SITE_USER, "pwd": SITE_PASS}]
    if os.path.exists(p):
        try:
            v = json.load(open(p, encoding="utf-8"))
            if isinstance(v, list) and v:
                seen, out = set(), []
                for c in list(v) + base:
                    k = (str(c.get("user")), str(c.get("pwd")))
                    if k not in seen:
                        seen.add(k)
                        out.append(c)
                return out
        except Exception:
            pass
    return base


def _site_logged(t):
    """Мы вошли: слова «Панель управления» ИЛИ страница большая и без формы пароля
    (новая панель uCoz — SPA-оболочка, слов «Панель управления» в HTML может не быть)."""
    if "Панель управления" in t or "Вы вошли" in t:
        return True
    return 'name="password"' not in t and len(t) > 3000


def _attr(t, name):
    """Значение атрибута HTML-тега: с кавычками или без (uCoz пишет name=a value=dologin)."""
    m = re.search(name + r'=["\']([^"\']*)["\']', t, re.I) or \
        re.search(name + r"=([^\s>]+)", t, re.I)
    return m.group(1) if m else None


def _parse_pass_form(h):
    """Первая форма с полем password: (action, поля со скрытыми value, имя поля логина).
    Понимает кавыченные И безкавычные атрибуты — без этого терялись
    скрытые поля uCoz (a=dologin, ss=1) и вход не проходил."""
    for fm in re.findall(r"<form[^>]*>.*?</form>", h, re.S | re.I):
        if not re.search(r"name=[\"']?password", fm, re.I):
            continue
        act = re.search(r'action=["\']?([^"\'\s>]+)', fm, re.I)
        fields = {}
        user_key = None
        for mm in re.finditer(r"<input[^>]*>", fm, re.I):
            t = mm.group(0)
            nm = _attr(t, "name")
            if not nm:
                continue
            vv = _attr(t, "value")
            ty = _attr(t, "type")
            ty = ty.lower() if ty else "text"
            if ty in ("submit", "button", "image"):
                continue
            fields[nm] = vv if vv is not None else ""
            kl = nm.lower()
            if "pass" in kl:
                fields[nm] = ""
            elif kl in ("user", "username", "login", "email", "mail"):
                user_key = nm
        return ((act.group(1) if act else "/panel/"), fields, user_key)
    return None


def _cookie_session():
    """v16.2: сессия из куков браузера (relay_work/site_cookies.json).
    Куки сняты с x99999.ru уже вошедшего админа — вход без пароля."""
    p = os.path.join(WORK, "site_cookies.json")
    try:
        raw = json.load(open(p, encoding="utf-8"))
    except Exception:
        return None, "нет файла site_cookies.json (команда #relay COOKIE)"
    if isinstance(raw, dict):
        raw = [f"{k}={v}" for k, v in raw.items()]
    s = requests.Session()
    s.headers.update(UA)
    n = 0
    for line in raw:
        for kv in str(line).replace("\t", "; ").replace("\n", "; ").split(";"):
            kv = kv.strip()
            if "=" not in kv:
                continue
            k, v = kv.split("=", 1)
            k, v = k.strip(), v.strip().strip('"').strip("'")
            if k and v:
                try:
                    s.cookies.set(k, v, domain="x99999.ru")
                    n += 1
                except Exception:
                    pass
    if not n:
        return None, "в файле нет ни одной пары имя=значение"
    try:
        home = s.get(BASE + "/", timeout=40)
        t = home.text
        marks = [m for m in ("вы вошли как", ">выход<", ">выйти<")
                 if m in t.lower()]
        r2 = s.get(BASE + "/panel/?a=cp", timeout=40)
        pw = bool(re.search(r'name=["\']?password', r2.text, re.I))
        if _site_logged(r2.text) or marks:
            return s, "куки " + str(n) + " шт приняты, вход признан: " + \
                   (", ".join(marks) or "панель открыта без пароля")
        return None, ("куки " + str(n) + " шт есть, но вход не признан: "
                      "гл.стр " + str(len(t)) + "b " +
                      (", ".join(marks) or "без признаков входа") +
                      ", панель: пароль-форма " + ("есть" if pw else "нет"))
    except Exception as e:
        return None, "куки не применились: " + str(e)[:80]


def _cookie_probe():
    s, msg = _cookie_session()
    if s is not None:
        _send("#relay> 🍪 " + msg + " ✅ Можно запускать: #relay RUN")
    else:
        _send("#relay> 🍪 куки не сработали: " + msg +
              "\nПроверь, что куки скопированы с x99999.ru при входе на ФРОНТЕНТ "
              "(главная, «Вы вошли как Аббат»), и пришли снова.")


def _site_login():
    # v16.2: сначала пробуем сессию из куков браузера
    try:
        sc_s, _sc_msg = _cookie_session()
        if sc_s is not None:
            return sc_s, True
    except Exception:
        pass
    errs = []
    for cred in _site_auth_list():
        user, pwd = str(cred.get("user", SITE_USER)), str(cred.get("pwd", SITE_PASS))
        s = requests.Session()
        s.headers.update(UA)
        try:
            p0 = s.get(BASE + "/panel/", timeout=40)
            open(os.path.join(WORK, "diag_panel_before.html"), "w",
                 encoding="utf-8").write(p0.text)
            code = ""
            m = re.search(r'src="([^"]*secure[^"]*)"', p0.text)
            if m and _need_captcha(p0.text):
                img = m.group(1)
                if img.startswith("/"):
                    img = BASE + img
                try:
                    cr = s.get(img, timeout=40)
                    cap = os.path.join(WORK, "captcha_login.png")
                    open(cap, "wb").write(cr.content)
                    _send_photo(cap, "#relay> CAPTCHA на входе в панель сайта — "
                                     "ответьте: #relay code login <цифры>")
                    ev = _code_wait.setdefault("login", threading.Event())
                    ev.clear()
                    if ev.wait(timeout=600):
                        code = _codes.get("login", "")
                except Exception as e:
                    errs.append("капча входа: " + str(e)[:80])
            variants = []
            pf = _parse_pass_form(p0.text)
            if pf:
                act, fields, ukey = pf
                fields = dict(fields)
                if ukey:
                    fields[ukey] = user
                for nm in list(fields):
                    if "pass" in nm.lower():
                        fields[nm] = pwd
                if code:
                    fields["code"] = code
                url = act if act.startswith("http") else \
                    BASE + (act if act.startswith("/") else "/" + act)
                variants.append((url, fields, "форма панели"))
            sub = {"user": user, "password": pwd, "a": "dologin", "ss": 1,
                   "uri": "/panel/"}
            if code:
                sub["code"] = code
            variants.append((BASE + "/panel/sub/", sub, "panel/sub"))
            for url, data, label in variants:
                pr = s.post(url, data=data, timeout=40,
                            headers={"Referer": BASE + "/panel/"})
                pb = pr.text
                open(os.path.join(WORK, "diag_post_last.html"), "w",
                     encoding="utf-8").write(pb)
                low = pb.lower()
                marks = [m for m in ("неправильн", "неверн", "некоррект",
                                     "ошибка", "подтвер", "введите код")
                         if m in low]
                logged_marks = [m for m in ("вы вошли как", ">выход<", "a=exit")
                                if m in low]
                try:
                    sc = ",".join(x.split("=")[0] for x in
                                  pr.raw.headers.getlist("Set-Cookie"))[:80]
                except Exception:
                    sc = "—"
                home = s.get(BASE + "/", timeout=40)
                t3 = home.text
                hmarks = [m for m in ("вы вошли как", ">выход<", ">выйти<")
                          if m in t3.lower()]
                r2 = s.get(BASE + "/panel/?a=cp", timeout=40)
                t2 = r2.text
                open(os.path.join(WORK, "diag_login_last.html"), "w",
                     encoding="utf-8").write(t2)
                chain = "→".join(str(h.status_code) for h in pr.history) or "-"
                if _site_logged(t2) or hmarks:
                    return s, True
                if len(pb.strip()) <= 8:
                    errs.append(f"{user} [{label}]: почти пустой ответ "
                                f"({len(pb)}b): {pb[:20]!r}, цеп:{chain} — "
                                f"продолжаю остальные попытки")
                    time.sleep(4)
                    continue
                pw = bool(re.search(r'name=["\']?password', t2, re.I))
                tb = f", тело:{pb[:40]!r}" if len(pb) <= 80 else ""
                errs.append(f"{user} [{label}]: POST {pr.status_code}/{len(pb)}b"
                            f" цеп:{chain}{tb}"
                            f"{'/ошибка:' + ','.join(marks) if marks else ''}"
                            f"{'/вход-признак' if logged_marks else ''}"
                            f", sc:{sc} → панель {r2.status_code}/{len(t2)}b, "
                            f"пароль-форма {'есть' if pw else 'нет'}, "
                            f"гл.стр: {','.join(hmarks) or 'нет'}")
        except Exception as e:
            errs.append(f"{user}: {str(e)[:90]}")
        time.sleep(6)  # v16.1: пауза против флуд-контроля uCoz
    return None, "; ".join(errs[:8])


def _site_probe():
    """Диагностика: что реально видит бот на страницах входа сайта."""
    rep = []
    s = requests.Session()
    s.headers.update(UA)
    h = ""
    try:
        r = s.get(BASE + "/panel/", timeout=40)
        h = r.text
        open(os.path.join(WORK, "probe_panel.html"), "w", encoding="utf-8").write(h)
        title = (re.findall(r"<title>(.*?)</title>", h, re.I | re.S) or ["—"])[0]
        rep.append(f"/panel/: HTTP {r.status_code}, {len(h)}b, титул «{title[:70]}»")
        forms = []
        for fm in re.findall(r"<form[^>]*>.*?</form>", h, re.S | re.I)[:4]:
            act = re.search(r'action=["\']?([^"\'\s>]+)', fm, re.I)
            names = re.findall(r'name=["\']?([^"\'\s>]+)["\']?', fm, re.I)
            forms.append("action=" + (act.group(1) if act else "—") + " поля=" +
                         ",".join(dict.fromkeys(names))[:80])
        rep.append("формы: " + (" || ".join(forms) if forms else "не найдены"))
        rep.append("капча на входе: " + ("ДА" if _need_captcha(h) else "нет"))
    except Exception as e:
        rep.append("/panel/: ошибка " + str(e)[:120])
    if h:
        try:
            fm0 = re.search(r"<form[^>]*>.*?</form>", h, re.S | re.I)
            _send("#relay> ФОРМА ВХОДА /panel/ (как есть):\n" +
                  (fm0.group(0)[:4000] if fm0 else "не найдена"))
            hid = [( _attr(t,"name"), _attr(t,"value"), _attr(t,"type"))
                   for t in re.findall(r"<input[^>]*>", fm0.group(0), re.I)]
            hid = [(n, v, ty) for n, v, ty in hid if n]
            _send("#relay> СКРЫТЫЕ ПОЛЯ ФОРМЫ: " + "; ".join(
                f"{n}={'' if v is None else v[:40]}({ty or 'text'})" for n, v, ty in hid)[:900])
            scripts = re.findall(r"<script[^>]*>.*?</script>", h, re.S | re.I)
            body = "\n---\n".join(scripts)[:3000]
            _send(("#relay> СКРИПТЫ страницы входа (первые 3000 зн.):\n" + body)
                  if body else "#relay> СКРИПТЫ страницы входа: нет")
        except Exception as e:
            _send("#relay> дамп формы/скриптов: " + str(e)[:100])
        try:
            pf = _parse_pass_form(h)
            if pf:
                act, fields0, ukey = pf
                for cred in _site_auth_list():
                    u, pwd = str(cred.get("user")), str(cred.get("pwd"))
                    fields = dict(fields0)
                    if ukey:
                        fields[ukey] = u
                    for nm in list(fields):
                        if "pass" in nm.lower():
                            fields[nm] = pwd
                    url = act if act.startswith("http") else \
                        BASE + (act if act.startswith("/") else "/" + act)
                    sp = s.post(url, data=fields, timeout=40,
                                headers={"Referer": BASE + "/panel/"})
                    open(os.path.join(WORK, "probe_post.html"), "w",
                         encoding="utf-8").write(sp.text)
                    low = sp.text.lower()
                    em = [m for m in ("неправильн", "неверн", "некоррект",
                                      "ошибка", "подтвер", "введите код")
                          if m in low]
                    hm = [m for m in ("вы вошли как", ">выход<", ">выйти<")
                          if m in low]
                    try:
                        sc = ",".join(x.split("=")[0] for x in
                                      sp.raw.headers.getlist("Set-Cookie"))[:80]
                    except Exception:
                        sc = "—"
                    chain = "→".join(str(x.status_code) for x in sp.history) or "-"
                    tb = f", тело: {sp.text[:20]!r}" if len(sp.text) <= 60 else ""
                    rep.append(f"POST [{u} / …{pwd[-3:]}]: HTTP {sp.status_code}, "
                               f"{len(sp.text)}b, цеп:{chain}{tb}, "
                               f"ошибка-маркеры: {','.join(em) or 'нет'}, "
                               f"вход-маркеры: {','.join(hm) or 'нет'}, sc: {sc}")
                    if len(sp.text.strip()) <= 8:
                        if sp.text.strip():
                            rep.append("↑ код «" + sp.text.strip()[:12] +
                                       "» — неверная пара (отказ uID), пробую следующую")
                            time.sleep(2)
                            continue
                        rep.append("↑ пустой ответ — похоже на "
                                   "флуд-контроль; остальные POST отменены")
                        break
                    try:
                        r2p = s.get(BASE + "/panel/?a=cp", timeout=40)
                        if _site_logged(r2p.text):
                            rep.append("↑ ЭТОТ ВАРИАНТ РАБОТАЕТ [" + u +
                                       "] — RUN пройдёт с ним")
                            break
                    except Exception:
                        pass
                    if hm and not em:
                        rep.append("↑ ЭТОТ ВАРИАНТ РАБОТАЕТ [" + u +
                                   "] — RUN пройдёт с ним")
                        break
            else:
                rep.append("контрольные POST: форма входа не найдена")
        except Exception as e:
            rep.append("контрольные POST: " + str(e)[:100])
    try:
        r2 = s.get(BASE + "/panel/?a=cp", timeout=40)
        t2 = r2.text
        open(os.path.join(WORK, "probe_panel_cp.html"), "w", encoding="utf-8").write(t2)
        rep.append(f"/panel/?a=cp без входа: HTTP {r2.status_code}, {len(t2)}b, "
                   "пароль-форма " +
                   ("есть" if re.search(r'name=["\']?password', t2, re.I) else "нет"))
    except Exception as e:
        rep.append("/panel/?a=cp: ошибка " + str(e)[:120])
    try:
        r3 = s.get(BASE + "/", timeout=40)
        h3 = r3.text
        open(os.path.join(WORK, "probe_home.html"), "w", encoding="utf-8").write(h3)
        found = False
        for fm in re.findall(r"<form[^>]*>.*?</form>", h3, re.S | re.I):
            if re.search(r"name=[\"']?password", fm, re.I):
                act = re.search(r'action=["\']?([^"\'\s>]+)', fm, re.I)
                names = re.findall(r'name=["\']?([^"\'\s>]+)["\']?', fm, re.I)
                rep.append("гл. страница, форма входа: action=" +
                           (act.group(1) if act else "—") + " поля=" +
                           ",".join(dict.fromkeys(names))[:80])
                found = True
                break
        if not found:
            rep.append("гл. страница: формы входа с паролем нет")
    except Exception as e:
        rep.append("/: ошибка " + str(e)[:120])
    try:
        rep.append("cookies: " + (", ".join(sorted({c.name for c in s.cookies})) or "нет"))
    except Exception:
        pass
    rep.append("HTML целиком сохранён в relay_work: probe_panel.html, "
               "probe_panel_cp.html, probe_home.html (можно скачать из панели "
               "bot-hosting и прислать агенту).")
    _send("#relay> 🔍 ПРОБ САЙТА x99999.ru\n" + "\n".join(rep))


def _login_try(user, pwd):
    """Одна попытка входа на САЙТ (фронтенд-форма, не /panel/).
    Возвращает (session|None, описание попытки)."""
    s = requests.Session()
    s.headers.update(UA)
    try:
        h0 = s.get(BASE + "/", timeout=45).text
    except Exception as e:
        return None, f"гл.страница не открылась: {str(e)[:80]}"
    act, fields, ukey = None, {}, None
    for fm in re.findall(r"<form[^>]*>.*?</form>", h0, re.S | re.I):
        if re.search(r'name=["\']?password', fm, re.I):
            pf = _parse_pass_form(fm)
            if pf:
                act, fields, ukey = pf
                break
    if act:
        url = act if act.startswith("http") else \
            BASE + (act if act.startswith("/") else "/" + act)
        where = "форма гл.стр → " + url.split("?")[-1][:50]
    else:
        url = BASE + "/panel/sub/"
        fields = {"user": user, "password": pwd, "a": "dologin", "ss": 1,
                  "uri": "/"}
        where = "стандарт /panel/sub/ uri=/"
    data = dict(fields)
    if ukey:
        data[ukey] = user
    for nm in list(data):
        if "pass" in nm.lower():
            data[nm] = pwd
    try:
        pr = s.post(url, data=data, timeout=45, headers={"Referer": BASE + "/"})
    except Exception as e:
        return None, f"POST не прошёл: {str(e)[:80]}"
    chain = "→".join(str(h.status_code) for h in pr.history) or "-"
    try:
        h1 = s.get(BASE + "/", timeout=45).text
    except Exception:
        h1 = pr.text
    marks = [m for m in ("вы вошли как", ">выход<", ">выйти<",
                         "личный профиль", "мои материалы") if m in h1.lower()]
    if marks:
        return s, (f"OK ✅ POST {pr.status_code} цеп:{chain} ({where}), "
                   f"признаки входа: {','.join(marks[:3])}")
    cap2 = bool(re.search(r"введите код|secure[/-]", (pr.text + h1)[:200000], re.I))
    return None, (f"нет ❌ POST {pr.status_code}/{len(pr.text)}b цеп:{chain} ({where})"
                  f"{', КАПЧА на входе' if cap2 else ''}")


def _rights_probe(s):
    """Что даёт сессия: панель, права на материалы, группа."""
    out = []
    try:
        t2 = s.get(BASE + "/panel/?a=cp", timeout=45).text
        out.append("  панель той же сессией: " +
                   ("ОТКРЫТА ✅" if _site_logged(t2) else "нет (снова форма входа)"))
    except Exception as e:
        out.append("  панель: ошибка " + str(e)[:60])
    entry = ""
    lb = ""
    try:
        lb = s.get(BASE + "/board/", timeout=45).text
        m = re.search(r'href="(https?://[^"\']+/board/[^"\']+)"', lb)
        if m:
            entry = m.group(1)
            p1 = s.get(entry, timeout=45).text
            edit = bool(re.search(r"Редактировать материал", p1, re.I))
            out.append("  запись доски " + entry.rsplit("/", 1)[-1][:40] + ": " +
                       ("кнопки «Редактировать материал» ЕСТЬ ✅ (админ-права на материалы)"
                        if edit else "редактирование недоступно (права ограничены?)"))
    except Exception as e:
        out.append("  права на материалы: ошибка " + str(e)[:70])
    try:
        prof = ""
        for src in (lb, ""):
            mm = re.search(r'href="([^"]*index/8[^"]*)"', src, re.I)
            if mm:
                prof = mm.group(1)
                break
        if not prof:
            hm = s.get(BASE + "/", timeout=45).text
            mm = re.search(r'href="([^"]*index/8[^"]*)"', hm, re.I)
            prof = mm.group(1) if mm else ""
        if prof:
            uu = prof if prof.startswith("http") else BASE + prof
            pp = s.get(uu, timeout=45).text
            gm = re.search(r"Группа[:;]\s*(?:<[^>]*>\s*)*([^<]{2,40})", pp)
            out.append("  профиль: Группа: " + (gm.group(1).strip() if gm else "не найдена"))
    except Exception as e:
        out.append("  группа: ошибка " + str(e)[:60])
    return "\n".join(out)


def _logintest():
    """Проба входа на САЙТ паролем сайта UcQ18KHn6a (не панель).
    3 логина, пауза 5с, стоп на первом успехе."""
    pwd = "UcQ18KHn6a"
    combos = [("z6857392", pwd), ("TFT999@ya.ru", pwd), ("TFT999", pwd)]
    rep = ["🔍 LOGINTEST: вход на САЙТ x99999.ru (фронтенд-форма, не панель)"]
    for user, p in combos:
        s, info = _login_try(user, p)
        rep.append(f"  {user} / …{p[-3:]}: {info}")
        if s is not None:
            rep.append(_rights_probe(s))
            break
        time.sleep(5)
    else:
        rep.append("  ни одна пара на фронтенде не сработала → гостевой режим (v7) "
                   "или ключ uAPI")
    _send("\n".join(rep)[:3500])


def _hidden_fields(h):
    f = {}
    for m in re.finditer(r'<input[^>]*type="hidden"[^>]*>', h):
        t = m.group(0)
        nm = re.search(r'name="([^"]+)"', t)
        vl = re.search(r'value="([^"]*)"', t)
        if nm:
            f[nm.group(1)] = vl.group(1) if vl else ""
    return f


def _get_form(s, section, tries=3):
    last = ""
    for _ in range(tries):
        try:
            r = s.get(f"{BASE}/{section}/0-0-0-0-1", timeout=45)
            if r.status_code == 200 and len(r.text) > 5000:
                return r.text
            last = f"HTTP {r.status_code}, {len(r.text)}b"
        except Exception as e:
            last = str(e)[:150]
        time.sleep(3)
    raise RuntimeError(f"форма {section} не загрузилась: {last}")


def _need_captcha(h):
    return ("Код безопасности" in h) or ('name="code"' in h) or ("secure/?f=" in h)


def _pick_ocat(h, section):
    """Категория add-формы: подбираем по названию рядом с radio name="ocat"."""
    want = {"board": ("товар", "вещ", "разн", "прода"),
            "load": ("прода", "товар", "магаз"),
            "dir": ("магаз", "товар", "потре", "интернет")}.get(section, ())
    first = None
    for m in re.finditer(r'name="ocat"[^>]*value="(\d+)"[^>]*>', h):
        val = m.group(1)
        nxt = h.find("<input", m.end())
        if nxt < 0:
            nxt = m.end() + 160
        txt = re.sub(r"<[^>]+>", " ", h[m.end():min(nxt, m.end() + 160)]).lower()
        if first is None:
            first = val
        if any(w in txt for w in want):
            return val
    return first


def _file_inputs(h):
    out = []
    for m in re.finditer(r'<input[^>]*type="file"[^>]*>', h, re.I):
        nm = re.search(r'name="([^"]+)"', m.group(0))
        if nm and nm.group(1) not in out:
            out.append(nm.group(1))
    return out


def _form_names(h):
    names = set()
    for mm in re.finditer(r"<(input|select|textarea)[^>]*>", h, re.I):
        t = mm.group(0)
        nm = re.search(r'name=["\']?([^"\'>\s]+)', t, re.I)
        if nm:
            names.add(nm.group(1))
    return names


def _select_option(h, name, want_labels):
    """Значение option с нужной подписью в select name=..."""
    m = re.search(r'<select[^>]*name=["\']?' + name + r'["\'][^>]*>(.*?)</select>',
                  h, re.S | re.I)
    if not m:
        return None
    for om in re.finditer(r'<option[^>]*value=["\']?([^"\'>]*)["\']?[^>]*>(.*?)</option>',
                          m.group(1), re.S | re.I):
        label = re.sub(r"<[^>]+>", " ", om.group(2)).lower()
        if any(w in label for w in want_labels):
            return om.group(1)
    return None


def _map_fields(section, h, p):
    """v3: собираем data строго по полям, реально присутствующим в форме.
    Board требует телефон и e-mail — их отсутствие и валило прошлые попытки.
    Все ссылочные поля: продукт (buy), магазин (shop), канал MAX — из текста."""
    data = _hidden_fields(h)
    names = _form_names(h)
    oc = _pick_ocat(h, section)
    if oc:
        data["ocat"] = oc
    buy = p.get("buy_link", "")
    shop = p.get("shop_url", "https://t.me/www5xxx_mk_75_bot")

    def setf(key, val):
        if key in names:
            data[key] = val

    if section == "board":
        setf("title", p.get("title", ""))
        setf("brief", p.get("brief", ""))
        setf("description", p.get("brief", ""))
        setf("message", p.get("board_message", p.get("brief", "")))
    elif section == "load":
        setf("title", p.get("load_title", p.get("title", "")))
        setf("brief", p.get("brief", ""))
        setf("description", p.get("brief", ""))
        setf("message", p.get("load_desc", p.get("board_message", p.get("brief", ""))))
    else:
        setf("title", p.get("dir_title", p.get("title", "")))
        setf("message", p.get("dir_desc", p.get("brief", "")))
        setf("description", p.get("brief", ""))

    # формат полного описания — HTML, если форма позволяет
    setf("message_type", "html")

    # контактные поля (любые встречающиеся имена)
    for key in ("aname", "name"):
        setf(key, "Константин")
    for key in ("aemail", "email"):
        setf(key, "x99999@ya.ru")
    for key in ("asite", "author_site"):
        setf(key, shop)
    for key in ("phone", "aphone", "tel"):
        setf(key, "+7 953 ***-**-05")
    setf("other1", "Красноярск")
    setf("other2", buy)
    setf("other3", shop)

    # тип объявления: radio ad_type, иначе select-фильтр с «Продаю…»
    if re.search(r'name=["\']ad_type["\'][^>]*', h):
        data["ad_type"] = "3"
    else:
        for mm in re.finditer(r'name=["\'](filter\d+)["\']', h, re.I):
            fname = mm.group(1)
            val = _select_option(h, fname, ("прода", "товар", "услуг"))
            if val:
                data[fname] = val
                break

    if section == "load":
        for key in ("link", "url", "ss", "source"):
            if key in names:
                data[key] = buy
                break
    elif section == "dir":
        for key in ("url", "link", "surl", "web"):
            if key in names:
                data[key] = shop  # v17.7: «Перейти на сайт» → страница магазина
                break
    return data


# ---------------- uAPI (v17): публикация без входа и капч ----------------
def _uapi_token():
    try:
        j = json.load(open(os.path.join(WORK, "uapi_keys.json"), encoding="utf-8"))
        t = str(j.get("token") or "").strip()
        return t or None
    except Exception:
        return None


_UAPI_ADD = ["/uapi/{m}", "/uapi/{m}/add", "/uapi/{m}/entry", "/uapi/{m}/new",
             "/uapi/{m}/create", "/uapi/{m}/putadd", "/uapi/{m}/entries"]
_UAPI_GET = ["/uapi/{m}/category", "/uapi/{m}/cats", "/uapi/{m}/entries?page=1"]


def _label_field(h, label):
    """v17.3: имя поля формы по тексту лейбла (лейбл из ошибки API).
    v17.6: варианты с &nbsp;/неразрывным пробелом (uCoz так пишет лейблы)."""
    for variant in (label, label.replace(" ", "&nbsp;"),
                    label.replace(" ", "\u00a0")):
        try:
            m = re.search(re.escape(variant), h, re.I)
        except Exception:
            continue
        if m:
            im = re.search(r'name=["\']([A-Za-z0-9_\-]{2,32})["\']',
                           h[m.end():m.end() + 1500])
            if im:
                return im.group(1)
    return None


def _smart_fill(h, nm, label, p):
    """v17.3: осмысленное значение обязательного поля по смыслу лейбла."""
    ll = (label or "").lower()
    if any(w in ll for w in ("тип", "вид")):
        sv = _select_option(h, nm, ("прода", "услуг", "товар"))
        if sv:
            return sv
        for rm in re.finditer(r'name=["\']' + re.escape(nm) +
                              r'["\'][^>]*value=["\']([^"\']+)["\']',
                              h, re.I):
            seg = h[rm.end():rm.end() + 300].lower()
            if any(w in seg for w in ("прода", "услуг", "товар")):
                return rm.group(1)
        return "3"
    if any(w in ll for w in ("полное имя", "имя файла", "назван")):
        return str(p.get("title", "") or p.get("brief", "") or "Товар")[:100]
    if any(w in ll for w in ("город",)):
        return "Красноярск"
    if any(w in ll for w in ("телефон", "тел")):
        return "+7 953 ***-**-05"
    if any(w in ll for w in ("почт", "mail")):
        return "x99999@ya.ru"
    if any(w in ll for w in ("сайт", "ссылк", "url")):
        return str(p.get("buy_link", "") or p.get("shop_url", ""))
    if any(w in ll for w in ("цена", "стоимост")):
        return "300"
    return str(p.get("title", "") or "Товар")[:100]


def _uapi_call(meth, path, data=None, files=None):
    h = dict(UA)
    h["Authorization"] = "Bearer " + (_uapi_token() or "")
    h["Accept"] = "application/json"
    f = requests.request(meth, BASE + path, data=data, files=files,
                         headers=h, timeout=60)
    try:
        j = f.json()
    except Exception:
        j = None
    return f.status_code, j, f.text


def _uapi_probe():
    """v17.1: категории модулей через uAPI + тела ответов для диагностики."""
    if not _uapi_token():
        return None, "нет токена — команда: #relay APISET <токен>"
    rep, good = [], []
    for m in ("board", "load", "dir"):
        for path in [q.format(m=m) for q in _UAPI_GET]:
            try:
                st, j, txt = _uapi_call("GET", path)
                snip = (json.dumps(j, ensure_ascii=False)[:110] if j is not None
                        else txt[:110])
                rep.append(f"GET {path} -> {st} {snip}")
                if st == 200 and j is not None:
                    good.append(m)
                    break
            except Exception as e:
                rep.append(f"GET {path} -> сбой {str(e)[:60]}")
    return good, "\n".join(rep[:18])


def _apiset_probe():
    ok, rep = _uapi_probe()
    if ok is None:
        _send("#relay> 🟡 uAPI: " + rep)
    elif ok:
        _send("#relay> 🟢 uAPI отвечает для: " + ", ".join(ok) +
              "\n" + rep[:700] +
              "\nЗапуск: #relay RUN — публикация пойдёт через API (без капч и входа)")
    else:
        _send("#relay> 🟡 uAPI эндпоинты не ответили:\n" + rep[:700] +
              "\nПроверь в панели: Сайт -> uAPI -> модули включены "
              "(доска/файлы/каталог сайтов), ключ создан от имени Аббат; "
              "токен прислать целиком: #relay APISET <токен>")


def _post_one_api(section, p):
    """Один товар через uAPI: те же поля, что строит _map_fields для веб-формы
    (uCoz API зеркалит поля формы), минус капча/skey; фото — multipart-слотами."""
    s = requests.Session()
    s.headers.update(UA)
    try:
        h = _get_form(s, section)
        data = _map_fields(section, h, p)
    except Exception as e:
        return {"num": p["num"], "ok": False,
                "err": "форма/поля: " + str(e)[:120], "via": "api"}
    for k in list(data):
        if k.lower() in ("code", "skey", "seckey", "captcha", "seccode"):
            data.pop(k)
    # v17.1: канонические поля uAPI (по официальному примеру) поверх полей формы
    cat = data.pop("ocat", None) or data.pop("category", None) or "1"
    title = data.pop("title", "") or data.pop("name", "")
    brief = data.pop("brief", "") or data.pop("description", "")
    msg = data.pop("message", "")
    udata = {"category": str(cat), "title": str(title),
             "description": str(brief), "brief": str(brief),
             "message": str(msg), "pending": "0", "comments": "0", "ontop": "0",
             "description_type": "html", "message_type": "html",
             "html_message": "1", "html_brief": "1"}
    udata.update({k: v for k, v in data.items() if v not in (None, "")})
    data = udata
    # v17.3: проактивно закрываем известные обязательные лейблы
    for lbl in ("Тип объявления", "Вид объявления", "Полное имя",
                "Полное имя файла"):
        nm = _label_field(h, lbl)
        if nm and nm not in data:
            data[nm] = _smart_fill(h, nm, lbl, p)
    # v17.4: текст-кандидаты «Полное имя» по именам полей формы
    try:
        nnames = set(_form_names(h))
    except Exception:
        nnames = set()
    for cn in ("fname", "fname1", "fname2", "fullname", "file_name", "yname",
               "pname", "polnoe", "f_name", "nfile", "filename"):
        if cn in nnames and cn not in data:
            data[cn] = str(p.get("title", "") or "Товар")[:100]
    if section == "load":
        # v17.5: «Ссылка для скачивания архива с другого сервера» = llink
        data.setdefault("llink", str(p.get("buy_link", "") or ""))
    ipath = _img_path(p.get("num")) or os.path.join(WORK, "img", p.get("image", ""))
    if not (ipath and os.path.exists(ipath)):
        # v17.5/v17.6: своего фото нет — готовое изображение из img/
        # (предпочитаем <=400Kb: лимиты слотов 450-500Kb)
        try:
            _idir = os.path.join(WORK, "img")
            _all = [f for f in os.listdir(_idir)
                    if f.lower().endswith((".jpg", ".jpeg", ".png"))
                    and os.path.getsize(os.path.join(_idir, f)) > 1000]
            _ok = [f for f in _all
                   if os.path.getsize(os.path.join(_idir, f)) <= 400_000]
            _pool = _ok or _all
            if _pool:
                _pool.sort(key=lambda f: os.path.getmtime(
                    os.path.join(_idir, f)))
                ipath = os.path.join(_idir, _pool[-1])
        except Exception:
            pass
    if not (ipath and os.path.exists(ipath)):
        # v17.5: изображений нет вообще — PNG-заглушка
        try:
            os.makedirs(os.path.join(WORK, "img"), exist_ok=True)
            ipath = os.path.join(WORK, "img", "_placeholder.png")
            if not os.path.exists(ipath):
                import base64
                open(ipath, "wb").write(base64.b64decode(
                    "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNk"
                    "YPhfDwAChwGA60e6kgAAAABJRU5ErkJggg=="))
        except Exception:
            pass
    slots = []
    if ipath and os.path.exists(ipath):
        mime = "image/png" if ipath.lower().endswith(".png") else "image/jpeg"
        fnames = {"file1", "file2", "file3", "photo", "fphoto", "ss", "scr",
                  "screen", "skrin", "img", "image", "f1", "f2", "f3", "fd",
                  "img1", "img2", "img3", "img0", "file0", "file4",
                  "ss1", "scr1", "screen1", "fd1",
                  "file", "img4", "img5"}
        for fm in re.finditer(
                r'type=["\']file["\'][^>]*?name=["\']([A-Za-z0-9_\-]{2,32})["\']'
                r'|name=["\']([A-Za-z0-9_\-]{2,32})["\'][^>]*?type=["\']file["\']',
                h, re.I):
            fnames.add(fm.group(1) or fm.group(2))
        # v17.5: имя файла = название товара («Полное имя» = имя файла)
        _tfn = re.sub(r'[^\w\- ]', '', str(p.get("title", "") or "Товар"))[:60] or "Товар"
        _fext = ".png" if ipath.lower().endswith(".png") else ".jpg"
        slots = [(fn, _tfn + _fext, mime) for fn in sorted(fnames)]
    tried = []
    cands = [c.format(m=section) for c in _UAPI_ADD]
    idx, fills = 0, 0
    while idx < len(cands):
        cand = cands[idx]
        files = {}
        for fn, nm, mime in slots:
            try:
                files[fn] = (nm, open(ipath, "rb"), mime)
            except OSError:
                pass
        try:
            st, j, txt = _uapi_call("POST", cand, data=data, files=files or None)
        except Exception as e:
            tried.append(f"{cand}: сбой {str(e)[:80]}")
            idx += 1
            continue
        if st == 404 or (isinstance(txt, str) and txt.lstrip().startswith("<")):
            tried.append(f"{cand}: HTTP {st} (нет эндпоинта)")
            idx += 1
            continue
        if isinstance(j, dict):
            code = str(j.get("code") or "")
            # v17.3/v17.4: самовосстановление — API называет недостающее поле
            if code == "MISSING_REQ_PARAM" and fills < 6:
                mlab = re.search(r'[«"„]([^»"“]{2,60})[»"“]',
                                 str(j.get("msg", "")))
                if mlab:
                    lbl = mlab.group(1).strip()
                    ll = lbl.lower()
                    if any(w in ll for w in ("скрин", "фото", "снимок",
                                             "изображ", "файл")):
                        # файловый слот — цепляем изображение
                        fnames2 = ["screen", "img1", "ss", "scr", "file1",
                                   "fphoto", "fd", "img", "photo"]
                        nmf = _label_field(h, lbl) or fnames2[min(
                            fills, len(fnames2) - 1)]
                        if ipath and os.path.exists(ipath):
                            files[nmf] = (os.path.basename(ipath),
                                          open(ipath, "rb"), mime)
                            fills += 1
                            tried.append(f"{cand}: файл-слот «{lbl}» → {nmf}")
                            continue
                    else:
                        nmf = _label_field(h, lbl)
                        if nmf:
                            data[nmf] = _smart_fill(h, nmf, lbl, p)
                            fills += 1
                            tried.append(f"{cand}: дозаполнено «{lbl}» → {nmf}")
                            continue
                # правильный путь найден, но поля не хватает — другие пути не нужны
                tried.append(f"{cand}: HTTP {st} " +
                             json.dumps(j, ensure_ascii=False)[:150])
                break
            eobj = j.get("error") or j.get("errors") or ""
            err = json.dumps(eobj, ensure_ascii=False)[:200] if eobj else ""
            dd = j.get("data") if isinstance(j.get("data"), dict) else {}
            ok = (not eobj and not code and
                  (j.get("status") in (None, "success", "ok")
                   or j.get("ok") or j.get("id") or j.get("entry")))
            url = ""
            aid = j.get("id") or dd.get("id")
            for k in ("url", "link", "entry_url", "href"):
                v = j.get(k) or dd.get(k)
                if v:
                    url = str(v)
                    break
            tried.append(f"{cand}: HTTP {st} " + (err or ("OK" if ok else
                         json.dumps(j, ensure_ascii=False)[:120])))
            if ok:
                return {"num": p["num"], "ok": True, "err": None,
                        "url": url or None, "id": aid, "http": st,
                        "via": "api", "path": cand}
        else:
            lowt = txt.lower()
            if st == 200 and ("добавлен" in lowt or "success" in lowt):
                return {"num": p["num"], "ok": True, "err": None,
                        "url": None, "http": st, "via": "api", "path": cand}
            tried.append(f"{cand}: HTTP {st} {txt[:80]!r}")
        time.sleep(2)
        idx += 1
    return {"num": p["num"], "ok": False,
            "err": "uAPI все пути | " + " | ".join(tried)[:450],
            "http": None, "via": "api"}


def _run_api(sections, frm, to, products):
    """v17: публикация через uAPI — без входа, капч и гостевого режима."""
    results = _site_results()
    rp = os.path.join(WORK, "results.json")
    _send("#relay> 🚀 API-RUN начат: разделы " + ", ".join(sections) +
          f", товары №{frm}–№{to} (uAPI, права ключа «Аббат»)")
    total_new = 0
    for section in sections:
        good, bad, skip = 0, [], 0
        for num in range(frm, to + 1):
            if _abort.is_set():
                _send("#relay> ⏹ остановлено")
                break
            p = products.get(num)
            if not p:
                continue
            if (results.get(section, {}).get(str(num)) or {}).get("ok"):
                skip += 1
                continue
            try:
                res = _post_one_api(section, p)
            except Exception as e:
                res = {"num": num, "ok": False, "err": str(e)[:160], "via": "api"}
            results.setdefault(section, {})[str(num)] = res
            if res["ok"]:
                if not res.get("url"):
                    try:
                        _u = _resolve_by_search(num, section)
                    except Exception:
                        _u = None
                    if _u:
                        res["url"] = _u
                        results[section][str(num)] = res
                good += 1
                total_new += 1
            else:
                bad.append(f"№{num}: {res.get('err') or '—'}")
            json.dump(results, open(rp, "w", encoding="utf-8"),
                      ensure_ascii=False, indent=1)
            time.sleep(4)
            if (good + len(bad)) % 7 == 0:
                _send(f"#relay> [API {section}] новых {good}, ошибок {len(bad)}, "
                      f"пропущено {skip}")
        msg = f"#relay> ✅ [API {section}] ГОТОВО: новых {good}, ошибок {len(bad)}, " \
              f"пропущено (было раньше) {skip}."
        if bad:
            msg += "\n" + "\n".join(bad[:10])
        _send(msg)
    _send("#relay> 🏁 API-RUN завершён: новых публикаций " + str(total_new) +
          ". Проверка страниц: #relay VERIFY")


def _post_one(s, section, p):
    h = _get_form(s, section)
    open(os.path.join(WORK, f"form_{section}_last.html"), "w", encoding="utf-8").write(h)
    data = _map_fields(section, h, p)
    files = {}
    fins = _file_inputs(h)
    ipath = _img_path(p.get("num")) or os.path.join(WORK, "img", p.get("image", ""))
    if fins and ipath and os.path.exists(ipath):
        mime = "image/png" if ipath.lower().endswith(".png") else "image/jpeg"
        for fname in fins:  # v3: заполняем ВСЕ файловые слоты (фото/скрин/архив)
            try:
                files[fname] = (os.path.basename(ipath), open(ipath, "rb"), mime)
            except OSError:
                pass
    if _need_captcha(h):
        skey = data.get("skey", "")
        r = s.get(f"{BASE}/secure/?f={section}-add&skey={skey}", timeout=40)
        img = os.path.join(WORK, f"captcha_{section}.png")
        open(img, "wb").write(r.content)
        _send_photo(img, f"#relay> CAPTCHA {section} для товара №{p['num']} — "
                         f"пришлите код: #relay CODE {section} <цифры>")
        ev = _code_wait.setdefault(section, threading.Event())
        ev.clear()
        if not ev.wait(timeout=600):
            return {"num": p["num"], "ok": False, "err": "капча не получена за 10 минут"}
        data["code"] = _codes.get(section, "")
    r = s.post(f"{BASE}/{section}/", data=data, files=files, timeout=60,
               headers={"Referer": f"{BASE}/{section}/0-0-0-0-1"})
    hh = r.text
    err = re.search(r"(Не заполнено[^<\n]*|Неправильный код[^<\n]*|Ошибка[^<\n]*|Недопустимые символы[^<\n]*)", hh)
    ok = re.search(r"(добавлен|успешно|модерац|ожидает проверки|Благодарим)", hh, re.I)
    um = re.search(r'href="([^"]*' + re.escape(section) + r'/[^"]*\d[^"]*)"', hh)
    return {"num": p["num"], "ok": bool(ok) and not err,
            "err": err.group(0)[:120] if err else None,
            "url": um.group(1) if um else None, "http": r.status_code}


def _site_nums():
    tp = os.path.join(WORK, "tasks.json")
    try:
        j = json.load(open(tp, encoding="utf-8"))
        ps = j.get("products") if isinstance(j, dict) else j
        return sorted({int(p["num"]) for p in ps if str(p.get("num", "")).isdigit()})
    except Exception:
        return []


def _site_results():
    rp = os.path.join(WORK, "results.json")
    return json.load(open(rp, encoding="utf-8")) if os.path.exists(rp) else {}


def _site_pending():
    """Номера товаров, ещё не размещённые на сайте (по results.json)."""
    res = _site_results()
    pending = []
    for section in ("board", "load", "dir"):
        items = res.get(section, {})
        pending += [n for n in _site_nums() if not (items.get(str(n)) or {}).get("ok")]
    return pending


def _run(arg):
    if not _enabled():
        return
    with _lock:
        _abort.clear()
        sections, frm, to = ["board", "load", "dir"], None, None
        if arg:
            if arg[0].lower() in ("board", "load", "dir"):
                sections = [arg[0].lower()]
            if len(arg) >= 2 and arg[1].isdigit():
                frm = int(arg[1])
            if len(arg) >= 3 and arg[2].isdigit():
                to = int(arg[2])
        products = {p["num"]: p for p in (
            (lambda j: j.get("products") if isinstance(j, dict) else j)(
                json.load(open(os.path.join(WORK, "tasks.json"), encoding="utf-8")) or []))}
        if not products:
            _send("#relay> нет tasks.json — сначала пришлите части T64")
            return
        nums = sorted(products)
        # диапазон по умолчанию — реальные номера товаров из tasks.json
        if frm is None or to is None:
            frm = nums[0] if frm is None else frm
            to = nums[-1] if to is None else to
        # v17: с API-токеном публикуем через uAPI — вход и капчи не нужны
        if _uapi_token():
            _run_api(sections, frm, to, products)
            return
        s, logged = _site_login()
        if s is None:
            # гостевой режим: если форма добавления открыта гостям — логин не нужен
            gs = requests.Session(); gs.headers.update(UA)
            guest_ok = False
            try:
                hf = _get_form(gs, sections[0])
                guest_ok = bool(re.search(
                    r'name=["\']?(ocat|message|title|other\d|brief|faw)', hf, re.I))
            except Exception:
                guest_ok = False
            if not guest_ok:
                _send("#relay> ❌ вход на сайт не удался, гостевая форма недоступна — "
                      "задача прервана\n" + str(logged)[:200])
                return
            s = gs
            _send("#relay> ⚠️ вход не удался, включаю гостевой режим "
                  "(форма добавления открыта без логина)")
        results = _site_results()
        rp = os.path.join(WORK, "results.json")
        todo = [n for n in range(frm, to + 1) if products.get(n)]
        _send(f"#relay> 🚀 RUN начат: разделы {', '.join(sections)}, товары №{frm}–№{to}")
        total_new = 0
        for section in sections:
            good, bad, skip = 0, [], 0
            for num in todo:
                if _abort.is_set():
                    _send("#relay> ⏹ остановлено")
                    break
                if (results.get(section, {}).get(str(num)) or {}).get("ok"):
                    skip += 1
                    continue
                p = products[num]
                try:
                    res = _post_one(s, section, p)
                except Exception as e:
                    res = {"num": num, "ok": False, "err": str(e)[:160]}
                results.setdefault(section, {})[str(num)] = res
                if res["ok"]:
                    good += 1
                    total_new += 1
                else:
                    bad.append(f"№{num}: {res.get('err') or 'HTTP ' + str(res.get('http'))}")
                json.dump(results, open(rp, "w", encoding="utf-8"),
                          ensure_ascii=False, indent=1)
                time.sleep(5)
                if (good + len(bad)) % 7 == 0:
                    _send(f"#relay> [{section}] новых {good}, ошибок {len(bad)}, "
                          f"уже было {skip}, осталось ~{len(todo) - skip - good - len(bad)}")
            msg = f"#relay> ✅ [{section}] ГОТОВО: новых {good}, ошибок {len(bad)}, " \
                  f"пропущено (было раньше) {skip}."
            if bad:
                msg += "\n" + "\n".join(bad[:10])
            _send(msg)
        _send(f"#relay> 🏁 RUN завершён: сегодня новых публикаций {total_new}. "
              f"Состояние: #relay SITESTATUS · проверка страниц: #relay VERIFY")


def _apitest():
    """v17.2: точечный тест путей создания board/load с реальным pending-товаром."""
    if not _uapi_token():
        _send("#relay> нет токена — сначала #relay APISET <токен>")
        return
    try:
        j = json.load(open(os.path.join(WORK, "tasks.json"), encoding="utf-8"))
        ps = j.get("products") if isinstance(j, dict) else j
        products = {int(p["num"]): p for p in ps
                    if str(p.get("num", "")).isdigit()}
    except Exception as e:
        _send("#relay> нет tasks.json: " + str(e)[:80])
        return
    results = _site_results()
    rep = []
    for section in ("board", "load"):
        rep.append("== " + section + " ==")
        # v17.4: карта полей формы для точной диагностики
        try:
            s2 = requests.Session()
            s2.headers.update(UA)
            h2 = _get_form(s2, section)
            nms = sorted(set(_form_names(h2)))
            lbls = []
            for lm in re.finditer(r'<t[dh][^>]*>([^<]{3,60})</t[dh]>', h2):
                lv = lm.group(1).strip()
                if lv and lv not in lbls:
                    lbls.append(lv)
            rep.append("имена: " + " ".join(nms)[:800])
            rep.append("лейблы: " + " | ".join(lbls)[:800])
        except Exception as e:
            rep.append("форма: " + str(e)[:80])
        pend = [n for n in sorted(products)
                if not (results.get(section, {}).get(str(n)) or {}).get("ok")]
        if not pend:
            rep.append("нет pending товаров")
            continue
        res = _post_one_api(section, products[pend[0]])
        if res.get("ok"):
            rep.append(f"№{pend[0]}: ✅ СОЗДАН путь={res.get('path')} "
                       f"url={res.get('url')} id={res.get('id')}")
            results.setdefault(section, {})[str(pend[0])] = res
            json.dump(results, open(os.path.join(WORK, "results.json"), "w",
                                    encoding="utf-8"),
                      ensure_ascii=False, indent=1)
        else:
            rep.append(f"№{pend[0]}: ❌ " + str(res.get("err"))[:1200])
    _send("#relay> 🧪 APITEST (реальная публикация первого pending-товара):\n" +
          "\n".join(rep)[:3800] +
          "\nЕсли где-то ✅ — сразу #relay RUN (готовое пропустит).")


def _uapi_update(section, res, p):
    """v17.7: правка существующего материала — тот же путь, что создал, + id."""
    s = requests.Session()
    s.headers.update(UA)
    try:
        h = _get_form(s, section)
        data = _map_fields(section, h, p)
    except Exception as e:
        return {"ok": False, "err": "форма: " + str(e)[:100]}
    if not res.get("id"):
        return {"ok": False, "err": "нет ID материала — правка невозможна"}
    data["id"] = res["id"]
    for k in list(data):
        if k.lower() in ("code", "skey", "seckey", "captcha", "seccode"):
            data.pop(k)
    path = res.get("path") or "/uapi/" + section
    try:
        st, j, txt = _uapi_call("POST", path, data=data)
    except Exception as e:
        return {"ok": False, "err": str(e)[:120]}
    if st != 200:
        return {"ok": False, "err": "HTTP " + str(st)}
    if isinstance(j, dict):
        code = str(j.get("code") or "")
        eobj = j.get("error") or j.get("errors") or ""
        if code or eobj:
            err = ((code + " " + str(j.get("msg", ""))[:80] + " " +
                    str(eobj)[:150]).strip() or str(j)[:180])
            return {"ok": False, "err": err}
        return {"ok": True}
    return {"ok": False, "err": "ответ не JSON: " + str(txt)[:150]}


def _fixlinks(apply=False):
    """v17.7: ремонт опубликованных материалов.
    Шаг 1: добор URL (поиск по уникальной buy-ссылке);
    Шаг 2: dir — «Перейти на сайт» → страница магазина (пере-заливка полей);
    Шаг 3: замена старой ссылки MAX на актуальную (#relay MAXSET).
    Без GO — только отчёт, ничего не меняет."""
    results = _site_results()
    tasks = {}
    try:
        j = json.load(open(os.path.join(WORK, "tasks.json"), encoding="utf-8"))
        ps = j.get("products") if isinstance(j, dict) else j
        tasks = {int(p["num"]): p for p in ps if str(p.get("num", "")).isdigit()}
    except Exception:
        pass
    mx_old = MAX_URL
    mx_new = _max_url()
    mx_changed = (mx_new != mx_old)
    rep = []
    need = 0
    _nocard = 0
    _stop = False
    for section in ("board", "load", "dir"):
        for num, res in sorted(results.get(section, {}).items(),
                               key=lambda kv: int(kv[0])):
            num = str(num)
            if not res.get("ok"):
                continue
            reasons = []
            if section == "dir" and not res.get("fixed_dir"):
                reasons.append("кнопка «Перейти на сайт» → магазин")
            if mx_changed and mx_old in json.dumps(res, ensure_ascii=""):
                reasons.append("старая ссылка MAX")
            p = tasks.get(int(num))
            if not p:
                _nocard += 1
                continue
            _urlnote = ""
            if not url:
                u = _resolve_by_search(num, section)
                if u:
                    url = u
                    _urlnote = (f"[{section}] №{num}: ✅ URL " +
                                ("исправлен: " if _was_foreign else "найден: ")
                                + u)
                    if apply:
                        res["url"] = u
                        results[section][num] = res
                        json.dump(results, open(os.path.join(
                            WORK, "results.json"), "w", encoding="utf-8"),
                            ensure_ascii=False, indent=1)
                elif not _was_foreign:
                    rep.append(f"[{section}] №{num}: 🔍 URL поиском не найден")
                    continue
            if not res.get("id") and url:
                mt = re.search(r"-(\d+)/?$", url.split("?")[0])
                if mt:
                    res["id"] = int(mt.group(1))
                    if apply:
                        results[section][num] = res
                        json.dump(results, open(os.path.join(
                            WORK, "results.json"), "w", encoding="utf-8"),
                            ensure_ascii=False, indent=1)
            if url:
                if not url.startswith("http"):
                    url = BASE + url
                try:
                    hh = requests.get(url, timeout=40, headers=UA).text
                    if mx_changed and mx_old in hh and                             not any("MAX" in r for r in reasons):
                        reasons.append("старая ссылка MAX на странице")
                    if "vk.ru/club243065024" not in hh and \
                            "vk.com/club243065024" not in hh:
                        reasons.append("нет VK-ссылки")
                except Exception as e:
                    rep.append(f"[{section}] №{num}: ⚠️ страница не открылась "
                               f"({str(e)[:50]})")
                    continue
            elif _was_foreign:
                reasons.append("URL чужого раздела")
            if _urlnote:
                rep.append(_urlnote)
            if not reasons:
                continue
            need += 1
            if apply and need > 50:
                _stop = True
                break
            if not apply:
                rep.append(f"[{section}] №{num}: " + ", ".join(reasons) +
                           " (нужна правка)")
                continue
            r2 = _uapi_update(section, res, p)
            if r2.get("ok"):
                if section == "dir":
                    res["fixed_dir"] = 1
                json.dump(results, open(os.path.join(
                    WORK, "results.json"), "w", encoding="utf-8"),
                    ensure_ascii=False, indent=1)
                rep.append(f"[{section}] №{num}: ✅ исправлено (" +
                           ", ".join(reasons) + ")")
            else:
                rep.append(f"[{section}] №{num}: ✖ правка не прошла: " +
                           str(r2.get("err"))[:120])
            time.sleep(2)
        if _stop:
            break
    if len(rep) > 50:
        rep = rep[:50] + [f"…и ещё {len(rep) - 50} строк"]
    if _nocard:
        rep.append("— пропущено без карточек в tasks.json: " + str(_nocard) +
                   " (старые №53–72)")
    if _stop:
        rep.append("— лимит 50 правок за запуск: запустите #relay FIXLINKS GO "
                   "ещё раз для продолжения")
    total_ok = sum(1 for s in results.values()
                   for r in s.values() if r.get("ok"))
    head = ("#relay> 🔧 FIXLINKS " + ("ПРИМЕНЕНА ✅" if apply else "ОТЧЁТ (без GO)") +
            "\nОпубликованных: " + str(total_ok) + ", требуют правки: " + str(need) +
            ("" if mx_changed else "\n(MAXSET не задан — замену ссылки MAX пропускаю)"))
    _send(head + "\n" + "\n".join(rep)[:3200])


def _verify():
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
                    if res.get("ok"):
                        lines.append(f"[{section}] №{num}: 🟡 создан "
                                     f"(API, путь {res.get('path') or '—'}), "
                                     f"URL не записан")
                    else:
                        lines.append(f"[{section}] №{num}: ✖ не создался")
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
                        ttl0 = re.sub(r"\s+", " ", m[0]).strip().lower()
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
        msg = head if not lines else head + "\n" + "\n".join(lines)
        for i in range(0, len(msg), 3800):
            _send(msg[i:i + 3800])


# ---------------- v3: SYNC / SEED / MAKE / FORM (конвейер продукт→объявления) ----------------

BOT_SHOP = "https://t.me/www5xxx_mk_75_bot"
MAX_URL = "https://max.ru/join/XAKkUYvdFyb1VR7u7LEcqLEmrFtEmVt7AfUa-_izNhs"
MAX_NAME = "«Полезные гайды | Тройка»"


def _max_url():
    """v17.7: актуальная ссылка MAX (#relay MAXSET) или базовая из кода."""
    try:
        j = json.load(open(os.path.join(WORK, "max_url.json"), encoding="utf-8"))
        u = str(j.get("url") or "").strip()
        if u:
            return u
    except Exception:
        pass
    return MAX_URL


def _resolve_by_search(num, section=None):
    """v17.8: URL материала СВОЕГО раздела — поиск по buy_<num>."""
    import urllib.parse
    try:
        q = urllib.parse.quote("buy_{}".format(num))
        rr = requests.get(BASE + "/search/?q=" + q, timeout=40, headers=UA)
        hits = []
        for mm in re.finditer(
                r'href="((?:https?://x99999\.ru)?/(?:board|load|dir)/[^"]+)"',
                rr.text):
            u = mm.group(1)
            if u.startswith("/"):
                u = BASE + u
            if re.search(r"/\d+-\d+-\d+-\d+/?$", u.split("?")[0]):
                if u not in hits:
                    hits.append(u)
        if section:
            for u in hits:
                if "/" + section + "/" in u:
                    return u
            return None
        return hits[0] if hits else None
    except Exception:
        return None
VK_URL = "https://vk.ru/club243065024"
VK_CHANNEL_URL = "https://vk.ru/im/channels/-243145473"
_seed_parts = {}


# ---------------- v18: VK-публикация продуктов на стену сообщества ----------------

VK_GROUP_ID = "243065024"
VK_GROUP = "-" + VK_GROUP_ID
VK_API = "https://api.vk.com/method/"
VK_APIV = "5.199"
_VK_STOP = {"flag": False}


def _vk_token():
    try:
        return open(os.path.join(WORK, "vk_token"),
                    encoding="utf-8").read().strip() or ""
    except Exception:
        return ""


def _vk_call(method, **params):
    tok = _vk_token()
    if not tok:
        return {"error": "нет токена — сначала #relay VKSET <токен>"}
    params.update(access_token=tok, v=VK_APIV)
    last = ""
    for delay in (0, 4, 10):
        if delay:
            time.sleep(delay)
        try:
            r = requests.post(VK_API + method, data=params, timeout=(8, 40))
            d = r.json()
            if "error" in d:
                err = d["error"]
                if err.get("error_code") in (6, 9, 10):
                    last = str(err.get("error_msg", ""))[:140]
                    continue
                return {"error": str(err.get("error_code", "")) + " " +
                        str(err.get("error_msg", ""))[:160]}
            return d.get("response", {})
        except Exception as e:
            last = str(e)[:140]
    return {"error": last or "нет ответа"}


_VK_TAG = re.compile(r"<[^>]+>")


def _vk_plain(html):
    """HTML объявления -> читаемый текст стены VK (ссылки отдельной строкой)."""
    t = html.replace("<br>", "\n").replace("<br/>", "\n").replace("<br />", "\n")
    t = re.sub(r'<a [^>]*href="([^"]+)"[^>]*>(.*?)</a>',
               lambda m: (m.group(2).strip() + ": " + m.group(1))
               if m.group(1) not in m.group(2) else m.group(2), t, flags=re.S)
    t = t.replace("</p>", "\n").replace("&quot;", '"').replace("&amp;", "&")
    t = t.replace("&nbsp;", " ").replace("&laquo;", "«").replace("&raquo;", "»")
    t = _VK_TAG.sub("", t)
    t = re.sub(r"[ \t]+\n", "\n", t)
    t = re.sub(r"\n{3,}", "\n\n", t)
    return t.strip()


# -*- coding: utf-8 -*-
"""SEO-хэштеги по продуктам (num -> теги). Используют relay v18.1 и генератор постов."""
VK_TAGS_MAP = {
    33: "#домашниезадания #школьник #мотивация",
    34: "#путешествиясдетьми #выходные #россия",
    35: "#автопутешествие #маршрут #россия",
    36: "#бюджет #финансы #планирование",
    37: "#автопутешествие #чеклист #дорога",
    38: "#семейныйбюджет #планирование #экономия",
    39: "#менюнанеделю #рецепты #экономия",
    40: "#нейросети #промпты #шаблоны",
    41: "#нейросети #промпты #перевод",
    42: "#дизайнинтерьера #нейросети #промпты",
    43: "#английскийязык #путешествия #разговорник",
    44: "#собеседование #карьера #чеклист",
    45: "#детскийпраздник #игры #сценарии",
    46: "#финансы #экономия #учетрасходов",
    47: "#школьник #самостоятельность #мотивация",
    48: "#семейныйбюджет #таблицы #финансы",
    49: "#школьник #режим #чеклист",
    50: "#маркетплейсы #продажи #бизнес",
    51: "#автопутешествие #чеклист #маршрут",
    52: "#telegram #промпты #контент",
    75: "#уборка #чеклист #чистота",
    76: "#семейныйбюджет #финансы #планирование",
    77: "#новыйгод #подготовка #праздник",
    78: "#бюджет #финансы #семья",
    79: "#планирование #семейныйбюджет #накопления",
    80: "#школьник #планирование #мотивация",
    81: "#налоговыйвычет #инструкция #финансы",
    82: "#школьник #режим #привычки",
    83: "#автопутешествие #маршруты #россия",
    84: "#telegram #продажи #скрипты",
    85: "#фотография #промпты #мобильнаясъемка",
    86: "#питомцы #уход #чеклист",
    88: "#кошка #уход #чеклист",
    90: "#английскийязык #разговорник #путешествия",
    92: "#менюнанеделю #экономия #рецепты",
    93: "#егэ #подготовка #экзамен",
    94: "#менюнанеделю #рецепты #планирование",
}


def _vk_tags(num):
    t = VK_TAGS_MAP.get(int(num), "")
    return " ".join("#" + w.lstrip("#") for w in t.split())


def _vk_post_text(p, site_url):
    """Пост продукта для VK: SEO-заголовок + текст карточки + сайт + теги."""
    num = int(p.get("num") or 0)
    price = int(p.get("price") or 390)
    raw_title = (p.get("title") or p.get("board_title") or "").split(" — ")[0].strip()
    if not raw_title:
        raw_title = "Гайд №" + str(num)
    head = ("📗 " + raw_title + " — купить PDF-гайд за " + str(price) +
            " ₽ | Магазин «Тройка»")
    body = _vk_plain(p.get("board_message") or p.get("load_desc") or "")
    ls = body.split("\n")
    if len(ls) >= 2 and ls[0].strip() and \
            ls[1].strip().startswith(ls[0].strip()):
        body = "\n".join(ls[1:])
    body = "\n".join(ln for ln in body.split("\n")
                     if "poleznye_gaidy" not in ln
                     and not ln.startswith("Сайт магазина")).strip()
    if "max.ru" not in body:
        body += ("\n\n🛒 Все гайды магазина: " + BOT_SHOP +
                 "\n📢 Канал с новинками: " + MAX_NAME + " (MAX) — " +
                 _max_url() +
                 "\n👥 Мы во ВКонтакте: группа «Тройки» " + VK_URL +
                 " • VK-канал новинок " + VK_CHANNEL_URL)
    site = ""
    if site_url:
        site = "\n\n🌐 Страница гайда на сайте: " + site_url
    tags = _vk_tags(num)
    if tags:
        tags = "\n\n" + tags + " #тройка #гайды #полезныематериалы"
    return (head + "\n\n" + body + site + tags).strip()


def _vk_results():
    fp = os.path.join(WORK, "vk_results.json")
    try:
        d = json.load(open(fp, encoding="utf-8"))
        return d if isinstance(d, dict) else {}
    except Exception:
        return {}


def _vk_results_save(d):
    json.dump(d, open(os.path.join(WORK, "vk_results.json"), "w",
                      encoding="utf-8"), ensure_ascii=False, indent=1)


def _vk_upload_photo(num):
    ip = _img_path(num)
    if not ip:
        return ""
    gid = VK_GROUP_ID
    try:
        up = _vk_call("photos.getWallUploadServer", group_id=gid)
        if not isinstance(up, dict) or "upload_url" not in up:
            return ""
        with open(ip, "rb") as f:
            u = requests.post(up["upload_url"], files={"photo": f},
                              timeout=(8, 90)).json()
        save = _vk_call("photos.saveWallPhoto", group_id=gid,
                        photo=u.get("photo", ""), server=u.get("server", ""),
                        hash=u.get("hash", ""))
        if isinstance(save, list) and save:
            return "photo%d_%s" % (save[0].get("owner_id"), save[0].get("id"))
    except Exception:
        pass
    return ""


def _cmd_vkset(tok):
    if not tok or len(tok) < 60:
        _send("#relay> формат: #relay VKSET <access_token одной строкой> "
              "(scope: wall,photos,groups,offline)")
        return
    open(os.path.join(WORK, "vk_token"), "w",
         encoding="utf-8").write(tok.strip())
    g = _vk_call("groups.getById", group_id=VK_GROUP_ID,
                 fields="members_count,screen_name")
    if isinstance(g, dict) and g.get("groups"):
        gi = g["groups"][0]
        _send("#relay> ✅ VK-токен сохранён. Группа: " +
              str(gi.get("name", "")) + " (club" + VK_GROUP_ID +
              ", участников: " + str(gi.get("members_count", "?")) +
              ")\nПревью поста: #relay VKPREVIEW <номер>\n"
              "Запуск публикации: #relay VKRUN · контроль: #relay VKSTATUS")
    else:
        _send("#relay> ⚠️ токен сохранён, но группа недоступна: " +
              str(g)[:160] + "\nПроверь scope и срок действия токена.")


def _cmd_vkrun(a=None, b=None):
    tok = _vk_token()
    if not tok:
        _send("#relay> ❌ VKRUN: нет токена. Сначала: #relay VKSET <токен>")
        return
    tasks = {}
    try:
        j = json.load(open(os.path.join(WORK, "tasks.json"), encoding="utf-8"))
        ps = j.get("products") if isinstance(j, dict) else j
        tasks = {int(p["num"]): p for p in ps
                 if str(p.get("num", "")).isdigit()}
    except Exception as e:
        _send("#relay> ❌ VKRUN: tasks.json не читается: " + str(e)[:80])
        return
    results = _site_results()
    vkres = _vk_results()
    nums = sorted(n for n in tasks
                  if a is None or (a <= n <= (b if b is not None else 10 ** 9)))
    todo = [n for n in nums if not vkres.get(str(n), {}).get("ok")]
    if not todo:
        _send("#relay> ✅ VKRUN: публиковать нечего (все " + str(len(nums)) +
              " продуктов уже на стене). Контроль: #relay VKSTATUS")
        return
    _send("#relay> 🚀 VKRUN: к публикации " + str(len(todo)) +
          " постов (club" + VK_GROUP_ID + "), пауза ~65 c. "
          "Остановка: #relay VKSTOP")
    _VK_STOP["flag"] = False
    posted, noimg = 0, []
    for i, num in enumerate(todo):
        if _VK_STOP["flag"]:
            _send("#relay> ⏹ VKRUN остановлен (осталось " +
                  str(len(todo) - i) + ")")
            break
        p = tasks[num]
        rdir = (results.get("dir", {}) or {}).get(str(num)) or {}
        text = _vk_post_text(p, rdir.get("url") or "")
        att = _vk_upload_photo(num)
        if not att:
            noimg.append(num)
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
        if (i + 1) % 5 == 0:
            _send("#relay> VKRUN: " + str(i + 1) + "/" + str(len(todo)) +
                  " готово, опубликовано " + str(posted))
        time.sleep(65)
    errs = ["№" + str(k) + ": " + str(v.get("err", ""))[:70]
            for k, v in sorted(vkres.items(), key=lambda kv: int(kv[0]))
            if isinstance(v, dict) and not v.get("ok")]
    rep = ["#relay> ✅ VKRUN завершён: опубликовано " + str(posted) + "/" +
           str(len(todo))]
    if noimg:
        rep.append("Без фото: " +
                   ", ".join("№" + str(x) for x in noimg[:20]))
    if errs:
        rep.append("Ошибки:\n" + "\n".join(errs[:10]))
    _send("\n".join(rep))



_VKP_BOT = "https://t.me/www5xxx_mk_75_bot"
_VKP_SITE = "https://x99999.ru"
_VKP_TG = "https://t.me/poleznye_gaidy"
_VKP_MAX = "https://max.ru/join/XAKkUYvdFyb1VR7u7LEcqLEmrFtEmVt7AfUa-_izNhs"


def _vk_ok(r):
    return isinstance(r, dict) and not r.get("error")


def _vk_upfile(upload_url, field, path):
    with open(path, "rb") as f:
        return requests.post(upload_url, files={field: f},
                             timeout=(8, 180)).json()


def _vk_page_wall_photo(path, caption=""):
    """Загрузка фото для постов/обложки (нужен токен пользователя)."""
    up = _vk_call("photos.getWallUploadServer", group_id=VK_GROUP_ID)
    if not _vk_ok(up):
        return None
    u = _vk_upfile(up["upload_url"], "photo", path)
    save = _vk_call("photos.saveWallPhoto", group_id=VK_GROUP_ID,
                    photo=u.get("photo", ""), server=u.get("server", ""),
                    hash=u.get("hash", ""), caption=caption)
    if isinstance(save, list) and save:
        return "%d_%s" % (save[0].get("owner_id"), save[0].get("id"))
    return None


def _vk_page_cover(idir, rep):
    cov = os.path.join(idir, "cover.png")
    if not os.path.exists(cov):
        rep.append("обложка: нет img/cover.png"); return
    done = False
    try:
        up = _vk_call("photos.getCoverUploadServer", group_id=VK_GROUP_ID)
        if _vk_ok(up):
            u = _vk_upfile(up["upload_url"], "file", cov)
            r = _vk_call("photos.saveCoverPhoto", group_id=VK_GROUP_ID,
                         photos=u.get("photos", ""), hash=u.get("hash", ""))
            done = _vk_ok(r)
    except Exception:
        pass
    if not done:
        try:
            pid = _vk_page_wall_photo(cov)
            if pid:
                done = _vk_ok(_vk_call("groups.edit", group_id=VK_GROUP_ID,
                                       cover_id=pid))
        except Exception:
            pass
    rep.append("обложка: " + ("ок" if done else "не вышло"))


def _vk_page_avatar(idir, rep):
    av = os.path.join(idir, "avatar.png")
    if not os.path.exists(av):
        rep.append("аватар: нет img/avatar.png"); return
    try:
        up = _vk_call("photos.getOwnerPhotoUploadServer", oid=VK_GROUP)
        if _vk_ok(up):
            u = _vk_upfile(up["upload_url"], "photo", av)
            r = _vk_call("photos.saveOwnerPhoto", owner_id=VK_GROUP,
                         photo=u.get("photo", ""), hash=u.get("hash", ""))
            rep.append("аватар: " + ("ок" if _vk_ok(r) else str(r)[:60]))
        else:
            rep.append("аватар: " + str(up.get("error", ""))[:60])
    except Exception as e:
        rep.append("аватар: ошибка " + str(e)[:60])


def _vk_page_album(idir, rep):
    try:
        files = [os.path.join(idir, "album%d.png" % i) for i in range(1, 7)]
        files = [f for f in files if os.path.exists(f)]
        if not files:
            rep.append("альбом: нет img/album1..6.png"); return
        alb = _vk_call("photos.createAlbum", group_id=VK_GROUP_ID,
                       title="Гайды в жизни 📚 фото сообщества",
                       description="Наши читатели и их гайды. Каталог: " + _VKP_SITE)
        aid = (alb.get("album_id") or alb.get("aid")
               if isinstance(alb, dict) else None)
        if not aid:
            rep.append("альбом: " + str(alb)[:60]); return
        up = _vk_call("photos.getUploadServer", group_id=VK_GROUP_ID,
                      album_id=aid)
        if not _vk_ok(up):
            rep.append("альбом: сервер загрузки недоступен"); return
        fl = []
        for i, f in enumerate(files, 1):
            fl.append(("file%d" % i, (os.path.basename(f),
                                      open(f, "rb").read(), "image/png")))
        u = requests.post(up["upload_url"], files=fl, timeout=(8, 240)).json()
        r = _vk_call("photos.save", group_id=VK_GROUP_ID, album_id=aid,
                     server=u.get("server", ""), photos_list=u.get("photos_list", ""),
                     hash=u.get("hash", ""))
        rep.append("альбом: %d фото — %s" % (
            len(r) if isinstance(r, list) else 0, "ок" if r else str(r)[:60]))
    except Exception as e:
        rep.append("альбом: ошибка " + str(e)[:60])


def _vk_page_topics(rep):
    try:
        have = set()
        g = _vk_call("board.getTopics", group_id=VK_GROUP_ID, preview=0)
        if isinstance(g, dict):
            have = {str(t.get("title", "")) for t in g.get("items", []) or []}
        made = 0
        for title, msg in [
            ("💬 Вопросы и ответы",
             "Задавайте вопросы о гайдах, оплате и файлах — отвечаем быстро. "
             "Бот-магазин: " + _VKP_BOT),
            ("⭐ Отзывы покупателей",
             "Купили гайд? Расскажите, что внедрили — отзывы помогают нам "
             "делать материалы лучше."),
        ]:
            if title in have:
                continue
            r = _vk_call("board.addTopic", group_id=VK_GROUP_ID,
                         title=title, text=msg)
            if _vk_ok(r):
                made += 1
        rep.append("обсуждения: +%d" % made)
    except Exception as e:
        rep.append("обсуждения: " + str(e)[:60])


def _vk_page_links(rep):
    try:
        g = _vk_call("groups.getById", group_id=VK_GROUP_ID, fields="links")
        have = {lk.get("url", "") for lk in
                ((g.get("groups") or [{}])[0].get("links") or [])}
        made = 0
        for url, text, desc in [
            (_VKP_BOT, "🛒 Купить гайд — бот-магазин",
             "Оплата картой/СБП, PDF приходит сразу после оплаты"),
            (_VKP_SITE, "🌐 Каталог всех гайдов — сайт",
             "PDF-гайды с чек-листами и шаблонами"),
            (_VKP_TG, "📢 Канал новинок (Telegram)", "Новые гайды и акции"),
            (_VKP_MAX, "💬 Сообщество в MAX", "Чат и новости"),
        ]:
            if url in have:
                continue
            r = _vk_call("groups.editLink", group_id=VK_GROUP_ID,
                         url=url, text=text, description=desc)
            if _vk_ok(r):
                made += 1
        rep.append("ссылки: +%d" % made)
    except Exception as e:
        rep.append("ссылки: " + str(e)[:60])


def _vk_page_pin(rep):
    try:
        n = len(_products()) if _products() else 102
        text = (
            "📚 Добро пожаловать в «Полезные гайды» — магазин практических "
            "PDF-инструкций!\n\n"
            "Мы делаем гайды, которые работают с первого вечера: чек-листы, "
            "таблицы, шаблоны и пошаговые планы без воды.\n\n"
            "🔥 Что у нас (%d+ гайдов):\n"
            "• 💰 Семейный бюджет и накопления\n"
            "• 🎒 Школьники: уроки, режим, мотивация\n"
            "• 🚗 Автопутешествия по России\n"
            "• 🧠 Нейросети и промпты для быта и работы\n"
            "• 🧹 Уборка, порядок, планирование недели\n\n"
            "🛒 КАК КУПИТЬ (30 секунд):\n"
            "1️⃣ Бот-магазин: %s\n"
            "2️⃣ Выбираете гайд и оплачиваете (карта / СБП)\n"
            "3️⃣ PDF приходит сразу в чат\n\n"
            "🌐 Каталог: %s\n📢 Новинки: %s\n"
            "☎️ +7 953 ***-**-05 • x99999@ya.ru • Константин\n\n"
            "#полезныегайды #pdfгайд #магазин #чеклист") % (
            n, _VKP_BOT, _VKP_SITE, _VKP_TG)
        att = ""
        cov = os.path.join(WORK, "img", "cover.png")
        if os.path.exists(cov):
            att = _vk_page_wall_photo(cov) or ""
        kw = {"attachments": att} if att else {}
        r = _vk_call("wall.post", owner_id=VK_GROUP, from_group=1,
                     message=text, **kw)
        if isinstance(r, dict) and r.get("post_id"):
            _vk_call("wall.pin", owner_id=VK_GROUP, post_id=r["post_id"])
            rep.append("закреп: ок (post %s%s)" % (r["post_id"],
                                                   ", с фото" if att else ""))
        else:
            rep.append("закреп: " + str(r)[:80])
    except Exception as e:
        rep.append("закреп: ошибка " + str(e)[:60])


def _vk_page_market(rep):
    try:
        j = json.load(open(os.path.join(WORK, "tasks.json"),
                           encoding="utf-8"))
        ps = j.get("products") if isinstance(j, dict) else j
        tasks = {int(p["num"]): p for p in ps
                 if str(p.get("num", "")).isdigit()}
        if not tasks:
            rep.append("маркет: tasks.json пуст"); return
        cat = 1
        try:
            cats = _vk_call("market.getCategories", count=1000)
            items = cats.get("items", []) if isinstance(cats, dict) else []
            for c in items:
                nm = str(c.get("name", "")).lower()
                if "электронн" in nm or ("книг" in nm and "журнал" in nm):
                    cat = c.get("id", 1); break
        except Exception:
            pass
        mres = _sc_load("vk_market", {})
        idir = os.path.join(WORK, "img")
        added, nophoto, errs = 0, 0, []
        for i, (num, p) in enumerate(sorted(tasks.items()), 1):
            if mres.get(str(num), {}).get("ok"):
                continue
            try:
                title = (p.get("title") or "").split(" — ")[0].strip() \
                        or ("Гайд №%d" % num)
                price = max(int(p.get("price") or 390), 1)
                brief = re.sub(r"\s+", " ",
                               (p.get("brief") or p.get("board_message") or "")
                               ).strip()[:600]
                buy = p.get("buy_link") or (_VKP_BOT + "?start=buy_%d" % num)
                desc = ("🛒 Купить мгновенно (карта/СБП, файл сразу после "
                        "оплаты): %s\n🌐 Все гайды: %s\n☎️ +7 953 ***-**-05 • "
                        "x99999@ya.ru\n\n%s\n%s" % (
                            buy, _VKP_SITE, brief,
                            VK_TAGS_MAP.get(num, "")))
                photo_id = None
                ip = _img_path(num)
                if not ip:
                    cand = os.path.join(idir, "prod_%d.png" % num)
                    ip = cand if os.path.exists(cand) else None
                if ip:
                    try:
                        up = _vk_call("photos.getMarketUploadServer",
                                      group_id=VK_GROUP_ID, main_photo=1)
                        u = _vk_upfile(up["upload_url"], "file", ip)
                        save = _vk_call("photos.saveMarketPhoto",
                                        group_id=VK_GROUP_ID,
                                        server=u.get("server", ""),
                                        photo=u.get("photo", ""),
                                        hash=u.get("hash", ""),
                                        crop_data=u.get("crop_data", ""),
                                        crop_hash=u.get("crop_hash", ""))
                        if isinstance(save, list) and save:
                            photo_id = save[0].get("id")
                    except Exception:
                        photo_id = None
                if not photo_id:
                    nophoto += 1
                kw = {"main_photo_id": photo_id} if photo_id else {}
                r = _vk_call("market.add", owner_id=VK_GROUP,
                             name=title[:100], description=desc[:1800],
                             category_id=cat, price=price, price_old=0, **kw)
                if isinstance(r, dict) and r.get("market_item_id"):
                    mres[str(num)] = {"ok": 1, "item": r["market_item_id"]}
                    added += 1
                else:
                    mres[str(num)] = {"ok": 0,
                                      "err": str(r.get("error", r))[:120]}
                    if len(errs) < 8:
                        errs.append("№%d %s" % (num, str(r)[:70]))
                _sc_save("vk_market", mres)
                if i % 20 == 0:
                    _send("#relay> VKPAGE маркет: " + str(i) + "/" +
                          str(len(tasks)) + " готово, добавлено " + str(added))
                time.sleep(1.2)
            except Exception as e:
                if len(errs) < 8:
                    errs.append("№%d %s" % (num, str(e)[:60]))
        rep.append("маркет: добавлено %d, без фото %d" % (added, nophoto))
        if errs:
            rep.append("маркет-ошибки:\n" + "\n".join(errs))
    except Exception as e:
        rep.append("маркет: ошибка " + str(e)[:80])


def _cmd_vkpage():
    rep = ["#relay> 🎨 VKPAGE — оформление club" + VK_GROUP_ID]
    try:
        r = _vk_call("wall.delete", owner_id=VK_GROUP, post_id=24)
        if isinstance(r, dict) and r.get("error"):
            rep.append("удаление черновика-24: " + str(r["error"])[:90])
        else:
            rep.append("тестовый черновик-24 удалён")
    except Exception as e:
        rep.append("удаление черновика-24: ошибка " + str(e)[:80])
    idir = os.path.join(WORK, "img")
    _vk_page_cover(idir, rep)
    _vk_page_avatar(idir, rep)
    _vk_page_album(idir, rep)
    _vk_page_topics(rep)
    _vk_page_links(rep)
    _vk_page_pin(rep)
    _send("#relay> 🎨 оформление:\n" + "\n".join(rep))
    _vk_page_market(rep)
    total = sum(1 for v in _sc_load("vk_market", {}).values()
                if isinstance(v, dict) and v.get("ok"))
    _send("#relay> ✅ VKPAGE готов. Маркет-товаров всего: " + str(total) +
          "\nДальше: #relay VKDAILY 12 2 (новинки на стену), "
          "#relay DUMP (файлы агенту)")


def _vk_auto_cycle():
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


def _cmd_vkstatus():
    vkres = _vk_results()
    tasks = 0
    try:
        j = json.load(open(os.path.join(WORK, "tasks.json"),
                           encoding="utf-8"))
        ps = j.get("products") if isinstance(j, dict) else j
        tasks = len(ps)
    except Exception:
        pass
    ok = [k for k, v in vkres.items()
          if isinstance(v, dict) and v.get("ok")]
    bad = [k for k, v in vkres.items()
           if isinstance(v, dict) and not v.get("ok")]
    rep = ("#relay> 📊 VKSTATUS: на стене " + str(len(ok)) + "/" +
           str(tasks) + " продуктов" +
           (", с ошибками: " + str(len(bad)) if bad else ""))
    det = ["№" + k + " post_id=" + str(vkres[k].get("post_id"))
           for k in ok[:12]]
    if det:
        rep += "\n" + "\n".join(det)
    if bad:
        rep += "\nОшибки: " + ", ".join("№" + k for k in bad[:15])
    _send(rep)


def _vk_preview(num):
    p = None
    try:
        j = json.load(open(os.path.join(WORK, "tasks.json"),
                           encoding="utf-8"))
        ps = j.get("products") if isinstance(j, dict) else j
        for q in ps:
            if str(q.get("num")) == str(num):
                p = q
                break
    except Exception:
        pass
    if not p:
        _send("#relay> нет карточки №" + str(num))
        return
    results = _site_results()
    rdir = (results.get("dir", {}) or {}).get(str(num)) or {}
    t = _vk_post_text(p, rdir.get("url") or "")
    _send("#relay> 👁 Превью поста №" + str(num) + ":\n" + t[:3600])


def _db():
    """БД бота (troika.db) — доступна, т.к. релей живёт в одном процессе с агентом."""
    try:
        import db as _dbm
        return _dbm
    except Exception:
        return None


def _esc(t):
    return (t or "").replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def _contacts_line():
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


def _task_message(pid, price, hook, desc, bullets):
    """Полный HTML объявления (новый стандарт): абзацы, жирный, иконки, 3 ссылки."""
    deep = f"{BOT_SHOP}?start=buy_{pid}"
    b = "<br>".join("— " + _esc(x) for x in bullets) if bullets else "— пошаговые материалы из гайда"
    return (
        f"<p><strong>{_esc(hook)}</strong></p>"
        f"<p>{_esc(desc)}</p>"
        f"<p>📐 <strong>ЧТО ВНУТРИ:</strong><br>{b}</p>"
        f"<p>📄 <strong>ФОРМАТ:</strong> PDF-файл &nbsp;•&nbsp; 💰 <strong>ЦЕНА:</strong> {price} ₽."
        f"<br>Оплата по СБП или карте прямо в боте — файл приходит в чат автоматически сразу после оплаты, 24/7.</p>"
        f"<p>📲 <strong>КАК ПОЛУЧИТЬ (2 минуты):</strong><br>"
        f"1. Откройте <a href=\"{deep}\">страницу продукта в магазине «Тройка»</a> — бот сразу покажет этот гайд.<br>"
        f"2. Оплатите {price} ₽ в боте: СБП или карта.<br>"
        f"3. Нажмите «✅ Я оплатил» — файл придёт автоматически.</p>"
        f"<p>🛒 <strong>Все гайды магазина:</strong> <a href=\"{BOT_SHOP}\">страница магазина «Тройка»</a><br>"
        f"📢 <strong>Канал с новинками:</strong> <a href=\"{_max_url()}\">{MAX_NAME}</a> (MAX)<br>"
        f"👥 <strong>Мы во ВКонтакте:</strong> <a href=\"{VK_URL}\">группа «Тройки»</a> • "
        f"<a href=\"{VK_CHANNEL_URL}\">VK-канал новинок</a></p>"
        f"<p>📇 <strong>Контакты:</strong> {_contacts_line()}</p>"
    )


def _task_dir_desc(pid, price, hook, desc):
    deep = f"{BOT_SHOP}?start=buy_{pid}"
    return (
        f"<p>{_esc(hook)} {_esc(desc[:200])}</p>"
        f"<p>💰 Цена: <strong>{price} ₽</strong> — оплата в боте (СБП или карта), файл приходит автоматически.</p>"
        f"<p>📲 Получить: <a href=\"{deep}\">страница продукта в боте «Тройки»</a><br>"
        f"🛒 Все гайды: <a href=\"{BOT_SHOP}\">магазин «Тройка»</a><br>"
        f"📢 Канал новинок: <a href=\"{_max_url()}\">{MAX_NAME}</a> (MAX)<br>"
        f"👥 ВКонтакте: <a href=\"{VK_URL}\">группа «Тройки»</a> • "
        f"<a href=\"{VK_CHANNEL_URL}\">VK-канал новинок</a></p>"
        f"<p>📇 Контакты: {_contacts_line()}</p>"
    )


def _build_task_from_product(p):
    """tasks-запись из строки products БД бота (новый формат объявлений)."""
    pid = int(p["id"])
    price = int(p.get("price_rub") or 390)
    title = (p.get("title") or "").strip()
    desc = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", p.get("description") or "")).strip()
    m = re.match(r"(.{30,160}?[.!?])\s", desc)
    hook = m.group(1) if m else (desc[:140] or title)
    bullets = []
    try:
        for sec in (_db().content_of(p) or [])[:5]:
            bt = ""
            if isinstance(sec, dict):
                bt = str(sec.get("title") or sec.get("h") or sec.get("heading") or "")[:80]
            elif isinstance(sec, str):
                bt = sec[:80]
            bt = bt.strip()
            if bt:
                bullets.append(bt)
    except Exception:
        pass
    deep = f"{BOT_SHOP}?start=buy_{pid}"
    board_title = f"{title} — купить за {price} ₽"
    msg = _task_message(pid, price, hook, desc, bullets)
    _cfgc = _scfg()
    brief = (f"{title} за {price} ₽ (PDF). {desc[:140]}… "
             f"Получить: {deep} | Все гайды: {BOT_SHOP} | Канал в MAX: {_max_url()} | "
             f"Контакты: {_cfgc.get('ad_phone', '')}, {_cfgc.get('contact_email', '')}")
    return {
        "num": pid, "price": price, "buy_link": deep, "shop_url": BOT_SHOP,
        "title": board_title,
        "load_title": f"{title} (PDF-гайд)",
        "dir_title": f"{title} — магазин «Тройка»",
        "brief": brief[:400],
        "board_message": msg, "load_desc": msg,
        "dir_desc": _task_dir_desc(pid, price, hook, desc),
        "image": f"gaid_{pid}.jpg",
    }


def _cmd_sync(full=False):
    """Пересобрать tasks.json из опубликованных товаров БД бота (новые — добавить)."""
    d = _db()
    if not d:
        _send("#relay> ❌ SYNC: БД бота недоступна (релей отдельно от агента?)")
        return
    rows = d.products(status="published")
    if not rows:
        _send("#relay> SYNC: в БД нет опубликованных товаров")
        return
    tp = os.path.join(WORK, "tasks.json")
    try:
        cur = json.load(open(tp, encoding="utf-8"))
        cur = cur.get("products") if isinstance(cur, dict) else (cur or [])
    except Exception:
        cur = []
    by_num = {}
    for q in cur:
        try:
            by_num[int(q["num"])] = q
        except Exception:
            pass
    added, skipped = [], 0
    for p in rows:
        try:
            t = _build_task_from_product(p)
        except Exception as e:
            added.append(f"№{p.get('id')}: ошибка {str(e)[:60]}")
            continue
        if t["num"] not in by_num or full:
            if not _img_path(t["num"]):
                # нет фото — объявление без картинки не публикуем (условие проекта)
                skipped += 1
                continue
            by_num[t["num"]] = t
            added.append(f"№{t['num']} «{t['title'][:40]}…»")
    if skipped:
        added.append(f"(без фото пропущено {skipped})")
    tasks = {"products": [by_num[k] for k in sorted(by_num)]}
    json.dump(tasks, open(tp, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    nums = sorted(by_num)
    _send(f"#relay> 🔄 SYNC{' ALL — карточки пересобраны по шаблону с VK-ссылкой' if full else ''}: tasks.json теперь {len(by_num)} товаров (№{nums[0]}–№{nums[-1]}). "
          f"Новые: {('; '.join(added[:8]) + (' …' if len(added) > 8 else '')) if added else 'нет'}\n"
          f"Фото новых: канал + подпись #relay IMG <номер>. Публикация на сайт: #relay RUN")


def _seedrun():
    with _lock:
        d = _db()
        if not d:
            _send("#relay> ❌ SEEDRUN: БД бота недоступна")
            return
        fp = os.path.join(WORK, "opportunities.json")
        try:
            data = json.load(open(fp, encoding="utf-8"))
        except Exception as e:
            _send(f"#relay> ❌ SEEDRUN: нет opportunities.json ({str(e)[:80]})")
            return
        ok, dup = 0, 0
        for o in data:
            try:
                r = d.add_opportunity(o)
                ok += 1 if r > 0 else 0
                dup += 1 if r == -1 else 0
            except Exception:
                dup += 1
        # заморозка автопилота, чтобы фабрика не перехватила партию между SEEDRUN и MAKE
        d.set_setting("factory_interval_h", "999")
        d.set_setting("scout_interval_h", "999")
        _send(f"#relay> 🌱 SEEDRUN: возможностей добавлено {ok}, дублей пропущено {dup}. "
              f"Автопилот фабрики заморожен до MAKE. Дальше: #relay MAKE <сколько>")


def _cmd_make(n):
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
        cjk = re.compile(r"[\u3040-\u30ff\u3400-\u4dbf\u4e00-\u9fff\uf900-\ufaff]")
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
              f"в канал вышло {published}. Дальше: #relay SYNC, фото, #relay RUN")


def _form_dump(section):
    gs = requests.Session(); gs.headers.update(UA)
    try:
        _get_form(gs, section)
        s = gs
    except Exception:
        if not _lock.acquire(timeout=8):
            _send("#relay> FORM: замок занят другой задачей — повторите позже")
            return
        try:
            s, logged = _site_login()
        finally:
            _lock.release()
        if s is None:
            _send("#relay> FORM: вход не удался и гостевая форма недоступна: "
                  + str(logged)[:180])
            return
        try:
            h = _get_form(s, section)
        except Exception as e:
            _send(f"#relay> FORM {section}: форма не загрузилась: {str(e)[:120]}")
            return
        open(os.path.join(WORK, f"form_debug_{section}.html"), "w",
             encoding="utf-8").write(h)
        lines = [f"FORM {section}: {len(h)} байт, поля:"]
        for mm in re.finditer(r"<(input|select|textarea)[^>]*>", h, re.I):
            t = mm.group(0)
            tag = mm.group(1).lower()
            nm = re.search(r'name=["\']?([^"\'>\s]+)', t, re.I)
            if not nm:
                continue
            ty = re.search(r'type=["\']?([^"\'>\s]+)', t, re.I)
            lines.append(f"  {(ty.group(1).lower() if ty else tag)}:{nm.group(1)}")
        for grp in sorted(set(re.findall(r'name=["\'](ocat|ad_type|filter\d+)["\']', h, re.I))):
            vals = re.findall(r'name=["\']' + grp + r'["\'][^>]*value=["\']?([^"\'> ]+)',
                              h, re.I)[:10]
            lines.append(f"  GROUP {grp}: {vals}")
        for i in range(0, len(lines), 40):
            _send("\n".join(lines[i:i + 40]))
        _send("#relay> FORM: полный HTML формы сохранён на хосте (form_debug_"
              + section + ".html)")


def _seed_save(m):
    n, total, chunk = int(m.group(1)), int(m.group(2)), m.group(3)
    _seed_parts.setdefault(total, {})[n] = chunk
    if len(_seed_parts[total]) == total:
        b64 = "".join(_seed_parts[total][i] for i in range(1, total + 1))
        try:
            data = base64.b64decode(b64)
            json.loads(data)  # валидация
            open(os.path.join(WORK, "opportunities.json"), "wb").write(data)
            _send(f"#relay> 🌱 SEED получен: {len(json.loads(data))} возможностей ✅ "
                  f"Дальше: #relay SEEDRUN")
        except Exception as e:
            _send(f"#relay> ошибка сборки opportunities.json: {str(e)[:150]}")
        _seed_parts.clear()
    else:
        _send(f"#relay> часть {n}/{total} принята")


def _enabled():
    return not os.path.exists(os.path.join(WORK, "off"))


def _images_note():
    n = _images_count()
    if n < 20:
        _send(f"#relay> фото получено {n}/20. Пришлите каждое фото в канал с подписью "
              f"#relay IMG <номер товара>. Номера — команда GOODS.")


def _accept_photo(mid, photo):
    idir = os.path.join(WORK, "img")
    os.makedirs(idir, exist_ok=True)
    try:
        r = requests.get(photo, timeout=60, headers=UA)
        ext = ".jpg"
        p = os.path.join(idir, f"photo_{mid}{ext}")
        open(p, "wb").write(r.content)
        return True
    except Exception:
        return False



# ---------- v3.4: вход команд через Bot API getUpdates ----------
_UPD_OFF = os.path.join(WORK, "upd_offset.txt")
_upd_offset = None


def _proc_channel_post(mid, text, photo_bytes):
    """Обработка одного поста канала (общая для входа через tgbot и скрейпа)."""
    global _last_id
    with _post_lock:
        if mid and mid <= _last_id:
            return
        _last_id = mid or _last_id
        _save_last_id()
        cap_m = re.search(r"#relay IMG (\d+)", text or "")
        if cap_m and photo_bytes is not None:
            idir = os.path.join(WORK, "img")
            os.makedirs(idir, exist_ok=True)
            num = cap_m.group(1)
            src = os.path.join(idir, f"photo_{mid}.jpg")
            try:
                open(src, "wb").write(photo_bytes)
                os.replace(src, os.path.join(idir, f"gaid_{num}.jpg"))
                _send(f"#relay> фото для товара №{num} принято ✅")
            except Exception as e:
                _send(f"#relay> фото №{num} не сохранено: {str(e)[:120]}")
            return
        if not text or text.startswith("#relay>"):
            return
        if text.startswith("#relay "):
            try:
                _handle(text)
            except Exception as e:
                _send(f"#relay> ошибка команды: {str(e)[:160]}")


def _poll_updates():
    """Официальный вход: getUpdates (не зависит от блокировок t.me/s).
    Возвращает число обработанных апдейтов; -1 — сам канал недоступен."""
    global _upd_offset
    try:
        off = None
        try:
            off = int(open(_UPD_OFF).read().strip())
        except Exception:
            off = None
        params = {"timeout": 0}
        if off:
            params["offset"] = off
        r = requests.get(f"https://api.telegram.org/bot{TOKEN}/getUpdates",
                         params=params, timeout=25)
        data = r.json()
        if not data.get("ok"):
            return -1
        ups = data.get("result", [])
        n = 0
        for u in ups:
            cp = u.get("channel_post") or u.get("edited_channel_post") or {}
            if not cp:
                continue
            text = (cp.get("text") or cp.get("caption") or "").strip()
            photo_bytes = None
            ph = (cp.get("photo") or [None])[-1]
            if ph:
                try:
                    pf = requests.get(
                        f"https://api.telegram.org/bot{TOKEN}/getFile",
                        params={"file_id": ph["file_id"]}, timeout=25).json()
                    fp = (pf.get("result") or {}).get("file_path")
                    if fp:
                        photo_bytes = requests.get(
                            f"https://api.telegram.org/file/bot{TOKEN}/{fp}",
                            timeout=60).content
                except Exception:
                    photo_bytes = None
            before = _last_id
            _proc_channel_post(cp.get("message_id", 0), text, photo_bytes)
            if _last_id != before:
                n += 1
        mx = max((u["update_id"] for u in ups), default=0)
        if mx:
            _upd_offset = mx + 1
            try:
                open(_UPD_OFF, "w").write(str(_upd_offset))
            except Exception:
                pass
        return n
    except Exception:
        return -1


# ============================================================
# ==============  v2.0 · СКАУТ → ФАБРИКА → РЕКЛАМЩИК  ========
# ============================================================

SC_DIR = os.path.join(WORK, "scout")
os.makedirs(SC_DIR, exist_ok=True)

DEFAULT_CFG = {
    "auto": False,
    "per_site_day": 2,      # публикаций на одну площадку в день
    "total_day": 12,        # публикаций всего в день по всем площадкам
    "pause_min": 20,        # пауза между публикациями, сек
    "pause_max": 40,
    "auto_scout_h": 4,      # период разведки в автопилоте (круглосуточный скан интернета)
    "auto_adv_h": 2,        # период размещений в автопилоте
    "auto_vk_h": 12,        # v19.1: период VK-работника (стена club243065024)
    "auto_vk_n": 2,         # v19.1: сколько новинок за цикл VK-работника
    "email_base": "troika.shop.ads@gmail.com",  # ящик админа: +метки падают в один инбокс
    "ad_phone": "+7 953 ***-**-05",  # v14: телефон по умолчанию (doski.ru требует E-mail ИЛИ телефон); #relay PHONE меняет
    "ad_name": "Константин",
    "city": "Красноярск",
    # v19: паузы между площадками и видимая контактная строка в объявлениях
    "board_pause_min": 30,            # сек — отдых между площадками в цикле ADV
    "board_pause_max": 60,
    "contact_email": "x99999@ya.ru",  # почта в тексте объявлений
}


def _sc_load(name, default):
    p = os.path.join(SC_DIR, name + ".json")
    if os.path.exists(p):
        try:
            return json.load(open(p, encoding="utf-8"))
        except Exception:
            pass
    return default


def _sc_save(name, obj):
    p = os.path.join(SC_DIR, name + ".json")
    tmp = p + ".tmp"
    json.dump(obj, open(tmp, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    os.replace(tmp, p)


def _scfg():
    cfg = dict(DEFAULT_CFG)
    cfg.update(_sc_load("config", {}))
    if not cfg.get("ad_phone"):
        # v14: телефон по умолчанию — доски вида «Обязательно укажите или свой
        # E-mail или телефон» (doski.ru) валили публикацию с пустым полем
        cfg["ad_phone"] = DEFAULT_CFG["ad_phone"]
    return cfg


def _sc_log(line):
    stamp = time.strftime("%d.%m %H:%M")
    try:
        open(os.path.join(SC_DIR, "scout_log.txt"), "a", encoding="utf-8").write(f"[{stamp}] {line}\n")
    except Exception:
        pass


def _stoplist():
    return set(_sc_load("stoplist", [
        # гиганты и площадки со строгими правилами — СКАУТ их не предлагает
        "avito.ru", "youla.ru", "vk.com", "ok.ru", "dzen.ru", "youtube.com", "pikabu.ru",
        "ozon.ru", "wildberries.ru", "market.yandex.ru", "aliexpress.ru", "avito.ma",
        "auto.ru", "drom.ru", "cian.ru", "domclick.ru", "hh.ru", "superjob.ru", "habr.com",
        "vc.ru", "dtf.ru", "reddit.com", "wikipedia.org", "github.com", "t.me", "telegram.org",
        "facebook.com", "instagram.com", "twitter.com", "x.com", "tiktok.com", "irr.ru",
    ]))


def _stoplist_add(domain):
    sl = _sc_load("stoplist", [])
    d = _norm_domain(domain)
    if d and d not in sl:
        sl.append(d)
        _sc_save("stoplist", sl)


def _stoplist_remove(domain):
    sl = _sc_load("stoplist", [])
    d = _norm_domain(domain)
    if d in sl:
        sl.remove(d)
        _sc_save("stoplist", sl)
        sites = _sc_load("sites", {})
        if d in sites:
            sites[d]["status"] = "new"
            _sc_save("sites", sites)


_BLOCK_RE = re.compile(
    r"(avito|youla|vk\.com|ok\.ru|dzen|youtube|youtu\.be|pikabu|reddit|ozon|wildberries|"
    r"yandex|ya\.ru|market\.|google|bing\.|mojeek|duckduckgo|yahoo|baidu|github|gitlab|"
    r"stackoverflow|habr|vc\.ru|dtf|wikipedia|livejournal|instagram|facebook|twitter|"
    r"tiktok|telegram|t\.me|tgstat|telemetr|hh\.ru|superjob|cian|domclick|drom|auto\.ru|"
    r"aliexpress|lamoda|wixsite|w3schools|php\.net|mysite\.ru|narod\.ru|docs\.|\.pdf$|"
    r"facebook\.com|linkedin|vk\.ru|ok\.ru|sberbank|gismeteo|yandex\.ru|kinopoisk)",
    re.I)

_RELEVANT_RE = re.compile(
    r"(доск[аиу]|объявлен|board|ads|classified|baraholka|барахолк|announce|obyavl|"
    r"объявления|обьявления|doska|obyavleniya)", re.I)


def _norm_domain(u):
    u = (u or "").strip().lower()
    u = re.sub(r"^https?://", "", u)
    u = re.sub(r"^www\.", "", u)
    u = u.split("/")[0].split("?")[0].split(":")[0]
    return u if re.match(r"^[a-z0-9\-]+(\.[a-z0-9\-]+)+$", u) else ""


# ---------------- СКАУТ: поисковики ----------------
QUERIES = [
    "доска объявлений добавить объявление бесплатно",
    "разместить объявление бесплатно доска объявлений Россия",
    "добавить объявление на доску объявлений онлайн",
    "доска объявлений подать объявление без регистрации",
    "free classified ads Russia post ad online",
    "доска частных объявлений добавить товар",
    "барахолка разместить объявление о продаже",
    "сайт объявлений бесплатное размещение с фото",
    "добавить объявление на сайт бесплатно без регистрации",
    "разместить объявление онлайн форма добавления",
    "каталог сайтов добавить свой сайт бесплатно",
    "сайт объявлений подать объявление регистрация",
]
# движки: СКАУТ перебирает их по очереди, пока не наберёт кандидатов
# (датацентр-IP часто блокируют — поэтому движков много и ошибки глотаются)
ENGINES = ("bing", "mojeek", "mailru", "yandex", "ddg", "ddglite", "yahoo",
           "ecosia", "startpage")   # v14: +2 движка на случай блокировок датацентр-IP

_ENGINE_INTERNAL = re.compile(
    r"(bing\.com|microsoft|msn\.com|duckduckgo|mojeek|go\.mail\.ru|mail\.ru|img\.mail\.ru|"
    r"yandex|ya\.ru|clck\.|yabs|yastat|mc\.yandex|doubleclick|goo\.gl|recaptcha|gstatic|"
    r"ecosia\.org|startpage\.com)",
    re.I)


def _parse_ddg(html):
    out = []
    for m in re.finditer(r'uddg=([^&"\'<>]+)', html):
        u = urllib.parse.unquote(m.group(1))
        if u.startswith("http"):
            out.append(u)
    return out


def _parse_bing(html):
    return re.findall(r'<h2[^>]*><a[^>]*href="(http[^"]+)"', html)


def _parse_mojeek(html):
    return (re.findall(r'<a class="title[^"]*" href="(http[^"]+)"', html)
            or re.findall(r'<h2><a href="(http[^"]+)"', html))


def _parse_yahoo(html):
    """Yahoo заворачивает ссылки: r.search.yahoo.com/.../RU=<закодированный URL>/RK=..."""
    out = []
    for m in re.finditer(r'[?&/]RU=([^&"/]+)', html):
        u = urllib.parse.unquote(m.group(1))
        if u.startswith("http"):
            out.append(u)
    return out


def _generic_links(html):
    """Внешние ссылки из любой выдачи (для движков без стабильной разметки)."""
    seen, out = set(), []
    for m in re.finditer(r'href="(https?://[^"\'<> ]+)"', html):
        u = m.group(1)
        if _ENGINE_INTERNAL.search(u) or u in seen:
            continue
        seen.add(u)
        out.append(u)
    return out


def _se_fetch(engine, q):
    """Возвращает список URL из поисковой выдачи. Ошибки глотаются."""
    out = []
    try:
        if engine == "ddg":
            r = requests.get("https://html.duckduckgo.com/html/", params={"q": q},
                             headers=UA, timeout=30)
            out = _parse_ddg(r.text) or _generic_links(r.text)
        elif engine == "bing":
            r = requests.get("https://www.bing.com/search",
                             params={"q": q, "setmkt": "ru-RU", "count": "25"},
                             headers=UA, timeout=30)
            out = _parse_bing(r.text) or _generic_links(r.text)
        elif engine == "mojeek":
            r = requests.get("https://www.mojeek.com/search", params={"q": q},
                             headers=UA, timeout=30)
            out = _parse_mojeek(r.text) or _generic_links(r.text)
        elif engine == "mailru":
            r = requests.get("https://go.mail.ru/search", params={"q": q},
                             headers=UA, timeout=30)
            out = _generic_links(r.text)
        elif engine == "ddglite":
            r = requests.get("https://lite.duckduckgo.com/lite/", params={"q": q},
                             headers=UA, timeout=30)
            out = _parse_ddg(r.text) or _generic_links(r.text)
        elif engine == "yahoo":
            r = requests.get("https://search.yahoo.com/search",
                             params={"q": q, "ei": "UTF-8"}, headers=UA, timeout=30)
            out = _parse_yahoo(r.text) or _generic_links(r.text)
        elif engine == "yandex":
            r = requests.get("https://yandex.ru/search/", params={"text": q},
                             headers=UA, timeout=30)
            out = _generic_links(r.text)
        elif engine == "ecosia":
            r = requests.get("https://www.ecosia.org/search", params={"q": q},
                             headers=UA, timeout=30)
            out = _generic_links(r.text)
        elif engine == "startpage":
            r = requests.get("https://www.startpage.com/sp/search", params={"query": q},
                             headers=UA, timeout=30)
            out = _generic_links(r.text)
    except Exception as e:
        _sc_log(f"поисковик {engine}: {str(e)[:100]}")
    return out


def _catalog_candidates():
    """Запасной источник кандидатов: каталог досок doski.ru («Все доски»).
    Работает даже когда поисковики блокируют датацентр-IP."""
    out, seen = [], set()
    r = _get("https://www.doski.ru/")
    if not r or r.status_code >= 400:
        return out
    for u in _generic_links(r.text):
        d = _norm_domain(u)
        if (not d or d in seen or d.endswith("doski.ru") or _BLOCK_RE.search(d)):
            continue
        seen.add(d)
        out.append(d)
    return out


def _scout_cycle():
    """Один цикл разведки: движки перебираются по очереди (2 запроса каждый),
    пока не наберётся 8 кандидатов → проверка → реестр."""
    if not _enabled():
        return
    with _lock:
        _abort.clear()
        cfg = _scfg()
        sites = _sc_load("sites", {})
        stop = _stoplist()
        qi = int(time.time() // 3600) % len(QUERIES)
        q_pair = [QUERIES[qi], QUERIES[(qi + 1) % len(QUERIES)]]
        ri = int(time.time() // 3600) % len(ENGINES)
        order = ENGINES[ri:] + ENGINES[:ri]     # стартуем с нового движка каждый цикл
        cands, seen, silent = [], set(), []
        for engine in order:
            if _abort.is_set() or len(seen) >= 8:
                break
            got = 0
            for q in q_pair:
                if _abort.is_set():
                    break
                for u in _se_fetch(engine, q):
                    d = _norm_domain(u)
                    if (not d or d in seen or d in stop or d in sites
                            or _BLOCK_RE.search(d)):
                        continue
                    if os.path.exists(os.path.join(SC_DIR, "stop_extra", d)):
                        continue
                    seen.add(d)
                    cands.append(d)
                    got += 1
            if got:
                _sc_log(f"СКАУТ: движок {engine}: кандидатов {got}")
            else:
                silent.append(engine)
        if len(seen) < 5:                      # поисковики дали мало — добираем из каталога досок
            extra = [d for d in _catalog_candidates()
                     if d not in seen and d not in sites and d not in stop]
            for d in extra[:10]:
                seen.add(d)
                cands.append(d)
            if extra:
                _sc_log(f"СКАУТ: добор из каталога doski.ru: {min(len(extra), 10)} доменов")
        new, ready, dead = 0, [], 0
        for d in cands[:10]:
            if _abort.is_set():
                break
            st = _classify_with_limit(d, cfg)
            sites[d] = st
            _sc_save("sites", sites)
            if st["status"] == "dead" or st["status"] == "skip":
                dead += 1
            else:
                new += 1
                if st["status"] in ("ready", "needs_reg"):
                    ready.append(f"{d} [{st['status']}{' / капча' if st.get('captcha') else ''}]")
            time.sleep(random.uniform(6, 10))
        _sc_log(f"СКАУТ: новых {new}, готовых {len(ready)}, отбраковано {dead}; "
                f"молчат: {', '.join(silent) or 'нет'}")
        if not cands:
            _send("#relay> 🔭 СКАУТ: поисковики не дали ни одной площадки. IP "
                  "датацентра, вероятно, блокируется (журнал: relay_work/scout/"
                  "scout_log.txt). Решение: добавьте доски вручную — "
                  "#relay ADDSITE <url> — или повторите SCOUT позже.")
            return
        msg = (f"#relay> 🔭 СКАУТ готов: проверено {len(cands[:10])} новых доменов, "
               f"площадок добавлено {new}, отбраковано {dead}.")
        if ready:
            msg += "\nГотовые к работе:\n" + "\n".join(ready[:8])
        if silent:
            msg += f"\n(молчали движки: {', '.join(silent)})"
        msg += f"\nВсего в реестре: {len(sites)}. Детали: SITES · запуск: ADV"
        _send(msg)


# ------------- v19: ТРЕНДЫ РОССИИ → ТЕМЫ ДЛЯ ФАБРИКИ -------------
TRENDS_RSS = "https://trends.google.com/trending/rss?geo=RU"


def _trends_fetch():
    """Горячие поисковые запросы России (Google Trends RSS — работает с любого IP)."""
    try:
        r = requests.get(TRENDS_RSS, headers=UA, timeout=25)
        r.raise_for_status()
    except Exception as e:
        _sc_log(f"ТРЕНДЫ: источник недоступен: {str(e)[:120]}")
        return []
    items = re.findall(r"<title>(?:<!\[CDATA\[)?(.*?)(?:\]\]>)?</title>", r.text, re.S)
    return [re.sub(r"\s+", " ", t).strip() for t in items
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
        msg += (f"\n✅ Новых тем для Фабрики: {added} — уже в очереди на производство."
                "\nЗапуск производства: #relay MAKE 2")
    elif topics:
        msg += "\nТемы отфильтрованы как дубли — Фабрика уже получала похожие."
    else:
        msg += "\nТемы не сформированы: " + (err or "LLM недоступен")
        msg += "\nСырые тренды: " + ", ".join(tr[:5])
    _send(msg)


# ---------------- ВЕРИФИКАТОР: формы и движки ----------------
def _req_session():
    s = requests.Session()
    s.headers.update(UA)
    return s


def _decode(r):
    """Нормализует decoding ответа: сайты без charset в заголовке ломают кириллицу."""
    if not r.encoding or r.encoding.lower() == "iso-8859-1":
        try:
            r.encoding = r.apparent_encoding or r.encoding
        except Exception:
            pass
    return r


def _enc_post_data(data, enc):
    """Кодирует значения POST-формы в кодировку сайта. doski.ru и старые доски —
    windows-1251; requests по умолчанию шлёт UTF-8, сервер читает текст как
    кракозябры («Ð“Ð°Ð¹…») и бракует объявление («большое количество символов
    в ВЕРХНЕМ РЕГИСТРЕ», «Регистр изменён»)."""
    if not enc or enc.lower().replace("-", "") in ("utf8",):
        return data
    out = {}
    for k, v in data.items():
        if isinstance(v, str):
            try:
                out[k] = v.encode(enc, "replace")
            except Exception:
                out[k] = v
        else:
            out[k] = v
    return out


def _base_url(u):
    m = re.match(r"(https?://[^/]+)", u or "")
    return (m.group(1) + "/") if m else (u or "")


def _fill_chooser(s, page_html, page_url, form, data, cfg):
    """Доски с попап-рубрикатором (стиль doski.ru): hidden cat/reg пустые,
    рубрика и регион выбираются поиском do.php?tp=3 (рубрика) и tp=4 (регион).
    Лист рубрики отдаёт JS «cat').value=NNN» и селект типа объявления
    («Продам» = 1). Рубрику ищем по словам «книги/журналы/обучение»
    (наши PDF-гайды), регион — по cfg["city"]."""
    base = _base_url(page_url)
    mid = re.search(r"do=7&id=(\d+)", page_html)

    def _q(tp, word):
        w = urllib.parse.quote(word.encode("windows-1251", "replace"))
        rr = _get(f"{base}do.php?tp={tp}&sr={w}", s, timeout=25)
        return rr.text if rr else ""

    # рубрика + тип объявления
    if data.get("cat", "") in ("", "0"):
        for word in ("книги", "журналы", "обучение", "услуги"):
            t3 = _q(3, word)
            # только блок «Найдены…», иначе поймаем «Прочее разное» из бокового дерева
            leaf = re.search(r"Найдены следующие рубрики.*?Mn\(8,\d+,(\d+)\)", t3, re.S) \
                or re.search(r"Mn\(8,0,(\d+)\)", t3) \
                or re.search(r"Mn\(8,\d+,(\d+)\)", t3)
            if leaf:
                data["cat"] = leaf.group(1)
                break
    if data.get("cat"):
        if mid:
            rr = _get(f"{base}post.php?do=8&id={mid.group(1)}&id2={data['cat']}", s, timeout=25)
            lt = rr.text if rr else ""
            setcat = re.search(r"cat['\"]?\)\.value=(\d+)", lt)
            if setcat:
                data["cat"] = setcat.group(1)
            opts = re.findall(r"<option value=(\d+)>", lt)
            prod = re.search(r"<option value=(\d+)>(?:Продам|Прода)", lt)
            if prod:
                data["mtp"] = prod.group(1)
            elif [o for o in opts if o != "0"]:
                data["mtp"] = [o for o in opts if o != "0"][0]
    # регион: город ПЛОЩАДКИ (для doski каждый город — отдельный поддомен-доска).
    # Город берём из заголовка главной страницы доски («Доски бесплатных
    # объявлений в Санкт-Петербурге…»); doski ищет регионы в именительном
    # падеже — пробуем слово как есть и без хвостовой «е» (…Петербурге → …Петербург).
    if data.get("reg", "") in ("", "0"):
        city = ""
        root = _get(_base_url(page_url), s, timeout=25)
        if root:
            tm = re.search(r"<title[^>]*>(.*?)</title>", root.text, re.S | re.I)
            # 1–2 слова с заглавной («Новосибирске», «Нижний Новгород»),
            # не глотая хвост «на сайте Доски.ру»
            mt = re.search(r"объявлений\s+в\s+((?:[А-ЯЁ][а-яё\-]+)(?:\s+(?:на\s+)?[А-ЯЁ][а-яё\-]+)?)",
                           tm.group(1)) if tm else None
            if mt:
                city = mt.group(1).strip()
        if not city or city.lower().startswith("росси"):
            city = cfg.get("city") or city or "Москва"
        cands = [city]
        if city.lower().endswith("е") and len(city) > 6:
            cands.append(city[:-1])
        reg = None
        for i, c in enumerate(cands):
            t4 = _q(4, c)
            m2 = re.search(r"St\((\d+)\)[^<]*<label[^>]*>\s*" + re.escape(c) + r"\b", t4)
            if m2:
                reg = m2
                break
            if i == len(cands) - 1:
                reg = re.search(r"St\((\d+)\)", t4)  # последний шанс — первый из результатов
        if reg:
            data["reg"] = reg.group(1)
    # «Частное лицо» — первое радио ptp
    ptp = next((f for f in form["fields"] if f["name"].lower() == "ptp" and f["type"] == "radio"), None)
    if ptp and "ptp" not in data:
        data["ptp"] = ptp.get("value", "1")
    # doski-класс досок не принимает плюс в e-mail: dot-alias того же ящика gmail
    if "mail" in data and "+" in str(data["mail"]):
        data["mail"] = str(data["mail"]).replace("+", ".")


def _get(url, s=None, timeout=25):
    s = s or _req_session()
    try:
        r = s.get(url, timeout=timeout, allow_redirects=True)
        return _decode(r)
    except Exception:
        return None


def _abs_url(base, href):
    return urllib.parse.urljoin(base, href.strip())


def _find_add_link(html, base_url):
    """Ищет ссылку «добавить объявление» в разметке главной.
    v14: doski.ru даёт кнопку без слова add в href — <a href="/post.php" class=add>;
    смотрим также class/name ссылки, иначе страница добавления не находится."""
    anchors = re.findall(r'<a\b([^>]*?)>(.*?)</a>', html, re.S | re.I)
    best, best_score = "", 0
    for attrs, txt in anchors:
        hm = re.search(r'href=["\']([^"\']+)["\']', attrs, re.I) or re.search(r"href=([^\s>]+)", attrs, re.I)
        if not hm:
            continue
        href = hm.group(1)
        t = re.sub(r"<[^>]+>", "", txt).lower()
        h = href.lower()
        cm = re.search(r'class=["\']?([^"\'>\s]+)', attrs, re.I)
        cls = cm.group(1).lower() if cm else ""
        score = 0
        if _RELEVANT_RE.search(t) and re.search(r"(добав|размест|подать|подать|new|add|create|submit)", t + " " + h):
            score += 3
        if re.search(r"(add|new|dobav|create|submit)", h) and _RELEVANT_RE.search(h):
            score += 2
        if cls and ("add" in cls.split() or cls == "add" or "post" in cls.split()):
            score += 4  # doski-стиль: class=add на кнопке «подать объявление»
        if h.startswith("javascript") or h.startswith("#") or "login" in h or "register" in h:
            score = 0
        if score > best_score:
            best, best_score = href, score
    return _abs_url(base_url, best) if best else ""


COMMON_ADD_PATHS = [
    "/board/0-0-0-0-1", "/add.html", "/add-adv.html", "/dobavit-obyavlenie.html",
    "/add-advert.html", "/new-ad.html", "/submit-ad.html", "/index.php?do=addnews",
    "/item/new", "/ads/new", "/board/add", "/obyavlenie/add", "/post/add/",
    "/post.php", "/add.php", "/newad.php", "/add_ad.php", "/advert_add.php",
]
COMMON_REG_PATHS = [
    "/index/3", "/register", "/registration", "/signup", "/sign-up",
    "/index.php?do=register", "/user/register", "/registraciya",
]
PW_INPUT_RE = re.compile(r"<input[^>]+type=[\"']?password", re.I)


def _has_pw_input(html):
    """Настоящее поле пароля (input type=password), а не слово «password» в JS-скрипте.
    Слово password встречается в скриптах валидации почти на каждом сайте —
    по нему регистрация находилась ложно (пример: terdo.ru)."""
    return bool(PW_INPUT_RE.search(html or ""))


def _forms(html):
    """Все формы страницы: [{action, method, fields:[{name,type,tag,value}], has_file, has_password}]"""
    out = []
    for m in re.finditer(r'<form\b([^>]*)>(.*?)</form>', html, re.S | re.I):
        attrs, body = m.group(1), m.group(2)
        am = re.search(r'action=["\']?([^"\'\s>]+)', attrs, re.I)
        mm = re.search(r'method=["\']?([a-z]+)', attrs, re.I)
        fields = []
        for im in re.finditer(r'<(input|textarea|select)\b([^>]*)>', body, re.I):
            tag, at = im.group(1).lower(), im.group(2)
            nm = re.search(r'name=["\']?([^"\'\s>]+)', at, re.I)
            ty = re.search(r'type=["\']?([^"\'\s>]+)', at, re.I)
            vl = re.search(r'value=["\']?([^"\'\s>]+)', at, re.I)  # doski.ru: value без кавычек
            f = {"name": nm.group(1) if nm else "", "tag": tag,
                 "type": (ty.group(1) if ty else ("textarea" if tag == "textarea" else "select" if tag == "select" else "text"))}
            if vl:
                f["value"] = vl.group(1)
            if re.search(r"(?<![-_a-z])checked(?![a-z])", at, re.I):
                f["checked"] = True
            fields.append(f)
        out.append({
            "action": _abs_url(base_of(html) or "", am.group(1)) if am else "",
            "method": (mm.group(1) or "get").lower(),
            "fields": fields,
            "has_file": any(f["type"] == "file" for f in fields),
            "has_password": any(f["type"] == "password" for f in fields),
        })
    return out


def base_of(_html):
    """Заглушка: action уже нормализован при парсинге через текущий URL (см. _forms_at)."""
    return ""


def _forms_at(html, page_url):
    """Формы с нормализацией action относительно адреса страницы."""
    out = _forms(html)
    for f in out:
        if f["action"] and not f["action"].startswith("http"):
            f["action"] = _abs_url(page_url, f["action"])
    return out


def _score_form(form):
    """Насколько форма похожа на «добавить объявление»."""
    names = " ".join(f["name"].lower() for f in form["fields"])
    s = 0
    # sbj/txt (doski.ru), tema/msg — типовые «криптонимы» полей заголовка/текста
    if re.search(r"(title|subject|heading|заголовк|name_t|ad_title|\bsbj\b|\btema\b)", names):
        s += 2
    if re.search(r"(message|\btext\b|\btxt\b|\bmsg\b|descr|content|body|текст|описан)", names) \
            or any(f["tag"] == "textarea" for f in form["fields"]):
        s += 2
    if form["has_file"]:
        s += 1
    if form["has_password"]:
        s -= 3
    if re.search(r"(captcha|sec_code|code)", names):
        s += 0  # капча не плюс и не минус — обрабатываем отдельно
    return s


def _detect_engine(html, url):
    if re.search(r"(/board/0-0-0-0-1|ucoz|uCoz)", html, re.I) or "0-0-0-0-1" in url:
        return "ucoz"
    if re.search(r"(oc-content|osclass)", html, re.I):
        return "osclass"
    if "com_adsmanager" in html:
        return "joomla"
    if re.search(r"wp-content", html, re.I):
        return "wordpress"
    if re.search(r"(engine/classes|dle_news|/engine/)", html, re.I):
        return "dle"
    return ""


def _has_captcha_img(html, page_url):
    """Простая графическая капча (img с captcha/kcaptcha в адресе). reCAPTCHA -> 'recaptcha'."""
    if re.search(r"(recaptcha|g-recaptcha|h-captcha)", html, re.I):
        return "recaptcha"
    for m in re.finditer(r'<img[^>]*src=["\']([^"\']+)["\']', html, re.I):
        src = m.group(1).lower()
        if re.search(r"(captcha|kcaptcha|securitycode|secure_image|img\.php\?|code\.php)", src):
            return _abs_url(page_url, m.group(1))
    if re.search(r'name=["\']?(code|captcha|sec_code)["\']?', html, re.I) and re.search(r"Код безопасности|капч", html, re.I):
        return "text"
    return ""


def _classify_site(domain, cfg):
    """Проверка кандидата: живой? есть форма добавления? капча? ссылки можно?"""
    st = {"url": f"https://{domain}/", "engine": "", "status": "new", "score": 0,
          "links_ok": False, "captcha": "", "add_url": "", "reg_url": "", "notes": "",
          "found": time.strftime("%d.%m.%Y"), "last_try": time.strftime("%d.%m.%Y")}
    r = _get(st["url"])
    if not r or r.status_code >= 400 or len(r.text or "") < 500:
        r2 = _get(f"http://{domain}/")
        if not r2 or r2.status_code >= 400 or len(r2.text or "") < 500:
            st["status"] = "dead"
            st["notes"] = "не отвечает или пустая страница"
            return st
        r = r2
    html = r.text
    st["url"] = r.url
    title = ""
    tm = re.search(r"<title[^>]*>(.*?)</title>", html, re.S | re.I)
    if tm:
        title = htmllib.unescape(re.sub(r"<[^>]+>", "", tm.group(1))).lower()
    st["engine"] = _detect_engine(html, r.url)
    if st["engine"]:
        st["score"] += 3
    if _BLOCK_RE.search(domain) or _BLOCK_RE.search(title):
        st["status"] = "skip"
        st["notes"] = "попал в чёрный список по содержимому"
        return st
    # УНИВЕРСАЛЬНЫЙ РЕЖИМ: сайт не обязан быть доской объявлений. Если пометки
    # «доска/объявления» нет, проверяем дальше — вдруг есть форма публикации
    # (каталоги, форумы, городские порталы, сайты объявлений — как x99999.ru).
    relevant = bool(_RELEVANT_RE.search(title + " " + domain + " " + html[:3000]))
    add_url = _find_add_link(html, r.url)
    if not add_url and st["engine"] == "ucoz":
        add_url = _abs_url(r.url, "/board/0-0-0-0-1")
    if not add_url:
        srv_bad = False
        for path in COMMON_ADD_PATHS:  # v14: перебираем ВЕСЬ список (doski: /post.php — №14, в первых 6 его нет)
            cand = _abs_url(r.url, path)
            rr = _get(cand)
            if rr and rr.status_code == 200:
                fs = _forms_at(rr.text, cand)
                if any(_score_form(f) >= 3 for f in fs):
                    add_url = cand
                    break
            elif rr and rr.status_code >= 500:
                srv_bad = True
            time.sleep(1)
    if not add_url:
        for path in COMMON_REG_PATHS:
            cand = _abs_url(r.url, path)
            rr = _get(cand)
            if rr and rr.status_code == 200 and _has_pw_input(rr.text):
                st["reg_url"] = cand
                break
            time.sleep(1)
        st["status"] = "needs_reg" if st["reg_url"] else ("unclear" if not relevant else "no_form")
        st["notes"] = "форма добавления не найдена" + (", но есть регистрация" if st["reg_url"] else "")
        if srv_bad:
            st["notes"] += "; страница подачи объявления не работает (ошибка сервера)"
        if not relevant and st["status"] == "needs_reg":
            st["notes"] += " · универсальная площадка: ADV зарегистрируется и ищет форму сам"
        return st
    ar = _get(add_url)
    if not ar or ar.status_code >= 400:
        st["status"] = "no_form"
        st["notes"] = "страница добавления не открылась"
        return st
    st["add_url"] = add_url
    fs = _forms_at(ar.text, add_url)
    form = max(fs, key=_score_form, default=None)
    need = 3 if relevant else 4      # не-доскам нужна явная форма «заголовок + текст»
    if not form or _score_form(form) < need:
        st["status"] = "no_form"
        st["notes"] = "форма добавления не распознана" + (
            "" if relevant else " (для универсальной площадки нужна форма с заголовком и текстом)")
        return st
    st["score"] += _score_form(form)
    names = " ".join(f["name"].lower() for f in form["fields"])
    st["links_ok"] = bool(re.search(r"(asite|^url$|^site$|^link$|^web$|site_url|source)", names))
    cap = _has_captcha_img(ar.text, add_url)
    if cap:
        st["captcha"] = cap if cap in ("recaptcha", "text") else "img"
    st["status"] = "ready"
    st["notes"] = f"движок: {st['engine'] or 'неизвестный'}, поля: {names[:80]}"
    if not relevant:
        st["notes"] = "универсальная площадка (не доска объявлений); " + st["notes"]
    if form["has_password"]:
        st["status"] = "needs_reg"
        st["notes"] += "; на форме добавления требуется пароль — нужна регистрация"
    return st


# ---------------- ФАБРИКА текстов ----------------
CTAS = [
    "Подробности и покупка — в боте магазина (ссылка ниже).",
    "Оплата и мгновенная выдача — в Telegram-боте магазина.",
    "Забрать гайд можно в пару кликов — ссылка в объявлении.",
    "Читать первые страницы и купить — по ссылке ниже.",
    "Полное описание и покупка — в боте магазина.",
]

TITLE_TPL = [
    "{title}",
    "{title} (PDF, {price} ₽)",
    "Гайд: {title}",
]

LINK_LINE_OK = "Заказ и мгновенная выдача: {link}"
LINK_LINE_NO = ("Выдача сразу после оплаты через Telegram-бот магазина — "
                "ник продавца указан в профиле.")


def _factory_text(domain, p, links_ok):
    """Уникальный текст объявления для пары «сайт×товар» из реальных полей tasks.json."""
    seed = int(hashlib.md5(f"{domain}:{p['num']}".encode("utf-8")).hexdigest(), 16)
    title = TITLE_TPL[seed % len(TITLE_TPL)].format(title=p["title"], price=p.get("price", ""))
    hook = (p.get("brief") or "").strip().split("\n")[0][:220]
    body_src = (p.get("board_message") or p.get("load_desc") or p.get("brief") or "").strip()
    body = body_src[:750]
    cta = CTAS[(seed >> 3) % len(CTAS)]
    link_line = LINK_LINE_OK.format(link=p["buy_link"]) if links_ok else LINK_LINE_NO
    parts = [x for x in (hook, body, cta, link_line,
                         f"Цена: {p.get('price', '')} ₽. Город: Константин-online, выдача онлайн."
                         .replace("Константин-online", "онлайн-магазин")) if x]
    # v19: видимые контакты в каждом объявлении (телефон, почта, бот)
    parts.append("Контакты: " + _contacts_plain())
    return {"title": title, "body": "\n\n".join(parts)}


def _products():
    tp = os.path.join(WORK, "tasks.json")
    if not os.path.exists(tp):
        return None
    try:
        return {p["num"]: p for p in json.load(open(tp, encoding="utf-8"))["products"]}
    except Exception:
        return None


def _factory_preview():
    prods = _products()
    if not prods:
        return "#relay> нет tasks.json — пришлите его командами T64"
    sites = _sc_load("sites", {})
    ready = [d for d, st in sites.items() if st.get("status") == "ready"]
    dom = ready[0] if ready else "(пример-сайта)"
    links_ok = bool(ready) and sites[ready[0]].get("links_ok")
    lines = [f"#relay> 🏭 ФАБРИКА: образцы текстов для «{dom}» (ссылки: {'можно' if links_ok else 'нельзя'})"]
    for num in sorted(prods)[:3]:
        t = _factory_text(dom, prods[num], links_ok)
        lines.append(f"\n— товар №{num} —\nЗАГОЛОВОК: {t['title']}\nТЕКСТ: {t['body'][:600]}")
    return "\n".join(lines)


# ---------------- РЕКЛАМЩИК: регистрация и публикация ----------------
USERNAME = "KonstantinT"


def _site_email(domain, cfg):
    local, _, edom = cfg["email_base"].partition("@")
    # doski-класс досок бракует «+» в e-mail → dot-alias того же ящика
    # (gmail игнорирует точки в локальной части, метка не теряется)
    return f"{local}.{domain.replace('.', '')}@{edom}"


def _site_pass():
    abc = "abcdefghjkmnpqrstuvwxyz23456789"
    return "".join(random.choice(abc) for _ in range(12)) + "1A"


def _img_path(num):
    """Фото товара gaid_NN: ищем .jpg / .jpeg / .png (на хостинге лежат png)."""
    idir = os.path.join(WORK, "img")
    for ext in (".jpg", ".jpeg", ".png"):
        p = os.path.join(idir, f"gaid_{num}{ext}")
        if os.path.exists(p):
            return p
    return None


def _images_count():
    idir = os.path.join(WORK, "img")
    return (len([f for f in os.listdir(idir) if f.endswith((".jpg", ".jpeg", ".png"))])
            if os.path.isdir(idir) else 0)


def _try_register(s, domain, site, cfg):
    """Пытается зарегистрироваться по найденной форме. False = не вышло."""
    url = site.get("reg_url") or ""
    if not url:
        for path in COMMON_REG_PATHS:
            cand = _abs_url(site["url"], path)
            rr = _get(cand, s)
            if rr and rr.status_code == 200 and _has_pw_input(rr.text):
                url = cand
                site["reg_url"] = url
                break
            time.sleep(1)
    if not url:
        site["status"], site["notes"] = "no_form", "страница регистрации не найдена"
        return False
    r = _get(url, s)
    if not r or r.status_code >= 400:
        site["status"], site["notes"] = "reg_fail", "регистрация не открылась"
        return False
    fs = _forms_at(r.text, url)
    form = next((f for f in fs if f["has_password"]), None)
    if not form:
        site["status"], site["notes"] = "needs_admin", "форма регистрации не распознана"
        return False
    user = USERNAME + str(random.randint(1000, 9999))
    email = _site_email(domain, cfg)
    pwd = _site_pass()
    data = {}
    for f in form["fields"]:
        n = f["name"].lower()
        if f["type"] in ("password",):
            data[f["name"]] = pwd
        elif f["type"] == "hidden":
            data[f["name"]] = f.get("value", "")
        elif re.search(r"(user|login|nick|uname|username)", n):
            data[f["name"]] = user
        elif re.search(r"(email|mail)", n):
            data[f["name"]] = email
        elif re.search(r"(name|fio|имя)", n):
            data[f["name"]] = cfg["ad_name"]
        elif re.search(r"(city|gorod|город)", n):
            data[f["name"]] = cfg["city"]
        elif f["type"] == "select":
            continue
        elif f["type"] == "checkbox":
            if re.search(r"(apr|agree|sogl|consent|person|rules|term)", n):
                data[f["name"]] = f.get("value") or "on"
    if _has_captcha_img(r.text, url):
        site["status"], site["notes"] = "captcha", "на регистрации капча — вынесено админу"
        return False
    rr = s.post(form["action"] or url, data=_enc_post_data(data, r.encoding), timeout=60, headers={"Referer": url})
    _decode(rr)
    hh = rr.text.lower()
    if re.search(r"(успешн|активаци|подтверд|завершена|welcome|добро пожаловать|complete)", hh) \
            and not re.search(r"(ошибка|error|заполн|неверн|некорректн)", hh):
        acc = {"user": user, "email": email, "pass": pwd, "status": "ok",
               "created": time.strftime("%d.%m.%Y")}
        accounts = _sc_load("accounts", {})
        accounts[domain] = acc
        _sc_save("accounts", accounts)
        if re.search(r"(активир|подтверд|activation|confirm)", hh):
            acc["status"] = "email_confirm"
            site["status"], site["notes"] = "needs_email", "аккаунт создан, нужно подтвердить почту админом"
            return False
        site["status"], site["notes"] = "ready", f"аккаунт {user} создан"
        return True
    site["status"], site["notes"] = "reg_fail", "форма не принята (смотрите reg_last.html)"
    open(os.path.join(SC_DIR, f"reg_{domain}_last.html"), "w", encoding="utf-8").write(rr.text[:200000])
    return False


TITLE_F = re.compile(r"(title|subject|heading|ad_title|obj_title|заголовок|\bsbj\b|\btema\b)", re.I)
BODY_F = re.compile(r"(message|\btext\b|\btxt\b|\bmsg\b|content|descr|description|body|ad_text|описан|текст)", re.I)
PRICE_F = re.compile(r"^(price|cost|cena|цена)$", re.I)
CITY_F = re.compile(r"^(city|gorod|town|city_name|город)$", re.I)
EMAIL_F = re.compile(r"(email|mail)", re.I)
NAME_F = re.compile(r"(aname|author|contact|user_name|fio|имя|kontakt|\bname\b)", re.I)
LINK_F = re.compile(r"^(asite|url|site|link|web|site_url|source|сайт|ссылка)$", re.I)
CODE_F = re.compile(r"(sec_code|^code$|captcha)", re.I)


def _map_generic(form, p, pack, domain, cfg):
    """Заполняет произвольную форму добавления объявления. Возвращает (data, files, err)."""
    data, files = {}, {}
    title_done, body_done, brief_done = False, False, False
    textareas = [f for f in form["fields"] if f["tag"] == "textarea"]
    text_i = 0
    for f in form["fields"]:
        n = f["name"]
        ln = n.lower()
        ty = f["type"]
        if ty == "file":
            ipath = _img_path(p["num"])
            if ipath:
                mime = "image/png" if ipath.endswith(".png") else "image/jpeg"
                files[n] = (os.path.basename(ipath), open(ipath, "rb"), mime)
            continue
        if ty == "hidden":
            data[n] = f.get("value", "")
            continue
        if ty in ("button", "submit", "reset", "image"):
            continue
        if ty in ("checkbox", "radio"):
            # согласие на обработку персональных данных и отмеченные по умолчанию
            if f.get("checked") or re.search(r"(apr|agree|sogl|consent|person|rules|term)", ln):
                data[n] = f.get("value") or "on"
            continue
        if ty == "select":
            continue  # оставляем выбранный по умолчанию пункт
        if ty == "password":
            continue
        if re.match(r"^(pas|pass|password)$", ln):
            # текстовое поле «пароль для изменения объявления» (как на doski.ru):
            # заполняем паролем аккаунта площадки, если он есть, иначе новым
            acc = _sc_load("accounts", {}).get(domain, {})
            data[n] = acc.get("pass") or _site_pass()
            continue
        if not title_done and TITLE_F.search(ln):
            data[n] = pack["title"][:200]
            title_done = True
            continue
        if f["tag"] == "textarea" or BODY_F.search(ln):
            if not body_done:
                data[n] = pack["body"][:4000]
                body_done = True
            elif not brief_done:
                data[n] = (p.get("brief") or "")[:500]
                brief_done = True
            continue
        if PRICE_F.match(ln):
            data[n] = str(p.get("price", ""))
            continue
        if CITY_F.match(ln):
            data[n] = cfg["city"]
            continue
        if EMAIL_F.search(ln):
            data[n] = _site_email(domain, cfg)
            continue
        if NAME_F.search(ln):
            data[n] = cfg["ad_name"]
            continue
        if LINK_F.match(ln):
            data[n] = p["buy_link"]
            continue
        if re.compile(r"^(phone|tel|telefon|телефон)$", re.I).match(ln):
            data[n] = cfg.get("ad_phone") or ""  # телефон админа, если задан (#relay PHONE)
            continue
        # прочее обязательное текстовое поле — не трогаем (пустое)
    if not title_done or not body_done:
        return data, files, "в форме не нашлись поля заголовка/текста"
    return data, files, ""


def _site_captcha(s, domain, page_html, page_url, form, data):
    """Графическая/text-капча: вынести админу и дождаться код. reCAPTCHA — отказ."""
    cap = _has_captcha_img(page_html, page_url)
    if not cap:
        return True, ""
    if cap == "recaptcha":
        return False, "reCAPTCHA — только вручную, площадка помечена"
    key = f"dom:{domain}"
    if cap.startswith("http"):
        r = s.get(cap, timeout=40)
        img = os.path.join(SC_DIR, f"captcha_{domain}.png")
        open(img, "wb").write(r.content)
        _send_photo(img, f"#relay> CAPTCHA на {domain} — пришлите: #relay CODE dom:{domain} <цифры>")
    else:
        _send(f"#relay> на {domain} капча-текст — пришлите: #relay CODE dom:{domain} <код>")
    ev = _code_wait.setdefault(key, threading.Event())
    ev.clear()
    if not ev.wait(timeout=600):
        return False, "капча не получена за 10 минут"
    code = _codes.get(key, "")
    target = next((f["name"] for f in form["fields"] if CODE_F.search(f["name"])), "code")
    data[target] = code
    return True, ""


def _post_to_site(s, domain, site, p, cfg):
    """Публикация одного товара на внешней площадке. Возвращает результат-словарь."""
    r = None
    for attempt in range(3):  # доски троттлят датацентровые IP: до 3 попыток с паузами
        r = _get(site["add_url"], s, timeout=30)
        if r and r.status_code < 400:
            break
        time.sleep(5 + attempt * 5)
    if not r or r.status_code >= 400:
        # форма могла переехать — перепроверяем площадку один раз
        st2 = _classify_site(domain, cfg)
        if st2.get("add_url"):
            site.update(st2)
            r = _get(site["add_url"], s, timeout=30)
        if not r or r.status_code >= 400:
            return {"ok": False, "err": "страница добавления не открылась (3 попытки)",
                    "http": getattr(r, "status_code", 0)}
    fs = _forms_at(r.text, site["add_url"])
    form = max(fs, key=_score_form, default=None)
    if not form or _score_form(form) < 3:
        site["status"], site["notes"] = "no_form", "форма исчезла — нужна повторная разведка"
        return {"ok": False, "err": "форма добавления не распознана", "http": r.status_code}
    pack = _factory_text(domain, p, site.get("links_ok"))
    data, files, err = _map_generic(form, p, pack, domain, cfg)
    if err:
        return {"ok": False, "err": err, "http": r.status_code}
    if "do.php?tp=" in r.text or re.search(r"Snd\(['\\\"]?post\.php\?do=[79]", r.text):
        # попап-рубрикатор doski-стиля (выбор рубрики/региона через попап)
        try:
            _fill_chooser(s, r.text, site["add_url"], form, data, cfg)
        except Exception:
            pass
    # чекбоксы согласия вне <form> (у doski apr стоит после таблицы формы)
    for m in re.finditer(r'<input[^>]*type=["\']?checkbox[^>]*name=["\']?(\w+)["\']?', r.text, re.I):
        nm = m.group(1)
        if nm not in data and re.search(r"(apr|agree|sogl|consent|person|rules|term)", nm, re.I):
            data[nm] = "on"
    # текстовые поля вне <form> (doski рвёт разметку: часть input'ов после таблицы) —
    # добираем контакты, иначе доска отвечает «Обязательно укажите или свой E-mail или телефон»
    for m in re.finditer(r'<input[^>]*name=["\']?(\w+)["\']?[^>]*>', r.text, re.I):
        tag, nm = m.group(0), m.group(1)
        if nm in data or re.search(r'type=["\']?(hidden|checkbox|radio|submit|button|image|file)', tag, re.I):
            continue
        ln = nm.lower()
        if re.search(r"(mail|email)", ln):
            data[nm] = _site_email(domain, cfg)
        elif re.match(r"^(tel|telefon|phone)", ln):
            if cfg.get("ad_phone"):
                data[nm] = cfg["ad_phone"]
        elif re.match(r"^(pas|pass)$", ln):
            acc = _sc_load("accounts", {}).get(domain, {})
            data[nm] = acc.get("pass") or _site_pass()
    okc, cerr = _site_captcha(s, domain, r.text, site["add_url"], form, data)
    if not okc:
        return {"ok": False, "err": cerr, "http": r.status_code}
    try:
        rr = s.post(form["action"] or site["add_url"], data=_enc_post_data(data, r.encoding),
                    files=files, timeout=70, headers={"Referer": site["add_url"]})
    except Exception as e:
        return {"ok": False, "err": str(e)[:140], "http": 0}
    _decode(rr)
    hh = rr.text
    try:
        open(os.path.join(SC_DIR, f"post_{domain}_last.html"), "w", encoding="utf-8", errors="ignore").write(hh[:200000])
    except Exception:
        pass
    errm = re.findall(r"(ошибка[^<\n]{0,140}|обязатель[^<\n]{0,120}|не заполнен[^<\n]{0,100}|"
                      r"заполните[^<\n]{0,100}|неверн[^<\n]{0,100}|недопустим[^<\n]{0,100}|"
                      r"некорректн[^<\n]{0,100}|не выбрана[^<\n]{0,100}|введите[^<\n]{0,100})", hh, re.I)
    okm = re.search(r"(добавлен|размещен|успешн|модерац|ожидает|проверк|благодарим|"
                    r"опубликован|success)", hh, re.I)
    um = re.search(r'href=["\']([^"\']*(?:board|ads|item|ad[-_/]|obyavlen|announ|msg)[^"\']*\d[^"\']*)["\']', hh, re.I)
    if not um:
        # постоянный адрес объявления (doski: https://city.doski.ru/…-msg9449474.htm)
        um = re.search(r"(https?://[^\s<\"']+-msg\d+\.htm)", hh, re.I)
    still = any(_score_form(f) >= 3 for f in _forms_at(hh, rr.url))
    errs = " / ".join(list(dict.fromkeys(" ".join(e.split()) for e in errm))[:2])
    ok = bool(okm) and not errm and not still
    if ok:
        err = None
    elif errm:
        err = errs[:160]
    elif still:
        err = "форма не принята — сервер вернул форму снова (детали: post_%s_last.html)" % domain
    else:
        err = "подтверждения публикации не найдено"
    return {"ok": ok, "err": err,
            "url": _abs_url(rr.url, um.group(1)) if um else None,
            "http": rr.status_code, "text": pack,
            "pas": str(data.get("pas") or "")}  # пароль управления объявлением


# ---------------- АДМИНИСТРАТОР: лимиты, учёт, отчёты ----------------
def _counters():
    c = _sc_load("counters", {})
    today = time.strftime("%d.%m.%Y")
    if c.get("date") != today:
        c = {"date": today, "sites": {}, "total": 0, "att": {}}
    return c


def _limits_ok(domain, cfg):
    c = _counters()
    per_site = c["sites"].get(domain, 0)
    att = c.get("att", {}).get(domain, 0)
    return (per_site < cfg["per_site_day"] and c["total"] < cfg["total_day"]
            and att < cfg["per_site_day"] * 3)


def _bump(domain):
    c = _counters()
    c["sites"][domain] = c["sites"].get(domain, 0) + 1
    c["total"] += 1
    _sc_save("counters", c)


def _bump_att(domain):
    """Счётчик ПОПЫТОК публикации: неудачные попытки не должны повторяться
    бесконечно каждые 2 часа — это спам и риск бана. Кап = 3 × дневной лимит."""
    c = _counters()
    att = c.setdefault("att", {})
    att[domain] = att.get(domain, 0) + 1
    _sc_save("counters", c)


def _adv_cycle(args=None):
    if not _enabled():
        return
    args = args or []
    with _lock:
        _abort.clear()
        cfg = _scfg()
        prods = _products()
        if not prods:
            _send("#relay> нет tasks.json — пришлите его командами T64")
            return
        # диапазон по умолчанию — реальные номера товаров из tasks.json
        nums_all = sorted(prods)
        frm, to = nums_all[0], nums_all[-1]
        if args:
            if len(args) >= 1 and args[0].isdigit():
                frm = int(args[0])
            if len(args) >= 2 and args[1].isdigit():
                to = int(args[1])
        sites = _sc_load("sites", {})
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
        targets = targets[:8]
        if not targets:
            _send("#relay> нет готовых площадок. Сначала: #relay SCOUT, потом SITES")
            return
        _send(f"#relay> 📣 РЕКЛАМЩИК: площадок в работе {len(targets)}, товары №{frm}–№{to}, "
              f"лимиты {cfg['per_site_day']}/сайт и {cfg['total_day']}/день")
        placements = _sc_load("placements", {})
        total_ok = 0
        _today = time.strftime("%d.%m.%Y")
        for domain in targets:
            if _abort.is_set():
                break
            if not _limits_ok(domain, cfg):
                _sc_log(f"{domain}: лимит на день исчерпан")
                continue
            site = sites[domain]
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
                _sc_save("sites", sites)
            good, bad, skipped, retried = 0, [], 0, 0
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
                try:
                    res = _post_to_site(s, domain, site, p, cfg)
                except Exception as e:
                    res = {"ok": False, "err": str(e)[:140]}
                _bump_att(domain)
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
                    if res.get("http") in (0, 403, 429, 500, 502, 503)                             or "не открылась" in errtxt:
                        # v19: площадка троттлит/недоступна — отдых 2 ч, потом ретрай
                        site["cool_until"] = time.strftime(
                            "%d.%m.%Y %H:%M", time.localtime(time.time() + 2 * 3600))
                        _sc_log(f"{domain}: сбой — пауза 2 ч (v19)")
                time.sleep(random.uniform(cfg["pause_min"], cfg["pause_max"]))
            _sc_save("sites", sites)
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
                                          cfg.get("board_pause_max", 60)))
        _sc_log(f"ADV: публикаций успешно {total_ok}")
        extra = (f" На паузе ({len(cooling)}): " + ", ".join(cooling[:4])) if cooling else ""
        _send(f"#relay> 🏁 цикл завершён. Успешных публикаций: {total_ok}.{extra} "
              f"Статус: STATE · реестр: SITES")


def _goods_report():
    """Список товаров из tasks.json: номера и названия."""
    prods = _products()
    if not prods:
        return "#relay> нет tasks.json — пришлите его командами T64"
    nums = sorted(prods)
    lines = [f"#relay> 📦 товаров в tasks.json: {len(nums)} (номера {nums[0]}–{nums[-1]}):"]
    for n in nums[:25]:
        lines.append(f"  №{n} — {(prods[n].get('title') or '')[:46]}")
    if len(nums) > 25:
        lines.append(f"  … и ещё {len(nums) - 25}")
    lines.append("Проба одного: ADVONE <домен> <№> · массово: ADV [от] [до]")
    return "\n".join(lines)


def _adv_one(domain, num):
    if not _enabled():
        return
    with _lock:
        _abort.clear()
        cfg = _scfg()
        prods = _products()
        if not prods:
            _send("#relay> нет tasks.json — пришлите его командами T64")
            return
        if num not in prods:
            nums = sorted(prods)
            _send(f"#relay> товара №{num} нет в tasks.json. Есть номера "
                  f"{nums[0]}–{nums[-1]}, всего {len(nums)}. Список: #relay GOODS")
            return
        sites = _sc_load("sites", {})
        if domain not in sites:
            _send(f"#relay> домена {domain} нет в реестре — сначала SCOUT")
            return
        site = sites[domain]
        s = _req_session()
        if site["status"] == "needs_reg":
            if not _try_register(s, domain, site, cfg):
                _sc_save("sites", sites)
                _send(f"#relay> [{domain}] регистрация не удалась: {site['notes']}")
                return
        try:
            res = _post_to_site(s, domain, site, prods[num], cfg)
        except Exception as e:
            res = {"ok": False, "err": str(e)[:140]}
        _bump_att(domain)
        placements = _sc_load("placements", {})
        pl_old = placements.get(domain, {}).get(str(num)) or {}
        placements.setdefault(domain, {})[str(num)] = {
            "date": time.strftime("%d.%m.%Y"), "ok": res["ok"], "url": res.get("url"),
            "http": res.get("http"), "err": res.get("err"),
            "text": res.get("text", {}).get("body", "")[:300],
            "pas": res.get("pas"),
            "tries": 0 if res["ok"] else int(pl_old.get("tries") or 0) + 1}
        _sc_save("placements", placements)
        if res["ok"]:
            _bump(domain)
        _sc_save("sites", sites)
        msg = (f"#relay> ADVONE {domain} №{num}: "
               f"{'✅ опубликовано' if res['ok'] else '❌ ' + str(res.get('err') or res.get('http'))}")
        if res.get("url"):
            msg += f"\nURL: {res['url']}"
        _send(msg)


def _classify_with_limit(d, cfg, limit=180):
    """Проверка сайта с жёстким лимитом времени: если сайт отвечает дольше
    limit секунд, помечаем его «не отвечает» и идём дальше (поток-проверка
    может виснуть на медленных сайтах с датацентр-IP)."""
    box = {}

    def _run():
        try:
            box["st"] = _classify_site(d, cfg)
        except Exception as e:
            box["st"] = {"url": f"https://{d}/", "engine": "", "status": "dead",
                         "score": 0, "links_ok": False, "captcha": "",
                         "add_url": "", "reg_url": "",
                         "notes": f"ошибка проверки: {str(e)[:80]}",
                         "found": time.strftime("%d.%m.%Y"),
                         "last_try": time.strftime("%d.%m.%Y")}

    th = threading.Thread(target=_bg, args=(_run,), daemon=True)
    th.start()
    th.join(limit)
    if "st" not in box:
        return {"url": f"https://{d}/", "engine": "", "status": "dead",
                "score": 0, "links_ok": False, "captcha": "",
                "add_url": "", "reg_url": "",
                "notes": f"проверка прервана: сайт не ответил за {limit} с",
                "found": time.strftime("%d.%m.%Y"),
                "last_try": time.strftime("%d.%m.%Y")}
    return box["st"]


def _add_sites(urls):
    """Ручное добавление площадок (до 5): проверить каждую и внести в реестр."""
    try:
        with _lock:
            _abort.clear()
            cfg = _scfg()
            sites = _sc_load("sites", {})
            stop = _stoplist()
            ok = 0
            for u in urls[:5]:
                if _abort.is_set():
                    break
                d = _norm_domain(u if "://" in u else "https://" + u)
                if not d:
                    _send(f"#relay> ❌ {u[:40]}: адрес не распознан")
                    continue
                if d in stop or _BLOCK_RE.search(d):
                    _send(f"#relay> ⛔ {d}: в стоп-листе / чёрном списке")
                    continue
                st = _classify_with_limit(d, cfg)
                sites[d] = st
                _sc_save("sites", sites)
                _sc_log(f"ADDSITE {d}: {st['status']} ({st['notes'][:60]})")
                marks = {"ready": "✅ готова к размещению",
                         "needs_reg": "🔑 нужна регистрация (ADV попробует сам)",
                         "needs_email": "📧 ждёт подтверждения почты",
                         "captcha": "🧩 капча",
                         "no_form": "🚫 форма добавления не найдена",
                         "unclear": "❓ не похоже на доску объявлений",
                         "dead": "💀 не отвечает"}
                mark = marks.get(st["status"], st["status"])
                extra = f" · капча: {st['captcha']}" if st.get("captcha") else ""
                extra += " · ссылки: можно" if st.get("links_ok") else ""
                if st["status"] in ("ready", "needs_reg", "needs_email"):
                    ok += 1
                _send(f"#relay> 📌 {mark} — {d}{extra}")
                time.sleep(2)
            _send(f"#relay> 📌 ADDSITE завершён: рабочих площадок {ok} из {len(urls[:5])}. "
                  f"Список: SITES · запуск: ADV")
    except Exception as e:
        _send(f"#relay> ошибка ADDSITE: {str(e)[:150]}")


def _sites_report():
    sites = _sc_load("sites", {})
    stop = _stoplist()
    if not sites:
        return "#relay> реестр пуст. Запустите: #relay SCOUT"
    by = {}
    for d, st in sites.items():
        by.setdefault(st.get("status", "?"), []).append((d, st))
    order = ["ready", "needs_reg", "needs_email", "captcha", "reg_fail", "no_form",
             "unclear", "dead", "skip", "new"]
    names = {"ready": "✅ готовые", "needs_reg": "🔑 нужна регистрация",
             "needs_email": "📧 ждать подтверждения почты", "captcha": "🧩 капча",
             "reg_fail": "⚠️ регистрация не удалась", "no_form": "🚫 форма не найдена",
             "unclear": "❓ не похоже на доску", "dead": "💀 мёртвые", "skip": "⛔ пропуск",
             "new": "🆕 новые"}
    lines = [f"#relay> РЕЕСТР ПЛОЩАДОК: всего {len(sites)}"]
    for st in order:
        if st not in by:
            continue
        lines.append(names.get(st, st) + f" ({len(by[st])}):")
        for d, info in sorted(by[st], key=lambda kv: -kv[1].get("score", 0))[:10]:
            extra = []
            if info.get("links_ok"):
                extra.append("ссылки:можно")
            if info.get("captcha"):
                extra.append(f"капча:{info['captcha']}")
            if info.get("engine"):
                extra.append(info["engine"])
            lines.append(f"  {d} [{', '.join(extra)}]")
    if stop:
        lines.append(f"Стоп-лист: {len(stop)} доменов")
    lines.append("Размещение: #relay ADV · пробное: #relay ADVONE <домен> <№>")
    return "\n".join(lines)


def _placed_report():
    placements = _sc_load("placements", {})
    rows = []
    for dom, items in placements.items():
        for num, it in items.items():
            rows.append((str(it.get("date") or ""), dom, num, it))
    rows.sort(key=lambda r: r[0], reverse=True)
    lines = [f"#relay> 📋 ПУБЛИКАЦИИ: всего {sum(1 for _, _, _, it in rows if it.get('ok'))} "
             f"успешных из {len(rows)}"]
    for date, dom, num, it in rows[:14]:
        if it.get("ok"):
            lines.append(f"✅ {dom} №{num} ({date}) {it.get('url') or '-'}")
        else:
            lines.append(f"💀 {dom} №{num} ({date}) — {(it.get('err') or '-')[:70]}")
    if not rows:
        lines.append("Пока пусто — первые записи появятся после цикла ADV")
    return "\n".join(lines)


def _state_report():
    cfg = _scfg()
    sites = _sc_load("sites", {})
    accounts = _sc_load("accounts", {})
    placements = _sc_load("placements", {})
    c = _counters()
    ready = [d for d, st in sites.items() if st.get("status") == "ready"]
    ok_pl = sum(1 for dom in placements.values() for it in dom.values() if it.get("ok"))
    ths = ",".join((t._target.__name__ if getattr(t, "_target", None)
                    else "?") for t in threading.enumerate())[:170]
    lines = [f"#relay> 📊 СОСТОЯНИЕ {time.strftime('%d.%m.%Y %H:%M')}",
             f"🔧 замок: {'ЗАНЯТ' if _lock.locked() else 'свободен'}; "
             f"потоки: {ths}",
             f"Площадки: всего {len(sites)}, готовых {len(ready)}, аккаунтов {len(accounts)}",
             f"Публикации: всего успешно {ok_pl}; сегодня {_counters()['total']} "
             f"(лимиты {cfg['per_site_day']}/сайт, {cfg['total_day']}/день)",
             f"Автопилот: {'ВКЛ' if cfg.get('auto') else 'ВЫКЛ'} "
             f"(SCOUT каждые {cfg['auto_scout_h']} ч, ADV каждые {cfg['auto_adv_h']} ч)",
             f"Фото-пакет: {_images_count()} шт. · tasks.json: {'есть' if os.path.exists(os.path.join(WORK, 'tasks.json')) else 'НЕТ'}",
             f"Сайт: {_site_counts()} · заполнение: #relay RUN"]
    if ready:
        lines.append("Готовые: " + ", ".join(sorted(ready)[:10]))
    log = os.path.join(SC_DIR, "scout_log.txt")
    if os.path.exists(log):
        tail = open(log, encoding="utf-8").read().strip().split("\n")[-3:]
        lines.append("Журнал: " + " | ".join(tail))
    return "\n".join(lines)


# ---------------- цикл и автопилот ----------------
def _site_counts():
    nums = _site_nums()
    if not nums:
        return "нет tasks.json"
    res = _site_results()
    ok = sum(1 for sec in ("board", "load", "dir") for n in nums
             if (res.get(sec, {}).get(str(n)) or {}).get("ok"))
    return f"{ok}/{3 * len(nums)}"


def _site_autostart():
    """При старте бота добираем то, чего ещё нет на сайте (каждое — 1 раз)."""
    time.sleep(45)
    try:
        if not _enabled() or _lock.locked():
            return
        nums = _site_nums()
        if not nums:
            return
        pending = _site_pending()
        if not pending:
            return
        _send(f"#relay> 🖥 САЙТ: не размещено {len(pending)} из {3 * len(nums)} "
              f"— автозапуск отключён (защита от дублей). "
              f"Команда: #relay RUN [раздел] [от] [до]")
    except Exception:
        pass


def _unpack_img_zip():
    """Если в relay_work лежит upload_images.zip — распаковать фото в relay_work/img.
    Так фото можно загрузить ОДНИМ файлом, а не 20 по одному."""
    zp = os.path.join(WORK, "upload_images.zip")
    if not os.path.exists(zp):
        return
    import zipfile
    idir = os.path.join(WORK, "img")
    os.makedirs(idir, exist_ok=True)
    try:
        n0 = len([f for f in os.listdir(idir)
                  if f.endswith((".jpg", ".jpeg", ".png"))])
        with zipfile.ZipFile(zp) as z:
            for info in z.infolist():
                if os.path.basename(info.filename).endswith((".jpg", ".jpeg", ".png")):
                    z.extract(info, idir)
        n1 = len([f for f in os.listdir(idir)
                  if f.endswith((".jpg", ".jpeg", ".png"))])
        os.rename(zp, zp + ".done")
        _send(f"#relay> 🖼 фото-пакет распакован: было {n0}, стало {n1}")
    except Exception as e:
        _send("#relay> ошибка распаковки upload_images.zip: " + str(e)[:100])


def _daily_report():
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
                     f"РЕКЛАМЩИК {cfg.get('auto_adv_h')} ч · ТРЕНДЫ 6 ч · "
                     f"VK {cfg.get('auto_vk_h', 12)} ч)"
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
        _send("\n".join(lines))
    except Exception as e:
        _sc_log("суточный отчёт не удался: " + str(e)[:120])


def start():
    _unpack_img_zip()
    _load_last_id()
    threading.Thread(target=_site_autostart, daemon=True).start()
    t = threading.Thread(target=_loop, daemon=True, name="troika-relay")
    t.start()
    return t


def _loop():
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
                    # v19.1: VK-работник — новинки на стену сообщества
                    if now - _auto.get("vk", 0.0) >= max(cfg.get("auto_vk_h", 12), 1) * 3600:
                        _auto["vk"] = now
                        threading.Thread(target=_bg, args=(_vk_auto_cycle,), daemon=True).start()
                # v19: суточный отчёт админу после 20:05, раз в сутки
                if time.strftime("%H:%M") >= "20:05" \
                        and _auto["day"] != time.strftime("%d.%m.%Y"):
                    _auto["day"] = time.strftime("%d.%m.%Y")
                    threading.Thread(target=_bg, args=(_daily_report,), daemon=True).start()
        except Exception:
            # v19: watchdog — длительный обрыв связи не молчим
            _auto["poll_errs"] = _auto.get("poll_errs", 0) + 1
            if _auto["poll_errs"] in (10, 30, 100):
                _send(f"#relay> ⚠️ связь с Telegram рвётся {_auto['poll_errs']} "
                      "опросов подряд — проверьте хостинг/интернет")
        _flush_outbox()
        try:
            if time.time() - _auto.get("beat", 0.0) >= 3600:
                _auto["beat"] = time.time()
                ok, err = _tg_post("sendMessage",
                    {"chat_id": _admin_chat(), "text": "#relay> 💡 жив (v19) "
                     + time.strftime("%H:%M")
                     + " · очередь отчётов: " + str(len(_outbox_load()))
                     + (" · ошибка связи " + str(err) if err else "")})
                if not ok:
                    with _outbox_lock:
                        ob = _outbox_load()
                        ob.append([time.strftime("%H:%M:%S"),
                                   "#relay> 💡 НЕ доставлен пульс "
                                   + time.strftime("%H:%M")])
                        open(_OUTBOX, "w", encoding="utf-8").write(
                            json.dumps(ob[-40:], ensure_ascii=False))
        except Exception:
            pass
        time.sleep(18)


