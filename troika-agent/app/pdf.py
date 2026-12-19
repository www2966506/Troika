# -*- coding: utf-8 -*-
"""ТРОЙКА · Типография Фабрики · дизайн-система «Тройка» (3 стиля по категориям).

Стили:
  premium  — тёмный премиум (тёмно-синий + оранжевый): финансы, бизнес, нейросети/промпты
  elegant  — светлый элегант (крем + терракота, serif): путешествия, досуг, язык
  workbook — рабочая тетрадь (белый + синий + жёлтый): дети, школа, планеры, чек-листы
Стиль выбирается автоматически по номеру/названию продукта, можно передать style= явно.
Крупный текст (13pt), иконки-цифры, обложка с фото, без внутренней кухни в футере.
"""
import os
import re

from fpdf import FPDF
from fpdf.enums import MethodReturnValue

import db

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
_FONT_DIR = os.path.join(BASE_DIR, "assets", "fonts")
if not os.path.exists(os.path.join(_FONT_DIR, "DejaVuSans.ttf")):
    _FONT_DIR = "/usr/share/fonts/truetype/dejavu"
FONT_REG = os.path.join(_FONT_DIR, "DejaVuSans.ttf")
FONT_BOLD = os.path.join(_FONT_DIR, "DejaVuSans-Bold.ttf")
FONT_SERIF = os.path.join(_FONT_DIR, "DejaVuSerif.ttf")
FONT_SERIF_BOLD = os.path.join(_FONT_DIR, "DejaVuSerif-Bold.ttf")

ICONS_DIR = os.path.join(BASE_DIR, "assets", "icons")
COVERS_DIR = os.path.join(BASE_DIR, "assets", "covers")
_TMP_COVER = "/tmp/troika_cover.jpg"

SHOP_LINE = "Магазин цифровых гайдов «ТРОЙКА»"
SITE_LINE = "x99999.ru"
BOT_LINE = "t.me/www5xxx_mk_75_bot"
CATALOG_LINE = "x99999.ru/load/"

W, M = 210.0, 18.0          # ширина A4 и поля
BODY_SZ, BODY_H = 13.0, 7.0  # основной текст: крупно, для чтения с телефона

# цветовые системы
STYLES = {
    "premium": dict(
        bg=(13, 25, 38), card=(21, 39, 58), card2=(29, 53, 80), accent=(242, 140, 30),
        tx=(233, 238, 245), mut=(159, 176, 195), ln=(39, 64, 88), on_bg=(255, 255, 255),
        icons="n", title_font="DejaVu", photo_h=100,
    ),
    "elegant": dict(
        bg=(250, 246, 239), card=(255, 255, 255), card2=(243, 233, 216), accent=(180, 85, 45),
        tx=(58, 51, 43), mut=(138, 127, 112), ln=(231, 220, 201), on_bg=(58, 51, 43),
        icons="nb", title_font="DejaVuSerif", photo_h=88,
    ),
    "workbook": dict(
        bg=(244, 247, 253), card=(255, 255, 255), card2=(238, 243, 251), accent=(29, 78, 216),
        hl=(251, 191, 36), tx=(30, 41, 59), mut=(91, 107, 130), ln=(219, 228, 243),
        on_bg=(30, 41, 59), icons="nb", title_font="DejaVu", photo_h=88,
    ),
}

# категория → стиль: финансы/бизнес/промпты = premium, путешествия/досуг/язык = elegant,
# дети/школа/планеры/чек-листы = workbook
PREMIUM_NUMS = {36, 38, 40, 41, 42, 46, 48, 50, 52}
ELEGANT_NUMS = {34, 35, 37, 43, 51}
WORKBOOK_NUMS = {33, 39, 45, 47, 49}


