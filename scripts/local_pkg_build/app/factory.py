# -*- coding: utf-8 -*-
"""ТРОЙКА · Фабрика. Превращает возможность в готовый PDF-гайд + продающий текст."""
import json
import os
import re

import db
import llm
import mockdata
import pdf as pdfmod

AGENT = "Фабрика"


def run(max_products: int = None) -> int:
    """Берёт лучшие возможности и производит по ним гайды. Возвращает число созданных."""
    limit_daily = int(db.num("daily_product_limit", 2))
    made_today = db.created_today()
    slots = max(0, limit_daily - made_today)
    if max_products:
        slots = min(slots, max_products)
    if slots == 0:
        db.log(AGENT, f"Дневной лимит производства исчерпан ({made_today}/{limit_daily}). "
                      "Можно изменить в Настройках.")
        return 0

    made = 0
    for _ in range(slots):
        opp = db.next_opportunity()
        if not opp:
            db.log(AGENT, "Нет свободных возможностей. Запустите Скаута.")
            break
        db.log(AGENT, f"Беру в работу: «{opp['title'][:80]}»")
        try:
            pid = _produce(opp)
            made += 1
            db.mark_opportunity(opp["id"], "used")
            db.log(AGENT, f"Готово: «{opp['title'][:60]}…» → PDF собран, отправлен Менеджеру "
                          f"на контроль качества (продукт №{pid}).")
        except llm.LLMError as e:
            db.log(AGENT, f"Модель недоступна, откладываю возможность: {e}", "error")
            break
        except Exception as e:  # noqa: BLE001 — агент не должен падать ни при каком контенте
            db.log(AGENT, f"Брак при производстве: {str(e)[:160]}", "error")
    return made


def _produce(opp: dict) -> int:
    use_llm = llm.available()

    outline = _make_outline(opp) if use_llm else dict(mockdata.MOCK_OUTLINE, title=opp["title"])
    content = _make_content(opp, outline) if use_llm else _mock_content(outline)
    copy = _make_copy(opp, outline) if use_llm else mockdata.MOCK_COPY

    title = str(outline.get("title") or opp["title"])[:220]
    subtitle = str(outline.get("subtitle", ""))[:300]
    price = opp.get("price_rub", 390)

    product_stub = {"title": title, "subtitle": subtitle, "content": content}
    fname = _safe_filename(title) + ".pdf"
    fpath = os.path.join(db.PRODUCTS_DIR, fname)
    pdfmod.build(product_stub, fpath)

    pid = db.add_product({
        "opportunity_id": opp["id"],
        "title": title, "subtitle": subtitle,
        "description": copy.get("description", opp.get("description", "")),
        "price_rub": price,
        "content": content,
        "file_path": os.path.relpath(fpath, db.BASE_DIR),
        "tg_post": copy.get("tg_post", ""),
        "status": "draft",
    })
    db.log(AGENT, f"Собран PDF ({os.path.getsize(fpath) // 1024} КБ), разделов: {len(content)}")
    return pid


def refine(product: dict, fix_notes: str):
    """Доработка по замечаниям Менеджера (не более 2 циклов)."""
    content = db.content_of(product)
    db.log(AGENT, f"Дорабатываю продукт №{product['id']} по замечаниям Менеджера: "
                  f"{fix_notes[:140]}")
    if llm.available():
        text_state = json.dumps(content, ensure_ascii=False)[:9000]
        try:
            data = llm.chat_json([{"role": "user", "content":
                "Ты — редактор цифровых гайдов на русском языке. Вот гайд в JSON "
                "( chapters[].title / text ). Замечания главного редактора: "
                f"«{fix_notes}»\nПерепиши гайд, устранив замечания. Сохрани объём и структуру, "
                "проблемные места переработай сильнее.\n"
                "Верни строго JSON: {\"chapters\":[{\"title\":\"...\",\"text\":\"...\"}]}\n\n"
                f"Гайд:\n{text_state}"}])
            new_content = data.get("chapters") or content
        except llm.LLMError as e:
            db.log(AGENT, f"Доработка отменена, модель недоступна: {e}", "error")
            return
    else:
        db.log(AGENT, "[ПЕСОЧНИЦА] Доработка имитируется — контент пересобран заново.")
        new_content = content

    product_new = dict(product, content=new_content)
    fpath = db.resolve_path(product["file_path"]) or os.path.join(db.PRODUCTS_DIR, _safe_filename(product["title"]) + ".pdf")
    pdfmod.build(product_new, fpath)
    db.update_product(product["id"], content_json=json.dumps(new_content, ensure_ascii=False),
                      file_path=fpath)


