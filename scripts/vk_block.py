# ---------------- v18: VK-публикация продуктов на стену сообщества ----------------

VK_GROUP_ID = "243065024"
VK_GROUP = "-" + VK_GROUP_ID
VK_API = "https://api.vk.com/method/"
VK_APIV = "5.199"
_VK_STOP = {"flag": False}


def _vk_token():
    try:
        return open(os.path.join(WORK, "vk_token"),
                    encoding="utf-8").read().strip() or ""
    except Exception:
        return ""


def _vk_call(method, **params):
    tok = _vk_token()
    if not tok:
        return {"error": "нет токена — сначала #relay VKSET <токен>"}
    params.update(access_token=tok, v=VK_APIV)
    last = ""
    for delay in (0, 4, 10):
        if delay:
            time.sleep(delay)
        try:
            r = requests.post(VK_API + method, data=params, timeout=(8, 40))
            d = r.json()
            if "error" in d:
                err = d["error"]
                if err.get("error_code") in (6, 9, 10):
                    last = str(err.get("error_msg", ""))[:140]
                    continue
                return {"error": str(err.get("error_code", "")) + " " +
                        str(err.get("error_msg", ""))[:160]}
            return d.get("response", {})
        except Exception as e:
            last = str(e)[:140]
    return {"error": last or "нет ответа"}


_VK_TAG = re.compile(r"<[^>]+>")


def _vk_plain(html):
    """HTML объявления -> читаемый текст стены VK (ссылки отдельной строкой)."""
    t = html.replace("<br>", "\n").replace("<br/>", "\n").replace("<br />", "\n")
    t = re.sub(r'<a [^>]*href="([^"]+)"[^>]*>(.*?)</a>',
               lambda m: (m.group(2).strip() + ": " + m.group(1))
               if m.group(1) not in m.group(2) else m.group(2), t, flags=re.S)
    t = t.replace("</p>", "\n").replace("&quot;", '"').replace("&amp;", "&")
    t = t.replace("&nbsp;", " ").replace("&laquo;", "«").replace("&raquo;", "»")
    t = _VK_TAG.sub("", t)
    t = re.sub(r"[ \t]+\n", "\n", t)
    t = re.sub(r"\n{3,}", "\n\n", t)
    return t.strip()


_VK_STOPW = {"и", "в", "на", "с", "по", "для", "от", "за", "как", "что",
             "без", "до", "у", "о", "об", "все", "всё", "или", "при"}


def _vk_tags(title):
    base = title.split(" — ")[0].strip()
    words = [w.strip(".,!?:;«»()\"'").lower()
             for w in re.split(r"\s+", base)]
    tags = []
    for w in words:
        if len(w) >= 4 and w not in _VK_STOPW and w not in tags:
            tags.append(w)
    return " ".join("#" + t for t in tags[:3])


def _vk_post_text(p, site_url):
    """Пост продукта для VK: стандарт проекта + SEO-заголовок, сайт, хэштеги."""
    price = int(p.get("price") or 390)
    raw_title = (p.get("board_title") or p.get("title") or "").split(" — ")[0].strip()
    head = ("📗 " + raw_title + " — купить PDF-гайд за " + str(price) +
            " ₽ | Магазин «Тройка»")
    body = _vk_plain(p.get("board_message") or p.get("load_desc") or "")
    site = ""
    if site_url:
        site = "\n\n🌐 Страница гайда на сайте: " + site_url
    tags = _vk_tags(p.get("title") or raw_title)
    if tags:
        tags = "\n\n" + tags + " #тройка #гайды #полезныематериалы"
    return (head + "\n\n" + body + site + tags).strip()


def _vk_results():
    fp = os.path.join(WORK, "vk_results.json")
    try:
        d = json.load(open(fp, encoding="utf-8"))
        return d if isinstance(d, dict) else {}
    except Exception:
        return {}


def _vk_results_save(d):
    json.dump(d, open(os.path.join(WORK, "vk_results.json"), "w",
                      encoding="utf-8"), ensure_ascii=False, indent=1)


def _vk_upload_photo(num):
    ip = _img_path(num)
    if not ip:
        return ""
    gid = VK_GROUP_ID
    try:
        up = _vk_call("photos.getWallUploadServer", group_id=gid)
        if not isinstance(up, dict) or "upload_url" not in up:
            return ""
        with open(ip, "rb") as f:
            u = requests.post(up["upload_url"], files={"photo": f},
                              timeout=(8, 90)).json()
        save = _vk_call("photos.saveWallPhoto", group_id=gid,
                        photo=u.get("photo", ""), server=u.get("server", ""),
                        hash=u.get("hash", ""))
        if isinstance(save, list) and save:
            return "photo%d_%s" % (save[0].get("owner_id"), save[0].get("id"))
    except Exception:
        pass
    return ""


