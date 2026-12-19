#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Сборка рекламного ролика «Тройка» (≤60 с, 1080x1920, 30 fps).
Режиссёрская структура: ведущая (видео-клипы) + продуктовые кадры (Ken Burns)
+ русские субтитры + ценовые чипы + финальная end-card.
Голос: английский TTS (tongtong); музыка: эмбиент-пад (music.wav).
Если видеофрагмент для сцены не сгенерирован — кадр-стопка с движением камеры."""
import os, subprocess, json
from PIL import Image, ImageDraw, ImageFont

AD = "/home/z/my-project/scripts/adwork"
OUT = "/home/z/my-project/download/video"
os.makedirs(OUT, exist_ok=True)
W, H, FPS = 1080, 1920, 30
FB = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
FR = "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"
ACCENT = (255, 213, 74)
WHITE = (255, 255, 255)
MUT = (170, 186, 204)

# (ключ, изображение, видеофайл, озвучка, длит.мин, субтитры RU, ценовой чип)
SHOTS = [
    ("s1", "img/base.png", "vid/s1.mp4", "aud/s1.wav", 5.0,
     "А что, если жизнь станет проще?", None),
    ("s2", "img/s2_desk.png", "vid/s2.mp4", "aud/s2.wav", 6.0,
     "Тройка — 100+ готовых PDF-гайдов,\nпланеров и шаблонов", None),
    ("s3", "img/card_94.png", None, "aud/s3.wav", 10.4,
     None, None),
    ("s4", "img/card_76.png", None, "aud/s4.wav", 6.6,
     None, None),
    ("s5", "img/card_77.png", None, "aud/s5.wav", 5.0,
     None, None),
    ("s6", "img/s5_holiday.png", "vid/s6.mp4", "aud/s6.wav", 13.8,
     "Каждый продукт — PDF-файл.\nМоментально на ваш телефон.\nОдно нажатие — и он ваш.", None),
    ("s7", None, None, None, 3.6, None, None),  # end card
]

# максимальный зум Ken Burns по сценам (карточки — почти без движения)
ZMAX = {"s3": 1.045, "s4": 1.045, "s5": 1.045, "s7": 1.0}


def dur(fp):
    r = subprocess.run(["ffprobe", "-v", "error", "-show_entries",
                        "format=duration", "-of",
                        "default=noprint_wrappers=1:nokey=1", fp],
                       capture_output=True, text=True, check=True)
    return float(r.stdout.strip())


def wrap(d, text, font, maxw):
    out = []
    for line in text.split("\n"):
        words, cur = line.split(), ""
        for w_ in words:
            t = (cur + " " + w_).strip()
            if d.textlength(t, font=font) <= maxw:
                cur = t
            else:
                out.append(cur)
                cur = w_
        out.append(cur)
    return out


def overlay(kind, sub=None, chip=None, idx=0):
    """Полупрозрачный PNG-оверлей поверх кадра."""
    im = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    f_chip = ImageFont.truetype(FB, 46)
    f_sub = ImageFont.truetype(FB, 52)
    if kind not in ("end", "s7"):
        # бренд-чип сверху
        d.rounded_rectangle([70, 84, 470, 148], radius=32,
                            fill=(10, 16, 24, 150))
        d.text((102, 100), "ТРОЙКА", font=f_chip, fill=ACCENT)
        d.ellipse([438, 108, 454, 124], fill=(90, 200, 120, 255))
        # субтитры снизу
        if sub:
            lines = wrap(d, sub, f_sub, W - 200)
            y = H - 430 - (len(lines) - 1) * 66
            for ln in lines:
                tw = d.textlength(ln, font=f_sub)
                d.text(((W - tw) / 2 + 3, y + 3), ln, font=f_sub,
                       fill=(0, 0, 0, 200))
                d.text(((W - tw) / 2, y), ln, font=f_sub, fill=WHITE)
                y += 66
        # ценовой чип
        if chip:
            bw = d.textlength(chip, font=f_chip) + 64
            d.rounded_rectangle([W - 90 - bw, 84, W - 90, 148], radius=32,
                                fill=ACCENT)
            d.text((W - 90 - bw + 32, 100), chip, font=f_chip,
                   fill=(20, 26, 34))
    fp = os.path.join(AD, "ov_%s.png" % kind)
    im.save(fp)
    return fp


def end_card():
    im = Image.new("RGB", (W, H))
    d = ImageDraw.Draw(im)
    for y in range(H):
        k = y / H
        d.line([(0, y), (W, y)], fill=(int(14 + 8 * k), int(27 + 13 * k),
                                       int(42 + 18 * k)))
    d.rectangle([(W - 240) / 2, 620, (W + 240) / 2, 628], fill=ACCENT)
    ft = ImageFont.truetype(FB, 150)
    d.text(((W - d.textlength("ТРОЙКА", font=ft)) / 2, 700), "ТРОЙКА",
           font=ft, fill=WHITE)
    fs = ImageFont.truetype(FB, 62)
    t1 = "100+ готовых PDF-гайдов"
    d.text(((W - d.textlength(t1, font=fs)) / 2, 910), t1, font=fs,
           fill=ACCENT)
    fr = ImageFont.truetype(FR, 52)
    t2 = "от 190 ₽ · мгновенная доставка"
    d.text(((W - d.textlength(t2, font=fr)) / 2, 1030), t2, font=fr,
           fill=(222, 232, 242))
    fb = ImageFont.truetype(FB, 66)
    t3 = "t.me/www5xxx_mk_75_bot"
    y3 = 1300
    d.rounded_rectangle([100, y3 - 24, W - 100, y3 + 74], radius=40,
                        fill=ACCENT)
    d.text(((W - d.textlength(t3, font=fb)) / 2, y3), t3, font=fb,
           fill=(20, 26, 34))
    fr2 = ImageFont.truetype(FR, 46)
    t4 = "x99999.ru"
    d.text(((W - d.textlength(t4, font=fr2)) / 2, 1440), t4, font=fr2,
           fill=MUT)
    return im.convert("RGB")


def render_shot(key, img, vid, wav, mindur, sub, chip):
    """Возвращает mp4 сцены: точная длительность = max(mindur, vo+pad)."""
    vo = dur(os.path.join(AD, wav)) if wav else 0.0
    total = max(mindur, vo + 1.3)
    src = os.path.join(AD, vid) if vid and os.path.exists(os.path.join(AD, vid)) else None
    of = overlay(key, sub, chip)
    tmp = os.path.join(AD, "shot_%s.mp4" % key)
    if src:
        # видеофрагмент; если короче total — дотягиваем клоном последнего кадра
        vf = ("[0:v]scale=1080:1920:force_original_aspect_ratio=increase,"
              "crop=1080:1920,fps=%d,tpad=stop_mode=clone:stop_duration=%.2f,"
              "overlay=1:1[v]" % (FPS, total)) if False else None
        cmd = ["ffmpeg", "-y", "-i", src, "-i", of]
        if wav:
            cmd += ["-i", os.path.join(AD, wav)]
        else:
            cmd += ["-f", "lavfi", "-i", "anullsrc=r=44100:cl=mono"]
        fades = "fade=t=in:d=0.5," if key == "s1" else ""
        cmd += [
            "-filter_complex",
            "[0:v]scale=1080:1920:force_original_aspect_ratio=increase,"
            "crop=1080:1920,fps=%d,tpad=stop_mode=clone:stop_duration=%.2f[v0];"
            "[v0][1:v]overlay=0:0,%sfade=t=out:st=%.2f:d=0.35[v];"
            "[2:a]apad=pad_dur=%.2f[a]" % (FPS, total, fades, total - 0.35,
                                           total),
            "-map", "[v]", "-map", "[a]",
            "-t", "%.2f" % total,
            "-c:v", "libx264", "-preset", "medium", "-crf", "18",
            "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "160k",
            "-ar", "44100", tmp]
        subprocess.run(cmd, check=True, capture_output=True)
    elif img:
        png = os.path.join(AD, "endcard.png") if key == "s7" else None
        if png:
            base_in = png
        else:
            base_in = os.path.join(AD, img)
        cmd = ["ffmpeg", "-y", "-loop", "1", "-i", base_in, "-i", of]
        if wav:
            cmd += ["-i", os.path.join(AD, wav)]
        else:
            cmd += ["-f", "lavfi", "-i", "anullsrc=r=44100:cl=mono"]
        frames = int(total * FPS)
        fades = "fade=t=in:d=0.5," if key == "s1" else ""
        fade_out = "fade=t=out:st=%.2f:d=0.9," % (total - 0.9) if key == "s7" \
            else "fade=t=out:st=%.2f:d=0.35," % (total - 0.35)
        fade_out = fade_out.rstrip(",")
        zmax = ZMAX.get(key, 1.10)
        cmd += [
            "-filter_complex",
            "[0:v]scale=1080:1920:force_original_aspect_ratio=increase,"
            "crop=1080:1920,zoompan=z='min(zoom+0.00045,%.3f)':d=%d:"
            "s=1080x1920:fps=%d[v0];"
            "[v0][1:v]overlay=0:0,%s%s[v];"
            "[2:a]apad=pad_dur=%.2f[a]" % (zmax, frames, FPS, fades,
                                           fade_out, total),
            "-map", "[v]", "-map", "[a]",
            "-t", "%.2f" % total,
            "-c:v", "libx264", "-preset", "medium", "-crf", "18",
            "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "160k",
            "-ar", "44100", tmp]
        subprocess.run(cmd, check=True, capture_output=True)
    return tmp, total


def product_card(photo, title, price, bullets):
    """Дизайнерская карточка продукта 1080x1920: фото + наш текст."""
    im = Image.new("RGB", (W, H))
    d = ImageDraw.Draw(im)
    for y in range(H):
        k = y / H
        d.line([(0, y), (W, y)], fill=(int(14 + 8 * k), int(27 + 13 * k),
                                       int(42 + 18 * k)))
    ph = Image.open(photo).convert("RGB")
    pw = W - 160
    ph = ph.resize((pw, int(ph.height * pw / ph.width)))
    ph = ph.crop((0, 0, pw, 760))
    mask = Image.new("L", ph.size, 0)
    ImageDraw.Draw(mask).rounded_rectangle([0, 0, pw, 760], radius=48,
                                           fill=255)
    im.paste(ph, (80, 200), mask)
    ft = ImageFont.truetype(FB, 74)
    y = 1060
    for ln in wrap(d, title, ft, W - 160):
        d.text((80, y), ln, font=ft, fill=WHITE)
        y += 92
    y += 24
    fb = ImageFont.truetype(FB, 60)
    d.rounded_rectangle([80, y, 80 + d.textlength(price, font=fb) + 64,
                         y + 92], radius=28, fill=ACCENT)
    d.text((112, y + 16), price, font=fb, fill=(20, 26, 34))
    y += 150
    fr = ImageFont.truetype(FR, 48)
    for b in bullets:
        lines = wrap(d, "• " + b, fr, W - 180)
        for ln in lines:
            d.text((80, y), ln, font=fr, fill=(214, 226, 238))
            y += 62
        y += 16
    return im


def main():
    # продуктовые карточки (наш текст + реальные фото продуктов)
    cards = {
        "img/card_94.png": ("img/prod_94.png",
                            "Меню на неделю\nбез стресса", "190 ₽",
                            ["7 дней готовых приёмов пищи",
                             "Список покупок за 5 минут",
                             "PDF — скачивается мгновенно"]),
        "img/card_76.png": ("img/prod_76.png",
                            "Семейный бюджет\nпод контролем", "390 ₽",
                            ["Учёт каждого рубля",
                             "План от зарплаты до накоплений",
                             "Готовые таблицы и планер"]),
        "img/card_77.png": ("img/prod_77.png",
                            "Гид по Новому году:\nот идеи до стола", "990 ₽",
                            ["Меню и подарки — продуманы",
                             "Сценарий праздника с таймингом",
                             "Всё в одном PDF"]),
    }
    for fp, (photo, t, p, b) in cards.items():
        product_card(photo, t.replace("\n", " "), p, b).save(fp)
    parts = []
    t_all = 0.0
    for (key, img, vid, wav, mindur, sub, chip) in SHOTS:
        if key == "s7":
            ec = end_card()
            ec.save(os.path.join(AD, "endcard.png"))
        tmp, total = render_shot(key, img, vid, wav, mindur, sub, chip)
        print("shot", key, "→", round(total, 2), "s")
        parts.append(tmp)
        t_all += total
    lst = os.path.join(AD, "list_ad.txt")
    open(lst, "w").write("\n".join("file '%s'" % p for p in parts))
    # склейка без перекрытий (тайминг голоса сохраняется) + музыка
    final = os.path.join(OUT, "TROIKA_AD_50s.mp4")
    subprocess.run(
        ["ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", lst,
         "-i", os.path.join(AD, "aud/music.wav"),
         "-filter_complex",
         "[1:a]volume=0.16,afade=t=out:st=%.2f:d=2.5[m];"
         "[0:a][m]amix=inputs=2:duration=first:dropout_transition=0,"
         "loudnorm=I=-15:TP=-1.5:LRA=9[a]" % max(t_all - 3.0, 1),
         "-map", "0:v", "-map", "[a]",
         "-c:v", "libx264", "-preset", "medium", "-crf", "18",
         "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "192k",
         "-ar", "44100", final],
        check=True, capture_output=True)
    r = subprocess.run(["ffprobe", "-v", "error", "-show_entries",
                        "format=duration,size", "-of", "json", final],
                       capture_output=True, text=True, check=True)
    print("FINAL", final)
    print(json.dumps(json.loads(r.stdout)["format"], indent=1))


if __name__ == "__main__":
    main()
