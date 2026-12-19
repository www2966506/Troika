#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Товары «Тройки» в VK-Маркет club243065024: продукты 33-52 (фото локально,
gaid_XX.png) и 75-94 (сгенерированные prod_XX.png). Тексты: tasks.json."""
import json, os, time, urllib.request, urllib.parse, uuid, re

VK = open("/home/z/my-project/scripts/vk_token.txt").read().strip()
GID = 243065024
IMG = "/home/z/my-project/scripts/vkimg"
PH = "/home/z/my-project/download/объявления_материалы"
BOT = "https://t.me/www5xxx_mk_75_bot"
SITE = "https://x99999.ru"
LOG = open("/home/z/my-project/scripts/vk_market.log", "w", encoding="utf-8")

def call(method, **kw):
    kw["access_token"] = VK; kw["v"] = "5.199"
    d = json.loads(urllib.request.urlopen(urllib.request.Request(
        "https://api.vk.com/method/%s" % method,
        urllib.parse.urlencode(kw).encode()), timeout=60).read().decode())
    if d.get("error"):
        raise RuntimeError("%s: %s" % (method, d["error"].get("error_msg")))
    return d["response"]

def up_market(path):
    up = call("photos.getMarketUploadServer", group_id=GID, main_photo=1)
    b = open(path, "rb").read()
    mp = uuid.uuid4().hex
    body = (("--%s\r\nContent-Disposition: form-data; name=\"file\"; filename=\"%s\"\r\n"
             "Content-Type: image/png\r\n\r\n" % (mp, os.path.basename(path))).encode()
            + b + ("\r\n--%s--\r\n" % mp).encode())
    res = json.loads(urllib.request.urlopen(urllib.request.Request(
        up["upload_url"], data=body,
        headers={"Content-Type": "multipart/form-data; boundary=" + mp}),
        timeout=120).read().decode())
    saved = call("photos.saveMarketPhoto", group_id=GID, server=res["server"],
                 photo=res["photo"], hash=res["hash"],
                 crop_data=res.get("crop_data", ""),
                 crop_hash=res.get("crop_hash", ""))
    return saved[0]["id"]

t = json.load(open("/home/z/my-project/upload/tasks[1].json", encoding="utf-8"))
prods = sorted(t["products"], key=lambda p: int(p["num"]))

# категория «Книги и журналы» → «Электронные книги» (или ближайшая)
CAT = 1
try:
    cats = call("market.getCategories", count=1000)
    items = cats.get("items", cats) if isinstance(cats, dict) else cats
    for c in items:
        nm = c.get("name", "").lower()
        if "электронн" in nm or ("книг" in nm and "журнал" in nm):
            CAT = c["id"]; break
except Exception as e:
    LOG.write("categories fail: %s\n" % str(e)[:120])

# что уже в маркете
have = set()
try:
    r = call("market.get", owner_id=-GID, count=200)
    have = {(it["title"].split(" — ")[0].strip().lower()) for it in r["items"]}
    LOG.write("market already: %d\n" % len(r["items"]))
except Exception as e:
    LOG.write("market.get fail (пустой маркет?): %s\n" % str(e)[:150])

SEO = {"33": "#школьник #домашниезадания #планер", "34": "#путешествиясдетьми #выходные",
       "35": "#автопутешествие #маршрут", "36": "#бюджет #финансы",
       "37": "#автопутешествие #чеклист", "38": "#семейныйбюджет #экономия",
       "39": "#менюнанеделю #рецепты", "40": "#нейросети #промпты",
       "41": "#нейросети #перевод", "42": "#дизайнинтерьера #нейросети",
       "43": "#английскийязык #разговорник", "44": "#собеседование #карьера",
       "45": "#детскийпраздник #игры", "46": "#финансы #учетрасходов",
       "47": "#школьник #самостоятельность", "48": "#семейныйбюджет #таблицы",
       "49": "#школьник #режим", "50": "#маркетплейсы #продажи",
       "51": "#автопутешествие #чеклист", "52": "#telegram #промпты"}

done, fail = [], []
for p in prods:
    n = int(p["num"])
    title = (p.get("title") or "").split(" — ")[0].strip() or ("Гайд №%d" % n)
    price = int(p.get("price") or 390)
    photo = None
    for cand in (os.path.join(PH, "gaid_%d.png" % n), os.path.join(IMG, "prod_%d.png" % n)):
        if os.path.exists(cand) and os.path.getsize(cand) > 20000:
            photo = cand; break
    if not photo:
        LOG.write("SKIP %d: нет фото\n" % n); continue
    if title.lower() in have:
        LOG.write("SKIP %d: уже в маркете\n" % n); continue
    brief = re.sub(r"\s+", " ", (p.get("brief") or "")).strip()
    desc = ("🛒 Купить мгновенно (карта/СБП, файл сразу после оплаты): %s?start=buy_%d\n"
            "🌐 Все гайды: %s\n☎️ +7 953 ***-**-05 • x99999@ya.ru\n\n%s\n\n%s"
            % (BOT, n, SITE, brief, SEO.get(str(n), "")))
    try:
        pid = up_market(photo)
        r = call("market.add", owner_id=-GID, name=title[:100], description=desc[:1800],
                 category_id=CAT, price=price, price_old=0, main_photo_id=pid)
        done.append((n, title[:40], price))
        LOG.write("ADD %d %s %s₽ photo=%s\n" % (n, title[:40], price, os.path.basename(photo)))
    except Exception as e:
        fail.append((n, str(e)[:150]))
        LOG.write("FAIL %d: %s\n" % (n, str(e)[:150]))
    LOG.flush()
    time.sleep(1.5)

LOG.write("DONE add=%d fail=%d\n" % (len(done), len(fail)))
print("DONE add=%d fail=%d" % (len(done), len(fail)))
for f in fail[:10]: print("FAIL", f)
