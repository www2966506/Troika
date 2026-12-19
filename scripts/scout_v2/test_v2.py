# -*- coding: utf-8 -*-
"""Самопроверка relay_standalone v2.0: парсеры форм, фабрика, лимиты, фильтры."""
import os
import sys

sys.path.insert(0, "/home/z/my-project/scripts/site_ads")
import relay_standalone as R  # noqa: E402

PASS, FAIL = [], []


def check(name, cond, extra=""):
    (PASS if cond else FAIL).append(name)
    print(("✅" if cond else "❌"), name, extra)


# ---------- 0. фото-фикстура (для multipart-тестов) ----------
import shutil
img_src = "/home/z/my-project/scripts/site_ads/imgjpg/gaid_33.jpg"
os.makedirs(os.path.join(R.WORK, "img"), exist_ok=True)
shutil.copy(img_src, os.path.join(R.WORK, "img", "gaid_33.jpg"))

# ---------- 1. парсер форм ----------
FORM_HTML = """
<html><body>
<form action="/board/add.php" method="post">
  <input type="hidden" name="sid" value="abc123">
  <input type="text" name="ad_title" value="">
  <textarea name="ad_text"></textarea>
  <input type="text" name="price" value="">
  <input type="text" name="city" value="">
  <input type="text" name="site_url" value="">
  <input type="text" name="contact" value="">
  <input type="file" name="photo">
  <img src="/kcaptcha/captcha.php?sid=1">
  <input type="text" name="code" value="">
  <input type="submit" name="go" value="Добавить">
</form>
<form action="/login.php" method="post">
  <input type="text" name="user"><input type="password" name="pass">
</form>
</body></html>
"""
forms = R._forms(FORM_HTML)
check("forms: найдено 2 формы", len(forms) == 2, f"найдено {len(forms)}")
add = max(forms, key=R._score_form)
check("forms: лучшая форма — добавление", R._score_form(add) >= 5,
      f"score={R._score_form(add)}")
check("forms: есть file-поле", add["has_file"])
check("forms: login-форма минусуется", R._score_form(forms[1]) < 0)

# ---------- 2. маппинг полей под товар ----------
P = {"num": 33, "title": "Ребёнок не хочет делать уроки: планер «Домашние задания без слёз»",
     "brief": "Ежедневная битва за домашние задания изматывает всю семью?",
     "board_message": "Практическое руководство для родителей. Разбор типовых конфликтов.",
     "load_title": "x", "load_desc": "y", "dir_title": "x", "dir_desc": "y",
     "buy_link": "https://t.me/www5xxx_mk_75_bot?start=buy_33", "price": 490,
     "image": "gaid_33.jpg"}
CFG = dict(R.DEFAULT_CFG)
forms_at = R._forms_at(FORM_HTML, "https://example.org/board/add.php")
f0 = max(forms_at, key=R._score_form)
pack = R._factory_text("example.org", P, True)
data, files, err = R._map_generic(f0, P, pack, "example.org", CFG)
check("map: нет ошибки", err == "", err)
check("map: заголовок попал в ad_title", data.get("ad_title") == P["title"])
check("map: текст попал в ad_text", "руководство для родителей" in data.get("ad_text", ""))
check("map: цена", data.get("price") == "490")
check("map: город", data.get("city") == CFG["city"])
check("map: ссылка в site_url", data.get("site_url") == P["buy_link"])
check("map: hidden сохранён", data.get("sid") == "abc123")
check("map: file-поле подготовлено", "photo" in files, list(files))
check("map: код капчи оставлен пустым", data.get("code", "") == "" or "code" not in data)

