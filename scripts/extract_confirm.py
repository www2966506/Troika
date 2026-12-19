#!/usr/bin/env python3
"""Достаёт полную ссылку подтверждения uID из письма (устойчиво к 429)."""
import json, time, requests, re, base64, sys

BASE = "https://api.mail.tm"
UA = {"User-Agent": "Mozilla/5.0"}
c = json.load(open("/home/z/my-project/scripts/mail_tm_creds.json"))


def req(method, url, **kw):
    hdr = kw.pop("headers", {})
    for i in range(5):
        r = requests.request(method, url, headers={**UA, **hdr}, timeout=25, **kw)
        if r.status_code == 429:
            time.sleep(6)
            continue
        return r
    sys.exit(f"mail.tm упорно отвечает {r.status_code}")


tok = req("POST", f"{BASE}/token", json={"address": c["address"], "password": c["password"]}).json()["token"]
time.sleep(2)
m = req("GET", f"{BASE}/messages/6aeecdd5e40b39b16ae45381",
        headers={"Authorization": f"Bearer {tok}"}).json()
html = " ".join(m.get("html", []))
urls = re.findall(r"https?://clicks\.nethu\.net[^\x22\x27<> ]+", html)
r = req("GET", urls[0], allow_redirects=True)
print("FINAL:", r.url[:120], file=__import__("sys").stderr)
print(r.url)
