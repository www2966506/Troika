#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""ТРОЙКА: постинг продуктов №42–52 на стену клуба VK (без фото, тексты фабрики)."""
import json, random, sys, time, urllib.parse, urllib.request

KEY = ("vk1.a.Isg1h6Q0_fQXBcmRygnyWuJqPxEGH-1EbfIYLHcOZRKatR_OZd4AELu8ahxggz7fH0oLn"
       "UmzO9qD9m-7PSxmVHaGLHo2QJRe_SolhGVODRNceWzfuuA_dnuQUjDKesbTnlDGF3MqXs1vawkA"
       "-3kjw-eRa4CfFmeVZgUu5r820duTsp8Fjiih-v6Pnn2nSVlzaj6JHyd47c_cRuLctyinaw")
CLUB = -243065024
TASKS = "/home/z/my-project/upload/tasks.json"
PROGRESS = "/home/z/my-project/ГЛОБАЛЬНЫЕ-ПЛАНЫ/vk_wall_42_52_progress.txt"

TAGS = {
    42: "#нейросети #дизайн #интерьер #дача", 43: "#английский #путешествия #язык",
    44: "#собеседование #работа #карьера", 45: "#детскийпраздник #семья #игры",
    46: "#бюджет #финансы #экономия", 47: "#школьник #учёба #самостоятельность",
    48: "#бюджет #таблицы #финансы", 49: "#школьник #режим #организация",
    50: "#маркетплейсы #бизнес #заработок", 51: "#автопутешествие #чеклист #дорога",
    52: "#промпты #телеграм #контент",
}
TAIL = ("\n\n👥 Мы во ВКонтакте: группа «Тройки» https://vk.ru/club243065024 · "
        "VK-канал новинок https://vk.ru/im/channels/-243145473"
        "\n📢 Новинки — в MAX-канале «Полезные гайды | Тройка»: "
        "https://max.ru/join/XAKkUVvdFyb1VR7u7LEcqEmmFtmEVt7AfUa_jzNhs"
        "\n🌐 Каталог: https://x99999.ru"
        "\n\n{tags} #тройка #гайды #полезныематериалы")

def vk(method, **p):
    p.update(access_token=KEY, v="5.199")
    r = urllib.request.Request("https://api.vk.com/method/" + method,
                               urllib.parse.urlencode(p).encode())
    with urllib.request.urlopen(r, timeout=25) as f:
        return json.load(f)

def log(m):
    with open(PROGRESS, "a", encoding="utf-8") as f:
        f.write(m + "\n")

def main():
    prods = [p for p in json.load(open(TASKS, encoding="utf-8"))["products"]
             if 42 <= p["num"] <= 52]
    ok = err = 0
    for p in prods:
        msg = p["board_message"].strip() + TAIL.format(tags=TAGS.get(p["num"], ""))
        for attempt in (1, 2, 3):
            r = vk("wall.post", owner_id=CLUB, from_group=1, message=msg)
            if "response" in r:
                ok += 1
                log(f"{p['num']} OK post_id={r['response'].get('post_id')}")
                break
            e = r.get("error", {})
            log(f"{p['num']} ERR{attempt} {e.get('error_code')} {str(e.get('error_msg'))[:80]}")
            if e.get("error_code") == 9:
                time.sleep(150)
            elif e.get("error_code") in (5, 214):
                err += 1
                break
            else:
                time.sleep(30)
        else:
            err += 1
        time.sleep(35 + random.randint(0, 10))
    log(f"ГОТОВО ok={ok} err={err}")

if __name__ == "__main__":
    main()
