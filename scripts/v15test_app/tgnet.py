# -*- coding: utf-8 -*-
"""ТРОЙКА · Общая HTTP-сессия для Telegram API с повторами и пулом соединений."""
import threading

import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

_lock = threading.Lock()
_session = None


def session() -> requests.Session:
    """Единая сессия: keep-alive, повторы на сетевых сбоях и кодах 5xx."""
    global _session
    if _session is None:
        with _lock:
            if _session is None:
                s = requests.Session()
                retry = Retry(total=3, connect=3, read=2, backoff_factor=1,
                              status_forcelist=(500, 502, 503, 504),
                              allowed_methods=frozenset({"GET", "POST"}))
                adapter = HTTPAdapter(max_retries=retry, pool_connections=4, pool_maxsize=8)
                s.mount("https://", adapter)
                s.mount("http://", adapter)
                _session = s
    return _session
