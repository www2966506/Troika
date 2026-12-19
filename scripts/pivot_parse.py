# -*- coding: utf-8 -*-
"""ПИВОТ «ГОТОВЫЙ СТАРТ» · Шаг 1: парсер двух md-архивов → pivot_data.json.

Нормализует варьирующиеся названия секций («Вложения»/«Стартовые вложения»,
«План»/«Пошаговый план реализации», «Доход»/«Потенциальный доход» и т.д.)
в единую структуру: essence, investment, steps[], skills, income, risks,
scaling, extras[].
"""
import json
import re

SRC = {
    "A": "/tmp/ideas_a/biz_ideas/20_sposobov_zarabotka.md",
    "B": "/tmp/ideas_b/biz_ideas_v2/20_novyh_sposobov_zarabotka.md",
}
OUT = "/home/z/my-project/scripts/pivot_data.json"

SECTION_MAP = {
    "суть идеи": "essence", "суть": "essence",
    "стартовые вложения": "investment", "вложения": "investment",
    "пошаговый план реализации": "steps", "пошаговый план": "steps",
    "план реализации": "steps", "план": "steps",
    "необходимые навыки": "skills", "навыки": "skills",
    "потенциальный доход": "income", "доход": "income",
    "монетизация": "income_extra",
    "риски и защита": "risks", "риски": "risks",
    "масштабирование": "scaling",
}


def parse_archive(path, line):
    raw = open(path, encoding="utf-8").read()
    # идеи — по заголовкам ## N.
    parts = re.split(r"\n## (?=\d+\.)", raw)
    ideas = []
    for part in parts[1:]:
        m = re.match(r"(\d+)\.\s*(.+?)\n", part)
        if not m:
            continue
        num = int(m.group(1))
        title = m.group(2).strip()
        # отрезать «Общие рекомендации»-хвост, если попал
        body = part.split("\n## ", 1)[0].split("\n# ", 1)[0]
        # секции по **Заголовок**
        chunks = re.split(r"\*\*(.+?)\*\*", "\n" + body)
        sec = {}
        order = []
        i = 1
        while i + 1 < len(chunks) + 1 and i < len(chunks):
            name = chunks[i].strip().rstrip("  \t").lower().strip()
            val = chunks[i + 1] if i + 1 < len(chunks) else ""
            name = re.sub(r"\s+", " ", name).strip(" :")
            if name in SECTION_MAP:
                key = SECTION_MAP[name]
                sec[key] = val.strip()
                order.append(key)
            elif name and val.strip():
                sec.setdefault("extras", []).append({"name": chunks[i].strip(), "val": val.strip()})
            i += 2
        # steps: превратить в список пунктов (сохранив подпункты с отступом)
        steps_raw = sec.get("steps", "")
        steps = []
        for ln in steps_raw.split("\n"):
            s = ln.rstrip()
            if not s.strip():
                steps.append("")
                continue
            steps.append(s)
        sec["steps"] = steps
        ideas.append(dict(num=num, title=title, line=line, order=order, **sec))
    return ideas


def main():
    all_ideas = []
    for line, path in SRC.items():
        ideas = parse_archive(path, line)
        print(f"Архив {line}: {len(ideas)} идей")
        for it in ideas:
            missing = [k for k in ("essence", "investment", "steps", "income") if not it.get(k)]
            sec_names = "|".join(it["order"])
            flag = " !ПУСТО:" + ",".join(missing) if missing else ""
            print(f"  {line}{it['num']:>2}. {it['title'][:52]:<54} секции: {sec_names}{flag}")
        all_ideas.extend(ideas)
    json.dump(all_ideas, open(OUT, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print("ИТОГО:", len(all_ideas), "идей →", OUT)


if __name__ == "__main__":
    main()
