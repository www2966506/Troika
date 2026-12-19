# -*- coding: utf-8 -*-
"""Материалы для юзера из фотопула:
1) коллаж «Как купить за 3 шага» (бейджи-цифры 1-3, синяя кайма) — для закрепа канала;
2) пакет аватаров (3 персоны с инструкцией куда ставить).
"""
import os
import shutil
from PIL import Image, ImageDraw, ImageFont

POOL = "/tmp/v19413/relay_work/img_pool"
OUT = "/home/z/my-project/download"
AV = os.path.join(OUT, "ТРОЙКА-аватары")
os.makedirs(AV, exist_ok=True)

# ---------- 1) коллаж «Как купить за 3 шага» ----------
W, H = 1200, 400
img = Image.new("RGB", (W, H), (255, 255, 255))
d = ImageDraw.Draw(img)
try:
    f_big = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 44)
    f_txt = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", 30)
    f_small = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", 22)
except Exception:
    f_big = f_txt = f_small = ImageFont.load_default()

d.rectangle([0, 0, W, 90], fill=(17, 68, 148))  # фирменная синяя шапка
title = "Как купить гайд «Тройки» за 3 шага"
tw = d.textlength(title, font=f_big)
d.text(((W - tw) / 2, 22), title, font=f_big, fill=(255, 255, 255))

steps = [
    ("1", "Переведите оплату", "СБП +7 953 588-51-05, Мешков К."),
    ("2", "Нажмите «Я оплатил»", "в боте @www5xxx_mk_75_bot"),
    ("3", "Получите файл", "PDF придёт в бот автоматически"),
]
cell_w = W // 3
for i, (num, head, text) in enumerate(steps):
    x0 = i * cell_w
    badge = Image.open(os.path.join(POOL, "cat_money.png"))  # временно — заменим бейджем
    # бейдж цифры — берём синие числа 1..3
    bsrc = os.path.join(POOL, "..", "img_pool")
    badge = Image.open(os.path.join(POOL, f"../../badge_{num}.png")) if False else None
    # цифры лежат в /tmp/klopov_icons (в пул не включены) — берём оттуда
    npath = f"/tmp/klopov_icons/icon_0{i + 1}_number_{i + 1}_blue.png" if i < 2 \
        else "/tmp/klopov_icons/icon_10_number_3_blue.png"
    npath = ["/tmp/klopov_icons/icon_01_number_1_blue.png",
             "/tmp/klopov_icons/icon_02_number_2_blue.png",
             "/tmp/klopov_icons/icon_03_number_3_blue.png"][i]
    badge = Image.open(npath).convert("RGBA")
    bg = Image.new("RGBA", badge.size, (255, 255, 255, 255))
    badge = Image.alpha_composite(bg, badge).convert("RGB").resize((120, 120))
    bx = x0 + (cell_w - 120) // 2
    img.paste(badge, (bx, 115))
    hw = d.textlength(head, font=f_txt)
    d.text((x0 + (cell_w - hw) / 2, 245), head, font=f_txt, fill=(17, 68, 148))
    # текст шага — до 2 строк
    words, lines, cur = text.split(), [], ""
    for w_ in words:
        t = (cur + " " + w_).strip()
        if d.textlength(t, font=f_small) > cell_w - 40:
            lines.append(cur)
            cur = w_
        else:
            cur = t
    lines.append(cur)
    y = 292
    for ln in lines[:2]:
        lw = d.textlength(ln, font=f_small)
        d.text((x0 + (cell_w - lw) / 2, y), ln, font=f_small, fill=(60, 60, 60))
        y += 30
    if i < 2:
        d.line([cell_w, 120, cell_w, H - 20], fill=(225, 228, 235), width=3)

out1 = os.path.join(OUT, "ТРОЙКА-как-купить-за-3-шага.png")
img.save(out1, "PNG")
print("коллаж:", out1, os.path.getsize(out1) // 1024, "КБ", img.size)

# ---------- 2) пакет аватаров ----------
AVI = {
    "persona_01_middle_aged_man.png": "аватар-консультант-бот-x99999_mk_ai_75_bot.png",
    "persona_07_business_man.png": "аватар-VK-сообщество-Полезные-гайды.png",
    "persona_02_middle_aged_woman.png": "аватар-канал-Полезные-материалы.png",
}
for src, dst in AVI.items():
    shutil.copyfile(os.path.join(POOL, src), os.path.join(AV, dst))
    print("аватар:", dst)

open(os.path.join(AV, "КУДА-СТАВИТЬ.txt"), "w", encoding="utf-8").write(
    """АВАТАРЫ «ТРОЙКИ» — куда ставить (1 клик на каждый)
====================================================
1) аватар-консультант-бот-x99999_mk_ai_75_bot.png
   → Telegram: открыть @BotFather → /setuserpic → выбрать @x99999_mk_ai_75_bot
   → прислать эту картинку. Покупатели увидят «лицо консультанта» в чате.

2) аватар-VK-сообщество-Полезные-гайды.png
   → VK: сообщество «Полезные гайды» (club243065024) → Управление → Настройки
   → Аватар → загрузить. Виден во всех постах стены и в рекламе.

3) аватар-канал-Полезные-материалы.png
   → Telegram: канал «Полезные материалы, гайды…» → изменить (карандаш)
   → «Задать фото» → выбрать. Запасной вариант: persona_07/business.

Остальные 7 персон лежат в фотопуле бота (relay_work/img_pool) — они
автоматически становятся обложками товаров без своего фото (v19.4.13).
""")
print("готово")
