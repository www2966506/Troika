#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Видео-пайплайн «Тройка»: карточка продукта -> вертикальное видео 1080x1920
(Shorts/TikTok/Reels): 5 слайдов (PIL) + русская озвучка (z-ai tts) + ffmpeg.
Запуск: python3 make_product_video.py [номера продуктов через запятую]
"""
import json, os, subprocess, sys, zipfile
from PIL import Image, ImageDraw

BASE = "/home/z/my-project"
TASKS = os.path.join(BASE, "upload/tasks[1].json")
ZIP = os.path.join(BASE, "download/upload_images.zip")
WORK = os.path.join(BASE, "scripts/videowork")
OUT = os.path.join(BASE, "download/video")
IMGDIR = os.path.join(WORK, "img")
FONT_B = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
FONT_R = "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"
W, H = 1080, 1920
BOT = "t.me/www5xxx_mk_75_bot"
SITE = "x99999.ru"
VOICE = "tongtong"
SPEED = "1.4"

BG_TOP = (14, 27, 42)
BG_BOT = (22, 40, 60)
ACCENT = (255, 213, 74)
WHITE = (255, 255, 255)
MUTED = (159, 179, 200)

os.makedirs(IMGDIR, exist_ok=True)
os.makedirs(OUT, exist_ok=True)


def load_products():
    ps = json.load(open(TASKS, encoding="utf-8"))["products"]
    return {int(p["num"]): p for p in ps if str(p.get("num", "")).isdigit()}


def ensure_photo(num):
    fp = os.path.join(IMGDIR, "prod_%d.png" % num)
    if os.path.exists(fp):
        return fp
    with zipfile.ZipFile(ZIP) as zf:
        names = [n for n in zf.namelist() if n.endswith("prod_%d.png" % num)]
        if names:
            open(fp, "wb").write(zf.read(names[0]))
            return fp
    return None


def clean_title(t):
    # убираем маркетинговый хвост «— купить за X ₽»
    for sep in (" — купить", " – купить"):
        if sep in t:
            t = t.split(sep)[0].strip()
    return t


def voice(text, fp):
    if os.path.exists(fp) and os.path.getsize(fp) > 20000:
        return fp
    subprocess.run(["z-ai", "tts", "-i", text, "-o", fp,
                    "--voice", VOICE, "--speed", SPEED, "--format", "wav"],
                   check=True, capture_output=True)
    return fp


def dur(fp):
    r = subprocess.run(["ffprobe", "-v", "error", "-show_entries",
                        "format=duration", "-of",
                        "default=noprint_wrappers=1:nokey=1", fp],
                       capture_output=True, text=True, check=True)
    return float(r.stdout.strip())


def wrap(draw, text, font, maxw):
    words, lines, cur = text.split(), [], ""
    for w_ in words:
        t = (cur + " " + w_).strip()
        if draw.textlength(t, font=font) <= maxw:
            cur = t
        else:
            if cur:
                lines.append(cur)
            cur = w_
    if cur:
        lines.append(cur)
    return lines


def rounded(im, radius=48):
    from PIL import ImageDraw
    m = Image.new("L", im.size, 0)
    ImageDraw.Draw(m).rounded_rectangle([0, 0, im.size[0], im.size[1]],
                                        radius=radius, fill=255)
    im.putalpha(m)
    return im


def render_slide(num_slide, total, title_lines, sub, badge, photo, footer):
    from PIL import Image, ImageDraw, ImageFont
    im = Image.new("RGB", (W, H))
    d = ImageDraw.Draw(im)
    for y in range(H):  # вертикальный градиент
        k = y / H
        d.line([(0, y), (W, y)], fill=tuple(
            int(a + (b - a) * k) for a, b in zip(BG_TOP, BG_BOT)))
    fb = ImageFont.truetype(FONT_B, 44)
    fr = ImageFont.truetype(FONT_R, 46)
    ft = ImageFont.truetype(FONT_B, 92)
    fs = ImageFont.truetype(FONT_B, 58)
    # шапка
    brand = "МАГАЗИН «ТРОЙКА»"
    d.text(((W - d.textlength(brand, font=fb)) / 2, 110), brand,
           font=fb, fill=MUTED)
    d.rectangle([(W - 200) / 2, 190, (W + 200) / 2, 196], fill=ACCENT)
    y = 330
    # прогресс (1/5)
    d.text((100, y), "%d/%d" % (num_slide, total), font=fb, fill=MUTED)
    y += 120
    for ln in title_lines:
        d.text((100, y), ln, font=ft, fill=WHITE)
        y += 118
    y += 40
    if badge:
        bw = d.textlength(badge, font=fs) + 70
        d.rounded_rectangle([100, y, 100 + bw, y + 100], radius=24,
                            fill=ACCENT)
        d.text((135, y + 18), badge, font=fs, fill=(20, 26, 34))
        y += 170
    if sub:
        for item in sub:  # каждый пункт — отдельные строки с маркером
            txt = item if item[0].isdigit() else "• " + item
            lines = wrap(d, txt, fr, W - 190)
            for ln in lines:
                d.text((100, y), ln, font=fr, fill=(222, 232, 242))
                y += 68
            y += 26
        y += 20
    if photo:
        ph = Image.open(photo).convert("RGB")
        pw = W - 200
        ph = ph.resize((pw, int(ph.height * pw / ph.width)))
        if ph.height > 620:
            ph = ph.crop((0, 0, pw, 620))
        im.paste(ph, (100, y + 20), rounded(ph))
        y += ph.height + 60
    if footer:
        for ln in footer:
            d.text((100, y), ln, font=fs, fill=ACCENT)
            y += 78
    # низ
    d.text((100, H - 210), BOT, font=fs, fill=WHITE)
    d.text((100, H - 130), "покупка за 1 минуту · " + SITE, font=fr,
           fill=MUTED)
    return im


def make_video(num, p, photo):
    title = clean_title(p["title"])
    price = p.get("price", "0")
    badge = "%s ₽" % price
    # --- сценарий: 5 слайдов, текст <=1024 зн. ---
    hook = {
        77: "Новый год уже близко! Готовый гид: меню, подарки, сценарий праздника и тайминг — всё продумано за вас.",
        94: "Надоело каждый день думать, что приготовить? Готовое меню на неделю со списком покупок решает это раз и навсегда.",
        76: "Деньги утекают, а куда — непонятно? Семейный бюджет под контролем — это реально и проще, чем кажется.",
    }.get(num, "Смотрите: полезный гайд, который экономит время и деньги.")
    slides = [
        dict(t=title.upper(), s=[], b=badge, v=hook, ph=None, f=[]),
        dict(t="ЧТО ВНУТРИ", s=["Краткие пошаговые инструкции",
                                "Проверенные шаблоны и чек-листы",
                                "Файл PDF — открывается на любом устройстве"],
             b=None, v="Внутри: пошаговые инструкции, готовые шаблоны и "
                       "чек-листы. Всё в одном PDF-файле, открывается на "
                       "любом устройстве.", ph=photo, f=[]),
        dict(t="ЧТО ПОЛУЧИТЕ", s=["Экономия нескольких часов времени",
                                  "Понятный план вместо хаоса",
                                  "Результат уже в первый день"],
             b=None, v="Вы экономите несколько часов и получаете понятный "
                       "план вместо хаоса. Результат виден уже в первый "
                       "день.", ph=None, f=[]),
        dict(t="ПОДХОДИТ, ЕСЛИ", s=["Нужен быстрый рабочий инструмент",
                                    "Нет времени разбираться с нуля",
                                    "Хочется просто взять и сделать"],
             b=None, v="Это подойдёт вам, если нужен быстрый рабочий "
                       "инструмент без долгого изучения темы. Просто "
                       "взяли и сделали.", ph=None, f=[]),
        dict(t="КАК КУПИТЬ", s=["1. Откройте бот по ссылке ниже",
                                "2. Нажмите «Купить»",
                                "3. Файл придёт в чат сразу после оплаты"],
             b=None, v="Как купить: откройте нашего бота по ссылке в "
                       "описании, нажмите кнопку купить — и файл придёт в "
                       "чат сразу после оплаты.", ph=None,
             f=["Цена: %s ₽" % price]),
    ]
    segs = []
    from PIL import Image, ImageDraw, ImageFont
    for i, sl in enumerate(slides, 1):
        sf = os.path.join(WORK, "v%d_%d.wav" % (num, i))
        voice(sl["v"], sf)
        dd = dur(sf)
        png = os.path.join(WORK, "s%d_%d.png" % (num, i))
        img = Image.new("RGB", (10, 10))
        dr = ImageDraw.Draw(img)
        lines = wrap(dr, sl["t"], ImageFont.truetype(FONT_B, 92), W - 200)
        # пункты не склеиваем — каждый переносится отдельно
        sub = sl["s"] if sl["s"] else []
        render_slide(i, len(slides), lines, sub, sl["b"], sl["ph"],
                     sl["f"]).save(png)
        seg = os.path.join(WORK, "seg%d_%d.mp4" % (num, i))
        subprocess.run(
            ["ffmpeg", "-y", "-loop", "1", "-i", png, "-i", sf,
             "-t", "%.2f" % (dd + 0.7),
             "-c:v", "libx264", "-tune", "stillimage", "-r", "30",
             "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "96k",
             "-shortest", seg],
            check=True, capture_output=True)
        segs.append(seg)
    lst = os.path.join(WORK, "list_%d.txt" % num)
    open(lst, "w").write("\n".join("file '%s'" % s for s in segs))
    final = os.path.join(OUT, "Shorts_%d.mp4" % num)
    subprocess.run(["ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", lst,
                    "-c", "copy", final], check=True, capture_output=True)
    return final


def verify(fp):
    r = subprocess.run(["ffprobe", "-v", "error", "-show_entries",
                        "format=duration,size", "-select_streams", "v",
                        "-show_entries", "stream=width,height,codec_name",
                        "-of", "json", fp], capture_output=True, text=True,
                       check=True)
    return json.loads(r.stdout)


if __name__ == "__main__":
    nums = [int(x) for x in (sys.argv[1].split(",") if len(sys.argv) > 1
                             else ["77", "94", "76"])]
    prods = load_products()
    for n in nums:
        p = prods[n]
        ph = ensure_photo(n)
        f = make_video(n, p, ph)
        v = verify(f)
        print("OK", n, "->", f, "|", v["streams"][0]["width"], "x",
              v["streams"][0]["height"], "|",
              round(float(v["format"]["duration"]), 1), "s |",
              round(int(v["format"]["size"]) / 1e6, 2), "MB")
