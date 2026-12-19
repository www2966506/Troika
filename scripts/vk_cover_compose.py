# -*- coding: utf-8 -*-
"""Композит VK-обложки «Тройка»: фото + слоган + подзаголовок. 1590x400 (десктоп) + 1196x400 (моб)."""
from PIL import Image, ImageDraw, ImageFont, ImageFilter

SRC = "/home/z/my-project/download/ТРОЙКА-обложка/cover_raw.png"
OUT_DIR = "/home/z/my-project/download/ТРОЙКА-обложка"

NAVY = (13, 25, 38)
AMBER = (242, 140, 30)
WHITE = (245, 243, 236)
LIGHT = (200, 210, 225)

BOLD = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
REG = "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"


def draw_scale(draw, box_w):
    s = box_w / 1590.0
    return s


def make(base_size=(1590, 400), out_name="cover_vk_desktop.png"):
    im = Image.open(SRC).convert("RGB")
    # центральная полоса чуть выше центра (чтобы лица не срезались)
    w, h = im.size
    band_h = int(w * base_size[1] / base_size[0])
    y0 = max(0, int((h - band_h) * 0.42))
    im = im.crop((0, y0, w, y0 + band_h)).resize(base_size, Image.LANCZOS)

    # лёгкое затемнение снизу для глубины
    grad = Image.new("L", (1, base_size[1]), 0)
    for y in range(base_size[1]):
        v = int(90 * max(0, (y - base_size[1] * 0.55) / (base_size[1] * 0.45)) ** 1.5)
        grad.putpixel((0, y), v)
    shadow = Image.new("RGB", base_size, NAVY)
    im = Image.composite(shadow, im, grad.resize(base_size))

    # левая подложка под текст (градиент navy)
    ov = Image.new("RGBA", base_size, (0, 0, 0, 0))
    d = ImageDraw.Draw(ov)
    stop_x = int(base_size[0] * 0.62)
    for x in range(stop_x):
        a = int(235 * (1 - x / stop_x) ** 1.3)
        d.line([(x, 0), (x, base_size[1])], fill=NAVY + (a,))
    im = Image.alpha_composite(im.convert("RGBA"), ov).convert("RGB")

    d = ImageDraw.Draw(im)
    s = draw_scale(d, base_size[0])
    x = int(64 * s) if base_size[0] == 1590 else int(48 * base_size[0] / 1196 * 1.0)
    x = int(base_size[0] * 0.045)

    # капсула «ЦИФРОВЫЕ ГАЙДЫ ДЛЯ РЕАЛЬНОЙ ЖИЗНИ»
    cap_font = ImageFont.truetype(BOLD, int(17 * s * 1.15))
    cap = "М А Г А З И Н   Ц И Ф Р О В Ы Х   Г А Й Д О В"
    cy = int(base_size[1] * 0.14)
    cw = d.textlength(cap, font=cap_font)
    d.rounded_rectangle([x - int(14 * s), cy - int(10 * s), x + cw + int(14 * s), cy + int(34 * s)],
                        radius=int(22 * s), fill=AMBER)
    d.text((x, cy), cap, font=cap_font, fill=(13, 25, 38))

    # слоган
    f1 = ImageFont.truetype(BOLD, int(58 * s * 1.05))
    ly = int(base_size[1] * 0.30)
    d.text((x, ly), "С «ТРОЙКОЙ» У ВАС", font=f1, fill=WHITE)
    d.text((x, ly + int(66 * s * 1.05)), "ВСЁ ПОЛУЧИТСЯ!", font=f1, fill=WHITE)

    # янтарная линия + подзаголовок
    ry = ly + int(150 * s * 1.05)
    d.rectangle([x, ry, x + int(150 * s), ry + int(5 * s)], fill=AMBER)
    f2 = ImageFont.truetype(REG, int(25 * s * 1.05))
    d.text((x, ry + int(16 * s)), "Гайды, планеры и чек-листы — для семьи, денег и дела",
           font=f2, fill=LIGHT)
    f3 = ImageFont.truetype(BOLD, int(22 * s * 1.05))
    d.text((x, ry + int(52 * s)), "x99999.ru  ·  купить за 2 минуты: @www5xxx_mk_75_bot",
           font=f3, fill=AMBER)

    im.save(f"{OUT_DIR}/{out_name}", quality=93)
    return f"{OUT_DIR}/{out_name}"


p1 = make((1590, 400), "cover_vk_desktop.png")
p2 = make((1196, 400), "cover_vk_mobile.png")
for p in (p1, p2):
    v = Image.open(p).convert("L").histogram()
    print(p.split("/")[-1], Image.open(p).size, "не-тёмных пикселей:", round(1 - v[0] / sum(v), 2))
