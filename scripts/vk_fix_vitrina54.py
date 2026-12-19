# -*- coding: utf-8 -*-
"""Правка поста-витрины VK (post 54): мёртвые ссылки t.me/x99999_mk_bot →
живые t.me/x99999_mk_ai_75_bot. Текст витрины берём из shop_ai.vitrina_text()."""
import sys, json, urllib.request, urllib.parse
sys.path.insert(0, "/tmp/v1945/app")
import shop_ai

TOK = open("/tmp/v1945/relay_work/vk_token", encoding="utf-8").read().strip()
OWNER = -243065024
POST = 54


def call(meth, **p):
    p.update(access_token=TOK, v="5.199")
    d = urllib.parse.urlencode(p).encode()
    with urllib.request.urlopen(urllib.request.Request(
            "https://api.vk.com/method/" + meth, data=d), timeout=20) as r:
        return json.load(r)


g = call("groups.getById", group_id=243065024, fields="members_count")
print("VK ключ жив:", g.get("response", {}).get("groups", [{}])[0].get("members_count", "?"), "участников")

msg = shop_ai.vitrina_text() + "\n\n#витрина #тройка #гайды #промпты #финансы #путешествия"
r = call("wall.post", owner_id=OWNER, from_group=1, message=msg)
if "response" in r and r["response"].get("post_id"):
    pid = r["response"]["post_id"]
    print(f"wall.post OK ✅ — новый пост-витрина id={pid}, ссылки t.me/x99999_mk_ai_75_bot?start=vit_*")
    print(f"→ в VK: пост {POST} (старый, с мёртвыми ссылками) удалить, новый {pid} закрепить")
else:
    print("wall.post НЕ прошёл:", json.dumps(r, ensure_ascii=False)[:200])
