# -*- coding: utf-8 -*-
"""Обложка VK «Тройка» v3: фотобаза + навигационная панель + слоган."""
from PIL import Image, ImageDraw, ImageFilter, ImageFont

RAW = '/home/z/my-project/download/ТРОЙКА-обложка-v3/cover_raw.png'
OUT = '/home/z/my-project/download/ТРОЙКА-обложка-v3/'
F = '/usr/share/fonts/truetype/english/Carlito-{}.ttf'
NAVY = (13, 25, 48)
GOLD = (212, 175, 85)
WHITE = (245, 247, 251)

def font(size, bold=True):
    return ImageFont.truetype(F.format('Bold' if bold else 'Regular'), size)

base = Image.open(RAW).convert('RGB')  # 1344x768

# ---------- ДЕСКТОП 1920x768 ----------
W, H = 1920, 768
canvas = Image.new('RGB', (W, H), NAVY)

# фото справа: 1200px ширины, кроп по центру-низу
ph = base.copy()
pw = 1240
scale = pw / ph.width
ph = ph.resize((pw, int(ph.height * scale)), Image.LANCZOS)
ph = ph.crop((0, 0, pw, H))
canvas.paste(ph, (W - pw, 0))

# навигационная панель: navy -> прозрачно-плавное слияние с фото
grad = Image.new('L', (pw, 1), 0)
for x in range(pw):
    # первые 380px = плотная панель, дальше плавное затухание до 0 на 620px
    if x < 300:
        a = 255
    else:
        a = max(0, 255 - int((x - 300) * 255 / 340))
    grad.putpixel((x, 0), a)
grad = grad.resize((pw, H))
panel = Image.new('RGB', (pw, H), NAVY)
canvas.paste(panel, (W - pw, 0), grad)

# лёгкое затемнение снизу всей картинки (для золотой плашки)
shade = Image.new('L', (1, H), 0)
for y in range(H):
    shade.putpixel((0, y), int(max(0, (y - H * 0.72)) * 140 / (H * 0.28)))
shade = shade.resize((W, H))
canvas.paste(Image.new('RGB', (W, H), (0, 0, 0)), (0, 0), shade)

d = ImageDraw.Draw(canvas)
LX = 96  # левый отступ текста

# золотая надпись ТРОЙКА
d.rectangle([LX, 150, LX + 12, 150 + 118], fill=GOLD)
t1 = font(112, True)
d.text((LX + 34, 138), 'ТРОЙКА', font=t1, fill=WHITE)
d.text((LX + 36, 140), 'ТРОЙКА', font=t1, fill=WHITE)

# слоган
t2 = font(54, True)
d.text((LX + 36, 288), 'С ТРОЙКОЙ У ВАС', font=t2, fill=WHITE)
d.text((LX + 36, 352), 'ВСЁ ПОЛУЧИТСЯ', font=t2, fill=GOLD)

# подстрока
t3 = font(31, False)
sub = ['Промты · Гайды · Чек-листы — готовые цифровые продукты',
       'для семьи, денег, учёбы, поездок и работы с нейросетями']
yy = 452
for s in sub:
    d.text((LX + 38, yy), s, font=t3, fill=(214, 222, 235))
    yy += 44

# нижняя плашка
chip = 'Магазин: x99999.ru · Витрина-бот: t.me/x99999_mk_bot'
cf = font(24, False)
cw = d.textlength(chip, font=cf)
d.rounded_rectangle([LX, H - 118, LX + cw + 48, H - 62], radius=8, outline=GOLD, width=2)
d.text((LX + 24, H - 104), chip, font=cf, fill=WHITE)

canvas.save(OUT + 'cover_vk_desktop_1920x768.png')
print('desktop ok')

# ---------- МОБАЙЛ 1190x380 ----------
MW, MH = 1190, 380
m = Image.new('RGB', (MW, MH), NAVY)
ph2 = base.copy()
scale = MH / ph2.height
ph2 = ph2.resize((int(ph2.width * scale), MH), Image.LANCZOS)
# берём правую часть фото (семья)
ph2 = ph2.crop((ph2.width - 780, 0, ph2.width, MH))
m.paste(ph2, (MW - 780, 0))
grad2 = Image.new('L', (780, 1), 0)
for x in range(780):
    grad2.putpixel((x, 0), max(0, 255 - int(x * 255 / 300)))
grad2 = grad2.resize((780, MH))
m.paste(Image.new('RGB', (780, MH), NAVY), (MW - 780, 0), grad2)

d = ImageDraw.Draw(m)
d.rectangle([48, 92, 60, 92 + 86], fill=GOLD)
d.text((76, 84), 'ТРОЙКА', font=font(62, True), fill=WHITE)
d.text((78, 168), 'С ТРОЙКОЙ У ВАС ВСЁ ПОЛУЧИТСЯ', font=font(30, True), fill=GOLD)
d.text((78, 216), 'Промты · Гайды · Чек-листы', font=font(26, False), fill=(214, 222, 235))
d.text((78, 262), 'x99999.ru · t.me/x99999_mk_bot', font=font(24, False), fill=WHITE)
m.save(OUT + 'cover_vk_mobile_1190x380.png')
print('mobile ok')

# ---------- АВАТАР 800x800 (бренд-кружок) ----------
a = Image.new('RGB', (800, 800), NAVY)
ad = ImageDraw.Draw(a)
ad.rectangle([90, 260, 108, 540], fill=GOLD)
ad.text((150, 300), 'Т', font=font(300, True), fill=WHITE)
ad.text((155, 305), 'Т', font=font(300, True), fill=WHITE)
ad.text((150, 610), 'ТРОЙКА', font=font(64, True), fill=GOLD)
a.save(OUT + 'avatar_800x800.png')
print('avatar ok')
