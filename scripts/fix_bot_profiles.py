# -*- coding: utf-8 -*-
"""Правка профилей TG-ботов через Bot API: убираем мёртвый юзернейм
x99999_mk_bot из описаний/имён, ставим живые deep-links и меню команд пульта."""
import json, urllib.request, urllib.parse

CONS_TOK = open("/tmp/v1945/relay_work/tg_token2", encoding="utf-8").read().strip()
PULT_TOK = "ТОКЕН-ТЕЛЕГРАМ-БОТА-СКРЫТ"  # @www5xxx_mk_75_bot (бот-пульт/покупок)
DEAD = "x99999_mk_bot"


def api(tok, meth, **params):
    data = urllib.parse.urlencode(params).encode()
    req = urllib.request.Request(f"https://api.telegram.org/bot{tok}/{meth}", data=data)
    with urllib.request.urlopen(req, timeout=20) as r:
        return json.load(r)


def show(tok, label):
    d = api(tok, "getMe")["result"]
    desc = api(tok, "getMyDescription").get("result", {})
    sd = api(tok, "getMyShortDescription").get("result", {})
    print(f"[{label}] @{d.get('username')} · имя: {d.get('first_name')!r}")
    print("  описание:", (desc.get("description") or "(пусто)")[:120].replace("\n", " ⏎ "))
    print("  короткое:", (sd.get("short_description") or "(пусто)")[:90])
    return d, desc.get("description") or ""


# ---------- консультант @x99999_mk_ai_75_bot ----------
d, desc = show(CONS_TOK, "консультант")
new_desc = (
    "Привет! Я консультант магазина «Тройка» 🏪 Жми строку раздела — пришлю товары и ссылки «Купить»:\n"
    "🤖 Промпты: t.me/x99999_mk_ai_75_bot?start=vit_ai\n"
    "👨‍👩‍👧 Семья: t.me/x99999_mk_ai_75_bot?start=vit_family\n"
    "🚗 Авто: t.me/x99999_mk_ai_75_bot?start=vit_road\n"
    "💰 Финансы: t.me/x99999_mk_ai_75_bot?start=vit_money\n"
    "🍳 Кухня: t.me/x99999_mk_ai_75_bot?start=vit_kitchen\n"
    "Каталог: x99999.ru/load/ · Покупка: t.me/www5xxx_mk_75_bot"
)
print("длина нового описания:", len(new_desc), "(лимит 512)")
assert len(new_desc) <= 512
api(CONS_TOK, "setMyDescription", description=new_desc)
api(CONS_TOK, "setMyShortDescription",
    short_description="Витрина «Тройки»: жми раздел — бот пришлёт товары и ссылки «Купить».")
api(CONS_TOK, "setMyName", name="ТРОЙКА · ИИ-консультант")
print("консультант: описание/имя обновлены ✅")

# ---------- пульт/покупок @www5xxx_mk_75_bot ----------
d2, desc2 = show(PULT_TOK, "пульт")
if DEAD in desc2:
    fixed = desc2.replace("t.me/" + DEAD, "t.me/x99999_mk_ai_75_bot").replace("@" + DEAD, "@x99999_mk_ai_75_bot")
    api(PULT_TOK, "setMyDescription", description=fixed[:512])
    print("пульт: в описании был мёртвый юзернейм — заменён ✅")
else:
    print("пульт: в описании мёртвых ссылок нет, не трогаю")

cmds = [{"command": "report", "description": "📊 Полный отчёт: VK, сайт, площадки, публикации"},
        {"command": "state", "description": "⚙️ Состояние: аккаунты, лимиты, автопилот"},
        {"command": "sites", "description": "🌐 Реестр площадок Скаута со статусами"},
        {"command": "placed", "description": "📌 Все публикации со ссылками"},
        {"command": "sitestatus", "description": "🖥 Публикации товаров на x99999.ru"},
        {"command": "vkstatus", "description": "📣 VK-работник: статус"},
        {"command": "goods", "description": "🛍 Список товаров"},
        {"command": "vitrina", "description": "🏪 Опубликовать витрину в VK"},
        {"command": "shopai", "description": "💬 Запустить ИИ-консультантов"},
        {"command": "help", "description": "❓ Все команды релея"}]
api(PULT_TOK, "setMyCommands", commands=json.dumps(cmds, ensure_ascii=False))
print("пульт: меню команд (/report /state /sites /placed …) установлено ✅")