def style_for(product: dict) -> str:
    if product.get("style"):
        return product["style"]
    num = product.get("num")
    if num in PREMIUM_NUMS:
        return "premium"
    if num in ELEGANT_NUMS:
        return "elegant"
    if num in WORKBOOK_NUMS:
        return "workbook"
    t = (product.get("title") or "").lower()
    if any(k in t for k in ("путешеств", "поездк", "выходные", "отпуск", "маршрут",
                            "англ", "фраз", "праздник", "рецепт", "меню")):
        return "elegant"
    if any(k in t for k in ("школьник", "ребён", "урок", "планер", "детск", "игр",
                            "чек-лист", "чеклист", "режим")):
        return "workbook"
    return "premium"


def _hex_fill(pdf, rgb):
    pdf.set_fill_color(*rgb)
    pdf.set_draw_color(*rgb)
    pdf.set_text_color(*rgb)


def _card(pdf, x, y, w, h, fill, r=4.0, border=None):
    pdf.set_fill_color(*fill)
    try:
        pdf.rect(x, y, w, h, style="F", round_corners=True, corner_radius=r)
    except TypeError:  # старые версии fpdf2 без скруглений
        pdf.rect(x, y, w, h, style="F")
    if border:
        pdf.set_draw_color(*border)
        pdf.set_line_width(0.4)
        try:
            pdf.rect(x, y, w, h, style="D", round_corners=True, corner_radius=r)
        except TypeError:
            pdf.rect(x, y, w, h, style="D")


def _measure(pdf, w, txt, h=BODY_H):
    return float(pdf.multi_cell(w, h, txt, dry_run=True, output=MethodReturnValue.HEIGHT))


def _icon(pdf, idx, x, y, size, st):
    """Иконка-цифра; если PNG недоступен (нет Pillow на VPS) — рисованный бейдж."""
    path = os.path.join(ICONS_DIR, f"{st['icons']}{idx}.png")
    try:
        pdf.image(path, x=x, y=y, w=size, h=size)
        return
    except Exception:
        pass
    _hex_fill(pdf, st["accent"])
    pdf.ellipse(x, y, size, size, style="F")
    pdf.set_text_color(*(255, 255, 255))
    pdf.set_font("DejaVu", "B", size * 0.9)
    pdf.set_xy(x, y + size * 0.14)
    pdf.cell(size, size * 0.72, str(idx), align="C")


