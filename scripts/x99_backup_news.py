#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Полный бэкап всех новостей x99999.ru через uAPI (ТОЛЬКО чтение).
Сохраняет сырые данные в download/x99_news_backup_<date>.json"""
import json, time, sys
import requests

API = "https://x99999.ru/uapi/news"
KEY = "sk_live_vfRPBq2nnCgfMh-KQPQSB3CicAKFjsij4uCcCiKx0YA"
H = {"Authorization": "Bearer " + KEY, "User-Agent": "Mozilla/5.0"}

def fetch_entry(eid):
    r = requests.get(API, params={"id": eid}, headers=H, timeout=60)
    if r.status_code != 200:
        return None
    try:
        j = r.json()
    except Exception:
        return None
    if isinstance(j, dict) and j.get("error"):
        return None
    return j

def fetch_list():
    """Список id новостей: пробуем /uapi/news (list), потом fallback на ids из лога."""
    ids = []
    r = requests.get(API, headers=H, timeout=60)
    if r.status_code == 200:
        try:
            j = r.json()
            if isinstance(j, dict) and isinstance(j.get("news"), list):
                ids = [e["id"] for e in j["news"]]
            elif isinstance(j, list):
                ids = [e["id"] for e in j]
        except Exception:
            pass
    # полный бэкап: все id из лога SEO-применения (35 шт.)
    log = json.load(open("/home/z/my-project/scripts/x99_apply_log.json"))
    for i in log["ok"]:
        if i not in ids:
            ids.append(i)
    return ids

def main():
    ids = fetch_list()
    print("IDs:", ids)
    out = []
    for eid in ids:
        e = fetch_entry(eid)
        if e is None:
            print(eid, "FAIL")
            continue
        out.append(e)
        print(eid, "OK", str(e.get("title", ""))[:50])
        time.sleep(0.8)
    path = "/home/z/my-project/download/x99_news_backup_2026-11-08.json"
    json.dump(out, open(path, "w"), ensure_ascii=False, indent=1)
    print("SAVED", path, "entries:", len(out))

if __name__ == "__main__":
    main()
