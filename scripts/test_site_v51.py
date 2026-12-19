# -*- coding: utf-8 -*-
"""Проверка v5.1: умный вход на сайт (_site_logged/_parse_pass_form/_site_login),
SITEPROBE, 4 варианта учётных данных. Всё офлайн, requests подменяется."""
import json
import os
import sys
import tempfile
import types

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


LOGIN_PAGE = """<html><title>Вход</title><form action="/panel/sub/" method="post">
<input type="hidden" name="ssid" value="tok123">
<input type="text" name="user" value="">
<input type="password" name="password" value="">
<input type="submit" value="Войти"></form></html>"""

LOGGED_SHELL = "<html><title>ЛК</title>" + "<div>панель x</div>" * 300 + "</html>"
LOGIN_PAGE_BIG = "<html>" + "<div>форма</div>" * 300 + \
    '<form><input name="password"></form></html>'
LOGIN_PAGE_SMALL = "<html><form><input name=\"password\"></form></html>"

# РЕАЛЬНАЯ форма входа x99999.ru/panel/ из дампа v5.2: скрытые поля БЕЗ кавычек!
REAL_FORM = """<form method="post" id="lform" action="/panel/sub/" >
<table id="lform-table" border="0" width="100%">
<tr id="lformDom"><td align="right" class="label">Сайт:</td>
<td><input type="text" value="abat.ucoz.ru" class="sw bold" readonly></td></tr>
<tr id="lformEmail" class="hidden"><td align="right">uID (e-mail):</td>
<td><input type="text" name="user" value="" maxlength="50" class="sw bold"></td></tr>
<tr><td align="right">Пароль:</td>
<td><input type="password" name="password" class="sw" maxlength="32" size="20"></td></tr>
<tr><td id="eMessage" align="right"></td>
<td id="eButton" flex-between flex-align-center >
<button id=subbutlform class="ubtn-default " type=submit>Вход</button>
</td></tr>
</table>

<input type=hidden name=a value=dologin id=lforma >
<input type=hidden name=ss value=1 >
<input type="hidden" name="uri" value="/panel/">
</form>"""

tmp = tempfile.mkdtemp()
R.WORK = tmp


class FakeResp:
    history = []
    url = "https://x99999.ru/panel/sub/"

    def __init__(self, text, status=200):
        self.text, self.status_code = text, status


class FakeSession:
    logged_in = False
    panel_html = LOGIN_PAGE
    resp_body = "<html><body>resp</body></html>"
    post_count = 0

    def __init__(self):
        self.headers = {}
        self.cookies = []
        self.calls = []
        self.last_data = {}

    def get(self, url, **k):
        self.calls.append(("GET", url))
        if "a=cp" in url and FakeSession.logged_in:
            return FakeResp(LOGGED_SHELL)
        if "/panel/" in url:
            return FakeResp(FakeSession.panel_html)
        return FakeResp("<html><title>main</title>ok</html>")

    def post(self, url, **k):
        self.calls.append(("POST", url))
        FakeSession.post_count += 1
        self.last_data = dict(k.get("data", {}))
        if k.get("data", {}).get("password") == "GOOD":
            FakeSession.logged_in = True
        return FakeResp(FakeSession.resp_body)


fake_requests = types.SimpleNamespace(Session=FakeSession)

# 1. _site_logged
check("вход: слово «Панель управления»", R._site_logged("xx Панель управления yy") is True)
check("вход: SPA-оболочка без пароля", R._site_logged(LOGGED_SHELL) is True)
check("не вошёл: большая страница с паролем", R._site_logged(LOGIN_PAGE_BIG) is False)
check("не вошёл: маленькая страница", R._site_logged(LOGIN_PAGE_SMALL) is False)

# 2. _parse_pass_form
act, fields, ukey = R._parse_pass_form(LOGIN_PAGE)
check("action распознан", act == "/panel/sub/")
check("скрытый ssid сохранён", fields.get("ssid") == "tok123")
check("поле логина найдено", ukey == "user")
check("пароль-поле пустое", fields.get("password") == "")

# 2a. РЕАЛЬНАЯ форма uCoz: скрытые поля БЕЗ кавычек — главный баг v5.2
act, fields, ukey = R._parse_pass_form(REAL_FORM)
check("real: action=/panel/sub/", act == "/panel/sub/")
check("real: a=dologin пойман", fields.get("a") == "dologin")
check("real: ss=1 пойман", fields.get("ss") == "1")
check("real: uri=/panel/ пойман", fields.get("uri") == "/panel/")
check("real: ukey=user", ukey == "user")
check("real: пароль-поле пустое", fields.get("password") == "")
check("real: input без name пропущен",
      all(k in ("user", "password", "a", "ss", "uri") for k in fields))

