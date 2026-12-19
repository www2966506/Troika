#!/usr/bin/env python3
"""Помощник для добавления материалов на сайт x99999.ru (uCoz) от имени Аббат.

Режимы:
  form <module>            — загрузить форму добавления, показать поля, скачать капчу
  submit <module> <код> <json-файл>  — отправить форму с кодом капчи
Модули: dir, board, load
Сессия: /tmp/cs.txt (cookie jar, логин Аббат уже выполнен)
"""
import json
import re
import subprocess
import sys

BASE = "https://x99999.ru"
JAR = "/tmp/cs.txt"


def curl(method, url, data=None, out=None, headers=None, retries=3):
    """curl через subprocess; ретраи из-за нестабильной сети."""
    cmd = ["curl", "-s", "--max-time", "40", "-b", JAR, "-c", JAR, "-X", method]
    if headers:
        for h in headers:
            cmd += ["-H", h]
    if data is not None:
        cmd += ["--data-binary", "@-"]
    if out:
        cmd += ["-o", out]
    cmd += [url]
    for attempt in range(retries):
        p = subprocess.run(cmd, input=(data.encode() if isinstance(data, str) else data),
                           capture_output=True)
        if p.returncode == 0:
            if out:
                with open(out, "rb") as f:
                    return f.read().decode("utf-8", "ignore")
            return p.stdout.decode("utf-8", "ignore")
        sys.stderr.write(f"curl retry {attempt+1}: rc={p.returncode}\n")
    raise RuntimeError(f"curl не смог: {url}")


def get_form(module):
    html = curl("GET", f"{BASE}/{module}/0-0-0-0-1", out=f"/tmp/form_{module}.html")
    fields = {}
    for m in re.finditer(r'<input[^>]*type="hidden"[^>]*>', html):
        tag = m.group(0)
        nm = re.search(r'name="([^"]+)"', tag)
        vl = re.search(r'value="([^"]*)"', tag)
        if nm:
            fields[nm.group(1)] = vl.group(1) if vl else ""
    return html, fields


def download_captcha(module, skey):
    """Скачать капчу в /tmp/captcha_{module}.png."""
    curl("GET", f"{BASE}/secure/?f={module}-add&skey={skey}", out=f"/tmp/captcha_{module}.png")
    return f"/tmp/captcha_{module}.png"


def submit(module, code, payload):
    """payload: dict полей формы (title, ocat, brief, message, ...).
    ВАЖНО: берёт hidden-поля из ранее скачанной формы (/tmp/form_{module}.html),
    чтобы skey совпадал с уже показанной капчей."""
    with open(f"/tmp/form_{module}.html", encoding="utf-8", errors="ignore") as f:
        html = f.read()
    fields = {}
    for m in re.finditer(r'<input[^>]*type="hidden"[^>]*>', html):
        tag = m.group(0)
        nm = re.search(r'name="([^"]+)"', tag)
        vl = re.search(r'value="([^"]*)"', tag)
        if nm:
            fields[nm.group(1)] = vl.group(1) if vl else ""
    data = dict(fields)
    data.update(payload)
    data["code"] = code
    # multipart/form-data (форма enctype=multipart)
    body = ""
    for k, v in data.items():
        body += f"--X99BOUNDARY\r\nContent-Disposition: form-data; name=\"{k}\"\r\n\r\n{v}\r\n"
    body += "--X99BOUNDARY--\r\n"
    resp = curl("POST", f"{BASE}/{module}", data=body,
                headers=["Content-Type: multipart/form-data; boundary=X99BOUNDARY",
                         "Referer: " + BASE + f"/{module}/0-0-0-0-1",
                         "X-Requested-With: XMLHttpRequest"])
    return resp


if __name__ == "__main__":
    mode = sys.argv[1]
    if mode == "form":
        module = sys.argv[2]
        html, fields = get_form(module)
        print("HIDDEN:", json.dumps(fields, ensure_ascii=False))
        for m in re.finditer(r'name="(ocat)"[^>]*value="(\d+)"[^>]*>\s*<label[^>]*>([^<]+)', html):
            print("cat:", m.group(2), m.group(3).strip())
        cap = download_captcha(module, fields.get("skey", ""))
        print("CAPTCHA:", cap)
    elif mode == "submit":
        module, code, jf = sys.argv[2], sys.argv[3], sys.argv[4]
        payload = json.load(open(jf, encoding="utf-8"))
        resp = submit(module, code, payload)
        print(resp[:3000])
