#!/usr/bin/env python3
"""E2 / T1-N* byte probe: stand-in for pppd on the transport port (run in the VM, before pppd).

Per connection: logs every received byte to <outdir>/rx-<ts>.bin, waits --delay s, sends the
pattern (all 256 byte values x --repeat, then '+++' with no guard time, then the 256 values again),
and prints peer, byte counts, SHA-256 of rx/tx and wall time, so both directions can be compared
with what the guest saw. Usage: e2_byte_probe.py [--port 5401] [--bind 0.0.0.0] [--outdir .]
"""
import argparse, hashlib, os, socket, sys, threading, time

def pattern(repeat):
    block = bytes(range(256))
    return block * repeat + b"+++" + block * repeat

def handle(conn, peer, outdir, delay, repeat):
    ts = time.strftime("%Y%m%dT%H%M%S")
    rx_path = os.path.join(outdir, f"rx-{ts}.bin")
    tx = pattern(repeat)
    rx = bytearray()
    t0 = time.monotonic()
    def sender():
        time.sleep(delay)
        try:
            conn.sendall(tx)
            print(f"[{peer}] sent {len(tx)} B sha256={hashlib.sha256(tx).hexdigest()} at +{time.monotonic()-t0:.3f}s", flush=True)
        except OSError as e:
            print(f"[{peer}] send failed: {e}", flush=True)
    threading.Thread(target=sender, daemon=True).start()
    while True:
        chunk = conn.recv(4096)
        if not chunk:
            break
        rx += chunk
    conn.close()
    with open(rx_path, "wb") as f:
        f.write(rx)
    print(f"[{peer}] closed after {time.monotonic()-t0:.3f}s rx={len(rx)} B sha256={hashlib.sha256(rx).hexdigest()} -> {rx_path}", flush=True)

def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--port", type=int, default=5401)
    ap.add_argument("--bind", default="0.0.0.0")
    ap.add_argument("--outdir", default=".")
    ap.add_argument("--delay", type=float, default=3.0)
    ap.add_argument("--repeat", type=int, default=4)
    a = ap.parse_args(argv)
    s = socket.socket(); s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    s.bind((a.bind, a.port)); s.listen(1)
    print(f"listening on {a.bind}:{a.port}", flush=True)
    while True:
        c, peer = s.accept()
        print(f"[{peer[0]}:{peer[1]}] connected", flush=True)
        handle(c, f"{peer[0]}:{peer[1]}", a.outdir, a.delay, a.repeat)

if __name__ == "__main__":
    main()
