# -*- coding: utf-8 -*-
"""v19.6.0: зондируем фронтенд x99999.ru — логин и механика удаления материалов."""
import json
import re
import sys
import os

import requests

BASE = "https://x99999.ru"
UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                    "Chrome/120 Safari/537.36"}
LOG = "/home/container/relay_work/v196_probe.log"


def log(*m):
    with open(LOG, "a", encoding="utf-8") as f:
        f.write(" ".join(str(x) for x in m) + "\n")


def login():
    s = requests.Session()
    s.headers.update(UA)
    h0 = s.get(BASE + "/", timeout=45).text
    form = None
    for fm in re.findall(r"<form[^>]*>.*?</form>", h0, re.S | re.I):
        if re.search(r'name=["\']?password', fm, re.I):
            form = fm
            break
    if not form:
        log("логин-форма на главной не найдена; пробуем /index/sub/")
        return s
    fields = {}
    for mm in re.finditer(r"<input[^>]*name=[\"']([^\"']+)[\"'][^>]*>", fm):
        nm = mm.group(1)
        vm = re.search(r'value=["\']([^"\']*)["\']', mm.group(0))
        fields[nm] = vm.group(1) if vm else ""
    actm = re.search(r'action=["\']([^"\']+)["\']', form, re.I)
    act = actm.group(1) if actm else "/index/sub/"
    fields["user"] = "Аббат"
    fields["password"] = "UcQ18KHn6a"
    url = act if act.startswith("http") else BASE + act
    r = s.post(url, data=fields, timeout=45)
    log("login POST", url, "->", r.status_code, "| cookies:",
        [c.name for c in s.cookies])
    return s


def main():
    log("=== probe start ===")
    s = login()
    h = s.get(BASE + "/board/", timeout=45).text
    logged = ("Аббат" in h) or ("вошли как" in h.lower()) or ("my回合" in h)
    log("board: вошли как Аббат =", "Аббат" in h, "| размер", len(h))
    # вытащим одну материальную ссылку старого объявления
    mats = re.findall(r'href="(https?://x99999\.ru/board/[^"]+)"', h)
    log("примеры ссылок:", mats[:6])
    # uAPI: достанем id и url старой записи 778
    tok = __import__("os").environ.get("UAPI_TOKEN", "") or (__import__("json").load(open("/home/container/relay_work/uapi_keys.json")).get("token") if __import__("os").path.isfile("/home/container/relay_work/uapi_keys.json") else "")
    r = requests.get(BASE + "/uapi/board", headers={"Authorization": "Bearer " + tok},
                     timeout=45)
    j = r.json()
    entries = j.get("ads") or []
    old = [e for e in entries if int(e.get("id") or 0) == 778] or entries[:1]
    if old:
        e = old[0]
        log("запись 778: keys=", sorted(e.keys()))
        log("запись 778: url=", e.get("url"), "| hgu=", e.get("hgu_title"),
            "| cat=", e.get("category"), "| who_add=", e.get("who_add"))
        page = e.get("url") or ""
        if page and not page.startswith("http"):
            page = BASE + "/" + str(page).lstrip("/")
        if page:
            hp = s.get(page, timeout=45).text
            log("материал", page, "размер", len(hp), "| Аббат на странице:", "Аббат" in hp)
            # ищем админ-ссылки/формы удаления
            for pat in (r'href="([^"]*"-?\d+"?[^"]*)"[^>]*>[^<]*(удал|Удал)',
                        r"del_item\((\d+)\)",
                        r'href="([^"]*)"[^>]*>[^<]*(Изменить|изменить)',
                        r"<form[^>]*>[^<]*(удал|del)",
                        r'(a href|onclick)="([^"]*(delete|del)[^"]*)"'):
                ms = re.findall(pat, hp, re.I)
                if ms:
                    log("паттерн", pat[:28], "->", ms[:4])
            # все ссылки с "биградмин"/edit/delete признаками
            links = re.findall(r'href="([^"]+)"[^>]*>([^<]{0,40})', hp)
            adm = [(u, t) for u, t in links if
                   re.search(r"(del|edit|удал|измен|admindel)", u + t, re.I)]
            log("админ-ссылки:", adm[:10])
            # формы на странице
            for fm in re.findall(r"<form[^>]*>.*?</form>", hp, re.S | re.I)[:8]:
                actm = re.search(r'action=["\']([^"\']+)["\']', fm, re.I)
                ins = re.findall(r'name=["\']([^"\']+)["\']', fm)
                if any(k.lower() in ("del_count", "c_delete", "do") for k in ins) or \
                        re.search(r"удал", fm, re.I):
                    log("форма с удалением:", actm.group(1) if actm else "?",
                        "поля:", ins[:14])
    log("=== probe end ===")


if __name__ == "__main__":
    main()
    print(open(LOG).read()[-3000:])