def _cmd_vkset(tok):
    if not tok or len(tok) < 60:
        _send("#relay> формат: #relay VKSET <access_token одной строкой> "
              "(scope: wall,photos,groups,offline)")
        return
    open(os.path.join(WORK, "vk_token"), "w",
         encoding="utf-8").write(tok.strip())
    g = _vk_call("groups.getById", group_id=VK_GROUP_ID,
                 fields="members_count,screen_name")
    if isinstance(g, dict) and g.get("groups"):
        gi = g["groups"][0]
        _send("#relay> ✅ VK-токен сохранён. Группа: " +
              str(gi.get("name", "")) + " (club" + VK_GROUP_ID +
              ", участников: " + str(gi.get("members_count", "?")) +
              ")\nПревью поста: #relay VKPREVIEW <номер>\n"
              "Запуск публикации: #relay VKRUN · контроль: #relay VKSTATUS")
    else:
        _send("#relay> ⚠️ токен сохранён, но группа недоступна: " +
              str(g)[:160] + "\nПроверь scope и срок действия токена.")


def _cmd_vkrun(a=None, b=None):
    tok = _vk_token()
    if not tok:
        _send("#relay> ❌ VKRUN: нет токена. Сначала: #relay VKSET <токен>")
        return
    tasks = {}
    try:
        j = json.load(open(os.path.join(WORK, "tasks.json"), encoding="utf-8"))
        ps = j.get("products") if isinstance(j, dict) else j
        tasks = {int(p["num"]): p for p in ps
                 if str(p.get("num", "")).isdigit()}
    except Exception as e:
        _send("#relay> ❌ VKRUN: tasks.json не читается: " + str(e)[:80])
        return
    results = _site_results()
    vkres = _vk_results()
    nums = sorted(n for n in tasks
                  if a is None or (a <= n <= (b if b is not None else 10 ** 9)))
    todo = [n for n in nums if not vkres.get(str(n), {}).get("ok")]
    if not todo:
        _send("#relay> ✅ VKRUN: публиковать нечего (все " + str(len(nums)) +
              " продуктов уже на стене). Контроль: #relay VKSTATUS")
        return
    _send("#relay> 🚀 VKRUN: к публикации " + str(len(todo)) +
          " постов (club" + VK_GROUP_ID + "), пауза ~65 c. "
          "Остановка: #relay VKSTOP")
    _VK_STOP["flag"] = False
    posted, noimg = 0, []
    for i, num in enumerate(todo):
        if _VK_STOP["flag"]:
            _send("#relay> ⏹ VKRUN остановлен (осталось " +
                  str(len(todo) - i) + ")")
            break
        p = tasks[num]
        rdir = (results.get("dir", {}) or {}).get(str(num)) or {}
        text = _vk_post_text(p, rdir.get("url") or "")
        att = _vk_upload_photo(num)
        if not att:
            noimg.append(num)
        kw = {"attachments": att} if att else {}
        r = _vk_call("wall.post", owner_id=VK_GROUP, from_group=1,
                     message=text[:15000], **kw)
        if isinstance(r, dict) and r.get("post_id"):
            vkres[str(num)] = {"ok": 1, "post_id": r["post_id"],
                               "att": att or ""}
            posted += 1
        else:
            vkres[str(num)] = {"ok": 0, "err": str(r)[:150]}
        _vk_results_save(vkres)
        if (i + 1) % 5 == 0:
            _send("#relay> VKRUN: " + str(i + 1) + "/" + str(len(todo)) +
                  " готово, опубликовано " + str(posted))
        time.sleep(65)
    errs = ["№" + str(k) + ": " + str(v.get("err", ""))[:70]
            for k, v in sorted(vkres.items(), key=lambda kv: int(kv[0]))
            if isinstance(v, dict) and not v.get("ok")]
    rep = ["#relay> ✅ VKRUN завершён: опубликовано " + str(posted) + "/" +
           str(len(todo))]
    if noimg:
        rep.append("Без фото: " +
                   ", ".join("№" + str(x) for x in noimg[:20]))
    if errs:
        rep.append("Ошибки:\n" + "\n".join(errs[:10]))
    _send("\n".join(rep))


def _cmd_vkstatus():
    vkres = _vk_results()
    tasks = 0
    try:
        j = json.load(open(os.path.join(WORK, "tasks.json"),
                           encoding="utf-8"))
        ps = j.get("products") if isinstance(j, dict) else j
        tasks = len(ps)
    except Exception:
        pass
    ok = [k for k, v in vkres.items()
          if isinstance(v, dict) and v.get("ok")]
    bad = [k for k, v in vkres.items()
           if isinstance(v, dict) and not v.get("ok")]
    rep = ("#relay> 📊 VKSTATUS: на стене " + str(len(ok)) + "/" +
           str(tasks) + " продуктов" +
           (", с ошибками: " + str(len(bad)) if bad else ""))
    det = ["№" + k + " post_id=" + str(vkres[k].get("post_id"))
           for k in ok[:12]]
    if det:
        rep += "\n" + "\n".join(det)
    if bad:
        rep += "\nОшибки: " + ", ".join("№" + k for k in bad[:15])
    _send(rep)


def _vk_preview(num):
    p = None
    try:
        j = json.load(open(os.path.join(WORK, "tasks.json"),
                           encoding="utf-8"))
        ps = j.get("products") if isinstance(j, dict) else j
        for q in ps:
            if str(q.get("num")) == str(num):
                p = q
                break
    except Exception:
        pass
    if not p:
        _send("#relay> нет карточки №" + str(num))
        return
    results = _site_results()
    rdir = (results.get("dir", {}) or {}).get(str(num)) or {}
    t = _vk_post_text(p, rdir.get("url") or "")
    _send("#relay> 👁 Превью поста №" + str(num) + ":\n" + t[:3600])