# 3. 4 варианта учётных данных по умолчанию
al = R._site_auth_list()
check("дефолт: 4 варианта", len(al) == 4)
check("есть z6857392+8Kn0R2H3SH",
      {"user": "z6857392", "pwd": "8Kn0R2H3SH"} in al)

# 4. _site_login: успех через пароль GOOD (первый cred промах, второй вход)
json.dump([{"user": "u1", "pwd": "BAD"}, {"user": "u2", "pwd": "GOOD"}],
          open(os.path.join(tmp, "site_auth.json"), "w"))
R.requests = fake_requests
sent = []
R._send = sent.append
s, oklogin = R._site_login()
check("вход удался", oklogin is True and s is not None)
posts = [c for c in s.calls if c[0] == "POST"]
check("в сессии успеха ровно 1 POST (u2, форма панели)", len(posts) == 1)
check("первый POST — форма панели с action",
      posts[0][1] == "https://x99999.ru/panel/sub/")
check("успешный POST последним", FakeSession.logged_in is True)

# 4a. Вход с РЕАЛЬНОЙ формой: POST должен нести все 5 полей
FakeSession.panel_html = REAL_FORM
FakeSession.logged_in = False
json.dump([{"user": "TFT999@ya.ru", "pwd": "GOOD"}],
          open(os.path.join(tmp, "site_auth.json"), "w"))
s4, ok4 = R._site_login()
check("real-форма: вход удался", ok4 is True and s4 is not None)
check("real-форма: POST несёт a/ss/uri/user/password",
      s4.last_data.get("a") == "dologin" and str(s4.last_data.get("ss")) == "1" and
      s4.last_data.get("uri") == "/panel/" and
      s4.last_data.get("user") == "TFT999@ya.ru" and
      s4.last_data.get("password") == "GOOD")
FakeSession.panel_html = LOGIN_PAGE

# 5. _site_login: полный неуспех → понятные ошибки, session None
FakeSession.logged_in = False
json.dump([{"user": "u1", "pwd": "BAD"}],
          open(os.path.join(tmp, "site_auth.json"), "w"))
s2, err = R._site_login()
check("не вошёл → session None", s2 is None)
check("в ошибке есть [форма панели]/[panel/sub], нет [sublogin]",
      "[форма панели]" in err and "[panel/sub]" in err and "sublogin" not in err)
check("в ошибке есть коды страниц", "POST 200" in err and "пароль-форма есть" in err)
check("в ошибке есть sc и гл.стр", "sc:" in err and "гл.стр:" in err)
check("в ошибке есть цепочка", "цеп:" in err)

# 5b. флуд-контроль: почти пустой ответ → остановка после 1 POST
FakeSession.resp_body = "err 3"
FakeSession.post_count = 0
FakeSession.logged_in = False
json.dump([{"user": "u1", "pwd": "BAD"}],
          open(os.path.join(tmp, "site_auth.json"), "w"))
s5, err5 = R._site_login()
check("флуд: session None", s5 is None)
check("флуд: текст с телом и остановкой",
      "err 3" in err5 and "прерваны" in err5)
check("флуд: ровно 1 POST (не долбим сайт)", FakeSession.post_count == 1)
FakeSession.resp_body = "<html><body>resp</body></html>"

# 6. _site_probe: собирает отчёт и пишет файлы
FakeSession.logged_in = False
json.dump([{"user": "u1", "pwd": "x"}],
          open(os.path.join(tmp, "site_auth.json"), "w"))
R._site_probe()
probe = [x for x in sent if "ПРОБ САЙТА" in x]
check("probe отправил отчёт", len(probe) == 1)
check("в отчёте /panel/ и формы", "/panel/: HTTP 200" in probe[0] and "формы:" in probe[0])
check("probe шлёт форму входа", any("ФОРМА ВХОДА" in x for x in sent))
check("probe шлёт скрипты-сообщение", any("СКРИПТЫ" in x for x in sent))
check("probe делает контрольные POST", any("POST [u1 / …x]" in x for x in sent))
check("файлы probe сохранены",
      os.path.exists(os.path.join(tmp, "probe_panel.html")) and
      os.path.exists(os.path.join(tmp, "probe_home.html")) and
      os.path.exists(os.path.join(tmp, "probe_post.html")))

# 7. SITESTATUS-строка не сломалась после правок
check("site_counts работает", isinstance(R._site_counts(), str))

print(f"\nИтог: {ok} OK, {len(fails)} FAIL {fails if fails else ''}")
sys.exit(1 if fails else 0)