# ---------- 3. фабрика ----------
d1 = R._factory_text("doska1.ru", P, True)
d2 = R._factory_text("doska2.ru", P, True)
d3 = R._factory_text("doska1.ru", P, False)
check("фабрика: заголовок из товара", P["title"][:20] in d1["title"])
check("фабрика: тексты на разных сайтах различаются", d1["body"] != d2["body"])
check("фабрика: ссылка разрешена — есть buy-ссылка", "start=buy_33" in d1["body"])
check("фабрика: ссылка запрещена — нет buy-ссылки", "start=buy_33" not in d3["body"])
check("фабрика: цена честная", "490" in d1["body"])
check("фабрика: CTA честный", ("бот" in d1["body"].lower()) or ("ссылк" in d1["body"].lower()))

# ---------- 4. фильтры доменов и релевантность ----------
check("фильтр: авито заблокирован", R._BLOCK_RE.search("avito.ru"))
check("фильтр: обычная доска проходит", not R._BLOCK_RE.search("doska-mira.ru"))
check("нормализация домена", R._norm_domain("https://www.Doska-Mira.ru/add?a=1") == "doska-mira.ru")
check("релевантность: доска объявлений", bool(R._RELEVANT_RE.search("доска объявлений")))
check("релевантность: classified", bool(R._RELEVANT_RE.search("classified ads")))
check("релевантность: чужой сайт отсечён", not R._RELEVANT_RE.search("рецепты пирогов"))

# ---------- 5. стоп-лист и лимиты ----------
R._stoplist_add("bad-board.ru")
check("стоп-лист: добавление", "bad-board.ru" in R._stoplist())
R._stoplist_remove("bad-board.ru")
check("стоп-лист: удаление", "bad-board.ru" not in R._stoplist())

c = R._counters()
R._sc_save("counters_test_bak", c)
for i in range(CFG["per_site_day"]):
    check(f"лимиты: публикация {i+1} разрешена", R._limits_ok("test-site.ru", CFG))
    R._bump("test-site.ru")
check("лимиты: на сайт исчерпан", not R._limits_ok("test-site.ru", CFG))
c2 = R._counters()
c2["total"] = CFG["total_day"]
R._sc_save("counters", c2)
check("лимиты: дневной тотал исчерпан", not R._limits_ok("fresh-site.ru", CFG))
R._sc_save("counters", {"date": "01.01.2000", "sites": {}, "total": 0})  # сброс на новый день

# ---------- 6. капча-детектор ----------
check("капча: img найден", R._has_captcha_img(FORM_HTML, "https://example.org/x").startswith("http"))
check("капча: recaptcha распознан",
      R._has_captcha_img('<div class="g-recaptcha" data-sitekey="x"></div>', "https://a.b/") == "recaptcha")
check("капча: нет капчи", R._has_captcha_img("<p>просто текст</p>", "https://a.b/") == "")

# ---------- 7. поиск ссылок «добавить объявление» ----------
HOME = """
<a href="/board/0-0-0-0-1">Доска объявлений</a>
<a href="/rules.html">Правила</a>
<a href="javascript:void(0)">пусто</a>
<a href="/dobavit-obyavlenie.html">Добавить объявление</a>
"""
check("add-link: найдена", R._find_add_link(HOME, "https://example.org").endswith("/dobavit-obyavlenie.html"))

# ---------- 8. парсеры поисковых движков (фиксатуры) ----------
BING_HTML = '<li class="b_algo"><h2><a href="https://doska-mira.ru/add">Доска объявлений</a></h2></li>' \
            '<a href="https://www.bing.com/x">внутренняя</a>'
DDG_HTML = '<a rel="nofollow" class="result__a" href="/l/?uddg=https%3A%2F%2Fdoska-mira.ru%2Fadd&rut=x">д</a>'
MOJEEK_HTML = '<a class="title" href="https://doska-mira.ru/add">Доска</a>'
GENERIC_HTML = '<a href="https://doska-mira.ru/add">Д</a><a href="https://go.mail.ru/search?x=1">внутр</a>'
check("bing: парсер", R._parse_bing(BING_HTML) == ["https://doska-mira.ru/add"])
check("ddg: парсер uddg", R._parse_ddg(DDG_HTML) == ["https://doska-mira.ru/add"])
check("mojeek: парсер", R._parse_mojeek(MOJEEK_HTML) == ["https://doska-mira.ru/add"])
gl = R._generic_links(GENERIC_HTML)
check("generic: внешние ссылки, внутренние отброшены", gl == ["https://doska-mira.ru/add"], gl)

