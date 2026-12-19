# -*- coding: utf-8 -*-
"""Проверка патчей релея от 23.11: dot-alias, PHONE, дозаполнение контактов."""
import re
import sys

sys.path.insert(0, "/home/z/my-project/scripts/site_ads/relay_pkg/app")
import relay_standalone as R  # noqa: E402

ok = 0
fails = []

def check(name, cond):
    global ok
    if cond:
        ok += 1
        print("OK  ", name)
    else:
        fails.append(name)
        print("FAIL", name)

# 1. dot-alias вместо «+»
em = R._site_email("www.doski.ru", {"email_base": "troika.shop.ads@gmail.com"})
check("dot-alias www.doski.ru", em == "troika.shop.ads.wwwdoskiru@gmail.com")
em2 = R._site_email("spb.doski.ru", {"email_base": "troika.shop.ads@gmail.com"})
check("dot-alias spb.doski.ru", em2 == "troika.shop.ads.spbdoskiru@gmail.com" and "+" not in em2)

# 2. телефон из cfg (в _map_generic поле tel больше не пустое при заданном ad_phone)
form = {"fields": [
    {"name": "tema", "tag": "input", "type": "text"},
    {"name": "msg", "tag": "textarea", "type": ""},
    {"name": "tel", "tag": "input", "type": "text"},
    {"name": "mail", "tag": "input", "type": "text"},
    {"name": "apr", "tag": "input", "type": "checkbox", "value": "on"},
]}
p = {"num": 33, "price": 490, "buy_link": "https://t.me/x?start=buy_33",
     "brief": "кратко"}
pack = {"title": "Заголовок теста", "body": "Тело объявления " * 30}
cfg = {"email_base": "troika.shop.ads@gmail.com", "ad_phone": "+79001234567",
       "ad_name": "Константин", "city": "Красноярск"}
data, files, err = R._map_generic(form, p, pack, "www.doski.ru", cfg)
check("mail заполнен dot-alias", data.get("mail") == "troika.shop.ads.wwwdoskiru@gmail.com")
check("tel из ad_phone", data.get("tel") == "+79001234567")
check("заголовок/текст на месте", err == "")

# 3. дозаполнение контактов из сырого HTML (input вне <form>)
HTML = ('<form action="add.php"><input name="subj"><textarea name="msg"></textarea></form>'
        '<input type="text" name="mail">'
        '<input name="tel">'
        '<input type="hidden" name="max" value="10">'
        '<input type="text" name="pas">')
found = {}
for m in re.finditer(r'<input[^>]*name=["\']?(\w+)["\']?[^>]*>', HTML, re.I):
    tag, nm = m.group(0), m.group(1)
    if re.search(r'type=["\']?(hidden|checkbox|radio|submit|button|image|file)', tag, re.I):
        continue
    ln = nm.lower()
    if re.search(r"(mail|email)", ln):
        found[nm] = R._site_email("omsk.doski.ru", cfg)
    elif re.match(r"^(tel|telefon|phone)", ln):
        if cfg.get("ad_phone"):
            found[nm] = cfg["ad_phone"]
    elif re.match(r"^(pas|pass)$", ln):
        found[nm] = "passwd123"
check("raw-HTML: mail вне формы найден", found.get("mail") == "troika.shop.ads.omskdoskiru@gmail.com")
check("raw-HTML: tel вне формы найден", found.get("tel") == "+79001234567")
check("raw-HTML: hidden max пропущен", "max" not in found)
check("raw-HTML: pas найден", found.get("pas") == "passwd123")

# 4. ad_phone по умолчанию есть в DEFAULT_CFG
check("DEFAULT_CFG.ad_phone", "ad_phone" in R.DEFAULT_CFG)

# 5. телефон без ad_phone → пусто (поле не крашится)
cfg2 = dict(cfg, ad_phone="")
data2, _, _ = R._map_generic(form, p, pack, "www.doski.ru", cfg2)
check("tel пустой без ad_phone", data2.get("tel") == "")

# 6. фото: _img_path находит и .jpg, и .png; mime/имя файла совпадают с реальным
import os, tempfile
tmp_img = tempfile.mkdtemp()
R.WORK = tmp_img
os.makedirs(os.path.join(tmp_img, "img"), exist_ok=True)
check("нет фото → None", R._img_path(99) is None)
open(os.path.join(tmp_img, "img", "gaid_33.png"), "wb").write(b"\x89PNG fake")
check("png найден", R._img_path(33).endswith("gaid_33.png"))
check("счётчик видит png", R._images_count() == 1)
open(os.path.join(tmp_img, "img", "gaid_34.jpg"), "wb").write(b"\xff\xd8 jpg fake")
check("jpg тоже находится", R._img_path(34).endswith("gaid_34.jpg") and R._images_count() == 2)
form_file = {"fields": [{"name": "tema", "tag": "input", "type": "text"},
                        {"name": "msg", "tag": "textarea", "type": ""},
                        {"name": "photo", "tag": "input", "type": "file"}]}
data3, files3, err3 = R._map_generic(form_file, {"num": 33}, pack, "www.doski.ru", cfg)
check("png прикладывается как image/png",
      err3 == "" and "photo" in files3 and files3["photo"][0] == "gaid_33.png"
      and files3["photo"][2] == "image/png")
data4, files4, err4 = R._map_generic(form_file, {"num": 34}, pack, "www.doski.ru", cfg)
check("jpg прикладывается как image/jpeg",
      files4["photo"][0] == "gaid_34.jpg" and files4["photo"][2] == "image/jpeg")

print(f"\nИтог: {ok} OK, {len(fails)} FAIL {fails if fails else ''}")
sys.exit(1 if fails else 0)
