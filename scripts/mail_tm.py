#!/usr/bin/env python3
"""Временная почта mail.tm: создание ящика и чтение писем.
Режимы:  create            — создать ящик, напечатать адрес и пароль;
         check             — показать новые письма (заголовки);
         read MSG_ID       — показать письмо целиком (текст + ссылки)."""
import sys, json, requests, string, random

BASE = "https://api.mail.tm"
UA = {"User-Agent": "Mozilla/5.0 (X11; Linux x86_64) troika-shop-setup/1.0"}
CRED_FILE = "/home/z/my-project/scripts/mail_tm_creds.json"


def _token(addr, pw):
    r = requests.post(f"{BASE}/token", json={"address": addr, "password": pw}, headers=UA, timeout=20)
    r.raise_for_status()
    return r.json()["token"]


def create():
    dom = requests.get(f"{BASE}/domains", headers=UA, timeout=20).json()
    domain = next(d["domain"] for d in dom["hydra:member"] if d.get("isActive"))
    user = "troika" + "".join(random.choices(string.ascii_lowercase + string.digits, k=8))
    addr, pw = f"{user}@{domain}", "Troika!2026x"
    r = requests.post(f"{BASE}/accounts", json={"address": addr, "password": pw}, headers=UA, timeout=20)
    r.raise_for_status()
    json.dump({"address": addr, "password": pw}, open(CRED_FILE, "w"))
    print(addr)


def check():
    c = json.load(open(CRED_FILE))
    tok = _token(c["address"], c["password"])
    msgs = requests.get(f"{BASE}/messages", headers={**UA, "Authorization": f"Bearer {tok}"}, timeout=20).json()
    for m in msgs["hydra:member"]:
        print(m["id"], "|", m["from"]["address"], "|", m["subject"])


def read(mid):
    c = json.load(open(CRED_FILE))
    tok = _token(c["address"], c["password"])
    m = requests.get(f"{BASE}/messages/{mid}", headers={**UA, "Authorization": f"Bearer {tok}"}, timeout=20).json()
    print("SUBJ:", m["subject"])
    print("FROM:", m["from"]["address"])
    print("TEXT:", (m.get("text") or "")[:3000])
    print("HTML_LINKS:", " | ".join(m.get("html", [""]) and __import__("re").findall(r"https?://[^\"'\\s<>]+", " ".join(m.get("html", [])))[:8]))


if __name__ == "__main__":
    {"create": create, "check": check, "read": read}[sys.argv[1]](*sys.argv[2:])
