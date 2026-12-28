# -*- coding: utf-8 -*-
"""ТРОЙКА · САМОСОВЕРШЕНСТВО v19.6.0 — рекурсивное улучшение проекта нейросетями.

Что делает (решение заказчика от 28.12.2026: «работники и сам проект должны
обладать и полностью пользоваться рекурсивным самосовершенствованием»):

1. Раз в N часов (настройка selfimprove_interval_h) собирает телеметрию
   проекта: журнал работников (Скаут/Фабрика/Рекламщик/Публикатор),
   статистику продаж, текущие настройки, счётчики брака.
2. Отдаёт телеметрию НЕЙРОСЕТЯМ: сначала GLM (основная модель проекта),
   затем — второе мнение Gemini API (ключ проекта «Konstantin» сохранён
   в настройках gemini_api_key и в relay_work/ai_keys.json).
3. Модели возвращают предложения-правки. Применяются ТОЛЬКО параметры из
   БЕЛОГО СПИСКА (интервалы работников, лимиты, порог качества) — код
   само по себе не переписывается, всё проходит валидацию диапазонов.
4. Каждая применённая правка логируется в журнал («Самосовершенствование»)
   и полный отчёт кладётся в relay_work/selfimprove/report_<дата>.json.
5. Идеи, требующие рук, уходят на пульт сообщением («РЕКОМЕНДАЦИИ»).

Границы безопасности: максимум 2 правки за цикл; правка запрещённых
параметров отбрасывается; все изменения воспроизводимы по отчётам.
"""
import json
import os
import re
import threading
import time
import urllib.request

import db

AGENT = "Самосовершенствование"

WORK = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                    "relay_work")
SIM_DIR = os.path.join(WORK, "selfimprove")

# Белый список: имя настройки → (мин, макс, тип). Всё вне списка — только
# в «РЕКОМЕНДАЦИИ» на пульт, без авто-применения.
WHITELIST = {
    "scout_interval_h":     (2, 24, int),
    "factory_interval_h":   (1, 12, int),
    "daily_product_limit":  (2, 20, int),
    "score_threshold":      (55, 90, int),
    "ideas_per_scout":      (2, 10, int),
    "selfimprove_interval_h": (2, 12, int),
}
MAX_CHANGES_PER_RUN = 2

_stop = {"flag": False}


# ---------------- нейросети ----------------
def _glm_available() -> bool:
    try:
        import llm
        return llm.available()
    except Exception:
        return False


def _glm_ask(prompt: str):
    try:
        import llm
        return llm.chat_json([{"role": "user", "content": prompt}], temperature=0.3)
    except Exception:
        return None


def _gemini_key() -> str:
    try:
        j = json.load(open(os.path.join(WORK, "ai_keys.json"), encoding="utf-8"))
        return str(j.get("gemini_api_key") or "").strip()
    except Exception:
        pass
    return (db.get_setting("gemini_api_key") or "").strip()


def _gemini_ask(prompt: str):
    """Второе мнение проекта — Gemini (ключ от заказчика, проект «Konstantin»).
    Поддержаны оба формата ключа: классический AIzaSy… (query-param) и новый
    краткоживущий AQ.Ab8… (только заголовок x-goog-apikey)."""
    key = _gemini_key()
    if not key:
        return None
    models = ("gemini-2.0-flash", "gemini-1.5-flash", "gemini-flash-latest")
    header_mode = key.startswith("AQ.")
    for model in models:
        for attempt in (0, 1):
            try:
                if header_mode:
                    url = (f"https://generativelanguage.googleapis.com/v1beta/models/"
                           f"{model}:generateContent")
                    hdr = {"Content-Type": "application/json", "x-goog-apikey": key}
                elif attempt == 0:
                    url = (f"https://generativelanguage.googleapis.com/v1beta/models/"
                           f"{model}:generateContent?key={key}")
                    hdr = {"Content-Type": "application/json"}
                else:  # классический ключ вторым заходом пробуем и через заголовок
                    url = (f"https://generativelanguage.googleapis.com/v1beta/models/"
                           f"{model}:generateContent")
                    hdr = {"Content-Type": "application/json",
                           "x-goog-apikey": key}
                body = json.dumps({"contents": [{"parts": [{"text": prompt}]}]}).encode()
                req = urllib.request.Request(url, data=body, headers=hdr)
                with urllib.request.urlopen(req, timeout=90) as r:
                    data = json.load(r)
                text = ((data.get("candidates") or [{}])[0].get("content") or {}) \
                    .get("parts", [{}])[0].get("text", "")
                if text:
                    return _extract_json(text) or {"notes": [text[:600]]}
            except Exception:
                continue
    return None


def _extract_json(text: str):
    text = re.sub(r"^```(?:json)?\s*|\s*```$", "", str(text or "").strip(), flags=re.S).strip()
    for pat in (r"\{.*\}", r"\[.*\]"):
        m = re.search(pat, text, flags=re.S)
        if m:
            try:
                return json.loads(m.group(0))
            except json.JSONDecodeError:
                continue
    return None


# ---------------- телеметрия ----------------
def _telemetry() -> dict:
    try:
        st = db.stats()
    except Exception:
        st = {}
    log_tail = []
    try:
        for row in db.journal(140):
            log_tail.append(f"[{row.get('created_at', '')[-8:]}] {row.get('agent', '')}: "
                            f"{str(row.get('message', ''))[:150]}")
    except Exception:
        pass
    settings = {k: v for k, v in (db.all_settings() or {}).items()
                if k in WHITELIST or k.startswith(("auto_", "pay_", "llm_"))}
    settings.pop("llm_api_key", None)
    return {
        "stats": st,
        "settings": settings,
        "journal_tail": log_tail[-70:],
        "ts": db.now(),
    }


