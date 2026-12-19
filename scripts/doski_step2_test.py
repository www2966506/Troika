# -*- coding: utf-8 -*-
"""Тест двухшаговой отправки doski: повторный POST с исправленными doski значениями."""
import sys, re, json

sys.path.insert(0, "/home/z/my-project/scripts/site_ads")
import relay_standalone as R

domain = "www.doski.ru"
cfg = dict(R.DEFAULT_CFG)
tasks = json.load(open("/home/z/my-project/scripts/site_ads/deployed/tasks.json", encoding="utf-8"))
p = next(x for x in tasks["products"] if x["num"] == 33)

st = R._classify_site(domain, cfg)
s = R._req_session()

# --- шаг 1: первый POST (как в doski_post_test.py) ---
r = R._get(st["add_url"], s, timeout=30)
form = max(R._forms_at(r.text, st["add_url"]), key=R._score_form)
pack = R._factory_text(domain, p, st.get("links_ok"))
data, files, err = R._map_generic(form, p, pack, domain, cfg)
data.update({"cat": "187", "reg": "982", "mtp": "1", "ptp": "1", "apr": "on"})
data["mail"] = data.get("mail", "").replace("+", ".")
data["sbj"] = pack["title"][:80]
data["txt"] = pack["body"][:3000]
rr = s.post(form["action"] or st["add_url"], data=data, files=files,
            timeout=70, headers={"Referer": st["add_url"]})
h1 = rr.text
print("шаг 1: HTTP", rr.status_code, "| длина", len(h1))
open("/tmp/doski_step1.html", "wb").write(rr.content)

# --- шаг 2: парсим возвращённую форму и отправляем её значения (doski их исправила) ---
fs2 = R._forms_at(h1, rr.url)
if not fs2:
    print("нет формы в шаге 1"); sys.exit(1)
form2 = max(fs2, key=R._score_form)
d2, f2, e2 = R._map_generic(form2, p, pack, domain, cfg)
# берём ТО, ЧТО ВЕРНУЛ doski (исправленные тексты) из value полей
for f in form2["fields"]:
    if f["name"] in ("sbj", "txt", "name") and f.get("value"):
        d2[f["name"]] = f["value"]
d2.update({"cat": "187", "reg": "982", "mtp": "1", "ptp": "1", "apr": "on"})
d2["mail"] = d2.get("mail", "").replace("+", ".")
print("шаг 2 sbj:", d2.get("sbj", "")[:70])
print("шаг 2 txt длина:", len(d2.get("txt", "")))
rr2 = s.post(form2["action"] or rr.url, data=d2, files=f2,
             timeout=70, headers={"Referer": rr.url})
h2 = rr2.text
print("шаг 2: HTTP", rr2.status_code, "| длина", len(h2))
open("/tmp/doski_step2.html", "wb").write(rr2.content)
t = re.search(r"<title[^>]*>(.*?)</title>", h2, re.S | re.I)
print("title:", t.group(1).strip()[:90] if t else "-")
okm = re.search(r"(добавлено|добавлен|объявление размещ|принято|проверк|номер объявления|"
                r"id=\d{5,})", h2, re.I)
print("OK-маркер:", okm.group(0) if okm else "нет")
for m in sorted(set(re.findall(r"(ошибка[^<\n]{0,100}|обязатель[^<\n]{0,90}|не заполнен[^<\n]{0,80}|"
                               r"неверн[^<\n]{0,80}|не выбрана[^<\n]{0,80})", h2, re.I)))[:8]:
    print("ERR:", " ".join(m.split())[:120])
# ссылки на созданное объявление
for m in re.findall(r'href=["\']([^"\']*item/[^"\']*|[^"\']*\?id=\d{5,}[^"\']*)["\']', h2)[:6]:
    print("LINK:", m[:100])
