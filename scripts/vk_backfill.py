# -*- coding: utf-8 -*-
import sys, time
sys.path.insert(0, "/root/troika-agent/app")
import vkpost, db

rows = db.products("published")
print("published products:", len(rows))
for p in rows:
    url = p.get("payment_link") or ""
    if not url:
        continue
    tg = p.get("tg_post")
    if not tg:
        tg = "🛍 " + p["title"] + "\n\n" + (p["description"] or "")
    if "http" not in tg:
        tg = tg + "\n\n👉 Купить: " + url
    res = vkpost.post_product(p, tg, url)
    print(p["id"], p["title"][:40], "->", res)
    time.sleep(4)
