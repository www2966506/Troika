#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Оформление VK-сообщества club243065024 «Полезные гайды»:
обложка, аватар, альбом с живыми людьми, описание, контакты, ссылки,
обсуждения, закреплённый пост. Токен: scripts/vk_token.txt."""
import json, os, subprocess, sys, time, urllib.request, io, uuid

VK = open("/home/z/my-project/scripts/vk_token.txt").read().strip()
GID = 243065024
IMG = "/home/z/my-project/scripts/vkimg"
API = "https://api.vk.com/method/%s"

def call(method, **kw):
    kw["access_token"] = VK; kw["v"] = "5.199"
    data = urllib.parse.urlencode(kw).encode()
    r = urllib.request.urlopen(urllib.request.Request(API % method, data=data), timeout=60)
    d = json.loads(r.read().decode())
    if d.get("error"):
        raise RuntimeError("%s: %s" % (method, d["error"].get("error_msg")))
    return d["response"]

def upload_file(url, field, path, extra=None):
    b = open(path, "rb").read()
    mp = uuid.uuid4().hex
    bound = "--%s" % mp
    parts = []
    if extra:
        for k, v in extra.items():
            parts.append('Content-Disposition: form-data; name="%s"\r\n\r\n%s\r\n' % (k, v))
    parts.append('Content-Disposition: form-data; name="%s"; filename="%s"\r\n'
                 'Content-Type: image/png\r\n\r\n' % (field, os.path.basename(path)))
    body = (bound + "\r\n" + "\r\n".join([]) )  # placeholder, assembled below
    chunks = []
    for p in parts[:-1]:
        chunks.append(bound + "\r\n" + p + "\r\n")
    chunks.append(bound + "\r\n" + parts[-1])
    body = b""
    for p in parts[:-1]:
        body += ("--%s\r\n%s\r\n" % (mp, p)).encode()
    body += ("--%s\r\n%s" % (mp, parts[-1])).encode() + b + ("\r\n--%s--\r\n" % mp).encode()
    req = urllib.request.Request(url, data=body,
        headers={"Content-Type": "multipart/form-data; boundary=" + mp})
    return json.loads(urllib.request.urlopen(req, timeout=120).read().decode())

import urllib.parse

def ok(label):
    print("OK", label)

# ---------- 1. Обложка ----------
try:
    up = call("photos.getCoverUploadServer", group_id=GID)
    res = upload_file(up["upload_url"], "file", os.path.join(IMG, "cover_1590x400.png"))
    if "photos" in res:
        call("photos.saveCoverPhoto", group_id=GID, photos=res["photos"], hash=res["hash"])
        ok("cover (saveCoverPhoto)")
    else:
        raise RuntimeError("нет photos в ответе: " + json.dumps(res)[:100])
except Exception as e:
    print("cover fallback (wall+cover_id):", str(e)[:120])
    try:
        up = call("photos.getWallUploadServer", group_id=GID)
        res = upload_file(up["upload_url"], "photo", os.path.join(IMG, "cover_1590x400.png"))
        saved = call("photos.saveWallPhoto", group_id=GID,
                     server=res["server"], photo=res["photo"], hash=res["hash"])
        pid = "%d_%d" % (saved[0]["owner_id"], saved[0]["id"])
        call("groups.edit", group_id=GID, cover_id=pid)
        ok("cover (cover_id=%s)" % pid)
    except Exception as e2:
        print("COVER FAIL:", str(e2)[:200])

# ---------- 2. Аватар ----------
try:
    up = call("photos.getOwnerPhotoUploadServer", oid=-GID)
    res = upload_file(up["upload_url"], "photo", os.path.join(IMG, "avatar_800.png"))
    call("photos.saveOwnerPhoto", owner_id=-GID, photo=res["photo"], hash=res["hash"])
    ok("avatar")
except Exception as e:
    print("AVATAR FAIL:", str(e)[:200])

# ---------- 3. Альбом с живыми людьми ----------
ALBUM_TITLE = "Гайды в жизни 📚 фото сообщества"
try:
    alb = call("photos.createAlbum", group_id=GID, title=ALBUM_TITLE,
               description="Наши читатели и их гайды. Практические PDF-инструкции для семьи, денег, учёбы и путешествий. Магазин: https://x99999.ru")
    aid = alb["album_id"] if isinstance(alb, dict) and "album_id" in alb else alb["aid"]
    up = call("photos.getUploadServer", group_id=GID, album_id=aid)
    files = [os.path.join(IMG, "album%d.png" % i) for i in range(1, 7)
             if os.path.exists(os.path.join(IMG, "album%d.png" % i))]
    res = upload_file(up["upload_url"], "file1", files[0],
                      {"album_id": str(aid), "group_id": str(GID)}) if False else None
    # мультифайловая загрузка
    import uuid as u2
    mp = u2.uuid4().hex
    body = b""
    for i, f in enumerate(files, 1):
        b = open(f, "rb").read()
        body += ("--%s\r\nContent-Disposition: form-data; name=\"file%d\"; filename=\"%s\"\r\n"
                 "Content-Type: image/png\r\n\r\n" % (mp, i, os.path.basename(f))).encode() + b + b"\r\n"
    body += ("--%s--\r\n" % mp).encode()
    req = urllib.request.Request(up["upload_url"], data=body,
        headers={"Content-Type": "multipart/form-data; boundary=" + mp})
    ures = json.loads(urllib.request.urlopen(req, timeout=180).read().decode())
    saved = call("photos.save", group_id=GID, album_id=aid, server=ures["server"],
                 photos_list=ures["photos_list"], hash=ures["hash"])
    ok("album %s: %d фото" % (ALBUM_TITLE, len(saved)))
except Exception as e:
    print("ALBUM FAIL:", str(e)[:200])

# ---------- 4. Описание, контакты, ссылки ----------
DESC = """📚 «Полезные гайды» — магазин практических PDF-гайдов и пошаговых инструкций.

