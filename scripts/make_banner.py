#!/usr/bin/env python3
"""Баннер для объявления-магазина на x99999.ru (800x600 JPEG)."""
from PIL import Image, ImageDraw, ImageFont

W, H = 800, 600
img = Image.new("RGB", (W, H), "#1d2330")
d = ImageDraw.Draw(img)
d.rounded_rectangle([20, 20, W - 20, H - 20], radius=24, outline="#3d6fb4", width=4)

FB = "/usr/share/fonts/truetype/chinese/NotoSansSC-Bold.ttf"
FR = "/usr/share/fonts/truetype/chinese/NotoSansSC-Regular.ttf"
f_title = ImageFont.truetype(FB, 58)
f_sub = ImageFont.truetype(FR, 30)
f_item = ImageFont.truetype(FR, 28)
f_price = ImageFont.truetype(FB, 46)
f_small = ImageFont.truetype(FR, 26)

t1 = "PDF-ГАЙДЫ"
d.text(((W - d.textlength(t1, font=f_title)) / 2, 90), t1, font=f_title, fill="#ffffff")
t2 = "для дома, семьи и работы"
d.text(((W - d.textlength(t2, font=f_sub)) / 2, 175), t2, font=f_sub, fill="#8fc1f7")

topics = [
    "• Нейросети: 50 готовых сценариев",
    "• Ревизия семейного бюджета",
    "• Планер школьника на 30 дней",
    "• Кошачий домик своими руками",
    "• Первые продажи на Авито",
]
y = 255
for t in topics:
    d.rounded_rectangle([90, y, W - 90, y + 52], radius=12, fill="#273043")
    d.text((115, y + 12), t, font=f_item, fill="#e8eef7")
    y += 64

d.text(((W - d.textlength("от 290 ₽", font=f_price)) / 2, y + 16), "от 290 ₽",
       font=f_price, fill="#ffd24d")
t3 = "Покупка через Telegram-бота — файл приходит автоматически"
d.text(((W - d.textlength(t3, font=f_small)) / 2, y + 84), t3, font=f_small, fill="#aab8cc")

img.save("/home/z/my-project/scripts/shop_banner.jpg", "JPEG", quality=88)
print("banner saved")