def _cover_photo(pdf, product, st):
    num = product.get("num")
    src = os.path.join(COVERS_DIR, f"prod_{num}.png") if num else ""
    if not os.path.exists(src):
        src = ""
        for cand in sorted(os.listdir(COVERS_DIR)) if os.path.isdir(COVERS_DIR) else []:
            src = os.path.join(COVERS_DIR, cand)
            break
    h = st["photo_h"]
    if src and os.path.exists(src):
        try:
            from PIL import Image
            im = Image.open(src).convert("RGB")
            tw, th = 1400, int(1400 * h / W)
            w0, h0 = im.size
            want = tw / th
            if w0 / h0 > want:
                nw = int(h0 * want)
                im = im.crop(((w0 - nw) // 2, 0, (w0 + nw) // 2, h0))
            else:
                nh = int(w0 / want)
                im = im.crop((0, max(0, (h0 - nh) // 3), w0, max(0, (h0 - nh) // 3) + nh))
            im.resize((tw, th), Image.LANCZOS).save(_TMP_COVER, quality=88)
            pdf.image(_TMP_COVER, x=0, y=0, w=W, h=h)
            return h
        except Exception:
            pass
    _hex_fill(pdf, st["card2"])
    pdf.rect(0, 0, W, h, style="F")
    return h


def _cover(pdf, product, st):
    pdf.add_page()
    ph = _cover_photo(pdf, product, st)
    # подложка под текст
    _hex_fill(pdf, st["bg"])
    pdf.rect(0, ph, W, 297 - ph, style="F")

    y = ph + 12
    _hex_fill(pdf, st["accent"])
    pdf.set_font("DejaVu", "B", 10.5)
    badge = "Ц И Ф Р О В О Й   Г А Й Д"
    bw = pdf.get_string_width(badge) + 12
    _card(pdf, M, y, bw, 9.5, st["accent"], r=2.5)
    pdf.set_xy(M + 6, y)
    ar, ag, ab = st["accent"]
    pdf.set_text_color(*(255, 255, 255) if (0.299*ar + 0.587*ag + 0.114*ab) < 160 else (13, 25, 38))
    pdf.cell(bw - 12, 9.5, badge)

    pdf.set_xy(M, y + 16)
    r, g, b = st["bg"]
    pdf.set_text_color(*(255, 255, 255) if (0.299*r + 0.587*g + 0.114*b) < 140 else st["tx"])
    if st["title_font"] == "DejaVuSerif":
        pdf.set_font("DejaVuSerif", "B", 25)
    else:
        pdf.set_font("DejaVu", "B", 25)
    pdf.multi_cell(W - 2 * M, 11.5, product.get("title", "Гайд"), align="L",
                   new_x="LMARGIN", new_y="NEXT")

    if product.get("subtitle"):
        pdf.ln(2)
        pdf.set_font("DejaVu", "", 12.5)
        pdf.set_text_color(*st["mut"])
        pdf.multi_cell(W - 2 * M, 6.6, product["subtitle"], align="L",
                       new_x="LMARGIN", new_y="NEXT")

    pdf.set_y(-46)
    pdf.set_font("DejaVu", "B", 10)
    pdf.set_text_color(*st["accent"])
    pdf.cell(0, 6, SHOP_LINE, align="C", new_x="LMARGIN", new_y="NEXT")
    pdf.set_font("DejaVu", "", 9.5)
    pdf.set_text_color(*st["mut"])
    pdf.cell(0, 6, f"{SITE_LINE} · {BOT_LINE}", align="C")


def _toc(pdf, chapters, st):
    pdf.add_page()
    _hex_fill(pdf, st["bg"])
    pdf.rect(0, 0, W, 297, style="F")
    pdf.set_xy(M, 20)
    pdf.set_font("DejaVu", "B", 10.5)
    pdf.set_text_color(*st["accent"])
    pdf.cell(0, 6, "С О Д Е Р Ж А Н И Е", new_x="LMARGIN", new_y="NEXT")
    pdf.set_font(st["title_font"], "B", 19)
    pdf.set_text_color(*st["on_bg"])
    pdf.cell(0, 12, "Ваш маршрут", new_x="LMARGIN", new_y="NEXT")
    pdf.set_fill_color(*st["accent"])
    pdf.rect(M, pdf.get_y() + 2, 24, 1.6, style="F")

    y = pdf.get_y() + 12
    cw = W - 2 * M
    _card(pdf, M, y, cw, 10 * len(chapters) + 10, st["card"], r=5,
          border=st["ln"] if st["bg"] == (250, 246, 239) or st["bg"] == (244, 247, 253) else None)
    yy = y + 5
    for i, ch in enumerate(chapters, 1):
        _icon(pdf, i, M + 8, yy + 0.5, 9, st)
        pdf.set_xy(M + 22, yy + 1.6)
        pdf.set_font("DejaVu", "B", 11.5)
        pdf.set_text_color(*st["tx"])
        t = ch.get("title", "")
        if pdf.get_string_width(t) > cw - 34:
            pdf.set_font("DejaVu", "", 11)
        pdf.cell(0, 7, t[:64])
        yy += 10


def _intro(pdf, text, st):
    pdf.add_page()
    _hex_fill(pdf, st["bg"])
    pdf.rect(0, 0, W, 297, style="F")
    pdf.set_xy(M, 20)
    pdf.set_font("DejaVu", "B", 10.5)
    pdf.set_text_color(*st["accent"])
    pdf.cell(0, 6, "И Н С Т Р У К Ц И Я", new_x="LMARGIN", new_y="NEXT")
    pdf.set_font(st["title_font"], "B", 19)
    pdf.set_text_color(*st["on_bg"])
    pdf.cell(0, 12, "Как пользоваться гайдом", new_x="LMARGIN", new_y="NEXT")
    pdf.set_fill_color(*st["accent"])
    pdf.rect(M, pdf.get_y() + 2, 24, 1.6, style="F")
    pdf.ln(10)
    _body_block(pdf, text, st)


def _chapter(pdf, idx, title, text, st):
    pdf.add_page()
    _hex_fill(pdf, st["bg"])
    pdf.rect(0, 0, W, 297, style="F")
    y0 = 18
    _icon(pdf, idx, M, y0, 13, st)
    pdf.set_xy(M + 19, y0 - 0.5)
    pdf.set_font("DejaVu", "B", 10)
    pdf.set_text_color(*st["accent"])
    pdf.cell(0, 6, f"Г Л А В А   {idx}", new_x="LMARGIN", new_y="NEXT")
    pdf.set_xy(M + 19, y0 + 5)
    pdf.set_font(st["title_font"], "B", 17.5)
    pdf.set_text_color(*st["on_bg"])
    pdf.multi_cell(W - M - 19 - M, 9.5, title, new_x="LMARGIN", new_y="NEXT")
    y = pdf.get_y() + 3
    pdf.set_fill_color(*st["accent"])
    pdf.rect(M, y, 24, 1.6, style="F")
    pdf.set_y(y + 8)
    _body_block(pdf, text, st)


def _body_block(pdf, text: str, st):
    """Абзацы разделяются пустой строкой; строки с '-' — список с цветными маркерами."""
    for para in [p.strip() for p in (text or "").split("\n\n") if p.strip()]:
        lines = para.split("\n")
        is_list = all(l.strip().startswith(("-", "•")) for l in lines) and len(lines) > 0
        if is_list:
            pdf.ln(1)
            for l in lines:
                l = l.strip().lstrip("-•").strip()
                pdf.set_x(M)
                if st["bg"] == (244, 247, 253):  # рабочая тетрадь: квадратик-чекбокс
                    _card(pdf, M, pdf.get_y() + 1.4, 3.6, 3.6, (255, 255, 255), r=0.8,
                          border=st["accent"])
                else:
                    _hex_fill(pdf, st["accent"])
                    pdf.ellipse(M, pdf.get_y() + 1.7, 2.6, 2.6, style="F")
                pdf.set_xy(M + 6.5, pdf.get_y())
                pdf.set_font("DejaVu", "", BODY_SZ)
                pdf.set_text_color(*st["tx"])
                pdf.multi_cell(W - 2 * M - 6.5, BODY_H, l, new_x="LMARGIN", new_y="NEXT")
                pdf.ln(1.6)
            pdf.ln(2)
        else:
            pdf.set_font("DejaVu", "", BODY_SZ)
            pdf.set_text_color(*st["tx"])
            pdf.multi_cell(W - 2 * M, BODY_H, para.replace("\n", " "),
                           new_x="LMARGIN", new_y="NEXT")
            pdf.ln(3.4)


def _final(pdf, st):
    pdf.add_page()
    _hex_fill(pdf, st["bg"])
    pdf.rect(0, 0, W, 297, style="F")
    r, g, b = st["bg"]
    dark_page = (0.299 * r + 0.587 * g + 0.114 * b) < 140
    y = 70
    pdf.set_xy(M, y)
    pdf.set_font(st["title_font"], "B", 22)
    pdf.set_text_color(*(255, 255, 255) if dark_page else st["tx"])
    pdf.multi_cell(W - 2 * M, 11, "Полезно? Расскажите тем,\nкому это нужно.",
                   new_x="LMARGIN", new_y="NEXT")
    pdf.ln(6)
    pdf.set_font("DejaVu", "", 11.5)
    pdf.set_text_color(*(st["mut"] if not dark_page else (200, 210, 225)))
    pdf.multi_cell(W - 2 * M, 6.6,
                   "Этот гайд — цифровой товар. Пожалуйста, не передавайте файл третьим лицам: "
                   "так вы поддерживаете создание новых материалов.",
                   new_x="LMARGIN", new_y="NEXT")
    pdf.ln(6)
    steps = [
        ("Ещё гайды «Тройки»", "Каталог всех продуктов: " + CATALOG_LINE),
        ("Покупка за 2 минуты", "Бот покупок: " + BOT_LINE),
        ("Новинки каждую неделю", "Подключайте уведомления в канале новинок"),
    ]
    for t, d in steps:
        _card(pdf, M, pdf.get_y(), W - 2 * M, 17,
              st["card"] if not dark_page else st["card2"], r=4,
              border=st["ln"] if not dark_page else None)
        pdf.set_xy(M + 7, pdf.get_y() + 3)
        pdf.set_font("DejaVu", "B", 11.5)
        pdf.set_text_color(*(255, 255, 255) if dark_page else st["tx"])
        pdf.cell(0, 6, t, new_x="LMARGIN", new_y="NEXT")
        pdf.set_xy(M + 7, pdf.get_y() + 0.5)
        pdf.set_font("DejaVu", "", 10.5)
        pdf.set_text_color(*(st["mut"] if not dark_page else (170, 190, 215)))
        pdf.cell(0, 6, d)
        pdf.set_y(pdf.get_y() + 20)
    pdf.set_y(-40)
    pdf.set_font("DejaVu", "B", 10)
    pdf.set_text_color(*st["accent"])
    pdf.cell(0, 6, SHOP_LINE, align="C", new_x="LMARGIN", new_y="NEXT")
    pdf.set_font("DejaVu", "", 9.5)
    pdf.set_text_color(*(st["mut"] if not dark_page else (170, 190, 215)))
    pdf.cell(0, 6, f"{SITE_LINE} · {BOT_LINE}", align="C")


class GuidePDF(FPDF):
    def __init__(self, st, *a, **kw):
        super().__init__(*a, **kw)
        self._st = st

    def footer(self):
        if self.page_no() == 1:
            return
        self.set_y(-14)
        self.set_font("DejaVu", "", 8.5)
        st = self._st
        self.set_text_color(*st["mut"])
        self.set_x(M)
        self.cell(60, 6, SHOP_LINE, align="L")
        self.set_x(105 - 20)
        self.cell(40, 6, f"— {self.page_no()} —", align="C")
        self.set_x(W - M - 40)
        self.cell(40, 6, SITE_LINE, align="R")


def build(product: dict, out_path: str) -> str:
    """Собирает PDF. product: {title, subtitle, description, content:[{title, text}]}. """
    content = product.get("content") or db.content_of(product)
    if not content:
        raise ValueError("нет контента для сборки PDF")

    st = STYLES[style_for(product)]
    pdf = GuidePDF(st, format="A4")
    pdf.set_auto_page_break(auto=True, margin=22)
    pdf.set_margins(M, 20, M)
    pdf.add_font("DejaVu", "", FONT_REG)
    pdf.add_font("DejaVu", "B", FONT_BOLD)
    serif = FONT_SERIF if os.path.exists(FONT_SERIF) else "/usr/share/fonts/truetype/dejavu/DejaVuSerif.ttf"
    serif_b = FONT_SERIF_BOLD if os.path.exists(FONT_SERIF_BOLD) else "/usr/share/fonts/truetype/dejavu/DejaVuSerif-Bold.ttf"
    if os.path.exists(serif) and os.path.exists(serif_b):
        pdf.add_font("DejaVuSerif", "", serif)
        pdf.add_font("DejaVuSerif", "B", serif_b)

    _cover(pdf, product, st)
    _toc(pdf, content, st)

    intro = product.get("description", "")
    if intro:
        _intro(pdf, intro, st)

    for i, ch in enumerate(content, 1):
        _chapter(pdf, i, ch.get("title", ""), ch.get("text", ""), st)

    _final(pdf, st)
    pdf.output(out_path)
    return out_path
