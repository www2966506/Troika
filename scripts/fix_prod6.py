# -*- coding: utf-8 -*-
"""Исправление товара №6: описание и пост от товара №5 (нейросети) вместо бюджета."""
import sys, json, urllib.request, urllib.parse
sys.path.insert(0, "/root/troika-agent/app")
import db, tgnet, vkpost

BUY = "https://t.me/www5xxx_mk_75_bot?start=buy_6"

tg_post = ("💰 <b>Чек-лист «Ревизия семейного бюджета за один вечер»</b>\n\n"
           "Пошаговый чек-лист: как за один вечер навести порядок в семейных финансах — "
           "без таблиц, сложных расчётов и занудной теории.\n\n"
           "✅ Найдёте «утечки» денег: лишние подписки и незаметные траты\n"
           "✅ Разложите расходы по понятным категориям\n"
           "✅ Получите простую схему «сколько можно тратить без стресса»\n\n"
           "📄 Формат PDF — откроется на телефоне и компьютере")

description = ("Практический чек-лист по семейному бюджету: пошаговая ревизия доходов и расходов "
               "за один вечер. Поиск лишних трат и подписок, разбор расходов по категориям, "
               "простая схема трат без стресса. Формат PDF.")

db.update_product(6, tg_post=tg_post, description=description)
p = db.product_by_id(6)
print("DB updated:", p["title"], "| desc:", p["description"][:60])

# --- исправление поста в Telegram-канале (message_id=24) ---
full = tg_post + "\n\n👉 Купить: " + BUY + ("\n\n💳 Оплата переводом на карту. Нажмите «Купить» — бот "
                                            "пришлёт реквизиты, а после подтверждения оплаты сам выдаст файл.")
tok = db.get_setting("tg_bot_token")
chan = db.get_setting("tg_channel")
s = tgnet.session()
r = s.post(f"https://api.telegram.org/bot{tok}/editMessageText",
           json={"chat_id": chan, "message_id": 24, "text": full, "parse_mode": "HTML"}, timeout=(8, 30))
print("TG edit:", r.json().get("ok"), r.json().get("description", "")[:80])

# --- исправление поста в VK (post_id=6) ---
tokvk = open("/root/troika-agent/vk_token").read().strip()
data = urllib.parse.urlencode({
    "owner_id": "-243065024", "post_id": "6",
    "message": vkpost.strip_html(full), "access_token": tokvk, "v": "5.199"}).encode()
rr = json.loads(urllib.request.urlopen(urllib.request.Request("https://api.vk.com/method/wall.edit", data=data), timeout=25).read().decode())
print("VK edit:", rr.get("response", rr.get("error")))