Что у нас: готовые системы для семьи, денег, учёбы, поездок и нейросетей. Каждый гайд — это чек-листы, таблицы и шаблоны, которые можно применить в тот же вечер. Без воды, только шаги и примеры.

🛒 Как купить: напишите боту-магазину — https://t.me/www5xxx_mk_75_bot (оплата картой/СБП, файл приходит сразу после оплаты).
🌐 Каталог всех гайдов на сайте: https://x99999.ru
📢 Новинки в TG-канале: https://t.me/poleznye_gaidy
👥 Сообщество в MAX: https://max.ru/join/XAKkUYvdFyb1VR7u7LEcqLEmrFtEmVt7AfUa-_izNhs

🔥 Популярные темы: семейный бюджет, планирование недели, школьники и уроки, автопутешествия по России, нейросети и промпты, уборка и порядок, Новый год, налоговый вычет.

☎️ Вопросы: +7 953 ***-**-05 (WhatsApp/Telegram), почта x99999@ya.ru, Константин.

#полезныегайды #pdfгайд #чеклист #планирование #семейныйбюджет #нейросети #инструкция"""
try:
    call("groups.edit", group_id=GID, description=DESC)
    ok("description")
except Exception as e:
    print("DESC FAIL:", str(e)[:200])

try:
    call("groups.edit", group_id=GID,
         contacts=json.dumps([{"title": "Константин — магазин «Тройка»",
                               "phone": "+7 953 ***-**-05",
                               "email": "x99999@ya.ru"}]))
    ok("contacts")
except Exception as e:
    print("CONTACTS FAIL (не критично):", str(e)[:120])

for url, text, desc in [
    ("https://t.me/www5xxx_mk_75_bot", "🛒 Купить гайд — бот-магазин",
     "Оплата картой/СБП, PDF приходит сразу после оплаты"),
    ("https://x99999.ru", "🌐 Каталог всех гайдов — сайт",
     "111+ PDF-гайдов с чек-листами и шаблонами"),
    ("https://t.me/poleznye_gaidy", "📢 Канал новинок (Telegram)",
     "Новые гайды и акции"),
]:
    try:
        call("groups.editLink", group_id=GID, url=url, text=text, description=desc)
        ok("link " + url)
    except Exception as e:
        print("LINK FAIL", url, str(e)[:120])

# ---------- 5. Обсуждения ----------
for title, msg in [
    ("💬 Вопросы и ответы", "Задавайте вопросы о гайдах, оплате и файлах — отвечаем быстро. Пишите в теме или боту https://t.me/www5xxx_mk_75_bot"),
    ("⭐ Отзывы покупателей", "Купили гайд? Расскажите, что понравилось и что внедрили — отзывы помогают нам делать материалы лучше."),
]:
    try:
        call("board.addTopic", group_id=GID, title=title, text=msg)
        ok("topic " + title)
    except Exception as e:
        print("TOPIC FAIL", title, str(e)[:120])

print("DECOR DONE")
