# -*- coding: utf-8 -*-
"""СКАУТ-МАСТЕР: поиск досок объявлений + живая проверка каждой площадки.

Выход: /home/z/my-project/download/доски-скан-1112.json (сырой отчёт)
       и печатная таблица со статусами для реестра.

Критерии годности для работников Тройки (авто-размещение без регистрации):
  ready      — живая, есть публичная форма подачи, капча решаема/нет
  needs_reg  — живая, но нужна регистрация (ручная работа Кости)
  no_form    — живая, но подачи без аккаунта не нашли
  dead       — не отвечает/ошибка/редирект на заглушку
"""
import json
import re
import time
import urllib.parse

import requests

UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                    "(KHTML, like Gecko) Chrome/126.0 Safari/537.36"}
ADD_HINTS = ("подать объявление", "добавить объявление", "разместить объявление",
             "добавление объявления", "подача объявления", "post ad", "add")
CAPTCHA_MARKS = ("recaptcha", "hcaptcha", "geetest", "funcaptcha", "yandex_captcha", "smartcaptcha")
LOGIN_MARKS = ("войдите", "войти или зарегистрироваться", "вход для зарегистрированных",
               "только для зарегистрированных", "необходимо зарегистрироваться",
               "нужно зарегистрироваться", "sign in", "log in")
FORM_PATHS = ["/add.html", "/add", "/item/add", "/post", "/post.php", "/podat-obyavlenie",
              "/dobavit", "/addad", "/newad", "/podat", "/dobavit-obyavlenie",
              "/add-announcement", "/publicaciya", "/submit"]
TIMEOUT = 18


def _get(url, allow_rdr=True):
    try:
        r = requests.get(url, headers=UA, timeout=TIMEOUT, allow_redirects=allow_rdr)
        return r.status_code, r.text, r.url
    except Exception as e:
        return 0, "", str(e)


def strip_www(host):
    return re.sub(r"^www\.", "", host or "").lower().strip("/")


def search_boards():
    """Мастер-поиск: z-ai web_search по запросам юзера + каталоги досок."""
    queries = [
        "подать объявление бесплатно и без регистрации доска объявлений Россия",
        "разместить объявление бесплатно без регистрации каталог досок объявлений",
        "объявления по России бесплатно и без регистрации подать объявление",
        "бесплатные доски объявлений без регистрации подать объявление список",
        "доска объявлений добавить объявление без регистрации товары обучение",
    ]
    hosts = {}
    for q in queries:
        try:
            import subprocess
            out = subprocess.run(["z-ai", "function", "-n", "web_search",
                                  "-a", json.dumps({"query": q, "num": 10})],
                                 capture_output=True, text=True, timeout=90).stdout
            m = re.search(r"\[.*\]", out, re.S)
            if not m:
                continue
            for r in json.loads(m.group(0)):
                u = urllib.parse.urlparse(r.get("url") or "")
                h = strip_www(u.netloc)
                ttl = (r.get("name") or "") + " " + (r.get("snippet") or "")
                # берём только то, что похоже на доску объявлений
                if h and "." in h and re.search(r"доск|объявл|барахолк|продам|купим", ttl, re.I):
                    hosts.setdefault(h, []).append((r.get("name") or "")[:80])
            time.sleep(1)
        except Exception as e:
            print("  поиск пропущен:", str(e)[:80])
    return hosts


