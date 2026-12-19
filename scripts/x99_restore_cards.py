#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Восстановление карточек на главной x99999.ru: старый текст + 2 фото в кратких описаниях.
Меняется ТОЛЬКО поле description. Всё остальное (title, message, other4/5) не трогается.
Перед записью сохраняет откаты-описания в scripts/x99_cards_rollback.json."""
import json, sys, time
import requests

API = "https://x99999.ru/uapi/news"
KEY = "sk_live_vfRPBq2nnCgfMh-KQPQSB3CicAKFjsij4uCcCiKx0YA"
H = {"Authorization": "Bearer " + KEY, "User-Agent": "Mozilla/5.0"}
BACKUP = "/home/z/my-project/download/x99_news_backup_2026-11-08.json"

# Старые тексты кратких описаний (Wayback 01.10.2026 + кэш пред-SEO версии, совпали дословно)
OLD_TEXT = {
    80: "Обнаружили клопов в квартире или доме? Самостоятельная борьба редко даёт результат: насекомые прячутся в щелях, устойчивы к бытовым ядам и быстро размножаются. Нужна профессиональная обработка от клопов.",
    81: "Каждая упущенная неделя при попытке вытравить тараканов самостоятельно оборачивается ростом колонии. Одна самка рыжего таракана (прусака) даёт до 40 яиц за раз. Пока вы пробуете гель или ловушку, популяция растёт, а насекомые осваивают кухню, ванную и комнаты.",
    83: "Решиться травить тараканов самостоятельно — естественно. Кажется: купил мел, гель или аэрозоль, прошёл плинтусы на кухне — и готово. Но через неделю «соседи» снова на столе. Почему? Потому что тараканы в красноярских квартирах живучи, а бытовая химия для них часто слишком слаба.",
    84: "«Мы всё перепробовали сами, а они вернулись» — частая фраза клиентов в Красноярске. Клопы в местных квартирах умеют прятаться и переживать бытовую химию. Поэтому травить клопов «на глаз» часто бесполезно.",
}

# 2 фото на карточку: собственные фото записи (пары "мужчина+женщина" там, где есть)
PHOTOS = {
    80: ["/u_1.webp", "/u_3.webp"],                       # мастер+клиентка; клиентка+мастер
    81: ["/obrabotka_ot_tarakanov_krasnojarsk.webp", "/obrabotka_ot_tarakanov_v_kvartire.webp"],
    83: ["/avatar/00/sluzhba_unichtozhenija_nasekomykh_v_krasnojarske.jpg",
         "/avatar/00/sluzhba_po_unichtozheniju_nasekomykh.jpg"],
    84: ["/travit_klopov_krasnojarsk.webp", "/travit_klopov_v_kvartire_krasnojarsk.webp"],
}

ALT = {80: "Обработка от клопов Красноярск", 81: "Обработка от тараканов Красноярск",
       83: "Травить тараканов Красноярск", 84: "Травить клопов Красноярск"}

def brief_html(eid):
    imgs = "".join(f'<img src="https://x99999.ru{p}" alt="{ALT[eid]}">' for p in PHOTOS[eid])
    # scoped-фикс мобильной вёрстки: на <=700px фото не всплывают, текст ниже;
    # на десктопе обтекание сохраняется (CSS шаблона)
    style = ("<style>@media(max-width:700px){.dynamic-content .eMessage .x99c img{float:none!important;"
             "display:inline-block!important;vertical-align:top!important}}</style>")
    return f'{style}<div class="x99c">{imgs}<div class="x99t">{OLD_TEXT[eid]}</div></div>'

def main(ids):
    backup = json.load(open(BACKUP))
    # откаточный файл: описания до правки (перезапись только если файла ещё нет)
    import os
    rb_path = "/home/z/my-project/scripts/x99_cards_rollback.json"
    if not os.path.exists(rb_path):
        rb = {str(e["id"]): {"description": e["description"]} for e in backup if int(e["id"]) in ids}
        json.dump(rb, open(rb_path, "w"), ensure_ascii=False, indent=1)
        print("Откат сохранён: scripts/x99_cards_rollback.json")
    else:
        print("Откат уже существует, не перезаписываю")

    for eid in ids:
        data = {"description": brief_html(eid), "description_type": "html"}
        r = requests.put(API, params={"id": eid}, headers=H, data=data, timeout=60)
        ok = r.status_code == 200 and '"error"' not in r.text.lower()
        print(eid, "PUT", r.status_code, "OK" if ok else r.text[:150])
        time.sleep(1.5)
        # проверка
        g = requests.get(API, params={"id": eid}, headers=H, timeout=60).json()
        same = g.get("description") == brief_html(eid)
        t_ok = g.get("title") == [e for e in backup if int(e["id"]) == eid][0]["title"]
        m_ok = g.get("message") == [e for e in backup if int(e["id"]) == eid][0]["message"]
        print(eid, "VERIFY: desc", same, "| title intact", t_ok, "| message intact", m_ok)

if __name__ == "__main__":
    ids = [int(x) for x in sys.argv[1].split(",")] if len(sys.argv) > 1 else [84]
    main(ids)