def _prompt(tel: dict) -> str:
    wl = "; ".join(f"{k} ({v[0]}–{v[1]})" for k, v in WHITELIST.items())
    return (
        "Ты — архитектор самоулучшения автономного магазина готовых бизнес-планов "
        "«ГОТОВЫЙ СТАРТ» (Telegram-канал @poleznye_gaidy + сайт x99999.ru). "
        "Работники проекта: Скаут (ищет темы и площадки), Фабрика (делает бизнес-планы), "
        "Менеджер (контроль качества), Публикатор (канал), Рекламщик (доски объявлений), "
        "VK-работник, ИИ-консультанты. Ниже телеметрия: журнал, статистика, настройки.\n\n"
        "ЗАДАЧА: найди 1-2 САМЫХ ЦЕННЫХ улучшения работы прямо сейчас. Править можно "
        "ТОЛЬКО эти параметры: " + wl + ".\n"
        "Если журнал показывает системный сбой работника (например, форма доски требует "
        "город, 429 у модели, нет площадок) — предложи настройку, которая уменьшит вред "
        "(реже ходить, меньше лимит, выше порог качества), и объясни это в reason.\n"
        "Не предлагай правки, если всё работает хорошо — тогда верни пустой changes.\n\n"
        "Верни СТРОГО JSON: {\"changes\":[{\"name\":\"имя_параметра\",\"value\":число,"
        "\"reason\":\"кратко почему\"}], \"notes\":[\"идея №1 для человека\", \"…\"]}\n\n"
        "ТЕЛЕМЕТРИЯ:\n" + json.dumps(tel, ensure_ascii=False)[:14000])


# ---------------- применение ----------------
def _apply_changes(proposals: list) -> list:
    applied = []
    if not isinstance(proposals, list):
        return applied
    for ch in proposals[:MAX_CHANGES_PER_RUN]:
        try:
            name = str(ch.get("name") or "").strip()
            if name not in WHITELIST:
                db.log(AGENT, f"Отклонено (вне белого списка): {name}", "warn")
                continue
            lo, hi, tp = WHITELIST[name]
            val = tp(float(ch.get("value")))
            if not (lo <= val <= hi):
                db.log(AGENT, f"Отклонено (вне диапазона {lo}–{hi}): {name}={val}", "warn")
                continue
            old = db.get_setting(name, str(lo))
            db.set_setting(name, str(val))
            reason = str(ch.get("reason") or "")[:200]
            db.log(AGENT, f"ПРАВКА ПРИМЕНЕНА: {name} {old} → {val}. Причина: {reason}")
            applied.append({"name": name, "old": old, "new": str(val),
                            "reason": reason})
        except Exception as e:  # noqa: BLE001 — одна плохая правка не рушит цикл
            db.log(AGENT, f"Ошибка применения правки: {e}", "error")
    return applied


def run_once(send_fn=None) -> dict:
    """Один цикл самоулучшения: телеметрия → нейросети → правки → отчёт."""
    os.makedirs(SIM_DIR, exist_ok=True)
    tel = _telemetry()
    prompt = _prompt(tel)
    answers, src = [], []
    if _glm_available():
        r = _glm_ask(prompt)
        if r:
            answers.append(r)
            src.append("GLM")
    g = _gemini_ask(prompt)
    if g:
        answers.append(g)
        src.append("Gemini")
    if not answers:
        db.log(AGENT, "Нейросети недоступны — цикл пропущен (проверь ключи).", "warn")
        return {"ok": False}

    changes, notes = [], []
    for a in answers:
        if not isinstance(a, dict):
            continue
        changes.extend(a.get("changes") or [])
        notes.extend(str(n) for n in (a.get("notes") or [])[:5])
    applied = _apply_changes(changes)

    fname = None
    report = {"ts": db.now(), "sources": src, "applied": applied,
              "notes": notes[:8], "proposed_total": len(changes)}
    try:
        fname = time.strftime("report_%Y%m%d_%H%M.json")
        with open(os.path.join(SIM_DIR, fname), "w", encoding="utf-8") as f:
            json.dump({"report": report, "telemetry_head": tel["stats"]}, f,
                      ensure_ascii=False, indent=1)
    except Exception:
        pass

    if send_fn:
        parts = []
        if applied:
            parts.append("правки: " + "; ".join(
                f"{a['name']} {a['old']}→{a['new']}" for a in applied))
        else:
            parts.append("правок не требуется")
        if notes:
            parts.append("рекомендации: " + " | ".join(notes[:3]))
        try:
            send_fn("#relay> 🧠 САМОСОВЕРШЕНСТВО (" + "+".join(src) + "): "
                    + " · ".join(parts)[:900])
        except Exception:
            pass
    db.log(AGENT, f"Цикл завершён: источники {src}, применено правок {len(applied)}, "
                  f"идей на пульт {min(len(notes), 8)}."
                  + (f" Отчёт: relay_work/selfimprove/{fname}" if fname else ""))
    return {"ok": True, "applied": applied, "notes": notes}


def loop(send_fn=None):
    """Фоновый цикл воркера (запускается релеем в автопилоте)."""
    while not _stop["flag"]:
        try:
            h = db.num("selfimprove_interval_h", 3)
            time.sleep(max(1.0, float(h)) * 3600)
            if _stop["flag"]:
                break
            run_once(send_fn)
        except Exception:
            time.sleep(600)
