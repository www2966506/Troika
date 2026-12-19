# -*- coding: utf-8 -*-
"""ТРОЙКА · Обёртка GLM API (Z.ai / BigModel). Совместима с OpenAI-протоколом chat/completions."""
import json
import re
import time

import requests

import db


class LLMError(Exception):
    pass


def available() -> bool:
    return bool(db.get_setting("llm_api_key", "")) and not db.flag("mock_mode")


def _headers() -> dict:
    return {
        "Authorization": f"Bearer {db.get_setting('llm_api_key', '')}",
        "Content-Type": "application/json",
    }


def chat(messages: list, temperature: float = 0.7, max_tokens: int = 8000,
         timeout: int = 180) -> str:
    """Один вызов LLM. Бросает LLMError при недоступности."""
    base = db.get_setting("llm_base_url", "https://api.z.ai/api/paas/v4/").rstrip("/")
    url = f"{base}/chat/completions"
    payload = {
        "model": db.get_setting("llm_model", "glm-4.6"),
        "messages": messages,
        "temperature": temperature,
        "max_tokens": max_tokens,
    }
    # У моделей GLM-4.5+ на площадках Z.ai/BigModel отключаем «внутренние
    # размышления»: быстрее, дешевле и чище JSON. Другие площадки параметр не получают.
    if "bigmodel" in base or "z.ai" in base:
        payload["thinking"] = {"type": "disabled"}
    last_err = None
    for attempt in range(2):
        try:
            r = requests.post(url, json=payload, headers=_headers(), timeout=timeout)
            if r.status_code == 429:
                time.sleep(8)
                last_err = f"HTTP 429 (лимит запросов): {r.text[:200]}"
                continue
            r.raise_for_status()
            data = r.json()
            content = data["choices"][0]["message"]["content"]
            if not content:
                raise LLMError("пустой ответ модели")
            return content
        except requests.RequestException as e:
            last_err = str(e)[:300]
            time.sleep(3)
    raise LLMError(f"LLM недоступен: {last_err}")


def chat_json(messages: list, temperature: float = 0.5) -> dict | list:
    """Вызов LLM с ожиданием JSON. Устойчив к ```-блокам и лишнему тексту."""
    text = chat(messages, temperature=temperature)
    raw = _extract_json(text)
    if raw is None:
        # вторая попытка: просим починить
        fix = chat(
            [{"role": "user",
              "content": "Верни ИСКЛЮЧИТЕЛЬНО валидный JSON без пояснений и ```-обёрток:\n" + text[:4000]}],
            temperature=0.1,
        )
        raw = _extract_json(fix)
    if raw is None:
        raise LLMError("модель не вернула валидный JSON")
    return raw


def _extract_json(text: str):
    text = text.strip()
    text = re.sub(r"^```(?:json)?\s*|\s*```$", "", text, flags=re.S).strip()
    for pat in (r"\{.*\}", r"\[.*\]"):
        m = re.search(pat, text, flags=re.S)
        if m:
            try:
                return json.loads(m.group(0))
            except json.JSONDecodeError:
                continue
    return None
