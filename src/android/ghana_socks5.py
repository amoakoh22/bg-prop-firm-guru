#!/usr/bin/env python3
"""Dual-protocol SOCKS5 + HTTP CONNECT proxy for Android Termux (Ghana IP gateway for MT5).

Auto-detects protocol on port 1080:
- Byte 0x05 -> SOCKS5 (supports IPv4, IPv6, domain ATYP=3, proper BND.ADDR/PORT)
- ASCII 'CONNECT ' -> HTTP CONNECT tunnel (MT5 ProxyType=2)

Zero external dependencies (pure Python stdlib). Bind to 0.0.0.0:1080 over private Tailscale mesh.
"""
import argparse
import select
import socket
import struct
import threading


def recv_exact(conn: socket.socket, n: int) -> bytes:
    buf = bytearray()
    while len(buf) < n:
        chunk = conn.recv(n - len(buf))
        if not chunk:
            raise EOFError("Connection closed during handshake")
        buf.extend(chunk)
    return bytes(buf)


def relay(src: socket.socket, dst: socket.socket) -> None:
    try:
        while True:
            r, _, _ = select.select([src, dst], [], [], 180)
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


def handle_socks5(conn: socket.socket, first_byte: bytes) -> None:
    nmethods = recv_exact(conn, 1)[0]
    recv_exact(conn, nmethods)
    conn.sendall(b"\x05\x00")

    req = recv_exact(conn, 4)
    if req[0] != 5 or req[1] != 1:
        conn.sendall(b"\x05\x07\x00\x01\x00\x00\x00\x00\x00\x00")
        return

    atyp = req[3]
    if atyp == 1:
        addr = socket.inet_ntoa(recv_exact(conn, 4))
    elif atyp == 3:
        ln = recv_exact(conn, 1)[0]
        addr = recv_exact(conn, ln).decode("utf-8", errors="ignore")
    elif atyp == 4:
        addr = socket.inet_ntop(socket.AF_INET6, recv_exact(conn, 16))
    else:
        conn.sendall(b"\x05\x08\x00\x01\x00\x00\x00\x00\x00\x00")
        return

    port = struct.unpack("!H", recv_exact(conn, 2))[0]
    remote = socket.create_connection((addr, port), timeout=20)
    remote.settimeout(None)
    conn.settimeout(None)
    try:
        bind_ip, bind_port = remote.getsockname()[:2]
        bind_bytes = socket.inet_aton(bind_ip)
    except OSError:
        bind_bytes, bind_port = b"\x00\x00\x00\x00", 0
    conn.sendall(b"\x05\x00\x00\x01" + bind_bytes + struct.pack("!H", bind_port))
    print(f"[SOCKS5 OK] {addr}:{port}", flush=True)
    relay(conn, remote)


def handle_http_connect(conn: socket.socket, first_byte: bytes) -> None:
    data = bytearray(first_byte)
    while b"\r\n\r\n" not in data and len(data) < 8192:
        chunk = conn.recv(1024)
        if not chunk:
            return
        data.extend(chunk)
    first_line = data.split(b"\r\n", 1)[0].decode("latin-1", errors="ignore")
    parts = first_line.split()
    if len(parts) < 2 or parts[0].upper() != "CONNECT":
        conn.sendall(b"HTTP/1.1 405 Method Not Allowed\r\n\r\n")
        return
    target = parts[1]
    if ":" in target:
        host, port_s = target.rsplit(":", 1)
        port = int(port_s)
    else:
        host, port = target, 443
    host = host.strip("[]")
    remote = socket.create_connection((host, port), timeout=20)
    remote.settimeout(None)
    conn.settimeout(None)
    conn.sendall(b"HTTP/1.1 200 Connection Established\r\n\r\n")
    print(f"[HTTP-CONNECT OK] {host}:{port}", flush=True)
    relay(conn, remote)


def handle_client(conn: socket.socket) -> None:
    try:
        conn.settimeout(20)
        first = conn.recv(1)
        if not first:
            conn.close()
            return
        if first == b"\x05":
            handle_socks5(conn, first)
        else:
            handle_http_connect(conn, first)
    except Exception as ex:
        print(f"[PROXY ERR] {type(ex).__name__}: {ex}", flush=True)
        try:
            conn.close()
        except OSError:
            pass


def main() -> None:
    p = argparse.ArgumentParser(description="Ghana Phone Dual SOCKS5 + HTTP CONNECT Gateway (Termux)")
    p.add_argument("--host", default="0.0.0.0", help="Bind host (default 0.0.0.0)")  # nosec B104 - Tailscale mesh gateway
    p.add_argument("--port", type=int, default=1080, help="Bind port (default 1080)")
    args = p.parse_args()

    srv = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    srv.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    srv.bind((args.host, args.port))
    srv.listen(128)
    print(f"[GHANA-GATEWAY] SOCKS5 + HTTP-CONNECT listening on {args.host}:{args.port} (keep Termux awake)", flush=True)
    while True:
        conn, _ = srv.accept()
        threading.Thread(target=handle_client, args=(conn,), daemon=True).start()


if __name__ == "__main__":
    main()
