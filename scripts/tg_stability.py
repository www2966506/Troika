#!/usr/bin/env python3
"""Оценка стабильности пути к Telegram: 12 попыток на порт 443 и 80."""
import socket, time

def tcp(ip, port, timeout=5):
    try:
        s = socket.create_connection((ip, port), timeout=timeout)
        s.close()
        return True
    except Exception:
        return False

for port in (443, 80):
    ok = 0
    results = []
    for i in range(12):
        r = tcp("149.154.167.220", port, timeout=4)
        ok += r
        results.append("+" if r else "-")
        time.sleep(1.5)
    print(f"port {port}: {ok}/12 ok  [{''.join(results)}]")