def probe(host):
    """Живая проверка одной площадки."""
    base = f"https://{host}/"
    st, html, url = _get(base)
    out = {"host": host, "http_home": st, "len_home": len(html), "via": ""}
    if st == 0:
        out["status"] = "dead"
        out["note"] = ("не отвечает из песочницы: " + url[:80])[:120]
        return out
    if st in (301, 302, 403) or "cloudflare" in html.lower()[:2000] and st == 403:
        out["status"] = "dead"
        out["note"] = f"HTTP {st} / блокировка или заглушка"[:120]
        return out
    if st != 200:
        # попробуем http
        st2, html2, _ = _get(f"http://{host}/")
        if st2 == 200:
            st, html = st2, html2
        else:
            out["status"] = "dead"
            out["note"] = f"HTTP {st}"[:120]
            return out
    low = html.lower()
    # страница подачи: ищем ссылку с признаком add/post
    add_url = ""
    for m in re.finditer(r'href=["\']([^"\']{2,140})["\']', html, re.I):
        href, txt_ctx = m.group(1), ""
        seg = low[max(0, m.start() - 120): m.end() + 120]
        if any(h in seg for h in ADD_HINTS) or any(h in href.lower() for h in
                ("add", "post", "podat", "dobav")):
            if href.startswith("#") or href.startswith("javascript"):
                continue
            add_url = urllib.parse.urljoin(base, href)
            break
    if not add_url:
        # типовые пути
        for p in FORM_PATHS:
            stp, hp, _ = _get(urllib.parse.urljoin(base, p))
            if stp == 200 and ("<form" in hp.lower() or "textarea" in hp.lower()):
                add_url = urllib.parse.urljoin(base, p)
                st, html = stp, hp
                break
    out["add_url"] = add_url[:140]
    if add_url:
        stp, hp, _ = _get(add_url)
        hlow = hp.lower()
        has_form = "<form" in hlow and ("textarea" in hlow or bool(re.search(
            r'<input[^>]+type=["\']?(text|title)', hlow)))
        cap = [c for c in CAPTCHA_MARKS if c in hlow]
        login = [l for l in LOGIN_MARKS if l in hlow]
        out["http_add"] = stp
        out["has_form"] = has_form
        out["captcha"] = ",".join(cap) or "-"
        if not has_form:
            out["status"] = "no_form"
            out["note"] = "страница подачи есть, но формы не нашли (JS/шаблон)"[:120]
        elif cap:
            out["status"] = "captcha"
            out["note"] = "форма есть, капча: " + (",".join(cap))[:80]
        elif login:
            out["status"] = "needs_reg"
            out["note"] = "подача требует аккаунт"[:120]
        else:
            out["status"] = "ready"
            out["note"] = "публичная форма подачи, капчи не видно"[:120]
        return out
    # ссылки не нашли: есть ли признаки login-only
    if any(l in low for l in LOGIN_MARKS[:6]):
        out["status"] = "needs_reg"
        out["note"] = "только для зарегистрированных"[:120]
        return out
    out["status"] = "no_form"
    out["note"] = "живая, страница подачи не найдена"[:120]
    return out


def main():
    print("== 1. Поиск по запросам юзера ==")
    found = search_boards()
    print("найдено хостов поиском:", len(found))
    user_list = ["avito.ru", "youla.ru", "vkupiprodai.ru", "1000do.ru",
                 "krasnoyarsk.gde.ru", "n555.su", "evenbox.ru", "dbo.ru",
                 "online24.ru", "doska.info", "pihnem.ru", "anypact.ru",
                 "gde.ru", "sibdom.ru", "doski.ru", "chance.ru"]
    cand = list(dict.fromkeys(user_list + sorted(found.keys())))
    # фильтр мусора: агрегаторы/новости/крупные маркетплейсы, где нам делать нечего
    skip_exact = {"youtube.com", "google.com", "yandex.ru", "wikipedia.org",
                  "tinkoff.ru", "sberbank.ru", "wildberries.ru", "ozon.ru",
                  "pinterest.com", "facebook.com", "instagram.com"}
    cand = [c for c in cand if c not in skip_exact and not c.endswith((".jpg", ".png"))]
    print("== 2. Живая проверка:", len(cand), "площадок ==")
    rows = []
    for h in cand:
        r = probe(h)
        r["titles_from_search"] = found.get(h, [])[:2]
        rows.append(r)
        print(f"  {h:34s} {r['status']:9s} {r.get('note','')[:70]}")
        time.sleep(0.6)
    out = "/home/z/my-project/download/доски-скан-1112.json"
    json.dump(rows, open(out, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print("== 3. Итог ==")
    by = {}
    for r in rows:
        by.setdefault(r["status"], []).append(r["host"])
    for k, v in by.items():
        print(f"{k:10s} {len(v):2d}: {', '.join(sorted(v))}")
    print("сохранено:", out)


if __name__ == "__main__":
    main()
