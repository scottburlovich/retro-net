#!/usr/bin/env python3
"""Stdlib-only look at a modem-sound WAV: per frame RMS, top spectral peaks and share of energy above 3.6 kHz.
Usage: analyze.py file.wav [frame_ms=100]   (T3b-02: out-of-band share should be ~0 after the line band-pass)"""
import cmath, math, struct, sys, wave

def fft(x):
    n = len(x)
    if n == 1: return x
    e, o = fft(x[0::2]), fft(x[1::2])
    t = [cmath.exp(-2j * math.pi * k / n) * o[k] for k in range(n // 2)]
    return [e[k] + t[k] for k in range(n // 2)] + [e[k] - t[k] for k in range(n // 2)]

def main(path, frame_ms=100):
    w = wave.open(path); rate = w.getframerate(); raw = w.readframes(w.getnframes())
    s = struct.unpack(f"<{len(raw)//2}h", raw); N = 2048
    win = [0.5 - 0.5 * math.cos(2 * math.pi * i / N) for i in range(N)]
    step = int(rate * frame_ms / 1000); total_hi = total = 0.0
    for start in range(0, len(s) - N, step):
        x = s[start:start + N]; rms = math.sqrt(sum(v * v for v in x) / N)
        if rms < 50: print(f"{start*1000//rate:6d} ms  quiet"); continue
        mag = [abs(c) ** 2 for c in fft([x[i] * win[i] for i in range(N)])[:N // 2]]
        hz = lambda k: k * rate / N
        hi = sum(m for k, m in enumerate(mag) if hz(k) > 3600); lo = sum(m for k, m in enumerate(mag) if hz(k) < 250)
        tot = sum(mag) or 1; total_hi += hi; total += tot
        peaks = sorted(range(2, N // 2 - 1), key=lambda k: -mag[k])
        top = []
        for k in peaks:
            if all(abs(k - p) > 3 for p in top): top.append(k)
            if len(top) == 3: break
        flat = math.exp(sum(math.log(m + 1e-9) for m in mag[10:300]) / 290) / (sum(mag[10:300]) / 290 + 1e-9)
        print(f"{start*1000//rate:6d} ms  rms {rms:6.0f}  >3.6k {100*hi/tot:5.1f}%  <250 {100*lo/tot:4.1f}%  flat {flat:4.2f}  peaks "
              + " ".join(f"{hz(k):5.0f}" for k in top))
    print(f"TOTAL out-of-band (>3.6 kHz) energy: {100*total_hi/(total or 1):.2f}%")

if __name__ == "__main__":
    main(sys.argv[1], int(sys.argv[2]) if len(sys.argv) > 2 else 100)
