# -*- coding: utf-8 -*-
"""ТРОЙКА · VK-постинг. Дублирует публикации в сообщество ВКонтакте (автопостинг).
Токен: файл vk_token рядом с db.py (см. VK_TOKEN_PATH). Токен бессрочный (scope: wall,photos,groups,offline).
"""
import os
import re
import time

import requests

import db

AGENT = "VK-постинг"
VK_TOKEN_PATH = "/root/troika-agent/vk_token"
API = "https://api.vk.com/method/"
API_VERSION = "5.199"
# owner_id сообщества (минус = группа). Меняется настройкой vk_group (/setvk в панели не нужен).
DEFAULT_GROUP = "-243065024"

_session = None


def _sess() -> requests.Session:
    global _session
    if _session is None:
        s = requests.Session()
        s.mount("https://", requests.adapters.HTTPAdapter(
            pool_connections=2, pool_maxsize=2, max_retries=3))
        _session = s
    return _session


def ready() -> bool:
    return os.path.exists(VK_TOKEN_PATH) and bool(group_id())


def group_id() -> str:
    g = str(db.get_setting("vk_group") or DEFAULT_GROUP).strip()
    if not g:
        return ""
    if not g.startswith("-"):
        g = "-" + g.lstrip("-")
    return g


def _call(method: str, **params):
    token = open(VK_TOKEN_PATH).read().strip()
    params.update(access_token=token, v=API_VERSION)
    for delay in (0, 4, 10):
        if delay:
            time.sleep(delay)
        try:
            r = _sess().post(API + method, data=params, timeout=(8, 30))
            data = r.json()
            if "error" in data:
                err = data["error"]
                # 6/9 — слишком часто: подождём и повторим ещё раз ниже
                if err.get("error_code") in (6, 9, 10):
                    continue
                return {"error": err.get("error_msg", str(err))[:180]}
            return data.get("response", {})
        except Exception as e:  # noqa: BLE001
            last = str(e)[:140]
    return {"error": last or "нет ответа"}


_TAG = re.compile(r"<[^>]+>")


def strip_html(text: str) -> str:
    text = text.replace("<br>", "\n").replace("<br/>", "\n").replace("<br />", "\n")
    text = text.replace("</p>", "\n").replace("&quot;", '"').replace("&amp;", "&")
    text = text.replace("&nbsp;", " ").replace("&laquo;", "«").replace("&raquo;", "»")
    return _TAG.sub("", text).strip()


def post_text(message: str, photo_path: str = "") -> dict:
    """Пост на стену сообщества от имени сообщества. Возвращает {'post_id': N} или {'error': ...}."""
    if not ready():
        return {"error": "нет токена/группы"}
    owner = group_id()
    params = {
        "owner_id": owner,
        "from_group": "1",
        "message": strip_html(message)[:4000],
    }
    if photo_path and os.path.exists(photo_path):
        try:
            up = _call("photos.getWallUploadServer", group_id=str(owner).lstrip("-"))
            if "upload_url" in up:
                with open(photo_path, "rb") as f:
                    u = _sess().post(up["upload_url"], files={"photo": f}, timeout=(8, 90)).json()
                save = _call("photos.saveWallPhoto", group_id=str(owner).lstrip("-"),
                             photo=u.get("photo", ""), server=u.get("server", ""), hash=u.get("hash", ""))
                if isinstance(save, list) and save:
                    ph = save[0]
                    params["attachments"] = "photo%d_%s" % (ph.get("owner_id"), ph.get("id"))
        except Exception:  # noqa: BLE001
            pass  # картинка не критична — текст уйдёт без неё
    res = _call("wall.post", **params)
    if isinstance(res, dict) and res.get("post_id"):
        db.log(AGENT, "Пост продублирован в ВКонтакте (vk.com/club%s?w=wall%s_%s)"
               % (str(owner).lstrip('-'), owner, res["post_id"]))
    return res


def post_product(p: dict, tg_post_html: str, buy_url: str) -> None:
    """Кросспост продукта: текст поста канала + кнопка «Купить» ссылкой."""
    try:
        text = tg_post_html or f"🛍 {p['title']}\n\n{p['description']}"
        text = f"{text}\n\n👉 Купить: {buy_url}"
        res = post_text(text)
        if isinstance(res, dict) and res.get("post_id"):
            db.log(AGENT, f"Кросспост продукта №{p['id']} в ВКонтакте: post_id={res['post_id']}")
        elif isinstance(res, dict) and "error" in res:
            db.log(AGENT, f"VK не принял кросспост №{p['id']}: {res['error']}", "warn")
    except Exception as e:  # noqa: BLE001
        db.log(AGENT, f"Ошибка кросспоста ВКонтакте №{p['id']}: {str(e)[:160]}", "warn")
