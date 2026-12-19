#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Мини SOCKS5-сервер поверх SSH-туннеля к VPS (paramiko).
Использование: python3 socks5_over_ssh.py [local_port]
Затем: curl --socks5-hostname 127.0.0.1:PORT https://..."""
import socket, threading, select, sys, time
import paramiko

VPS_HOST = "170.168.10.185"
VPS_USER = "root"
VPS_PASS = "c7sPvJ6Pkj"
LISTEN_PORT = int(sys.argv[1]) if len(sys.argv) > 1 else 1080

def connect_vps():
    c = paramiko.SSHClient()
    c.set_missing_host_key_policy(paramiko.AutoAddPolicy())
    c.connect(VPS_HOST, 22, VPS_USER, VPS_PASS,
              look_for_keys=False, allow_agent=False, timeout=25)
    return c

def pump(a, b):
    try:
        while True:
            r, _, _ = select.select([a, b], [], [], 120)
            if not r:
                break
            if a in r:
                d = a.recv(65536)
                if not d: break
                b.sendall(d)
            if b in r:
                d = b.recv(65536)
                if not d: break
                a.sendall(d)
    except Exception:
        pass
    finally:
        try: a.close()
        except Exception: pass
        try: b.close()
        except Exception: pass

def socks5_worker(client):
    try:
        client.settimeout(30)
        data = client.recv(2)
        if len(data) < 2 or data[0] != 5:
            client.close(); return
        nmethods = data[1]
        if nmethods:
            client.recv(nmethods)  # список методов (напр. 05 01 00)
        # без аутентификации
        client.sendall(b"\x05\x00")
        hdr = client.recv(4)
        if len(hdr) < 4 or hdr[0] != 5 or hdr[1] != 1:
            client.close(); return
        atyp = hdr[3]
        if atyp == 1:
            raw = client.recv(4)
            addr = socket.inet_ntoa(raw)
        elif atyp == 3:
            ln = client.recv(1)[0]
            addr = client.recv(ln).decode()
        elif atyp == 4:
            raw = client.recv(16)
            addr = socket.inet_ntop(socket.AF_INET6, raw)
        else:
            client.close(); return
        port_raw = client.recv(2)
        port = (port_raw[0] << 8) | port_raw[1]
        transport = SSH_TRANSPORT
        if transport is None or not transport.is_active():
            client.close(); return
        try:
            chan = transport.open_channel("direct-tcpip", (addr, port), ("127.0.0.1", 0))
        except Exception:
            client.sendall(b"\x05\x01\x00\x00" + b"\x00" * 6)
            client.close(); return
        if chan is None:
            client.sendall(b"\x05\x01\x00\x00" + b"\x00" * 6)
            client.close(); return
        client.sendall(b"\x05\x00\x00\x01" + b"\x00" * 4 + b"\x00" * 2)
        client.settimeout(None)
        chan.settimeout(None)
        t = threading.Thread(target=pump, args=(client, chan), daemon=True)
        t.start()
        pump(chan, client)
    except Exception as e:
        import traceback
        print("WORKER ERR:", e)
        traceback.print_exc()
        try: client.close()
        except Exception: pass

print("Connecting to VPS...")
_client = connect_vps()
SSH_TRANSPORT = _client.get_transport()
print("SSH OK, SOCKS5 on 127.0.0.1:%d" % LISTEN_PORT)

srv = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
srv.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
srv.bind(("127.0.0.1", LISTEN_PORT))
srv.listen(64)

def watchdog():
    while True:
        time.sleep(60)
        if not SSH_TRANSPORT.is_active():
            try:
                nc = connect_vps()
                SSH_TRANSPORT._transport = None
            except Exception as e:
                print("watchdog reconnect failed:", e)

threading.Thread(target=watchdog, daemon=True).start()

while True:
    conn, _ = srv.accept()
    threading.Thread(target=socks5_worker, args=(conn,), daemon=True).start()
