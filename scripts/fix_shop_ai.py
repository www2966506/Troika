#!/usr/bin/env python3
"""Патч shop_ai.py в контейнере: дедуп-ключи uAPI + выбор категории без мусора.

1. Дедуп: GET /{mod} парсить по правильным ключам (loads/ads/sites) с пагинацией.
2. Категория: исключить мусорные («юридич», «аудит», «частн», «клюпов»), приоритет
   «бизнес», «план», «цифров», «товар», «интернет», «прода».
"""
import ast
import re

P = '/home/container/app/shop_ai.py'
src = open(P, encoding='utf-8').read()

# 1. дедуп: заменить блок чтения существующих записей
OLD = """            existing = set()
            try:
                ents = _uapi_req(BASE, tok, "GET", f"/{mod}")
                lst = ents if isinstance(ents, list) else ents.get("entries") or []
                existing = {str(e.get("title", "")).strip().lower() for e in lst if isinstance(e, dict)}
            except Exception:
                pass"""
NEW = """            existing = set()
            try:
                ents = _uapi_req(BASE, tok, "GET", f"/{mod}")
                keymap = {"board": "ads", "load": "loads", "dir": "sites"}
                lst = ents.get(keymap.get(mod, "entries")) or [] if isinstance(ents, dict) else ents
                # пагинация: подмешать остальные страницы
                pages = int(ents.get("pages") or 1) if isinstance(ents, dict) else 1
                for pg in range(2, min(pages, 30) + 1):
                    more = _uapi_req(BASE, tok, "GET", f"/{mod}", {"page": str(pg)})
                    lst += more.get(keymap.get(mod, "entries")) or []
                existing = {str(e.get("title", "")).strip().lower() for e in lst if isinstance(e, dict)}
            except Exception:
                pass"""
assert OLD in src, 'блок дедупа не найден'
src = src.replace(OLD, NEW, 1)

# 2. подсказки категорий: без «услуг» (иначе попадаем в «Юридические услуги, аудит»)
OLD2 = """            hints = {"board": ("цифров", "товар", "услуг", "прода"),
                     "load": ("план", "бизнес", "гайд", "файл", "книг", "программ"),
                     "dir": ("бизнес", "товар", "интернет", "услуг")}[mod]
            cat = next((cid for cid, nm in cat_ids if any(h in nm.lower() for h in hints)),
                       cat_ids[0][0] if cat_ids else 1)"""
NEW2 = """            hints = {"board": ("бизнес", "план", "цифров", "товар", "интернет", "прода"),
                     "load": ("план", "бизнес", "гайд", "файл", "книг", "программ"),
                     "dir": ("бизнес", "товар", "интернет")}[mod]
            bad = ("юридич", "аудит", "частн", "клюпов", "бану", "страшн")
            good = [(cid, nm) for cid, nm in cat_ids
                    if not any(b in nm.lower() for b in bad)]
            cat = next((cid for cid, nm in good if any(h in nm.lower() for h in hints)),
                       good[0][0] if good else (cat_ids[0][0] if cat_ids else 1))"""
assert OLD2 in src, 'блок категорий не найден'
src = src.replace(OLD2, NEW2, 1)

open(P, 'w', encoding='utf-8').write(src)
ast.parse(src)
print('shop_ai.py пропатчен (дедуп + категории), синтаксис ОК')
