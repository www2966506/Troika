# -*- coding: utf-8 -*-
"""Быстрая проверка живости кандидатов-досок: GET главной, поиск формы подачи.
Только реально отвечающие (200 + форма/ссылка подачи) попадут в seed-реестр 4.12."""
import concurrent.futures as cf
import re
import requests

UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/126.0",
      "Accept-Language": "ru-RU,ru;q=0.9"}

CANDS = [
    "doska.ru", "board74.ru", "doska.ngs.ru", "krasland.ru", "24au.ru",
    "farpost.ru", "adiso.ru", "bistronado.ru", "sale.ru", "buygood.ru",
    "dobavim.ru", "doski-obyavleniy.ru", "irr2.ru", "marketplace.ural.ru",
    "board.ru", "doska-msk.ru", "obyavleniya.ru", "sdelkin.ru",
    "vse-doski.ru", "podat-obyavlenie.ru", "baza-minus.ru", "freeboard.ru",
    "annoard.ru", "doskabb.ru", "obyava.ru", "slonido.ru", "ukrboard.ru",
    "adding.ru", "announce.ru", "reklama.ru", "bordak.ru",
]

ADD_HINT = re.compile(
    r"(добав|размест|подать|новое объяв|создать объяв|add[-_/]?(ad|adv|item|new)|"
    r"/board/0-0-0-0-1|dobavit|obyavlenie/add)", re.I)


def probe(host):
    out = {"host": host, "http": 0, "len": 0, "hint": False, "note": ""}
    try:
        r = requests.get(f"https://{host}/", headers=UA, timeout=12, allow_redirects=True)
        out["http"] = r.status_code
        out["len"] = len(r.text or "")
        txt = r.text or ""
        if r.status_code == 200 and len(txt) > 800:
            out["hint"] = bool(ADD_HINT.search(txt))
            m = re.search(r"<title[^>]*>(.*?)</title>", txt, re.S | re.I)
            if m:
                out["note"] = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", "", m.group(1)))[:70]
    except Exception as e:
        out["note"] = str(e)[:60]
    return out


if __name__ == "__main__":
    with cf.ThreadPoolExecutor(max_workers=12) as ex:
        res = list(ex.map(probe, CANDS))
    for x in sorted(res, key=lambda v: (not v["hint"], v["http"])):
        flag = "ФОРМА✅" if x["hint"] else ("живой" if x["http"] == 200 else "—")
        print(f"{x['host']:28} http={x['http']:<4} len={x['len']:<7} {flag} {x['note']}")
