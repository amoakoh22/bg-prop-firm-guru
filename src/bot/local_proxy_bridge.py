#!/usr/bin/env python3
"""Localhost TCP bridge (127.0.0.1:1080 -> Ghana Phone Tailscale SOCKS5/HTTP proxy).

Allows Windows Firewall to block ALL non-loopback outbound traffic from terminal64.exe
so MT5 can physically ONLY reach the internet through the verified Ghana phone gateway.
"""
import argparse
import os
import select
import socket
import threading


def relay(a: socket.socket, b: socket.socket) -> None:
    try:
        while True:
            r, _, _ = select.select([a, b], [], [], 180)
            if not r:
                break
            for s in r:
                data = s.recv(65536)
                if not data:
                    return
                (b if s is a else a).sendall(data)
    except OSError:
        pass
    finally:
        for s in (a, b):
            try:
                s.close()
            except OSError:
                pass


def handle(conn: socket.socket, target_host: str, target_port: int, counter: list[int]) -> None:
    try:
        remote = socket.create_connection((target_host, target_port), timeout=20)
        counter[0] += 1
        print(f"[BRIDGE] tunnel #{counter[0]} established -> Ghana gateway", flush=True)
        relay(conn, remote)
    except Exception as ex:
        print(f"[BRIDGE ERR] {type(ex).__name__}", flush=True)
        try:
            conn.close()
        except OSError:
            pass


def main() -> None:
    p = argparse.ArgumentParser(description="Loopback TCP bridge to Ghana Phone Tailscale gateway")
    p.add_argument("--listen-port", type=int, default=1080)
    p.add_argument("--target", default=os.environ.get("BG_PROXY_ADDRESS", ""))
    args = p.parse_args()

    target = args.target.strip()
    if not target:
        raise SystemExit("BG_PROXY_ADDRESS is empty")
    if ":" in target:
        target_host, port_s = target.rsplit(":", 1)
        target_port = int(port_s)
    else:
        target_host, target_port = target, 1080

    srv = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    srv.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    srv.bind(("127.0.0.1", args.listen_port))
    srv.listen(128)
    counter = [0]
    print(f"[BRIDGE] Listening on 127.0.0.1:{args.listen_port} -> Ghana gateway", flush=True)
    while True:
        conn, _ = srv.accept()
        threading.Thread(target=handle, args=(conn, target_host, target_port, counter), daemon=True).start()


if __name__ == "__main__":
    main()
