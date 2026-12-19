#!/usr/bin/env python3
"""Исполнитель команд на VPS «Тройки» (170.168.10.185) через paramiko.
Режимы:  run 'CMD'   — выполнить команду;
         put L R     — загрузить файл.
Пароль берётся из env VPS_PASS (не хранится в файлах)."""
import os, sys, paramiko

HOST, USER = "170.168.10.185", "root"


def connect() -> paramiko.SSHClient:
    pw = os.environ.get("VPS_PASS")
    if not pw:
        sys.exit("Нужен env VPS_PASS")
    cl = paramiko.SSHClient()
    cl.set_missing_host_key_policy(paramiko.AutoAddPolicy())
    try:
        cl.connect(HOST, username=USER, password=pw, timeout=20, look_for_keys=False, allow_agent=False)
    except paramiko.ssh_exception.AuthenticationException:
        # fallback: keyboard-interactive
        cl.close()
        cl = paramiko.SSHClient()
        cl.set_missing_host_key_policy(paramiko.AutoAddPolicy())
        transport = paramiko.Transport((HOST, 22))
        transport.connect()

        def handler(title, instructions, prompts):
            for p in prompts:
                p[1].text = pw
        transport.auth_interactive(USER, handler)
        cl._transport = transport
    return cl


def main():
    mode = sys.argv[1]
    cl = connect()
    try:
        if mode == "run":
            _, out, err = cl.exec_command(sys.argv[2], timeout=300)
            o, e = out.read().decode("utf-8", "replace"), err.read().decode("utf-8", "replace")
            rc = out.channel.recv_exit_status()
            print("=== EXIT", rc, "===")
            if o.strip():
                print("--- STDOUT ---\n" + o)
            if e.strip():
                print("--- STDERR ---\n" + e)
        elif mode == "put":
            sftp = cl.open_sftp()
            sftp.put(sys.argv[2], sys.argv[3])
            print("UPLOADED", sys.argv[3])
        elif mode == "get":
            sftp = cl.open_sftp()
            sftp.get(sys.argv[2], sys.argv[3])
            print("DOWNLOADED", sys.argv[2], "->", sys.argv[3])
    finally:
        cl.close()


if __name__ == "__main__":
    main()
