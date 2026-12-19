#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""v19.2 — «VK-декоратор»: команда #relay VKPAGE полностью оформляет
сообщество club243065024 и наполняет Маркет (с фото — у серверного токена
права полные). Обложка, аватар, альбом с людьми, обсуждения, ссылки,
закреплённый пост, товары Маркета из tasks.json."""
import os, zipfile, py_compile

SRC = "/home/z/my-project/scripts/v17_build/relay_standalone.py"
ZIP = "/home/z/my-project/download/relay_v19_2.zip"
INSTR = """v19.2 (поверх v19.1) — «VK-декоратор»:

НОВОЕ: команда #relay VKPAGE — оформляет VK-сообщество полностью:
- обложка и аватар (фото из пакета upload_images.zip);
- альбом «Гайды в жизни» (6 фото с людьми);
- обсуждения «Вопросы и ответы» и «Отзывы покупателей»;
- ссылки на бот-магазин / сайт / канал;
- закреплённый пост-визитка;
- Маркет: все товары из tasks.json с фото, ценами и ссылкой на бот
  (дедупликация: уже добавленные не трогаем — vk_market.json).

УСТАНОВКА (два файла):
1) панель bot-hosting.net → проект troika → файлы → заменить
   app/relay_standalone.py содержимым relay_v19_2.zip → Рестарт.
2) загрузить upload_images.zip В КОРЕНЬ проекта (рядом с папкой app)
   — при старте сам распакуется в relay_work/img (обложка, аватар,
   6 альбомных фото + фото товаров 75-94).
Потом: #relay VKPAGE — и прислать отчёт агенту.

Дальше автопилот сам: SCOUT 4ч · ADV 2ч · TRENDS 6ч · VK-новинки 12ч ·
отчёт 20:05. Команды: #relay VKDAILY 12 2 · #relay VKRUN · #relay DUMP.
"""

src = open(SRC, encoding="utf-8").read()
reps = []

# ---------- R1: диспетчер ----------
reps.append((
'''    elif cmd == "vkdaily":
        _cmd_vkdaily(rest)''',
'''    elif cmd == "vkpage":
        _send("#relay> 🎨 VKPAGE: оформляю сообщество и заполняю Маркет "
              "(несколько минут, отчёт пришлю в личку)")
        threading.Thread(target=_bg, args=(_cmd_vkpage,), daemon=True).start()
    elif cmd == "vkdaily":
        _cmd_vkdaily(rest)'''))

# ---------- R2: HELP ----------
reps.append((
'''  #relay VKDAILY [ч] [шт]     — v19.1: VK-работник, новинки на стену VK (12 2)
  #relay HELP                 — список команд''',
'''  #relay VKDAILY [ч] [шт]     — v19.1: VK-работник, новинки на стену VK (12 2)
  #relay VKPAGE               — v19.2: оформить VK-сообщество и заполнить Маркет
  #relay HELP                 — список команд'''))

# ---------- R3: блок VKPAGE ----------
VKPAGE_CODE = '''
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
            "PDF-инструкций!\\n\\n"
            "Мы делаем гайды, которые работают с первого вечера: чек-листы, "
            "таблицы, шаблоны и пошаговые планы без воды.\\n\\n"
            "🔥 Что у нас (%d+ гайдов):\\n"
            "• 💰 Семейный бюджет и накопления\\n"
            "• 🎒 Школьники: уроки, режим, мотивация\\n"
            "• 🚗 Автопутешествия по России\\n"
            "• 🧠 Нейросети и промпты для быта и работы\\n"
            "• 🧹 Уборка, порядок, планирование недели\\n\\n"
            "🛒 КАК КУПИТЬ (30 секунд):\\n"
            "1️⃣ Бот-магазин: %s\\n"
            "2️⃣ Выбираете гайд и оплачиваете (карта / СБП)\\n"
            "3️⃣ PDF приходит сразу в чат\\n\\n"
            "🌐 Каталог: %s\\n📢 Новинки: %s\\n"
            "☎️ +7 953 ***-**-05 • x99999@ya.ru • Константин\\n\\n"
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
                title = (p.get("title") or "").split(" — ")[0].strip() \\
                        or ("Гайд №%d" % num)
                price = max(int(p.get("price") or 390), 1)
                brief = re.sub(r"\\s+", " ",
                               (p.get("brief") or p.get("board_message") or "")
                               ).strip()[:600]
                buy = p.get("buy_link") or (_VKP_BOT + "?start=buy_%d" % num)
                desc = ("🛒 Купить мгновенно (карта/СБП, файл сразу после "
                        "оплаты): %s\\n🌐 Все гайды: %s\\n☎️ +7 953 ***-**-05 • "
                        "x99999@ya.ru\\n\\n%s\\n%s" % (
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
            rep.append("маркет-ошибки:\\n" + "\\n".join(errs))
    except Exception as e:
        rep.append("маркет: ошибка " + str(e)[:80])


def _cmd_vkpage():
    rep = ["#relay> 🎨 VKPAGE — оформление club" + VK_GROUP_ID]
    try:
        _vk_call("wall.delete", owner_id=VK_GROUP, post_id=24)
        rep.append("тестовый черновик-24 удалён")
    except Exception:
        pass
    idir = os.path.join(WORK, "img")
    _vk_page_cover(idir, rep)
    _vk_page_avatar(idir, rep)
    _vk_page_album(idir, rep)
    _vk_page_topics(rep)
    _vk_page_links(rep)
    _vk_page_pin(rep)
    _send("#relay> 🎨 оформление:\\n" + "\\n".join(rep))
    _vk_page_market(rep)
    total = sum(1 for v in _sc_load("vk_market", {}).values()
                if isinstance(v, dict) and v.get("ok"))
    _send("#relay> ✅ VKPAGE готов. Маркет-товаров всего: " + str(total) +
          "\\nДальше: #relay VKDAILY 12 2 (новинки на стену), "
          "#relay DUMP (файлы агенту)")


def _vk_auto_cycle():'''
reps.append((
'''def _vk_auto_cycle():''',
VKPAGE_CODE))

# ---------- R4: инструкция-заголовок внутри файла не меняем ----------
for i, (old, new) in enumerate(reps, 1):
    c = src.count(old)
    assert c == 1, f"анкор R{i} найден {c} раз (нужно 1)"
    src = src.replace(old, new)

open(SRC, "w", encoding="utf-8").write(src)
py_compile.compile(SRC, doraise=True)

with zipfile.ZipFile(ZIP, "w", zipfile.ZIP_DEFLATED) as zf:
    zf.write(SRC, "app/relay_standalone.py")
    zf.writestr("ИНСТРУКЦИЯ-v19.2.txt", INSTR)
print(f"v19.2 собран: {len(reps)} правок, {os.path.getsize(ZIP)} байт → {ZIP}")
