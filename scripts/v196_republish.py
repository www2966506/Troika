# -*- coding: utf-8 -*-
"""v19.6.0: бережное переобновление постов канала (после flood-wait).
Каждый пост: editMessageText текст+клавиатура v19.6.0; при 429 — ждём retry_after.
Запуск: python3 scripts/v196_republish.py"""
import json
import os
import sys
import time

BASE_DIR = "/home/container"
sys.path.insert(0, os.path.join(BASE_DIR, "app"))
os.chdir(BASE_DIR)

import db  # noqa: E402
import publisher  # noqa: E402

CHANNEL = (db.get_setting("tg_channel") or "@poleznye_gaidy").strip()


def _tg(method, **payload):
    import requests
    tok = db.get_setting("tg_bot_token")
    r = requests.post(f"https://api.telegram.org/bot{tok}/{method}",
                      json=payload, timeout=40)
    return r.json()


def main():
    items = [p for p in db.products(status="published") if p.get("tg_message_id")]
    ok = fail = republished = 0
    for i, p in enumerate(items, 1):
        for attempt in (1, 2, 3):
            j = _tg("editMessageText", chat_id=CHANNEL,
                    message_id=int(p["tg_message_id"]),
                    text=publisher.build_post_text(p)[:4000],
                    parse_mode="HTML", disable_web_page_preview=True,
                    reply_markup=publisher.post_kb(p))
            desc = str(j.get("description") or "")
            if j.get("ok") or "not modified" in desc.lower():
                ok += 1
                break
            if "not found" in desc.lower():
                # пост не существует (канал пересоздавался) — публикуем заново
                db.update_product(p["id"], tg_message_id="")
                try:
                    if publisher.publish(p):
                        republished += 1
                        print(f"[{i}/{len(items)}] №{p['id']} republished (новый пост)",
                              flush=True)
                    else:
                        fail += 1
                except Exception as e:
                    fail += 1
                    print(f"[{i}/{len(items)}] №{p['id']} republish err {str(e)[:80]}",
                          flush=True)
                break
            if "too many requests" in desc.lower() or "retry after" in desc.lower():
                wait = 0
                try:
                    wait = int(j.get("parameters", {}).get("retry_after") or 0)
                except Exception:
                    wait = 0
                wait = max(wait, 6) + attempt * 4
                print(f"[{i}/{len(items)}] №{p['id']} flood — жду {wait}с", flush=True)
                time.sleep(wait)
                continue
            fail += 1
            print(f"[{i}/{len(items)}] №{p['id']} FAIL: {desc[:90]}", flush=True)
            break
        else:
            fail += 1
        time.sleep(2.6)
    print(f"REPUBLIC DONE: ok={ok} fail={fail} republished={republished}", flush=True)


if __name__ == "__main__":
    main()
