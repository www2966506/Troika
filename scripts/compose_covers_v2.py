# -*- coding: utf-8 -*-
"""4 варианта обложки VK «ТРОЙКА» (европейцы): desktop 1590x400 + mobile 1196x400.
Текст сдвинут правее (зона аватара ~0-250 px больше не перекрывает слоган)."""
from PIL import Image, ImageDraw, ImageFont

D = "/home/z/my-project/download/ТРОЙКА-обложка/v2"
NAVY = (13, 25, 38)
AMBER = (242, 140, 30)
WHITE = (245, 243, 236)
LIGHT = (205, 214, 228)
BOLD = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
REG = "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"

CAP = "М А Г А З И Н   Ц И Ф Р О В Ы Х   Г А Й Д О В"
FOOT = "x99999.ru  ·  купить за 2 минуты: @www5xxx_mk_75_bot"

VARIANTS = [
    ("raw1.png", "cover_v1", "С «ТРОЙКОЙ» У ВАС", "ВСЁ ПОЛУЧИТСЯ!",
     "Гайды, планеры и чек-листы — для семьи, денег и дела"),
    ("raw2.png", "cover_v2", "ЗНАНИЯ,", "КОТОРЫЕ РАБОТАЮТ",
     "Промпты, гайды и чек-листы — для дела и жизни"),
    ("raw3.png", "cover_v3", "ТВОЙ РОСТ —", "НАШЕ ДЕЛО",
     "Новые гайды каждую неделю: бизнес, деньги, быт"),
    ("raw4.png", "cover_v4", "УЧИСЬ ЛЕГКО.", "ДЕЛАЙ БЫСТРО.",
     "Гайды и чек-листы для учёбы, карьеры и семьи"),
]


def compose(src, out_base, line1, line2, sub, size, tx_k):
    im = Image.open(f"{D}/{src}").convert("RGB")
    w, h = im.size
    band_h = int(w * size[1] / size[0])
    y0 = max(0, int((h - band_h) * 0.40))
    im = im.crop((0, y0, w, y0 + band_h)).resize(size, Image.LANCZOS)

    # мягкое затемнение снизу
    grad = Image.new("L", (1, size[1]), 0)
    for y in range(size[1]):
        v = int(80 * max(0.0, (y - size[1] * 0.60) / (size[1] * 0.40)) ** 1.5)
        grad.putpixel((0, y), v)
    im = Image.composite(Image.new("RGB", size, NAVY), im, grad.resize(size))

    # левая navy-подложка под текст
    ov = Image.new("RGBA", size, (0, 0, 0, 0))
    d = ImageDraw.Draw(ov)
    stop_x = int(size[0] * 0.70 * tx_k)
    for x in range(stop_x):
        a = int(238 * (1 - x / stop_x) ** 1.25)
        d.line([(x, 0), (x, size[1])], fill=NAVY + (a,))
    im = Image.alpha_composite(im.convert("RGBA"), ov).convert("RGB")
    d = ImageDraw.Draw(im)

    s = size[0] / 1590.0
    x = int(size[0] * tx_k)            # текст правее зоны аватара
    x = max(x, int(270 * s))

    cy = int(size[1] * 0.12)
    cap_font = ImageFont.truetype(BOLD, max(11, int(16 * s)))
    cw = d.textlength(CAP, font=cap_font)
    d.rounded_rectangle([x - int(12 * s), cy - int(9 * s), x + cw + int(12 * s), cy + int(30 * s)],
                        radius=int(20 * s), fill=AMBER)
    d.text((x, cy), CAP, font=cap_font, fill=NAVY)

    f1 = ImageFont.truetype(BOLD, max(22, int(54 * s)))
    ly = int(size[1] * 0.28)
    d.text((x, ly), line1, font=f1, fill=WHITE)
    d.text((x, ly + int(60 * s)), line2, font=f1, fill=WHITE)

    ry = ly + int(134 * s)
    d.rectangle([x, ry, x + int(140 * s), ry + int(5 * s)], fill=AMBER)
    f2 = ImageFont.truetype(REG, max(12, int(23 * s)))
    f3 = ImageFont.truetype(BOLD, max(11, int(20 * s)))

    def tsh(pos, txt, font, fill):
        d.text((pos[0] + 2 * s, pos[1] + 2 * s), txt, font=font, fill=NAVY)  # тень для контраста
        d.text(pos, txt, font=font, fill=fill)

    tsh((x, ry + int(14 * s)), sub, f2, LIGHT)
    tsh((x, ry + int(48 * s)), FOOT, f3, AMBER)

    out = f"{D}/{out_base}.png"
    im.save(out, quality=93)
    return out


for raw, base, l1, l2, sub in VARIANTS:
    p1 = compose(raw, base + "_desktop_1590x400", l1, l2, sub, (1590, 400), 0.19)
    p2 = compose(raw, base + "_mobile_1196x400", l1, l2, sub, (1196, 400), 0.24)
    print("OK:", p1)
    print("OK:", p2)
