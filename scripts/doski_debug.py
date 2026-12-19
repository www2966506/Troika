# -*- coding: utf-8 -*-
"""Отладка публикации на doski.ru: точный payload и разбор ответа сервера."""
import sys, re, json

sys.path.insert(0, "/home/z/my-project/scripts/site_ads")
import relay_standalone as R

domain = "www.doski.ru"
cfg = dict(R.DEFAULT_CFG)
tasks = json.load(open("/home/z/my-project/scripts/site_ads/deployed/tasks.json", encoding="utf-8"))
p = next(x for x in tasks["products"] if x["num"] == 33)

st = R._classify_site(domain, cfg)
print("status:", st["status"], "| add_url:", st["add_url"])

s = R._req_session()
r = R._get(st["add_url"], s, timeout=30)
print("GET add_url:", r.status_code, "| длина:", len(r.text))
fs = R._forms_at(r.text, st["add_url"])
form = max(fs, key=R._score_form)
print("form action:", form["action"][:80])

pack = R._factory_text(domain, p, st.get("links_ok"))
data, files, err = R._map_generic(form, p, pack, domain, cfg)
print("map err:", err or "-")
print("--- ПОЛЕЙ В POST ---")
for k, v in data.items():
    print(f"  {k:8} = {str(v)[:55]!r}")
print("files:", list(files) or "нет")
print("radio-поля формы:", [(f["name"], f.get("value", ""), f.get("checked", False)) for f in form["fields"] if f["type"] == "radio"])

rr = s.post(form["action"] or st["add_url"], data=data, files=files,
            timeout=70, headers={"Referer": st["add_url"]})
open("/tmp/doski_resp.html", "wb").write(rr.content)
txt = rr.text
print("--- ОТВЕТ ---")
print("HTTP:", rr.status_code, "| длина:", len(txt))
t = re.search(r"<title[^>]*>(.*?)</title>", txt, re.S | re.I)
print("title:", t.group(1).strip()[:90] if t else "-")
for m in sorted(set(re.findall(r"(ошибка[^<\n]{0,100}|обязатель[^<\n]{0,80}|не заполнен[^<\n]{0,80}|"
                               r"заполните[^<\n]{0,80}|неверн[^<\n]{0,80}|некорректн[^<\n]{0,80}|"
                               r"указать[^<\n]{0,80}|указан[^<\n]{0,80}|введите[^<\n]{0,80})", txt, re.I)))[:12]:
    print("ERR:", " ".join(m.split())[:130])
for m in re.finditer(r'id=["\']?(\w+_er)["\']?[^>]*>([^<]{0,90})', txt):
    print("ПОЛЕ-ОШИБКА:", m.group(1), "→", m.group(2).strip()[:90])
okm = re.search(r"(добавлен|размещен|успешн|модерац|ожидает|проверк|благодарим|опубликован)", txt, re.I)
print("OK-маркер:", okm.group(0) if okm else "нет")
