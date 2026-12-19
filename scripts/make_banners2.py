#!/usr/bin/env python3
"""Два баннера: планер школьника и кошачий домик."""
from PIL import Image, ImageDraw, ImageFont

FB = "/usr/share/fonts/truetype/chinese/NotoSansSC-Bold.ttf"
FR = "/usr/share/fonts/truetype/chinese/NotoSansSC-Regular.ttf"


def banner(path, bg, accent, title_lines, price, subtitle):
    W, H = 800, 600
    img = Image.new("RGB", (W, H), bg)
    d = ImageDraw.Draw(img)
    d.rounded_rectangle([20, 20, W - 20, H - 20], radius=24, outline=accent, width=4)
    f_t = ImageFont.truetype(FB, 52)
    f_s = ImageFont.truetype(FR, 28)
    f_p = ImageFont.truetype(FB, 46)
    y = 110
    for line in title_lines:
        d.text(((W - d.textlength(line, font=f_t)) / 2, y), line, font=f_t, fill="#ffffff")
        y += 70
    d.text(((W - d.textlength(subtitle, font=f_s)) / 2, y + 30), subtitle, font=f_s, fill=accent)
    d.text(((W - d.textlength(price, font=f_p)) / 2, y + 120), price, font=f_p, fill="#ffd24d")
    t3 = "Покупка через Telegram-бота — PDF приходит автоматически"
    d.text(((W - d.textlength(t3, font=f_s)) / 2, y + 210), t3, font=f_s, fill="#aab8cc")
    img.save(path, "JPEG", quality=88)
    print("saved", path)


banner("/home/z/my-project/scripts/banner_planer.jpg", "#1d3a2f", "#7fd4a8",
       ["ПЛАНЕР ШКОЛЬНИКА", "на 30 дней"],
       "290 ₽", "Режим, уроки, дела — порядок без стресса")

banner("/home/z/my-project/scripts/banner_cat.jpg", "#3a2d1d", "#e8b96a",
       ["КОШАЧИЙ ДОМИК", "своими руками"],
       "490 ₽", "Чертежи, материалы, пошаговые инструкции")
