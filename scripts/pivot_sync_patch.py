# -*- coding: utf-8 -*-
"""ПИВОТ · Фаза 2b: sync-расширение relay (v19.5.0).

1. db.py: archive_before() — старый ассортимент (id<100) в статус archived.
2. relay: sync каталога получает content/subtitle из карточек, собирает PDF
   из вшитого контента и архивирует старые товары.
3. Исторический комментарий — под новый бренд.
"""
import py_compile
import sys

REL = "/tmp/v418/app/relay_standalone.py"
DBP = "/tmp/v418/app/db.py"


def patch(path, pairs):
    src = open(path, encoding="utf-8").read()
    for old, new in pairs:
        if src.count(old) != 1:
            print(f"FAIL {path}: якорь найден {src.count(old)} раз: {old[:90]}")
            sys.exit(1)
        src = src.replace(old, new)
    open(path, "w", encoding="utf-8").write(src)
    py_compile.compile(path, doraise=True)
    print(f"OK {path}")


# ---------- db.py ----------
patch(DBP, [
    ('def product_by_id(pid: int) -> dict | None:',
     '''def archive_before(min_id: int) -> int:
    """v19.5.0: пивот «ГОТОВЫЙ СТАРТ» — старый ассортимент (id < min_id)
    уходит в archived. Купившие сохраняют доступ к своим файлам, витрина
    и бот больше не продают старые товары."""
    c = _get_conn()
    with _lock:
        cur = c.execute("UPDATE products SET status='archived' "
                        "WHERE id < ? AND status IN ('published','approved')",
                        (int(min_id),))
        c.commit()
        return cur.rowcount


def product_by_id(pid: int) -> dict | None:''')
])

# ---------- relay_standalone.py ----------
patch(REL, [
    # 1) исторический комментарий
    ('«Полезные гайды (наша тройка)» с 10 декабря не выкладываются новые',
     '«ГОТОВЫЙ СТАРТ» — каталог пивота от 16.12: 40 бизнес-планов + мега-пакет'),

    # 2) helper сборки PDF из вшитого контента — перед sync
    ('def _sync_products_from_tasks(quiet=False):',
     '''def _build_pdf_for(d, pid: int):
    """v19.5.0: собрать PDF товара из content_json в БД (пивот-каталог).
    Пересборка только если файла нет или он меньше _PDF_MIN_OK."""
    try:
        p = d.product_by_id(pid)
        if not p:
            return
        fp = (p.get("file_path") or "").strip()
        path = db.resolve_path(fp) if fp else None
        if path and os.path.exists(path) and os.path.getsize(path) >= _PDF_MIN_OK:
            return
        try:
            cont = json.loads(p.get("content_json") or "[]")
        except Exception:
            return
        if not cont:
            return
        import pdf as pdfmod  # noqa: PLC0415
        os.makedirs(db.PRODUCTS_DIR, exist_ok=True)
        fpath = fp or f"products/prod_{pid}.pdf"
        product = dict(p, content=cont)
        pdfmod.build(product, db.resolve_path(fpath) or fpath)
        d.update_product(pid, file_path=fpath)
        d.log("Менеджер", f"PDF №{pid} собран из вшитого бизнес-плана.")
    except Exception as e:  # noqa: BLE001
        try:
            d.log("Менеджер", f"PDF №{pid}: ошибка сборки: {str(e)[:120]}", "error")
        except Exception:
            pass


def _sync_products_from_tasks(quiet=False):'''),

    # 3) retire перед циклом sync
    ('        _send("#relay> SYNC: каталог tasks.json не найден — пришли его (T64).")\n        return (0, 0, 0)',
     '''        _send("#relay> SYNC: каталог tasks.json не найден — пришли его (T64).")
        return (0, 0, 0)
    # v19.5.0: пивот — старый ассортимент в архив (купившие сохраняют файлы)
    try:
        gone = d.archive_before(100)
        if gone:
            d.log("Менеджер", f"Пивот: в архив ушло товаров старого каталога: {gone}.")
            _send(f"#relay> 📦 ПИВОТ: старых товаров в архиве: {gone}. "
                  "Купившие сохраняют свои файлы.")
    except Exception as e:  # noqa: BLE001
        d.log("Менеджер", f"Пивот: архивация не удалась: {str(e)[:120]}", "error")'''),

    # 4) добавление нового товара: content + subtitle из карточки
    ('''        cur = d.product_by_id(pid)
        if not cur:
            fp = _match_existing_pdf(d, title)
            d.add_product_raw({"title": title, "description": desc, "price_rub": price,
                               "status": "published", "file_path": fp}, pid)
            added += 1
            continue''',
     '''        cur = d.product_by_id(pid)
        cont = it.get("content") if isinstance(it.get("content"), list) else None
        if not cur:
            fp = _match_existing_pdf(d, title)
            d.add_product_raw({"title": title, "description": desc, "price_rub": price,
                               "status": "published", "file_path": fp,
                               "subtitle": str(it.get("subtitle") or ""),
                               "content": cont or []}, pid)
            added += 1
            if cont:
                _build_pdf_for(d, pid)
            continue'''),

    # 5) существующий товар: дослить content, затем собрать PDF
    ('''        if not (cur.get("file_path") or "").strip():
            fp = _match_existing_pdf(d, title)
            if fp:
                upd["file_path"] = fp
        if upd:
            d.update_product(pid, **upd)
            fixed += 1''',
     '''        if not (cur.get("file_path") or "").strip():
            fp = _match_existing_pdf(d, title)
            if fp:
                upd["file_path"] = fp
        if cont and not (cur.get("content_json") or "").strip():
            upd["content_json"] = json.dumps(cont, ensure_ascii=False)
        if upd:
            d.update_product(pid, **upd)
            fixed += 1
        _build_pdf_for(d, pid)'''),
])
print("SYNC-ПАТЧ ЗАВЕРШЁН")