# --------------- LLM-шаги ---------------
def _make_outline(opp: dict) -> dict:
    data = llm.chat_json([{"role": "user", "content":
        "Составь структуру продающего PDF-продукта на русском языке. Формат указан в "
        "описании аудитории (гайд, чек-лист, шаблоны, планер, мини-курс) — следуй ему.\n"
        f"Ниша: {opp['niche']}\nИдея: {opp['title']}\nАудитория: {opp['audience']}\n"
        f"Боль: {opp['description']}\n\n"
        "Требования: 5-7 глав, практично, без воды и без обещаний заработка/лечения. "
        "Верни строго JSON: {\"title\":\"...\",\"subtitle\":\"...\","
        "\"chapters\":[{\"title\":\"...\",\"key_points\":[\"...\",\"...\"]}]}"}])
    return data


def _make_content(opp: dict, outline: dict) -> list:
    chapters = outline.get("chapters") or []
    names = "; ".join(c.get("title", "") for c in chapters)
    data = llm.chat_json([{"role": "user", "content":
        "Напиши полный текст PDF-продукта на русском языке по структуре (если формат "
        "чек-лист/шаблоны/планер — делай упор на пункты, таблицы-заготовки и поля для "
        "заполнения в виде списков). "
        f"Название: {outline.get('title')}. Аудитория: {opp['audience']}.\n"
        f"Главы: {names}\n\n"
        "Правила: каждый раздел 250-400 слов; конкретные шаги, примеры и цифры вместо "
        "общих фраз; маркированные списки начинай с '- '; без воды, без клише, без "
        "медицинских диагнозов и финансовых гарантий. Тон — уверенный друг-практик.\n"
        "Верни строго JSON: {\"chapters\":[{\"title\":\"...\",\"text\":\"параграфы через "
        "пустую строку, списки с '- '\"}]}\n\n"}, {"role": "user", "content":
        f"Структура в JSON:\n{json.dumps(outline, ensure_ascii=False)[:6000]}"}],
        temperature=0.6)
    content = data.get("chapters") or []
    if len(content) < 3:
        raise ValueError(f"модель вернула слишком мало глав ({len(content)})")
    return content


def _make_copy(opp: dict, outline: dict) -> dict:
    data = llm.chat_json([{"role": "user", "content":
        "Напиши продающие тексты для Telegram-канала на русском языке.\n"
        f"Продукт: {outline.get('title')}\nАудитория: {opp['audience']}\n"
        f"Суть: {opp['description']}\nЦена: {opp['price_rub']} ₽\n\n"
        "Требования: честно, без агрессии и обещаний золотых гор; 4-6 строк; 1-2 уместных "
        "эмодзи; HTML-теги разрешены только <b> и <i>.\n"
        "Верни строго JSON: {\"tg_post\":\"...\",\"description\":\"описание для карточки, "
        "2 предложения\"}"}], temperature=0.7)
    return data


# --------------- утилиты ---------------
def _safe_filename(title: str) -> str:
    t = re.sub(r"[^\w\s-]", "", title.lower())
    t = re.sub(r"[\s_]+", "-", t.strip())[:60]
    return t or "guide"


def _mock_content(outline: dict) -> list:
    """Демо-контент песочницы: реальный текст + заголовки из структуры."""
    src = mockdata.MOCK_CHAPTERS
    out = []
    for i, ch in enumerate(outline.get("chapters", [])):
        base = src[min(i, len(src) - 1)]
        out.append({"title": ch.get("title", base["title"]),
                    "text": base["text"]})
    return out
