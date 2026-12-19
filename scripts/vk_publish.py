# -*- coding: utf-8 -*-
"""VK-публикация: обложка сообщества + бренд-пост с фото + витрина v19.4.3 (клуб)."""
import sys

sys.path.insert(0, "/tmp/v1942/app")
import json
import random
import urllib.parse
import urllib.request

import requests

import shop_ai

GP = "/home/z/my-project/ГЛОБАЛЬНЫЕ-ПЛАНЫ"
TOK = open(GP + "/vk_key_club_3_0812.txt", encoding="utf-8").read().strip().splitlines()[0].strip()
GID = 243065024
V = "5.199"
COVER = "/home/z/my-project/download/ТРОЙКА-обложка/cover_vk_desktop.png"


def call(method, **params):
    params.update(access_token=TOK, v=V)
    req = urllib.request.Request("https://api.vk.com/method/" + method,
                                 data=urllib.parse.urlencode(params).encode())
    with urllib.request.urlopen(req, timeout=25) as r:
        j = json.load(r)
    if "error" in j:
        return {"__error__": j["error"].get("error_msg")}
    return j.get("response")


def upfile(url, field, path):
    with open(path, "rb") as f:
        return requests.post(url, files={field: f}, timeout=(8, 120)).json()


# 1) обложка сообщества
up = call("photos.getCoverUploadServer", group_id=GID)
if isinstance(up, dict) and "upload_url" in up:
    u = upfile(up["upload_url"], "file", COVER)
    sv = call("photos.saveCoverPhoto", group_id=GID, photos=u.get("photos", ""), hash=u.get("hash", ""))
    print("обложка:", "установлена ✅" if isinstance(sv, dict) and not sv.get("__error__")
          else f"ошибка: {sv}")
else:
    print("обложка: getCoverUploadServer:", up)

# 2) бренд-пост с фото
upw = call("photos.getWallUploadServer", group_id=GID)
att = ""
if isinstance(upw, dict) and "upload_url" in upw:
    u = upfile(upw["upload_url"], "photo", COVER)
    sv = call("photos.saveWallPhoto", group_id=GID, photo=u.get("photo", ""),
              server=u.get("server", ""), hash=u.get("hash", ""))
    if isinstance(sv, list) and sv:
        att = f"photo{sv[0]['owner_id']}_{sv[0]['id']}"
brand = ("🏪 Знакомьтесь: ТРОЙКА — магазин цифровых гайдов\n\n"
         "Проверенные материалы, которые экономят время и деньги:\n"
         "🤖 Промпты и нейросети · 👨‍👩‍👧 Семья и дети · 🚗 Автопутешествия · "
         "💰 Финансы и бюджет · 🍳 Кухня и меню\n\n"
         "Каждый гайд — готовая система: понятные шаги, планеры и чек-листы. "
         "Скачал PDF — и сразу делаешь, без воды и лишней теории.\n\n"
         "✨ С «Тройкой» у вас всё получится!\n\n"
         "🛒 Купить за 2 минуты: @www5xxx_mk_75_bot\n"
         "💬 ИИ-консультант: @x99999_mk_bot\n"
         "🌐 Каталог: x99999.ru/load/")
p1 = call("wall.post", owner_id=-GID, from_group=1, message=brand, attachments=att)
print("бренд-пост:", "post_id=" + str(p1["response"]["post_id"]) if isinstance(p1, dict)
      and "response" in p1 else p1)

# 3) витрина v19.4.3 (живые разделы)
p2 = call("wall.post", owner_id=-GID, from_group=1, message=shop_ai.vitrina_text())
print("витрина:", "post_id=" + str(p2["response"]["post_id"]) if isinstance(p2, dict)
      and "response" in p2 else p2)