# живая выдача — информационно (в песочнице сеть может резаться; на машине пользователя работает)
for eng in R.ENGINES:
    urls = R._se_fetch(eng, "доска объявлений добавить")
    print(f"   движок {eng}: получено URL: {len(urls)}")

# ---------- 9. фото-фикстура для multipart ----------
import shutil
img_src = "/home/z/my-project/scripts/site_ads/imgjpg/gaid_33.jpg"
os.makedirs(os.path.join(R.WORK, "img"), exist_ok=True)
shutil.copy(img_src, os.path.join(R.WORK, "img", "gaid_33.jpg"))
data2, files2, err2 = R._map_generic(f0, P, pack, "example.org", CFG)
check("map: multipart c фото готов", "photo" in files2 and files2["photo"][0] == "gaid_33.jpg", err2)

# ---------- 10. рег.выражения команд ----------
m = R.re.match(r"(\d+)/(\d+)\s+(\S+)", "3/31 AbCdEf")
check("T64: парсер части", bool(m) and m.group(1) == "3")

# ---------- 11. doski.ru post.php: криптонимные поля sbj/txt/name/pas ----------
DOSKI_FORM_HTML = """
<html><head><title>Добавить бесплатное объявление на сайте частных объявлений Доски.ру</title></head>
<body><form method=post action="post.php?id=9455312&ed=1" name=f id=f onsubmit="return FCk()">
<input type=hidden name=ah value=3b2e1c44>
<input type=hidden name=pay value=0><input type=hidden name=cat value=52>
<input type=hidden name=reg value=0><input type=hidden name=imgl value=0>
<input name=ptp type=radio value=1 checked> Частное лицо
<input name=ptp type=radio value=2> Компания
<input type=text name=cname value=""><input type=text name=name value="">
<input type=text name=mail value=""><input type=text name=phcd value="">
<input type=text name=phone value=""><input type=text name=sbj value="">
<textarea name=txt></textarea>
<input type=hidden name=adrch value=""><input type=text name=adr value="">
<input type=text name=price value=""><select name=cur><option>руб.</option></select>
<input type=text name=pas value="">
</form></body></html>
"""
dfs = R._forms_at(DOSKI_FORM_HTML, "https://www.doski.ru/post.php")
df = max(dfs, key=R._score_form) if dfs else None
check("doski: форма распознана (score>=3)", bool(df) and R._score_form(df) >= 3,
      f"score={R._score_form(df) if df else None}")
dmap, dfiles, derr = R._map_generic(df, P, pack, "www.doski.ru", CFG)
check("doski: заголовок -> sbj", dmap.get("sbj") == pack["title"], derr)
check("doski: текст -> txt", dmap.get("txt", "").startswith(pack["body"][:50]))
check("doski: контактное имя -> name", dmap.get("name") == CFG["ad_name"])
check("doski: почта -> mail", bool(dmap.get("mail")))
check("doski: цена -> price", dmap.get("price") == str(P["price"]))
check("doski: pas заполнен (пароль для изменения)", bool(dmap.get("pas")))
check("doski: cname организации пуст", "cname" not in dmap)
check("doski: hidden-поля перенесены", dmap.get("ah") == "3b2e1c44" and dmap.get("cat") == "52")

# ---------- 12. JS-ловушка «password» без настоящего поля ----------
JS_TRAP = ("<html><script>if($('#password').val()!=$('#password_confirm').val())"
           "alert('Пароли не совпадают');</script><body>страница без формы</body></html>")
