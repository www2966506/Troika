# -*- coding: utf-8 -*-
"""v19.6.0 probe2: логин через /panel/sub/ и поиск механики удаления на
материальной странице СТАРОГО объявления (board)."""
import re
import sys

import requests

sys.path.insert(0, "/home/container/app")
import db  # noqa: E402

BASE = "https://x99999.ru"
UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                    "Chrome/120 Safari/537.36"}
LOG = "/home/container/relay_work/v196_probe2.log"


def log(*m):
    with open(LOG, "a", encoding="utf-8") as f:
        f.write(" ".join(str(x) for x in m) + "\n")


def main():
    log("=== probe2 start ===")
    s = requests.Session()
    s.headers.update(UA)
    pr = s.post(BASE + "/panel/sub/",
                data={"user": "Аббат", "password": "UcQ18KHn6a",
                      "a": "dologin", "ss": 1, "uri": "/"},
                timeout=45, headers={"Referer": BASE + "/"},
                allow_redirects=True)
    log("panel/sub POST ->", pr.status_code, "цеп:",
        [h.status_code for h in pr.history])
    h1 = s.get(BASE + "/", timeout=45).text
    marks = [m for m in ("вы вошли как", ">выход<", ">выйти<", "личный профиль",
                         "мои материалы") if m in h1.lower()]
    log("признаки входа:", marks)
    # одна СТАРАЯ запись board (не витрина)
    tok = __import__("os").environ.get("UAPI_TOKEN", "") or (__import__("json").load(open("/home/container/relay_work/uapi_keys.json")).get("token") if __import__("os").path.isfile("/home/container/relay_work/uapi_keys.json") else "")
    r = requests.get(BASE + "/uapi/board",
                     headers={"Authorization": "Bearer " + tok}, timeout=45)
    entries = r.json().get("ads") or []
    old = [e for e in entries if "витрина" not in str(e.get("title", "")).lower()
           and "мега-пакет: все бизнес-планы" not in str(e.get("title", "")).lower()]
    log("старых записей на board:", len(old), "из", len(entries))
    e = old[0]
    url = e.get("entry_url") or ""
    if url and not url.startswith("http"):
        url = BASE + "/" + str(url).lstrip("/")
    log("материал:", e.get("id"), "|", str(e.get("title"))[:50], "|", url)
    hp = s.get(url, timeout=45).text
    log("страница:", len(hp), "байт; вошли:", ("выход" in hp.lower()))
    # все ссылки/кнопки, похожие на админ-контроль
    links = re.findall(r'<a[^>]+href="([^"]+)"[^>]*>(.*?)</a>', hp, re.S)
    adm = []
    for u, t in links:
        t2 = re.sub(r"<[^>]+>", "", t).strip()
        if re.search(r"(удал|измен|edit|del|восст|repair|админ)", (u + " " + t2), re.I):
            adm.append((u[:110], t2[:40]))
    log("админ-ссылки:", adm[:14])
    # onclick-хендлеры
    for m in re.finditer(r'onclick="([^"]*(?:del|удал|edit)[^"]*)"', hp, re.I):
        log("onclick:", m.group(1)[:130])
    # формы
    for fm in re.findall(r"<form[^>]*>.*?</form>", hp, re.S | re.I)[:10]:
        actm = re.search(r'action=["\']([^"\']+)["\']', fm, re.I)
        ins = re.findall(r'name=["\']([^"\']+)["\']', fm)
        log("форма:", actm.group(1) if actm else "?", "поля:", ins[:16])
    log("=== probe2 end ===")
    print(open(LOG).read()[-3800:])


if __name__ == "__main__":
    main()
