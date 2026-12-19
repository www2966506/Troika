# -*- coding: utf-8 -*-
"""Решающий тест: полный POST на doski.ru со всеми обязательными полями."""
import sys, re, json

sys.path.insert(0, "/home/z/my-project/scripts/site_ads")
import relay_standalone as R

domain = "www.doski.ru"
cfg = dict(R.DEFAULT_CFG)
tasks = json.load(open("/home/z/my-project/scripts/site_ads/deployed/tasks.json", encoding="utf-8"))
p = next(x for x in tasks["products"] if x["num"] == 33)

st = R._classify_site(domain, cfg)
s = R._req_session()
r = R._get(st["add_url"], s, timeout=30)
fs = R._forms_at(r.text, st["add_url"])
form = max(fs, key=R._score_form)
pack = R._factory_text(domain, p, st.get("links_ok"))
data, files, err = R._map_generic(form, p, pack, domain, cfg)

# --- дозаполнение по правилам doski (найдено разведкой) ---
data["cat"] = "187"      # Обучение, спорт, отдых \ Книги, журналы
data["reg"] = "982"      # Красноярск (cfg city)
data["mtp"] = "1"        # Тип: Продам
data["ptp"] = "1"        # Частное лицо
data["apr"] = "on"       # согласие на обработку персональных данных
data["mail"] = data.get("mail", "").replace("+", ".")  # doski не принимает плюс
data["sbj"] = pack["title"][:80]
data["txt"] = pack["body"][:3000]

print("--- POST ПОЛЯ ---")
for k in ("ah", "cat", "reg", "mtp", "ptp", "apr", "name", "mail", "phone", "sbj", "price", "pas"):
    print(f"  {k:6} = {str(data.get(k))[:52]!r}")
print("  txt длина:", len(data.get("txt", "")))

rr = s.post(form["action"] or st["add_url"], data=data, files=files,
            timeout=70, headers={"Referer": st["add_url"]})
open("/tmp/doski_resp2.html", "wb").write(rr.content)
txt = rr.text
print("--- ОТВЕТ ---")
print("HTTP:", rr.status_code, "| длина:", len(txt))
t = re.search(r"<title[^>]*>(.*?)</title>", txt, re.S | re.I)
print("title:", t.group(1).strip()[:90] if t else "-")
for m in sorted(set(re.findall(r"(ошибка[^<\n]{0,100}|обязатель[^<\n]{0,90}|не заполнен[^<\n]{0,80}|"
                               r"заполните[^<\n]{0,80}|неверн[^<\n]{0,80}|указать[^<\n]{0,90}|"
                               r"введите[^<\n]{0,80}|не выбрана[^<\n]{0,80})", txt, re.I)))[:10]:
    print("ERR:", " ".join(m.split())[:130])
okm = re.search(r"(добавлено|объявление размещ|успешн|принято|благодарим|опубликован|модерац|ожидает)", txt, re.I)
print("OK-маркер:", okm.group(0) if okm else "нет")
um = re.search(r'href=["\']([^"\']*(?:board|item|ad[-_/]|obyavlen|announ)[^"\']*\d[^"\']*)["\']', txt, re.I)
print("ссылка на объявление:", um.group(1)[:90] if um else "нет")
