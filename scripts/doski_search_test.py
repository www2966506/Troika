# -*- coding: utf-8 -*-
"""Финальный тест doski: поиск рубрики/региона через do.php + POST в cp1251."""
import sys, re, json, urllib.parse

sys.path.insert(0, "/home/z/my-project/scripts/site_ads")
import relay_standalone as R

domain = "www.doski.ru"
cfg = dict(R.DEFAULT_CFG)
tasks = json.load(open("/home/z/my-project/scripts/site_ads/deployed/tasks.json", encoding="utf-8"))
p = next(x for x in tasks["products"] if x["num"] == 33)

st = R._classify_site(domain, cfg)
s = R._req_session()
r = R._get(st["add_url"], s, timeout=30)
enc = "windows-1251"
form = max(R._forms_at(r.text, st["add_url"]), key=R._score_form)
pack = R._factory_text(domain, p, st.get("links_ok"))
data, files, err = R._map_generic(form, p, pack, domain, cfg)
mid = re.search(r"do=7&id=(\d+)", r.text).group(1)

def srch(tp, q, extra=""):
    qe = urllib.parse.quote(q.encode(enc))
    rr = R._get(f"https://www.doski.ru/do.php?tp={tp}&sr={qe}{extra}", s, timeout=30)
    return rr.text if rr else ""

# --- поиск рубрики «книги» ---
t3 = srch(3, "книги", f"&id={mid}")
print("--- поиск рубрики «книги» ---")
for m in re.findall(r"Snd\([\"\']?post\.php\?do=(\d+)[^\"\']*?(\d{1,3})[^\"\']*\)[^<>]*>?([^<>]{2,60})<", t3)[:8]:
    print("  ", m)
items3 = re.findall(r"post\.php\?do=(\d+)&id=\d+&id2=(\d+)[^>]*>(?:<[^>]+>)*([^<>]{2,60})<", t3)
print("id2-пункты:", items3[:8])

# --- поиск региона «Красноярск» ---
t4 = srch(4, cfg["city"])
print("--- поиск региона «Красноярск» ---")
items4 = re.findall(r"(?:Mn\((\d+),(\d+)\)|id2=(\d+))[^<>]*>?([^<>]{2,60})?<", t4)
print("узлы:", items4[:10])
i = t4.find("Красноярск")
if i >= 0:
    print("контекст:", re.sub(r"\s+", " ", t4[max(0, i-200):i+150])[:330])
