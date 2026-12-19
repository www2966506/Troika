# -*- coding: utf-8 -*-
"""ТРОЙКА · Менеджер. Контроль качества: оценивает продукт и решает — публиковать или доработать."""
import json

import db
import factory
import llm
import mockdata

AGENT = "Менеджер"


def run() -> int:
    """Разбирает очередь черновиков. Возвращает число принятых решений."""
    decided = 0
    for p in db.products(status="draft") + db.products(status="refining"):
        if db.flag("paused"):
            break
        verdict = review(p)
        decided += 1
        score = int(verdict.get("score", 0))
        action = str(verdict.get("verdict", "refine"))
        notes = str(verdict.get("fix_notes", ""))[:500]
        issues = "; ".join(str(i) for i in (verdict.get("issues") or [])[:4])

        if action == "publish" and score >= db.num("score_threshold", 70):
            db.update_product(p["id"], status="approved", quality_score=score,
                              manager_notes=notes or issues)
            db.log(AGENT, f"Продукт №{p['id']} «{p['title'][:60]}…» — ПРИНЯТ "
                          f"(качество {score}/100). Передаю Публикатору.")
        elif p.get("refine_count", 0) >= 2:
            db.update_product(p["id"], status="approved" if score >= 55 else "rejected",
                              quality_score=score, manager_notes=notes or issues)
            db.log(AGENT, f"Продукт №{p['id']} исчерпал лимит доработок — решение по факту: "
                          f"{'принят как есть' if score >= 55 else 'забракован'}.", "warn")
        else:
            db.update_product(p["id"], status="refining", refine_count=p.get("refine_count", 0) + 1,
                              quality_score=score, manager_notes=notes or issues)
            db.log(AGENT, f"Продукт №{p['id']} — НА ДОРАБОТКУ (качество {score}/100): "
                          f"{(issues or notes)[:160]}")
            factory.refine(p, notes or issues)
    if decided:
        db.log(AGENT, f"Контроль качества завершён: разобрано {decided} шт.")
    return decided


def review(p: dict) -> dict:
    if not llm.available():
        return dict(mockdata.MOCK_VERDICT)

    content = db.content_of(p)
    digest = json.dumps(content, ensure_ascii=False)[:9000]
    try:
        data = llm.chat_json([{"role": "user", "content":
            "Ты — строгий главный редактор цифровой книжки для продажи в Telegram. "
            "Оцени гайд на русском языке по критериям: полнота (нет ли воды и пропусков), "
            "практическая польза (шаги, примеры), уникальность, готовность к продаже, "
            "отсутствие запрещённого (медицинские диагнозы, финансовые гарантии, плагиат "
            "по стилю, обман).\n"
            f"Название: {p['title']}\nТекст гайда:\n{digest}\n\n"
            "Верни строго JSON: {\"score\":0-100,\"issues\":[\"конкретные проблемы\"],"
            "\"verdict\":\"publish|refine|reject\",\"fix_notes\":\"что исправить, если refine\"}"}],
            temperature=0.3)
        score = max(0, min(100, int(data.get("score", 0))))
        return {"score": score, "issues": data.get("issues") or [],
                "verdict": str(data.get("verdict", "refine")),
                "fix_notes": str(data.get("fix_notes", ""))}
    except llm.LLMError as e:
        db.log(AGENT, f"Не смог оценить продукт №{p['id']} (LLM недоступен): {e}", "error")
        return {"score": 0, "issues": ["LLM недоступен"], "verdict": "refine",
                "fix_notes": "оценить позже"}
    except (ValueError, TypeError) as e:
        db.log(AGENT, f"Странный ответ модели для №{p['id']}: {e}", "warn")
        return {"score": 0, "issues": ["битый ответ модели"], "verdict": "refine",
                "fix_notes": "оценить позже"}
