# -*- coding: utf-8 -*-
"""ТРОЙКА · Фабрика. Превращает возможность в готовый бизнес-план + продающий текст."""
import json
import os
import re

import db
import llm
import mockdata
import pdf as pdfmod

AGENT = "Фабрика"

# v19.6.0: ПРОДУКТ ЛИНЕЙКИ — ТОЛЬКО «ГОТОВЫЙ БИЗНЕС-ПЛАН».
# Бытовые гайды/чек-листы/курсы/планеры «для себя» запрещены (грибы, школьник,
# паспорт, ЕГЭ, щенок…). Тема обязана описывать ЗАРАБОТОК: продажу товара,
# услугу, производство или цифровую продукцию.
_BIZ_POS = ("прода", "заработ", "доход", "бизнес", "услуг", "производств",
            "монетиз", "клиент", "маркетплейс", "фриланс", "сервис",
            "выручка", "подработка", "торговл", "магазин", "студия",
            "агентств", "бюро", "ферма", "аренд")
_BIZ_NEG = ("гид по", "гайд по", "гайд '", "путеводитель", "мини-курс",
            "курс \"", "курс «", "планер", "рабочая тетрадь", "режим школьника",
            "режим дня", "паспорт", "егэ", "рвп", "материнск", "копилк",
            "питом", "щен", "кота", "кошку", "английск", "огород", "уборка",
            "хранени", "маршрут", "рецепт", "трениров", "диета", "стих",
            "поздравл", "прокрастинац", "собеседован", "фотографию",
            "фотограф", "бюджет-планер", "приучения", "переезд", "праздник", "сценар", "меню на неделю", "стаж", "страхов", "новый год без")


def is_business_theme(title: str, brief: str = "") -> bool:
    """v19.6.0: гейт Фабрики — пропускает только бизнес-темы.
    Позитив: тема про заработок/продажи/услуги. Негатив: бытовой гайд,
    курс или планер «для себя». Спорные случаи решает Менеджер на контроле."""
    t = (str(title or "") + " " + str(brief or "")).lower()
    if not any(w in t for w in _BIZ_POS):
        return False
    # «Продажа/создание и продажа <чего-либо бытового>» — это БИЗНЕС: не режем.
    sells = re.search(r"(прода[её]т|прода[жж]а|создание и продажа|организац|сервис|"
                      r"услуг|производств|набор шаблонов|готовых шаблонов)", t)
    if sells:
        return True
    return not any(w in t for w in _BIZ_NEG)


def run(max_products: int = None) -> int:
    """Берёт лучшие возможности и производит по ним бизнес-планы. Возвращает число созданных."""
    # v19.4.12: дневной лимит производства поднят 2 → 8 (просилка юзера)
    limit_daily = int(db.num("daily_product_limit", 8))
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
        # v19.6.0: тема обязана быть БИЗНЕСОМ — иначе возвращаем её Скауту
        # с отказом (бытовые гайды/чек-листы в линейке запрещены решением пивота)
        if not is_business_theme(opp.get("title", ""), opp.get("description", "")):
            db.mark_opportunity(opp["id"], "rejected")
            db.log(AGENT, f"ТЕМА НЕ БИЗНЕС — отклонена: «{opp['title'][:70]}». "
                          "Линейка выпускает только готовые бизнес-планы.")
            continue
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


def _ladder_price(title: str, brief: str = "") -> int:
    """v19.6.0: единая ценовая линейка проекта — 550 / 800 ₽ (2800 ₽ только Мега).
    Онлайн/цифровые ниши — 550 ₽; услуги и производство — 800 ₽."""
    import shop_ai
    cat = shop_ai._classify_cat(title, brief)
    return 800 if cat in ("services", "production") else 550


def _produce(opp: dict) -> int:
    use_llm = llm.available()

    outline = _make_outline(opp) if use_llm else dict(mockdata.MOCK_OUTLINE, title=opp["title"])
    content = _make_content(opp, outline) if use_llm else _mock_content(outline)
    copy = _make_copy(opp, outline) if use_llm else mockdata.MOCK_COPY

    title = str(outline.get("title") or opp["title"])[:220]
    subtitle = str(outline.get("subtitle", ""))[:300]
    # v19.6.0: цена строго по линейке 550/800 (390/490/590/990… больше не появятся)
    price = _ladder_price(title, opp.get("description", ""))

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
                "Ты — редактор готовых бизнес-планов на русском языке. Вот план в JSON "
                "( chapters[].title / text ). Замечания главного редактора: "
                f"«{fix_notes}»\nПерепиши план, устранив замечания. Сохрани объём и структуру, "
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
        "Составь структуру продающего бизнес-плана на русском языке (готовая идея заработка: "
        "суть, вложения, пошаговый план запуска, навыки, доход, риски, масштабирование).\n"
        f"Ниша: {opp['niche']}\nИдея: {opp['title']}\nАудитория: {opp['audience']}\n"
        f"Боль: {opp['description']}\n\n"
        "v19.6.0 ЖЁСТКИЕ ПРАВИЛА ЛИНЕЙКИ «ГОТОВЫЙ СТАРТ»:\n"
        "- Продукт — это ГОТОВЫЙ БИЗНЕС-ПЛАН: план ЗАРАБОТКА, а не бытовая инструкция.\n"
        "- Если ниша бытовая (готовка, питомцы, учёба, документы, путешествия, уборка и т.п.), "
        "ПЕРЕСОБЕРИ её как БИЗНЕС на этой нише: продажа готовых наборов/шаблонов/гайдов, "
        "услуга, мини-производство. Пример: «гид по заготовке грибов» → «Домашняя заготовка "
        "грибов на продажу: наборы и рецепты как цифровой товар».\n"
        "- ЗАПРЕЩЕНО: гайды и чек-листы для личного пользования, курсы «для себя», "
        "планеры дня, документы (паспорт/РВП/вычеты), подготовка к экзаменам, дрессура.\n"
        "- Заголовок строго по шаблону: «<SEO-префикс>: <суть ниши в 4-8 словах> — "
        "готовый бизнес-план», SEO-префикс выбери один: «Как зарабатывать деньги в интернете», "
        "«Бизнес с нуля без вложений», «Дополнительный доход каждый месяц», "
        "«Подработка или основной доход», «Идеи для бизнеса 2026», «Работа на дому», "
        "«Пассивный доход и не только», «Малый бизнес с минимальными вложениями», "
        "«Как заработать первые деньги в 2026», «Как заработать деньги без вложений в 2026».\n\n"
        "Требования: 6-9 глав, практично, без воды и без обещаний гарантированного заработка. "
        "Верни строго JSON: {\"title\":\"...\",\"subtitle\":\"...\","
        "\"chapters\":[{\"title\":\"...\",\"key_points\":[\"...\",\"...\"]}]}"}])
    return data


def _make_content(opp: dict, outline: dict) -> list:
    chapters = outline.get("chapters") or []
    names = "; ".join(c.get("title", "") for c in chapters)
    data = llm.chat_json([{"role": "user", "content":
        "Напиши полный текст бизнес-плана на русском языке по структуре: конкретные шаги "
        "запуска, цифры вложений и дохода, практические советы. "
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
