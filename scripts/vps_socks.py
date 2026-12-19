#!/usr/bin/env python3
"""SOCKS5 proxy that relays TCP connections through an SSH server (dynamic forwarding).

Usage: VPS_PASS=... python3 vps_socks.py [listen_port]
Listens on 127.0.0.1:<listen_port> (default 1080), forwards every CONNECT
through the VPS via paramiko direct-tcpip channels.
"""
import socket
import struct
import sys
import threading
import select
import paramiko

VPS_HOST = "170.168.10.185"
VPS_PORT = 22
VPS_USER = "root"
LISTEN_PORT = int(sys.argv[1]) if len(sys.argv) > 1 else 1080

import os
VPS_PASS = os.environ.get("VPS_PASS", "c7sPvJ6Pkj")

transport = None
tlock = threading.Lock()


def get_transport():
    global transport
    with tlock:
        if transport is None or not transport.is_active():
            t = paramiko.Transport((VPS_HOST, VPS_PORT))
            t.connect(username=VPS_USER, password=VPS_PASS)
            transport = t
    return transport


def relay(sock, chan):
    try:
        while True:
            r, _, _ = select.select([sock, chan], [], [], 120)
            if not r:
                break
            if sock in r:
                data = sock.recv(65536)
                if not data:
                    break
                while data:
                    sent = chan.sendall(data) if False else None
                    data = data[chan.send(data):]
            if chan in r:
                data = chan.recv(65536)
                if not data:
                    break
                sock.sendall(data)
    except Exception:
        pass
    finally:
        try: chan.close()
        except Exception: pass
        try: sock.close()
        except Exception: pass


def handle(sock):
    try:
        # greeting
        data = b""
        while len(data) < 2:
            c = sock.recv(2 - len(data))
            if not c: return
            data += c
        if data[0] != 5:
            return
        nmethods = data[1]
        methods = b""
        while len(methods) < nmethods:
            methods += sock.recv(nmethods - len(methods))
        # reply: no auth required
        sock.sendall(b"\x05\x00")
        # request
        hdr = b""
        while len(hdr) < 4:
            c = sock.recv(4 - len(hdr))
            if not c: return
            hdr += c
        ver, cmd, rsv, atyp = hdr
        if cmd != 1:
            sock.sendall(b"\x05\x07\x00\x01" + b"\x00" * 6)
            return
        if atyp == 1:  # IPv4
            addr = b""
            while len(addr) < 4:
                addr += sock.recv(4 - len(addr))
            dst = socket.inet_ntoa(addr)
        elif atyp == 3:  # domain
            ln = sock.recv(1)[0]
            dom = b""
            while len(dom) < ln:
                dom += sock.recv(ln - len(dom))
            dst = dom.decode()
        elif atyp == 4:
            addr = b""
            while len(addr) < 16:
                addr += sock.recv(16 - len(addr))
            dst = socket.inet_ntop(socket.AF_INET6, addr)
        else:
            sock.sendall(b"\x05\x08\x00\x01" + b"\x00" * 6)
            return
        portb = b""
        while len(portb) < 2:
            portb += sock.recv(2 - len(portb))
        port = struct.unpack(">H", portb)[0]

        t = get_transport()
        try:
            chan = t.open_channel("direct-tcpip", (dst, port), ("127.0.0.1", 0))
        except paramiko.ChannelException:
            sock.sendall(b"\x05\x01\x00\x01" + b"\x00" * 6)
            return
        sock.sendall(b"\x05\x00\x00\x01" + socket.inet_aton("0.0.0.0") + struct.pack(">H", 0))
        relay(sock, chan)
    except Exception:
        try: sock.close()
        except Exception: pass


def main():
    srv = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    srv.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    srv.bind(("127.0.0.1", LISTEN_PORT))
    srv.listen(64)
    print(f"SOCKS5 relay on 127.0.0.1:{LISTEN_PORT} via {VPS_HOST}", flush=True)
    while True:
        s, _ = srv.accept()
        s.settimeout(60)
        threading.Thread(target=handle, args=(s,), daemon=True).start()


if __name__ == "__main__":
    main()
