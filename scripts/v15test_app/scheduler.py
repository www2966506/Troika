# -*- coding: utf-8 -*-
"""ТРОЙКА · Планировщик. Крутит автономный цикл: Скаут → Фабрика → Менеджер → Публикатор → Кассир."""
import threading
import time
import traceback
from datetime import datetime, timedelta

import db

STAGES = ("scout", "factory", "manager", "publisher", "accountant")

_state = {
    "paused": False,
    "running_stage": None,
    "last_run": {s: None for s in STAGES},
    "next_planned": {},
    "stop": False,
}
_lock = threading.Lock()


def status() -> dict:
    with _lock:
        return {
            "paused": _state["paused"],
            "running_stage": _state["running_stage"],
            "last_run": dict(_state["last_run"]),
            "next_planned": {k: str(v) for k, v in _state["next_planned"].items() if v},
        }


def set_paused(paused: bool):
    with _lock:
        _state["paused"] = paused
    db.log("Система", "⏸ Конвейер на паузе." if paused else "▶️ Конвейер запущен.")


def is_paused() -> bool:
    with _lock:
        return _state["paused"]


def run_stage(stage: str, force: bool = True):
    """Запуск этапа в отдельном потоке (ручная кнопка в панели)."""
    if stage not in STAGES:
        raise ValueError(f"неизвестный этап: {stage}")
    if _state["running_stage"] and not force:
        return False
    t = threading.Thread(target=_run_stage_safe, args=(stage,), daemon=True)
    t.start()
    return True


def _run_stage_safe(stage: str):
    with _lock:
        if _state["running_stage"]:
            db.log("Система", f"Этап «{stage}» пропущен: конвейер занят «{_state['running_stage']}».", "warn")
            return
        _state["running_stage"] = stage
    try:
        _dispatch(stage)
    except Exception:  # noqa: BLE001 — агент живучий
        db.log("Система", f"Сбой этапа «{stage}»: {traceback.format_exc(limit=2)[-300:]}", "error")
    finally:
        with _lock:
            _state["running_stage"] = None
            _state["last_run"][stage] = db.now()


def _dispatch(stage: str):
    # импорты внутри, чтобы избежать циклических зависимостей
    import scout, factory, manager, publisher, accountant  # noqa: PLC0415
    if stage == "scout":
        scout.run()
    elif stage == "factory":
        factory.run()
    elif stage == "manager":
        manager.run()
    elif stage == "publisher":
        publisher.run()
    elif stage == "accountant":
        accountant.poll_payments()


def _loop():
    from datetime import datetime as dt
    while not _state["stop"]:
        try:
            if not _state["paused"] and not _state["running_stage"]:
                due = _due_stage()
                if due:
                    _run_stage_safe(due)
            _plan_next()
        except Exception:  # noqa: BLE001
            db.log("Система", f"Планировщик споткнулся: {traceback.format_exc(limit=1)[-200:]}", "error")
        time.sleep(20)


def _due_stage() -> str | None:
    """Возвращает этап, который пора выполнить по расписанию."""
    now_dt = datetime.now()
    intervals = {
        "scout": timedelta(hours=db.num("scout_interval_h", 8)),
        "factory": timedelta(hours=db.num("factory_interval_h", 4)),
        "manager": timedelta(hours=db.num("manager_interval_h", 1)),
        "publisher": timedelta(minutes=max(10, db.num("accountant_interval_min", 10) * 2)),
        "accountant": timedelta(minutes=max(5, db.num("accountant_interval_min", 10))),
    }
    with _lock:
        last = _state["last_run"]
    for stage, delta in intervals.items():
        if last[stage] is None:
            return stage
        try:
            prev = datetime.strptime(last[stage], "%Y-%m-%d %H:%M:%S")
        except ValueError:
            return stage
        if now_dt - prev >= delta:
            return stage
    return None


def _plan_next():
    now_dt = datetime.now()
    plan = {}
    with _lock:
        last = dict(_state["last_run"])
    intervals = {
        "scout": timedelta(hours=db.num("scout_interval_h", 8)),
        "factory": timedelta(hours=db.num("factory_interval_h", 4)),
        "manager": timedelta(hours=db.num("manager_interval_h", 1)),
        "publisher": timedelta(minutes=max(10, db.num("accountant_interval_min", 10) * 2)),
        "accountant": timedelta(minutes=max(5, db.num("accountant_interval_min", 10))),
    }
    for stage, delta in intervals.items():
        if last.get(stage):
            try:
                plan[stage] = (datetime.strptime(last[stage], "%Y-%m-%d %H:%M:%S") + delta).strftime("%H:%M")
            except ValueError:
                pass
    with _lock:
        _state["next_planned"] = plan
    # ежедневный отчёт
    report_time = str(db.get_setting("daily_report_time", "20:05"))
    key = "last_daily_report"
    try:
        h, m = map(int, report_time.split(":")[:2])
    except ValueError:
        h, m = 20, 5
    target = now_dt.replace(hour=h, minute=m, second=0, microsecond=0)
    if now_dt >= target and db.get_setting(key) != now_dt.date().isoformat():
        import accountant  # noqa: PLC0415
        accountant.daily_report()
        db.set_setting(key, now_dt.date().isoformat())


def start():
    t = threading.Thread(target=_loop, daemon=True, name="troika-scheduler")
    t.start()
    return t
