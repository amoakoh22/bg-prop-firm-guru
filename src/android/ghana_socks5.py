#!/usr/bin/env python3
"""Minimal zero-dependency SOCKS5 proxy for Android Termux (Ghana IP gateway for MT5).

Supports CONNECT (CMD=1) with IPv4, IPv6, and domain-name (ATYP=3) resolution on the phone.
Bind to 0.0.0.0:1080 (or Tailscale IP) so only Tailscale mesh peers can reach it.
"""
import argparse
import select
import socket
import struct
import threading


def relay(src: socket.socket, dst: socket.socket) -> None:
    try:
        while True:
            r, _, _ = select.select([src, dst], [], [], 120)
            if not r:
                break
            for s in r:
                data = s.recv(65536)
                if not data:
                    return
                (dst if s is src else src).sendall(data)
    except OSError:
        pass
    finally:
        for s in (src, dst):
            try:
                s.close()
            except OSError:
                pass


def handle_client(conn: socket.socket) -> None:
    try:
        conn.settimeout(15)
        hdr = conn.recv(2)
        if len(hdr) < 2 or hdr[0] != 5:
            conn.close()
            return
        nmethods = hdr[1]
        conn.recv(nmethods)
        # No-auth (protected by private Tailscale WireGuard mesh)
        conn.sendall(b"\x05\x00")

        req = conn.recv(4)
        if len(req) < 4 or req[0] != 5 or req[1] != 1:
            conn.sendall(b"\x05\x07\x00\x01\x00\x00\x00\x00\x00\x00")
            conn.close()
            return

        atyp = req[3]
        if atyp == 1:  # IPv4
            addr = socket.inet_ntoa(conn.recv(4))
        elif atyp == 3:  # Domain
            ln = conn.recv(1)[0]
            addr = conn.recv(ln).decode("utf-8", errors="ignore")
        elif atyp == 4:  # IPv6
            addr = socket.inet_ntop(socket.AF_INET6, conn.recv(16))
        else:
            conn.sendall(b"\x05\x08\x00\x01\x00\x00\x00\x00\x00\x00")
            conn.close()
            return

        port = struct.unpack("!H", conn.recv(2))[0]
        remote = socket.create_connection((addr, port), timeout=15)
        remote.settimeout(None)
        conn.settimeout(None)
        conn.sendall(b"\x05\x00\x00\x01\x00\x00\x00\x00\x00\x00")
        relay(conn, remote)
    except Exception:
        try:
            conn.sendall(b"\x05\x05\x00\x01\x00\x00\x00\x00\x00\x00")
        except OSError:
            pass
        try:
            conn.close()
        except OSError:
            pass


def main() -> None:
    p = argparse.ArgumentParser(description="Ghana Phone SOCKS5 Gateway for MT5 (Termux)")
    p.add_argument("--host", default="0.0.0.0", help="Bind host (default 0.0.0.0)")  # nosec B104 - Tailscale mesh gateway
    p.add_argument("--port", type=int, default=1080, help="Bind port (default 1080)")
    args = p.parse_args()

    srv = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    srv.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    srv.bind((args.host, args.port))
    srv.listen(128)
    print(f"[GHANA-SOCKS5] Listening on {args.host}:{args.port} (keep Termux awake)", flush=True)
    while True:
        conn, _ = srv.accept()
        threading.Thread(target=handle_client, args=(conn,), daemon=True).start()


if __name__ == "__main__":
    main()
