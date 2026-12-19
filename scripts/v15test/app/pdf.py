# -*- coding: utf-8 -*-
"""ТРОЙКА · Типография Фабрики. Собирает красивый PDF-гайд из текста (fpdf2 + DejaVu)."""
import os

from fpdf import FPDF

import db

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
_FONT_DIR = os.path.join(BASE_DIR, "assets", "fonts")
if not os.path.exists(os.path.join(_FONT_DIR, "DejaVuSans.ttf")):
    # на VPS шрифты ставятся пакетом fonts-dejavu-core
    _FONT_DIR = "/usr/share/fonts/truetype/dejavu"
FONT_REG = os.path.join(_FONT_DIR, "DejaVuSans.ttf")
FONT_BOLD = os.path.join(_FONT_DIR, "DejaVuSans-Bold.ttf")

INK = (35, 38, 46)
MUTED = (110, 115, 128)
ACCENT = (198, 124, 20)      # тёплый янтарный
DARK = (24, 28, 38)
CREAM = (250, 247, 240)


class GuidePDF(FPDF):
    def footer(self):
        if self.page_no() == 1:
            return
        self.set_y(-14)
        self.set_font("DejaVu", "", 8)
        self.set_text_color(*MUTED)
        self.cell(0, 8, f"— {self.page_no()} —", align="C")


def _cover(pdf: GuidePDF, title: str, subtitle: str):
    pdf.add_page()
    pdf.set_fill_color(*DARK)
    pdf.rect(0, 0, 210, 297, style="F")
    pdf.set_fill_color(*ACCENT)
    pdf.rect(0, 118, 210, 3, style="F")

    pdf.set_y(60)
    pdf.set_font("DejaVu", "", 11)
    pdf.set_text_color(*ACCENT)
    pdf.cell(0, 8, "Ц И Ф Р О В О Й   Г А Й Д", align="C", new_x="LMARGIN", new_y="NEXT")

    pdf.set_y(130)
    pdf.set_font("DejaVu", "B", 24)
    pdf.set_text_color(245, 243, 236)
    pdf.multi_cell(0, 12, title, align="C", new_x="LMARGIN", new_y="NEXT")

    if subtitle:
        pdf.ln(6)
        pdf.set_font("DejaVu", "", 12)
        pdf.set_text_color(190, 193, 202)
        pdf.multi_cell(0, 8, subtitle, align="C", new_x="LMARGIN", new_y="NEXT")

    pdf.set_y(-40)
    pdf.set_font("DejaVu", "", 9.5)
    pdf.set_text_color(150, 154, 165)
    pdf.multi_cell(0, 6, "Подготовлено автономным агентом «Тройка» · Скаут → Фабрика → Менеджер",
                   align="C", new_x="LMARGIN", new_y="NEXT")


def _toc(pdf: GuidePDF, chapters: list):
    pdf.add_page()
    pdf.set_text_color(*ACCENT)
    pdf.set_font("DejaVu", "B", 13)
    pdf.cell(0, 10, "Содержание", new_x="LMARGIN", new_y="NEXT")
    pdf.ln(2)
    pdf.set_text_color(*INK)
    pdf.set_font("DejaVu", "", 11.5)
    for i, ch in enumerate(chapters, 1):
        pdf.multi_cell(0, 8, f"{i}.  {ch.get('title', '')}", new_x="LMARGIN", new_y="NEXT")


def _body_block(pdf: GuidePDF, text: str):
    """Параграфы разделяются пустой строкой; строки с '- ' — маркированный список."""
    for para in [p.strip() for p in text.split("\n\n") if p.strip()]:
        lines = para.split("\n")
        if all(l.strip().startswith(("-", "•")) for l in lines):
            for l in lines:
                l = l.strip().lstrip("-•").strip()
                pdf.set_x(22)
                pdf.set_text_color(*ACCENT)
                pdf.set_font("DejaVu", "B", 11)
                pdf.cell(5, 6.5, "•")
                pdf.set_text_color(*INK)
                pdf.set_font("DejaVu", "", 11)
                pdf.multi_cell(0, 6.5, l, new_x="LMARGIN", new_y="NEXT")
                pdf.ln(1.2)
            pdf.ln(2)
        else:
            pdf.set_font("DejaVu", "", 11)
            pdf.set_text_color(*INK)
            pdf.multi_cell(0, 6.5, para.replace("\n", " "), new_x="LMARGIN", new_y="NEXT")
            pdf.ln(3)


def build(product: dict, out_path: str) -> str:
    """Собирает PDF. product: {title, subtitle, content:[{title, text}]}. Возвращает путь."""
    content = product.get("content") or db.content_of(product)
    if not content:
        raise ValueError("нет контента для сборки PDF")

    pdf = GuidePDF(format="A4")
    pdf.set_auto_page_break(auto=True, margin=20)
    pdf.set_margins(22, 20, 22)
    pdf.add_font("DejaVu", "", FONT_REG)
    pdf.add_font("DejaVu", "B", FONT_BOLD)

    _cover(pdf, product.get("title", "Гайд"), product.get("subtitle", ""))
    _toc(pdf, content)

    intro = product.get("description", "")
    if intro:
        pdf.add_page()
        pdf.set_font("DejaVu", "B", 13)
        pdf.set_text_color(*ACCENT)
        pdf.cell(0, 10, "Как пользоваться гайдом", new_x="LMARGIN", new_y="NEXT")
        pdf.ln(2)
        _body_block(pdf, intro)

    for ch in content:
        pdf.add_page()
        pdf.set_font("DejaVu", "B", 15)
        pdf.set_text_color(*DARK)
        pdf.multi_cell(0, 10, ch.get("title", ""), new_x="LMARGIN", new_y="NEXT")
        pdf.set_draw_color(*ACCENT)
        pdf.set_line_width(0.6)
        pdf.line(22, pdf.get_y() + 1, 60, pdf.get_y() + 1)
        pdf.ln(6)
        _body_block(pdf, ch.get("text", ""))

    pdf.add_page()
    pdf.set_fill_color(*CREAM)
    pdf.rect(0, 40, 210, 70, style="F")
    pdf.set_y(55)
    pdf.set_font("DejaVu", "B", 12)
    pdf.set_text_color(*ACCENT)
    pdf.cell(0, 8, "Полезно? Расскажите тем, кому это нужно.", align="C",
             new_x="LMARGIN", new_y="NEXT")
    pdf.ln(3)
    pdf.set_font("DejaVu", "", 10.5)
    pdf.set_text_color(*INK)
    pdf.multi_cell(0, 6.5, "Этот гайд — цифровой товар. Пожалуйста, не передавайте файл "
                           "третьим лицам: так вы поддерживаете создание новых материалов.",
                   align="C", new_x="LMARGIN", new_y="NEXT")

    pdf.output(out_path)
    return out_path
