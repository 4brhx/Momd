#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Original 10 s soundtrack for the reel (loops seamlessly).

144 BPM, 24 beats; one drawing change per beat in the main section.
Intro (beats 0-7): drone + oud-like plucks in maqam Hijaz on D, following the
"eye" looking around. Drop (beat 8): impact on the first photo flash.
Beats 10-21: four-on-the-floor + darbuka teks + bass + oud riff; a metal
"iron" hit on the close-up of card 3, a bell when the full-red lattice
appears, whips on the punch-ins, shutter clicks on the photo flashes.
Beat 22: zoom-out sweep; beat 23: riser back into the start.
The cue points below follow Reel.BLOCKS in make_reel.py.

The score is rendered twice and the second pass is kept, so reverb tails from
the end wrap into the beginning: the file loops without a seam.

usage: python3 make_audio.py OUT.wav
"""
import math
import sys

import numpy as np
from scipy import signal

SR = 48000
BPM = 144.0
BEAT = 60.0 / BPM          # 0.41667 s  (= 10 frames @ 24 fps)
N_BEATS = 24
LOOP = N_BEATS * BEAT      # 10.0 s
rng = np.random.default_rng(20261203)

# D Hijaz
NOTE = {
    'D2': 73.42, 'Eb2': 77.78, 'F#2': 92.50, 'G2': 98.00, 'A2': 110.00, 'C3': 130.81,
    'D3': 146.83, 'Eb3': 155.56, 'F#3': 185.00, 'G3': 196.00, 'A3': 220.00,
    'Bb3': 233.08, 'C4': 261.63,
    'D4': 293.66, 'Eb4': 311.13, 'F#4': 369.99, 'G4': 392.00, 'A4': 440.00,
    'Bb4': 466.16, 'C5': 523.25, 'D5': 587.33, 'A5': 880.00,
}


# ----------------------------------------------------------------------------
def env_exp(n, tau, attack=0.002):
    t = np.arange(n) / SR
    e = np.exp(-t / tau)
    a = int(attack * SR)
    if a > 1:
        e[:a] *= np.linspace(0, 1, a)
    return e


def bandpass(x, lo, hi, order=2):
    sos = signal.butter(order, [lo, hi], btype='band', fs=SR, output='sos')
    return signal.sosfilt(sos, x)


def highpass(x, f, order=2):
    sos = signal.butter(order, f, btype='high', fs=SR, output='sos')
    return signal.sosfilt(sos, x)


def lowpass(x, f, order=2):
    sos = signal.butter(order, f, btype='low', fs=SR, output='sos')
    return signal.sosfilt(sos, x)


def peak_eq(x, f, q, gain_db):
    A = 10 ** (gain_db / 40)
    w0 = 2 * math.pi * f / SR
    al = math.sin(w0) / (2 * q)
    b = [1 + al * A, -2 * math.cos(w0), 1 - al * A]
    a = [1 + al / A, -2 * math.cos(w0), 1 - al / A]
    return signal.lfilter(b, a, x)


# ----- instruments -------------------------------------------------------------
def pluck(freq, dur=1.2, bright=0.55, decay=0.996):
    """Karplus-Strong string with an oud-ish body."""
    n = int(dur * SR)
    N = max(2, int(round(SR / freq)))
    y = np.zeros(n + N + 1)
    burst = rng.uniform(-1, 1, N)
    burst = lowpass(burst, 1200 + 5000 * bright, 1)
    pick = int(N * 0.18)                     # pluck position comb
    burst = burst - np.roll(burst, pick) * 0.6
    y[1:N + 1] = burst
    i = N + 1
    while i < n + N + 1:
        j = min(i + N, n + N + 1)
        L = j - i
        y[i:j] = decay * 0.5 * (y[i - N:i - N + L] + y[i - N - 1:i - N - 1 + L])
        i = j
    out = y[N + 1:N + 1 + n]
    out = peak_eq(out, 260, 1.2, 5)
    out = peak_eq(out, 1900, 2.0, 3)
    out *= env_exp(n, dur * 0.45, 0.001)
    return out / (np.abs(out).max() + 1e-9)


def kick(dur=0.45, f0=150, f1=46):
    n = int(dur * SR)
    t = np.arange(n) / SR
    f = f1 + (f0 - f1) * np.exp(-t / 0.035)
    ph = 2 * np.pi * np.cumsum(f) / SR
    x = np.sin(ph) * env_exp(n, 0.16, 0.001)
    click = rng.standard_normal(n) * env_exp(n, 0.003, 0.0)
    x = x + 0.25 * highpass(click, 1500)
    return np.tanh(1.6 * x) / np.tanh(1.6)


def dum(dur=0.35):
    n = int(dur * SR)
    t = np.arange(n) / SR
    f = 82 + 60 * np.exp(-t / 0.03)
    x = np.sin(2 * np.pi * np.cumsum(f) / SR) * env_exp(n, 0.12, 0.002)
    x += 0.15 * bandpass(rng.standard_normal(n), 120, 700) * env_exp(n, 0.03)
    return x


def tek(dur=0.12, bright=1.0):
    n = int(dur * SR)
    x = bandpass(rng.standard_normal(n), 2500 * bright, 7500, 2) * env_exp(n, 0.018, 0.0005)
    t = np.arange(n) / SR
    x += 0.35 * np.sin(2 * np.pi * 980 * bright * t) * env_exp(n, 0.012, 0.0005)
    return x / (np.abs(x).max() + 1e-9)


def clap(dur=0.35):
    n = int(dur * SR)
    x = np.zeros(n)
    for d in (0.0, 0.009, 0.019, 0.03):
        k = int(d * SR)
        m = n - k
        x[k:] += bandpass(rng.standard_normal(m), 900, 3200) * env_exp(m, 0.012 if d < 0.03 else 0.09, 0.0005)
    return x / (np.abs(x).max() + 1e-9)


def hat(dur=0.06, open_=False):
    n = int((0.22 if open_ else dur) * SR)
    x = highpass(rng.standard_normal(n), 7000, 2) * env_exp(n, 0.07 if open_ else 0.014, 0.0005)
    return x / (np.abs(x).max() + 1e-9)


def bass(freq, dur):
    n = int(dur * SR)
    t = np.arange(n) / SR
    x = np.sin(2 * np.pi * freq * t) + 0.25 * np.sin(2 * np.pi * 2 * freq * t)
    e = np.minimum(1, t / 0.006) * np.exp(-t / (dur * 0.7))
    rel = int(0.02 * SR)
    e[-rel:] *= np.linspace(1, 0, rel)
    return np.tanh(2.2 * x * e) * 0.8


def clang(f0=420.0, dur=2.2):
    """Struck iron bar: inharmonic partials of a free-free beam."""
    n = int(dur * SR)
    t = np.arange(n) / SR
    x = np.zeros(n)
    for r, a, tau in ((1.0, 1.0, 0.9), (2.756, 0.65, 0.6), (5.404, 0.45, 0.35), (8.933, 0.3, 0.22),
                      (13.34, 0.18, 0.14)):
        x += a * np.sin(2 * np.pi * f0 * r * t + rng.uniform(0, 6.28)) * np.exp(-t / tau)
    x += 0.5 * highpass(rng.standard_normal(n), 3000) * env_exp(n, 0.01, 0.0)
    return x / (np.abs(x).max() + 1e-9)


def bell(f0=880.0, dur=2.0):
    n = int(dur * SR)
    t = np.arange(n) / SR
    x = np.zeros(n)
    for r, a, tau in ((1.0, 1.0, 1.1), (2.0, 0.5, 0.7), (3.01, 0.3, 0.45), (4.2, 0.18, 0.3)):
        x += a * np.sin(2 * np.pi * f0 * r * t) * np.exp(-t / tau)
    x *= np.minimum(1, t / 0.003)
    return x / (np.abs(x).max() + 1e-9)


def whoosh(dur, f_from, f_to, rise=True):
    n = int(dur * SR)
    t = np.linspace(0, 1, n)
    noise = rng.standard_normal(n)
    out = np.zeros(n)
    blk = 1024
    for i in range(0, n, blk):
        tt = t[min(i + blk // 2, n - 1)]
        fc = f_from * (f_to / f_from) ** tt
        lo, hi = max(40, fc * 0.6), min(SR / 2 - 100, fc * 1.6)
        seg = noise[max(0, i - 2048):i + blk]
        y = bandpass(seg, lo, hi, 2)
        out[i:i + blk] = y[-len(out[i:i + blk]):]
    env = t ** 2.2 if rise else (1 - t) ** 1.8 * np.minimum(1, t / 0.03)
    return out * env / (np.abs(out).max() + 1e-9)


def sweep(dur, f0, f1, shape=2.0):
    n = int(dur * SR)
    t = np.linspace(0, 1, n)
    f = f0 * (f1 / f0) ** (t ** shape)
    x = np.sin(2 * np.pi * np.cumsum(f) / SR)
    return x * np.sin(np.pi * t) ** 0.7


def drone(dur):
    n = int(dur * SR)
    t = np.arange(n) / SR
    x = np.zeros(n)
    for f, a in ((NOTE['D2'], 1.0), (NOTE['A2'], 0.5), (NOTE['D3'], 0.3), (NOTE['A3'] * 1.003, 0.12)):
        x += a * (np.sin(2 * np.pi * f * t) + 0.3 * np.sin(4 * np.pi * f * t + 1))
    x *= 1 + 0.15 * np.sin(2 * np.pi * 0.6 * t)
    x = lowpass(x, 900)
    return x / (np.abs(x).max() + 1e-9)


def shutter():
    n = int(0.09 * SR)
    x = np.zeros(n)
    for d, a in ((0.0, 1.0), (0.045, 0.7)):
        k = int(d * SR)
        m = n - k
        x[k:] += a * bandpass(rng.standard_normal(m), 1800, 6000) * env_exp(m, 0.004, 0.0)
    return x


# ----- mixing -------------------------------------------------------------------
class Bus:
    def __init__(self, total):
        self.L = np.zeros(total)
        self.R = np.zeros(total)

    def add(self, x, t, gain=1.0, pan=0.0):
        i = int(round(t * SR))
        if i >= len(self.L):
            return
        x = x[:len(self.L) - i]
        gl = gain * math.cos((pan + 1) * math.pi / 4) * math.sqrt(2)
        gr = gain * math.sin((pan + 1) * math.pi / 4) * math.sqrt(2)
        if i < 0:
            x = x[-i:]
            i = 0
        self.L[i:i + len(x)] += x * gl
        self.R[i:i + len(x)] += x * gr


def reverb_ir(seconds=1.6, decay=0.45):
    n = int(seconds * SR)
    t = np.arange(n) / SR
    irs = []
    for _ in range(2):
        ir = rng.standard_normal(n) * np.exp(-t / decay)
        ir = lowpass(ir, 6000)
        ir[:int(0.012 * SR)] = 0
        irs.append(ir / np.sqrt((ir ** 2).sum()))
    return irs


def b(x):
    """beat index -> seconds"""
    return x * BEAT


def score(dry, wet, side, off):
    """Schedule one loop starting at time `off`."""
    # ---------------- intro: the eye ----------------
    dry.add(drone(b(8) + 0.4) * np.minimum(1, np.arange(int((b(8) + 0.4) * SR)) / (0.8 * SR)), off, 0.16)
    dry.add(whoosh(1.0, 6000, 300, rise=False), off, 0.22)
    dry.add(kick(0.6, 110, 40), off, 0.35)
    motif = [(0.0, 'D4'), (1.0, 'Eb4'), (1.5, 'F#4'), (2.0, 'G4'), (2.5, 'F#4'), (3.0, 'A4'), (3.5, 'Bb4'),
             (4.5, 'A4'), (5.0, 'G4'), (5.5, 'F#4'), (6.0, 'Eb4'), (6.5, 'D4'), (7.0, 'D3')]
    for bt, nt in motif:
        p = pluck(NOTE[nt], 1.4, 0.5)
        g = 0.58 if nt != 'D3' else 0.62
        dry.add(p, off + b(bt), g, -0.15)
        wet.add(p, off + b(bt), g * 0.5, -0.15)
    for k in range(16):                      # soft 8th ticks (pencil taps)
        dry.add(tek(0.05, 1.4), off + b(k * 0.5), 0.05 if k % 2 else 0.08, 0.3)
    # blink (beat 4): soft double tick
    dry.add(tek(0.08, 0.7), off + b(4.0), 0.18, 0.0)
    dry.add(tek(0.08, 0.8), off + b(4.25), 0.12, 0.0)
    # riser into the drop (beat 7)
    dry.add(whoosh(b(1), 400, 9000, rise=True), off + b(7), 0.30)
    dry.add(sweep(b(1), 220, 880, 1.5), off + b(7), 0.08)

    # ---------------- drop: first card's photo flash (beat 8) ----------------
    dry.add(kick(0.9, 170, 38), off + b(8), 0.95)
    side.append(off + b(8))
    crash = highpass(rng.standard_normal(int(1.6 * SR)), 3500) * env_exp(int(1.6 * SR), 0.45, 0.001)
    dry.add(crash, off + b(8), 0.16, 0.0)
    wet.add(crash, off + b(8), 0.10)
    dry.add(bass(NOTE['D2'], b(2) - 0.02), off + b(8), 0.55)
    tp = pluck(NOTE['D3'], 2.0, 0.7)
    dry.add(tp, off + b(8), 0.45, -0.1)
    wet.add(tp, off + b(8), 0.3)
    for k in (8.5, 9.0, 9.5, 9.75):
        dry.add(tek(0.12), off + b(k), 0.32, 0.35)
    dry.add(clap(), off + b(9), 0.5, 0.0)
    wet.add(clap(), off + b(9), 0.25)

    # ---------------- groove (beats 10-21) ----------------
    riff = ['D4', 'F#4', 'G4', 'A4', 'Bb4', 'A4', 'G4', 'F#4',
            'G4', 'F#4', 'Eb4', 'D4', 'Eb4', 'F#4', 'D4', None]
    bass_line = ['D2', 'D2', 'D2', 'Eb2', 'D2', 'D2', 'F#2', 'Eb2', 'D2', 'D2', 'D2', 'Eb2']
    for i, bt in enumerate(range(10, 22)):
        t0 = off + b(bt)
        dry.add(kick(), t0, 0.85)
        side.append(t0)
        dry.add(dum(), t0, 0.35)
        if bt % 2 == 1:
            c = clap()
            dry.add(c, t0, 0.48, 0.05)
            wet.add(c, t0, 0.22)
        dry.add(bass(NOTE[bass_line[i]], b(0.5) - 0.02), t0, 0.5)
        dry.add(bass(NOTE[bass_line[i]] * (2 if i % 4 == 3 else 1), b(0.25)), t0 + b(0.75), 0.32)
        for s16 in range(4):
            acc = 0.13 if s16 == 2 else 0.06
            dry.add(hat(open_=(s16 == 2 and i % 4 == 3)), t0 + b(s16 * 0.25), acc, 0.45)
        dry.add(tek(), t0 + b(0.5), 0.3, -0.35)
        if i % 2 == 0:
            dry.add(tek(0.1, 1.2), t0 + b(0.75), 0.16, -0.35)
        for h in range(2):
            nt = riff[(i * 2 + h) % 16]
            if nt:
                p = pluck(NOTE[nt], 0.7, 0.65, 0.993)
                dry.add(p, t0 + b(h * 0.5), 0.26, -0.2)
                wet.add(p, t0 + b(h * 0.5), 0.12)
    # photo flashes = shutter clicks on block starts
    for bt in (8, 10, 11, 13, 14, 16, 17, 19, 20, 21):
        dry.add(shutter(), off + b(bt) + 0.004, 0.14, 0.5)
    # iron hit on the close-up of card 3 (drawing 62)
    c = clang(415.0, 2.4)
    dry.add(c, off + 62 / 12.0, 0.34, 0.15)
    wet.add(c, off + 62 / 12.0, 0.25)
    # bells when the white lattice appears on full red (drawing 87)
    bl = bell(NOTE['A5'], 2.0)
    dry.add(bl, off + 87 / 12.0, 0.22, -0.2)
    wet.add(bl, off + 87 / 12.0, 0.22)
    dry.add(bell(NOTE['D5'], 1.6), off + 87 / 12.0 + b(0.5), 0.12, 0.2)
    # punch-in whips
    for u in (45, 62, 78, 91, 102):
        dry.add(whoosh(0.16, 1500, 7000, rise=True), off + u / 12.0 - 0.14, 0.2, 0.0)

    # ---------------- outro ----------------
    dry.add(kick(0.6, 150, 40), off + b(22), 0.7)
    side.append(off + b(22))
    dry.add(sweep(b(1), 900, 90, 0.8), off + b(22), 0.16)
    dry.add(whoosh(b(1), 5000, 200, rise=False), off + b(22), 0.18)
    p = pluck(NOTE['A3'], 1.0, 0.4)
    dry.add(p, off + b(22), 0.3)
    wet.add(p, off + b(22), 0.25)
    dry.add(whoosh(b(1), 300, 10000, rise=True), off + b(23), 0.36)
    dry.add(sweep(b(1), 180, 1200, 1.8), off + b(23), 0.09)
    for k in range(4):
        dry.add(tek(0.08, 1.0 + 0.1 * k), off + b(23 + k * 0.25), 0.12 + 0.05 * k, 0.2)


def main():
    out_path = sys.argv[1]
    total = int(round(2 * LOOP * SR)) + SR * 3
    dry, wet = Bus(total), Bus(total)
    side = []
    for loop in range(2):
        score(dry, wet, side, loop * LOOP)
    irL, irR = reverb_ir()
    wl = signal.fftconvolve(wet.L, irL)[:total]
    wr = signal.fftconvolve(wet.R, irR)[:total]
    L = dry.L + 0.9 * wl
    R = dry.R + 0.9 * wr
    # gentle ducking of everything but the kick on each kick (pump)
    duck = np.ones(total)
    for t in side:
        i = int(t * SR)
        n = int(0.18 * SR)
        if i < total:
            m = min(n, total - i)
            duck[i:i + m] = np.minimum(duck[i:i + m], 1 - 0.25 * np.exp(-np.arange(m) / (0.06 * SR)))
    L *= duck
    R *= duck
    # keep the second pass: tails of the end wrap into the start
    a, b_ = int(round(LOOP * SR)), int(round(2 * LOOP * SR))
    L, R = L[a:b_], R[a:b_]
    x = np.stack([L, R], 1)
    x = highpass(x.T, 28, 2).T
    peak = np.abs(x).max()
    x = x / peak * 1.4
    x = np.tanh(x) / np.tanh(1.4) * 0.89          # soft limit, peak ~ -1 dBFS
    pcm = (x * 32767).astype(np.int16)
    import wave
    with wave.open(out_path, 'wb') as w:
        w.setnchannels(2)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes(pcm.tobytes())
    print('wrote', out_path, pcm.shape[0] / SR, 's')


if __name__ == '__main__':
    main()
