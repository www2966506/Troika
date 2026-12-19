#!/usr/bin/env python3
"""Добавление объявления в /board x99999.ru через requests (v3 — полный multipart).
prep: GET формы → все поля → капча для родного skey → board_cap.png
post ОТВЕТ: POST multipart со всеми полями + баннер."""
import sys, re, json, pickle, requests

S = requests.Session()
S.headers.update({"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0 Safari/537.36",
                  "Accept-Language": "ru,en;q=0.8",
                  "Referer": "https://x99999.ru/board/0-0-0-0-1",
                  "Origin": "https://x99999.ru"})
FORM_URL = "https://x99999.ru/board/0-0-0-0-1"
ACTION = "https://x99999.ru/board/"
STATE = "/home/z/my-project/scripts/board_state.pkl"
FIELDVALS = "/home/z/my-project/scripts/board_fields.json"

AD = {
    "title": "PDF-гайды: нейросети, планер школьника, семейный бюджет, Авито, кошачий домик",
    "brief": ("Магазин полезных PDF-материалов: 5 готовых гайдов и чек-листов от 290 ₽. "
              "Покупка в 2 клика через Telegram-бота: оплата переводом по реквизитам, "
              "файл приходит в чат автоматически после подтверждения."),
    "message": """МАГАЗИН ПОЛЕЗНЫХ PDF-ГАЙДОВ

Готовые материалы для дома, семьи и работы. Каждый гайд — PDF-файл.
Как купить: нажмите ссылку «Купить» рядом с материалом → откроется Telegram-бот → переведите сумму по реквизитам счёта → нажмите «Я оплатил» → PDF придёт в чат автоматически.

КАТАЛОГ:

1. Нейросети в повседневной жизни: 50 сценариев экономии 10 часов в неделю — 490 ₽
Купить: https://t.me/www5xxx_mk_75_bot?start=buy_5
50 готовых запросов к ChatGPT для быта, работы и семьи — без программирования и жаргона.

2. Чек-лист «Ревизия семейного бюджета за один вечер» — 290 ₽
Купить: https://t.me/www5xxx_mk_75_bot?start=buy_6
Пошаговый разбор расходов за один вечер: найдите, куда утекают деньги.

3. Планер школьника: от пробуждения до уроков за 30 дней — 290 ₽
Купить: https://t.me/www5xxx_mk_75_bot?start=buy_7
Система режима для родителей и учеников: меньше стресса, порядок в делах.

4. Кошачий домик своими руками: практическое руководство — 490 ₽
Купить: https://t.me/www5xxx_mk_75_bot?start=buy_11
Чертежи, материалы и пошаговые инструкции домика для кошки своими руками.

5. Первый клиент на Авито: пошаговый чек-лист — 290 ₽
Купить: https://t.me/www5xxx_mk_75_bot?start=buy_12
Как получить первый заказ на Авито: упаковка профиля, тексты, диалог с клиентом.

Новые материалы выходят в нашем канале: https://t.me/poleznye_gaidy
Оплата переводом по реквизитам счёта банка. Выдача файла — автоматически через Telegram-бота, без ожидания.""",
    "aname": "Константин",
    "asite": "https://t.me/poleznye_gaidy",
    "other1": "Красноярск",
    "other2": "интернет-магазин, доставка файлов онлайн",
}

SKIP = {"q", "sfSbm", "file1", "screen", "doSmbBt"}  # служебные/файловые — отдельно
MINE = {"skey", "ocat", "filter3", "title", "brief", "message", "aname",
        "aemail", "asite", "phone", "other1", "other2", "fsize", "fcolor", "code"}


def prep():
    r = S.get(FORM_URL, timeout=30)
    html = r.text
    open("/home/z/my-project/scripts/board_form.html", "w").write(html)

    skey = re.search(r'name="skey" value="([0-9]+)"', html).group(1)

    data = {"skey": skey, "ocat": "149", "filter3": "3",
            "title": AD["title"], "brief": AD["brief"], "message": AD["message"],
            "aname": AD["aname"], "aemail": "", "asite": AD["asite"], "phone": "",
            "other1": AD["other1"], "other2": AD["other2"],
            "fsize": "", "fcolor": "", "code": ""}

    # все прочие hidden поля из формы (pya/pma/pda/pha/pmia, jkd, и т.п.)
    for m in re.finditer(r'<input[^>]*>', html):
        t = m.group(0)
        nm = re.search(r'name="([^"]+)"', t)
        if not nm or nm.group(1) in SKIP or nm.group(1) in MINE:
            continue
        if 'type="hidden"' not in t and 'type="text"' not in t:
            continue
        val = re.search(r'value="([^"]*)"', t)
        data[nm.group(1)] = val.group(1) if val else ""

    # select'ы с предустановленными значениями
    for m in re.finditer(r'<select[^>]*name="([^"]+)"[^>]*>(.*?)</select>', html, re.S):
        nm, body = m.group(1), m.group(2)
        if nm in data or nm.startswith("f"):
            continue
        cur = re.search(r'<option[^>]*selected[^>]*value="([^"]*)"', body)
        if cur:
            data[nm] = cur.group(1)

    img = S.get(f"https://x99999.ru/secure/?f=board-add&skey={skey}", timeout=30)
    open("/home/z/my-project/scripts/board_cap.png", "wb").write(img.content)
    pickle.dump(S.cookies, open(STATE, "wb"))
    json.dump(data, open(FIELDVALS, "w"), ensure_ascii=False)
    print("PREP_OK skey:", skey, "| fields:", sorted(data.keys()))
    print("IMG bytes:", len(img.content))


def post(answer):
    data = json.load(open(FIELDVALS))
    data["code"] = answer
    S.cookies.update(pickle.load(open(STATE, "rb")))
    files = {"file1": ("banner.jpg", open("/home/z/my-project/scripts/shop_banner.jpg", "rb"), "image/jpeg")}
    r = S.post(ACTION, data=data, files=files, timeout=60)
    open("/home/z/my-project/scripts/board_resp.html", "w").write(r.text)
    err = re.search(r"(Не заполнено[^<\n]*|Неправильный код[^<\n]*|Ошибка[^<\n]*)", r.text)
    ok = re.search(r"(добавлен[оы]?|успешно|модерац|ожидает проверки|Благодарим)", r.text, re.I)
    print("POST", r.status_code, "| ERR:", err.group(0) if err else None, "| OK:", ok.group(0) if ok else None)
    print("URL:", r.url)


if __name__ == "__main__":
    {"prep": prep, "post": post}[sys.argv[1]](*sys.argv[2:])
