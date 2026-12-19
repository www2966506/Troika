# -*- coding: utf-8 -*-
"""Проверка v14 релея: парсер скрейпа, поиск add-ссылки doski, CJK-фильтр."""
import sys, re, types

sys.path.insert(0, "/home/z/my-project/scripts/v14_build/app")
import relay_standalone as R

ok = True

# --- 1. _fetch_page на сохранённой странице канала (t.me/s/poleznye_gaidy) ---
saved = open("/tmp/render/tme.html", "rb").read()

class FakeResp:
    status_code = 200
    text = saved.decode("utf-8", "ignore")
    def json(self): return {}

R.requests.get = lambda *a, **k: FakeResp()
posts = R._fetch_page()
cmds = [t for _, t, _ in posts if t and t.startswith("#relay ")]
print("извлечено постов:", len(posts))
print("команды из канала:", cmds)
if "#relay PING" not in cmds or "#relay STATE" not in cmds:
    print("!!! PING/STATE не извлечены"); ok = False

# --- 2. _find_add_link на реальной главной omsk.doski.ru (cp1251) ---
raw = open("/tmp/render/omsk.html", "rb").read().decode("cp1251", "ignore")
add = R._find_add_link(raw, "https://omsk.doski.ru/")
print("add-ссылка doski:", add)
if add.rstrip("/") != "https://omsk.doski.ru/post.php":
    print("!!! doski add-ссылка не найдена"); ok = False

# --- 3. CJK-фильтр ---
cjk = re.compile(r"[\u3040-\u30ff\u3400-\u4dbf\u4e00-\u9fff\uf900-\ufaff]")
samples = {
    "пост с иероглифами": "ритуалы,合理安排 время на учебу и отдых",
    "чистый русский": "Планер «Режим школьника» — план на 30 дней",
    "pdf-глифы": "правильное время; 左右 перед早餐",
}
for name, s in samples.items():
    print(f"CJK [{name}]:", bool(cjk.search(s)))
if not cjk.search(samples["пост с иероглифами"]) or cjk.search(samples["чистый русский"]):
    ok = False

# --- 4. ENGINES и конфиг ---
print("ENGINES:", R.ENGINES)
assert "ecosia" in R.ENGINES and "startpage" in R.ENGINES
print("ad_phone по умолчанию:", R.DEFAULT_CFG["ad_phone"])

print("\nИТОГ:", "OK" if ok else "ЕСТЬ ОШИБКИ")
sys.exit(0 if ok else 1)