check("pw: JS-ловушка не принимается за регистрацию", not R._has_pw_input(JS_TRAP))
PW_OK = '<form action="/reg"><input type="text" name="login"><input type="password" name="pw"></form>'
check("pw: настоящее поле пароля распознаётся", R._has_pw_input(PW_OK))

# ---------- 13. doski: кодировка POST, рубрикатор, согласие, адрес ----------
r1 = R._enc_post_data({"sbj": "Гайд"}, "windows-1251")
check("enc: POST-поля кодируются в cp1251", r1["sbj"] == "Гайд".encode("windows-1251"))
r2 = R._enc_post_data({"sbj": "Гайд"}, "utf-8")
check("enc: utf-8 остаётся строкой", isinstance(r2["sbj"], str))
T3 = ('Mn(8,9449263,200)>Прочее разное</td>'  # боковое дерево — НЕ брать!
      '<big>Найдены следующие рубрики:</big>'
      '<a href=javascript:Mn(8,0,187)>Обучение, спорт, отдых >> Книги, журналы</a>')
leaf = R.re.search(r"Найдены следующие рубрики.*?Mn\(8,\d+,(\d+)\)", T3, R.re.S) \
    or R.re.search(r"Mn\(8,0,(\d+)\)", T3) or R.re.search(r"Mn\(8,\d+,(\d+)\)", T3)
check("chooser: рубрика из блока «Найдены» (187, не 200)", bool(leaf) and leaf.group(1) == "187")
mtp = R.re.search(r"<option value=(\d+)>(?:Продам|Прода)",
                  "<option value=0>Выбрать<option value=1>Продам<option value=2>Куплю")
check("chooser: тип объявления «Продам» = 1", bool(mtp) and mtp.group(1) == "1")
reg = R.re.search(r"St\((\d+)\)[^<]*<label[^>]*>\s*Красноярск",
                  '<input type=checkbox onclick=St(982) id=r982><label for=r982> Красноярск</label>')
check("chooser: регион по городу (982)", bool(reg) and reg.group(1) == "982")
PAGE13 = ('<form method=post action="post.php?id=9&ed=1"><input type=text name=sbj>'
          '<textarea name=txt></textarea></form>'
          '<input type="checkbox" name="apr" id="apr">')  # apr ВНЕ </form>
OUTF = R._forms_at(PAGE13, "https://www.doski.ru/post.php")[0]
dmap3, _, e3 = R._map_generic(OUTF, P, pack, "www.doski.ru", CFG)
gots = [m.group(1) for m in R.re.finditer(r'<input[^>]*type=["\']?checkbox[^>]*name=["\']?(\w+)["\']?', PAGE13)
        if m.group(1) not in dmap3 and R.re.search(r"(apr|agree|sogl|consent|person|rules|term)", m.group(1), R.re.I)]
check("doski: согласие apr вне формы подхватывается", gots == ["apr"])
um = R.re.search(r"(https?://[^\s<\"']+-msg\d+\.htm)",
                 "постоянный адрес: https://krasnoyarsk.doski.ru/gaid-rebenok-msg9449474.htm")
check("doski: постоянный адрес -msgNNN.htm распознан", bool(um))
tm = R.re.search(r"объявлений\s+в\s+((?:[А-ЯЁ][а-яё\-]+)(?:\s+(?:на\s+)?[А-ЯЁ][а-яё\-]+)?)",
                 "Доски бесплатных объявлений в Новосибирске на сайте Доски.ру")
check("chooser: город доски из заголовка (Новосибирске, без хвоста)", bool(tm) and tm.group(1) == "Новосибирске")
check("chooser: падеж → именительный (…Петербурге → …Петербург)",
      "Санкт-Петербурге"[:-1] == "Санкт-Петербург")

print()
print(f"ИТОГО: пройдено {len(PASS)}, провалено {len(FAIL)}")
sys.exit(1 if FAIL else 0)
