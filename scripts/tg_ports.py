#!/usr/bin/env python3
"""Поиск рабочего пути к Telegram: разные порты и подсети."""
import socket, time

def tcp(ip, port, timeout=5):
    t = time.time()
    try:
        s = socket.create_connection((ip, port), timeout=timeout)
        s.close()
        return f"OK {round(time.time()-t,2)}s"
    except Exception as e:
        return f"FAIL {type(e).__name__}"

# Порты Bot API: 443, 80, 88, 8443 (официально поддерживаются)
print("=== 149.154.167.220 по портам ===")
for p in (443, 80, 88, 8443):
    print(f"port {p:5}: {tcp('149.154.167.220', p)}")

# Другие подсети Telegram (AS62041 / AS44907)
print("=== другие IP Telegram ===")
alts = [
    ("91.108.56.130", "AS44907"),
    ("91.108.4.130", "AS62041 DC?"),
    ("91.108.8.149", "AS62041"),
    ("149.154.161.144", "149.154.160.0/20"),
    ("149.154.164.250", "149.154.160.0/20"),
    ("149.154.171.5", "149.154.160.0/20"),
]
for ip, tag in alts:
    print(f"{ip:17} {tag:16} : {tcp(ip, 443)}")
