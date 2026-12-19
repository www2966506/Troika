#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Массовая SEO-оптимизация 35 статей x99999.ru через uCoz uAPI."""
import json, re, time, sys
import requests

API = "https://x99999.ru/uapi/news"
KEY = "sk_live_vfRPBq2nnCgfMh-KQPQSB3CicAKFjsij4uCcCiKx0YA"
H = {"Authorization": "Bearer " + KEY, "User-Agent": "Mozilla/5.0"}
PHONE_CTA = {
    43: "Подбор и наличие автошин: +7 (391) 250-16-15.",
    93: "Запись на обработку (служба «КлоповНет»): <a href=\"tel:+7 953 ***-**-05\">+7 953 588-51-05</a>.",
    84: "Запись на обработку (служба «КлоповНет»): <a href=\"tel:+7 953 ***-**-05\">+7 953 588-51-05</a>.",
    83: "Запись на обработку (служба «КлоповНет»): <a href=\"tel:+7 953 ***-**-05\">+7 953 588-51-05</a>.",
    81: "Запись на обработку (служба «КлоповНет»): <a href=\"tel:+7 953 ***-**-05\">+7 953 588-51-05</a>.",
    80: "Запись на обработку (служба «КлоповНет»): <a href=\"tel:+7 953 ***-**-05\">+7 953 588-51-05</a>.",
}
DEFAULT_CTA = "Вызов мастера по Красноярску: <a href=\"tel:+7 953 ***-**-05\">+7 953 588-51-05</a>."
MARK = "<!--seo-aeblock-->"

def strip_junk(s):
    """Убирает мусорный префикс https:// у SEO-полей."""
    if not s:
        return ""
    s = s.strip()
    s = re.sub(r"^https?://", "", s, flags=re.I)
    return s.strip()

def build_block(c, eid):
    cta = PHONE_CTA.get(eid, DEFAULT_CTA)
    parts = ["<div>" + MARK,
             "<h2>" + c["h2"] + "</h2>",
             "<p>" + c["intro"] + "</p>",
             "<h2>Частые вопросы</h2>"]
    for q, a in c["faq"]:
        parts.append("<h3>" + q + "</h3><p>" + a + "</p>")
    parts.append("<p><strong>" + cta + "</strong></p></div>")
    return "".join(parts)

def fix_message(msg):
    # 1) дублирующий h1 внутри текста -> p
    msg = re.sub(r"<h1(\s[^>]*)?>", "<p>", msg, count=1, flags=re.I)
    msg = re.sub(r"</h1>", "</p>", msg, count=1, flags=re.I)
    # 2) мёртвые ссылки
    msg = msg.replace('href="http://rkr333.rutube.ru/"', 'href="https://x99999.ru/"')
    msg = msg.replace('href="http://cnt.krasland.ru/from?id=74012"', 'href="https://x99999.ru/"')
    return msg

def main(limit=None, only=None):
    api = json.load(open("/tmp/api_news.json"))
    content = json.load(open("/home/z/my-project/scripts/x99_seo_content.json"))
    entries = api["news"]
    if only:
        entries = [e for e in entries if e["id"] in only]
    if limit:
        entries = entries[:limit]
    ok, fail = [], []
    for e in entries:
        eid = e["id"]
        c = content[str(eid)]
        msg = e.get("message", "")
        new_msg = fix_message(msg)
        if MARK not in new_msg:
            new_msg = new_msg + "\n" + build_block(c, eid)
        data = {
            "title": c["title"][:150],
            # other1-3 в uCoz имеют тип «ссылка» — система сама добавляет https://
            # поэтому чистые SEO-поля кладём в other4/other5 (шаблон их и читает)
            "other1": "",
            "other2": "",
            "other3": "",
            "other4": strip_junk(c["kw"]),
            "other5": c["desc"],
            "description": c["desc"],
            "description_type": "plain",
            "message": new_msg,
            "message_type": "html",
        }
        r = requests.put(API, params={"id": eid}, headers=H, data=data, timeout=60)
        st = r.status_code
        body = r.text[:150]
        if st == 200 and '"error"' not in r.text.lower():
            ok.append(eid)
            print(eid, "OK", c["title"][:40])
        else:
            fail.append((eid, st, body))
            print(eid, "FAIL", st, body)
        time.sleep(1.2)
    print("\nИТОГО: ok=%d fail=%d" % (len(ok), len(fail)))
    json.dump({"ok": ok, "fail": fail}, open("/home/z/my-project/scripts/x99_apply_log.json", "w"), ensure_ascii=False)

if __name__ == "__main__":
    only = None
    if len(sys.argv) > 1:
        only = [int(x) for x in sys.argv[1].split(",")]
    main(only=only)
