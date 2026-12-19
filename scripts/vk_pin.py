#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Закреплённый пост + промо-пост на стене club243065024."""
import json, os, urllib.request, urllib.parse, uuid

VK = open("/home/z/my-project/scripts/vk_token.txt").read().strip()
GID = 243065024
IMG = "/home/z/my-project/scripts/vkimg"
BOT = "https://t.me/www5xxx_mk_75_bot"
SITE = "https://x99999.ru"
TGA = "https://t.me/poleznye_gaidy"
MAXU = "https://max.ru/join/XAKkUYvdFyb1VR7u7LEcqLEmrFtEmVt7AfUa-_izNhs"
LOG = open("/home/z/my-project/scripts/vk_pin.log", "w", encoding="utf-8")

def call(method, **kw):
    kw["access_token"] = VK; kw["v"] = "5.199"
    d = json.loads(urllib.request.urlopen(urllib.request.Request(
        "https://api.vk.com/method/%s" % method,
        urllib.parse.urlencode(kw).encode()), timeout=60).read().decode())
    if d.get("error"):
        raise RuntimeError("%s: %s" % (method, d["error"].get("error_msg")))
    return d["response"]

def up_wall(path, caption=""):
    up = call("photos.getWallUploadServer", group_id=GID)
    b = open(path, "rb").read()
    mp = uuid.uuid4().hex
    body = (("--%s\r\nContent-Disposition: form-data; name=\"photo\"; filename=\"%s\"\r\n"
             "Content-Type: image/png\r\n\r\n" % (mp, os.path.basename(path))).encode()
            + b + ("\r\n--%s--\r\n" % mp).encode())
    res = json.loads(urllib.request.urlopen(urllib.request.Request(
        up["upload_url"], data=body,
        headers={"Content-Type": "multipart/form-data; boundary=" + mp}),
        timeout=120).read().decode())
    saved = call("photos.saveWallPhoto", group_id=GID, server=res["server"],
                 photo=res["photo"], hash=res["hash"], caption=caption)
    return "%d_%d" % (saved[0]["owner_id"], saved[0]["id"])

TEXT1 = """📚 Добро пожаловать в «Полезные гайды» — магазин практических PDF-инструкций!

Мы делаем гайды, которые работают с первого вечера: чек-листы, таблицы, шаблоны и пошаговые планы без воды.

🔥 Что уже у нас (%d+ гайдов):
• 💰 Семейный бюджет и накопления
• 🎒 Школьники: уроки, режим, мотивация
• 🚗 Автопутешествия по России
• 🧠 Нейросети и промпты для быта и работы
• 🧹 Уборка, порядок, планирование недели
• 🎄 Подготовка к праздникам

🛒 КАК КУПИТЬ (30 секунд):
1️⃣ Заходите в бот-магазин: %s
2️⃣ Выбираете гайд и оплачиваете (карта / СБП)
3️⃣ PDF приходит сразу в чат — без ожидания и почты

🌐 Каталог со всеми гайдами: %s
📢 Новинки и акции — в канале: %s
💬 MAX-сообщество: %s
☎️ Вопросы: +7 953 ***-**-05 • x99999@ya.ru • Константин

#полезныегайды #pdfгайд #магазин #чеклист #планирование"""

TEXT2 = """🧠 «Нейросети в повседневной жизни» — гайд для тех, кто хочет использовать ИИ каждый день, а не «про запас».

Внутри: готовые промпты-шаблоны для семьи, учёбы и работы, живые примеры и разбор ошибок. Применить можно в тот же вечер.

🛒 Купить за пару минут: %s?start=buy_40
🌐 Все гайды: %s
☎️ +7 953 ***-**-05 • x99999@ya.ru

#нейросети #промпты #гайд #ии"""

def main():
    n_guides = 102
    # закреп (фото может быть недоступно ключу сообщества — тогда текст+ссылки)
    try:
        ph = up_wall(os.path.join(IMG, "cover_1590x400.png"), "Магазин «Полезные гайды»")
    except Exception as e:
        LOG.write("photo skip: %s\n" % str(e)[:120])
        ph = ""
    kw = {"attachments": ph} if ph else {}
    r = call("wall.post", owner_id=-GID, from_group=1,
             message=TEXT1 % (n_guides, BOT, SITE, TGA, MAXU), **kw)
    pid = r["post_id"]
    call("wall.pin", owner_id=-GID, post_id=pid)
    LOG.write("pinned post_id=%s (photo=%s)\n" % (pid, "да" if ph else "нет"))
    print("PIN OK", pid, "(photo:", "yes" if ph else "no", ")")

if __name__ == "__main__":
    try:
        main()
    except Exception as e:
        LOG.write("FAIL %s\n" % str(e)[:300]); print("FAIL", str(e)[:300])
