#!/usr/bin/env python3
"""Тест связи с api.telegram.org с VPS + разрешение имён."""
import time, socket, requests

print("DNS api.telegram.org ->", end=" ")
try:
    print(socket.getaddrinfo("api.telegram.org", 443)[0][4])
except Exception as e:
    print("DNS FAIL:", e)

for i in range(3):
    t = time.time()
    try:
        r = requests.get("https://api.telegram.org", timeout=10)
        print(f"try{i}: OK {r.status_code} {round(time.time()-t,2)}s")
    except Exception as e:
        print(f"try{i}: FAIL {type(e).__name__} {str(e)[:150]} {round(time.time()-t,2)}s")
