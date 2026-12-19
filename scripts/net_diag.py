#!/usr/bin/env python3
"""Диагностика сети VPS: контрольные хосты + альтернативные IP Telegram."""
import socket, time

def tcp(ip, port=443, timeout=6):
    t = time.time()
    try:
        s = socket.create_connection((ip, port), timeout=timeout)
        s.close()
        return f"OK {round(time.time()-t,2)}s"
    except Exception as e:
        return f"FAIL {type(e).__name__} {round(time.time()-t,1)}s"

hosts = [
    ("1.1.1.1", "Cloudflare (контроль)"),
    ("77.88.8.8", "Яндекс DNS (контроль)"),
    ("142.250.184.14", "Google (контроль)"),
    ("149.154.167.220", "Telegram DC2 (api.telegram.org)"),
    ("149.154.167.198", "Telegram alt 1"),
    ("149.154.167.51", "Telegram alt 2"),
    ("149.154.175.53", "Telegram DC? alt 3"),
    ("95.161.76.100", "Telegram alt 4"),
]
for ip, name in hosts:
    print(f"{ip:18} {name:32} {tcp(ip)}")

# IPv6
try:
    infos = socket.getaddrinfo("api.telegram.org", 443, socket.AF_INET6)
    for i in infos[:2]:
        ip6 = i[4][0]
        print(f"{ip6:18} {'Telegram IPv6':32} {tcp(ip6)}")
except Exception as e:
    print("IPv6: недоступен", type(e).__name__)
