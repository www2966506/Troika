# -*- coding: utf-8 -*-
"""v19.6.3 ФАЗА 4: пересборка контента товаров №127-140.
Сейчас у них от старой пикировки ЧУЖАЯ бытовая начинка (content_json/PDF).
Задача: сгенерировать нормальный бизнес-план под каждый заголовок через фабрику
(GLM/OpenRouter), собрать PDF, обновить БД. №140 «Мега-пакет» собирается
детерминированно из оглавлений всех планов, без LLM.
Запуск (nohup): python3 regen_content_v1963.py
"""
import json
import os
import re
import sys
import time

sys.path.insert(0, "/home/container/app")
import db  # noqa: E402
import factory as F  # noqa: E402
import pdf as pdfmod  # noqa: E402

LOG = "/home/container/relay_work/regen_v1963.log"


def log(m):
    line = f"[{time.strftime('%H:%M:%S')}] {m}"
    print(line, flush=True)
    with open(LOG, "a", encoding="utf-8") as f:
        f.write(line + "\n")


def build_pdf(pid, title, subtitle, content):
    product = {"id": pid, "title": title, "subtitle": subtitle, "content": content}
    fpath = f"products/prod_{pid}.pdf"
    os.makedirs(db.PRODUCTS_DIR, exist_ok=True)
    pdfmod.build(product, db.resolve_path(fpath) or fpath)
    size = os.path.getsize(db.resolve_path(fpath) or fpath)
    return fpath, size


ids = [i for i in range(127, 140)]
use_llm = F.llm.available() if hasattr(F, "llm") else True
log(f"старт пересборки №{ids[0]}-№{ids[-1]}, LLM={'да' if use_llm else 'нет (мок)'}")


PREFIXES = [
    "Как зарабатывать деньги в интернете:", "Как заработать первые деньги в 2026:",
    "Как заработать деньги без вложений в 2026:", "Бизнес с нуля без вложений:",
    "Дополнительный доход каждый месяц:", "Подработка или основной доход:",
    "Идеи для бизнеса 2026:", "Пассивный доход и не только:",
    "Малый бизнес с минимальными вложениями:", "Работа на дому:", "Бизнес-план:",
]


def core_name(title):
    t = str(title or "").strip()
    for pr in PREFIXES:
        if t.startswith(pr):
            t = t[len(pr):].strip()
            break
    t = re.sub(r"\s*[—-]\s*(готовый бизнес-план|план запуска)$", "", t)
    t = re.sub(r"\.\s*(Пошаговый план для новичка|Бизнес-план для новичков|"
               r"Готовый бизнес-план для старта|Готовый бизнес-план|"
               r"Готовый план запуска за 14 дней|практическое руководство 2026)$", "", t)
    return t.strip(" —-.").strip()

for pid in ids:
    p = db.product_by_id(pid)
    if not p:
        log(f"№{pid}: нет в БД — пропуск")
        continue
    title = p["title"]
    price = int(p.get("price_rub") or 550)
    core = core_name(title)
    opp = {"id": 0, "niche": core, "title": title,
           "audience": "новички без опыта, ищут подработку или первый бизнес",
           "description": f"готовый бизнес-план ниши «{core}»: вложения, пошаговый запуск, доход, риски",
           "demand": 7, "competition": 5, "price_rub": price}
    try:
        outline = F._make_outline(opp) if use_llm else dict(F.mockdata.MOCK_OUTLINE, title=title)
        outline["title"] = title  # заголовок товара не меняем — только начинку
        content = F._make_content(opp, outline) if use_llm else F._mock_content(outline)
        try:
            copy = F._make_copy(opp, outline) if use_llm else dict(F.mockdata.MOCK_COPY)
        except Exception:
            copy = {}
        subtitle = str(outline.get("subtitle") or p.get("subtitle") or "")[:300]
        desc = str(copy.get("description") or "").strip()
        tg = str(copy.get("tg_post") or "").strip()
        if tg and len(tg) > 60:
            tg = f"🛍 <b>{title}</b>\n\n{tg}"
        fpath, size = build_pdf(pid, title, subtitle, content)
        upd = {"content_json": json.dumps(content, ensure_ascii=False),
               "file_path": fpath, "subtitle": subtitle}
        if desc:
            upd["description"] = desc
        if tg:
            upd["tg_post"] = tg
        db.update_product(pid, **upd)
        log(f"№{pid}: OK «{title[:55]}» PDF {size//1024} КБ, разделов {len(content)}, текст={'фабрика' if tg else 'шаблон'}")
    except Exception as e:
        log(f"№{pid}: ERR {str(e)[:160]}")
    time.sleep(3)

# №140 Мега-пакет: сборник оглавлений всех планов проекта
try:
    mega_title = "Мега-пакет: все 40 бизнес-планов ГОТОВЫЙ СТАРТ одним файлом"
    sections = [{"title": "Введение: как пользоваться Мега-пакетом",
                 "text": ("Мега-пакет «ГОТОВЫЙ СТАРТ» — это все бизнес-планы проекта одним файлом. "
                          "Каждый план — отдельная ниша с расчётом вложений, пошаговым планом запуска, "
                          "прогнозом дохода и разбором рисков. Выбирайте нишу по своим ресурсам и интересам, "
                          "открывайте соответствующий раздел и действуйте по шагам. Планы не зависят друг "
                          "от друга: можно начать с любого.")}]
    for other in db.products(status="published"):
        if other["id"] == 140:
            continue
        try:
            cont = json.loads(other.get("content_json") or "[]")
        except Exception:
            cont = []
        heads = [str(x.get("title", "")).strip() for x in cont if isinstance(x, dict)]
        heads = [h for h in heads if h][:8]
        sections.append({
            "title": f"План №{other['id']}: {other['title']} — цена {int(other.get('price_rub') or 0)} ₽",
            "text": ("Оглавление плана: " + "; ".join(heads)) if heads
                    else "Полный текст плана входит в пакет отдельным разделом."})
    sections.append({"title": "Что делать после выбора ниши",
                     "text": ("1) Прочитайте выбранный план целиком. 2) Проверьте вложения по своему бюджету. "
                              "3) Зарегистрируйте самозанятость или ИП по чек-листу из плана. "
                              "4) Запускайте по шагам: первые продажи обычно занимают 2-4 недели. "
                              "5) Возвращайтесь к разделу «Доход» и сверяйте цифры с фактом.")})
    fpath, size = build_pdf(140, mega_title,
                            "Все планы «ГОТОВЫЙ СТАРТ» одним файлом: каталог идей 2026 с расчётами",
                            sections)
    db.update_product(140, content_json=json.dumps(sections, ensure_ascii=False), file_path=fpath,
                      subtitle="Все планы «ГОТОВЫЙ СТАРТ» одним файлом: каталог идей 2026 с расчётами")
    log(f"№140: OK мега-пакет PDF {size//1024} КБ, разделов {len(sections)}")
except Exception as e:
    log(f"№140: ERR {str(e)[:160]}")

log("ФАЗА 4 ЗАВЕРШЕНА")
print("REGEN-DONE", flush=True)
