"""Sound design for the IB Store reel.

Synthesises every effect from scratch (noise / sine / filters, no samples),
places them at the cue times exported by the timeline (window.__sfx) and mixes
them under the original voice-over.

usage: python sfx.py <voice.wav> <cues.json> <out.wav> [duration_seconds] [sfx_bus_db]
"""
import json
import sys

import numpy as np
from scipy import signal

SR = 48000
RNG = np.random.default_rng(20261129)


# ----------------------------------------------------------------- helpers
def tt(dur):
    return np.arange(int(dur * SR)) / SR


def noise(n):
    return RNG.standard_normal(n)


def sos_filter(x, kind, f, order=2):
    sos = signal.butter(order, f, btype=kind, fs=SR, output="sos")
    return signal.sosfilt(sos, x)


def sweep_bp(x, f_start, f_end, q=1.6, block=256):
    """Band-pass whose centre glides exponentially from f_start to f_end."""
    n = len(x)
    out = np.zeros(n)
    zi = None
    for i in range(0, n, block):
        p = i / max(1, n - 1)
        c = f_start * (f_end / f_start) ** p
        lo, hi = max(30.0, c / q), min(c * q, SR * 0.45)
        sos = signal.butter(2, [lo, hi], btype="band", fs=SR, output="sos")
        if zi is None:
            zi = np.zeros((sos.shape[0], 2))
        y, zi = signal.sosfilt(sos, x[i:i + block], zi=zi)
        out[i:i + block] = y
    return out


def stereo(x, pan=0.0):
    pan = np.broadcast_to(pan, x.shape)
    return np.stack([x * np.sqrt((1 - pan) / 2), x * np.sqrt((1 + pan) / 2)], 1)


def peak_norm(x, db):
    m = np.max(np.abs(x)) + 1e-12
    return x / m * 10 ** (db / 20)


def chirp(f, dur):
    """sine whose instantaneous frequency follows array f"""
    return np.sin(2 * np.pi * np.cumsum(f) / SR)


# ------------------------------------------------------------------ sounds
def whoosh(dur=0.46, up=True):
    t = tt(dur)
    x = sweep_bp(noise(len(t)), *(350, 4200) if up else (4200, 350))
    p = 0.6 * dur
    env = np.where(t < p, (t / p) ** 2.4, np.exp(-(t - p) / (dur * 0.13)))
    pan = np.linspace(-0.55, 0.55, len(t)) * (1 if up else -1)
    return stereo(x * env, pan)


def swell(dur=0.9):
    t = tt(dur)
    x = sos_filter(noise(len(t)), "band", [600, 6000])
    env = np.sin(np.pi * t / dur) ** 2 * np.exp(-t / 0.5)
    return stereo(x * env)


def pop(f0=1150, f1=520, dur=0.11):
    t = tt(dur)
    f = f1 + (f0 - f1) * np.exp(-t / 0.012)
    x = chirp(f, dur) * np.exp(-t / 0.024)
    click = sos_filter(noise(len(t)), "band", [2500, 9000]) * np.exp(-t / 0.0022) * 0.35
    return stereo(x + click)


def tick(dur=0.03, f=2600):
    t = tt(dur)
    x = np.sin(2 * np.pi * f * t) * np.exp(-t / 0.005) + sos_filter(noise(len(t)), "high", 3500) * np.exp(-t / 0.002) * 0.6
    return stereo(x)


def key(dur=0.035):
    t = tt(dur)
    x = sos_filter(noise(len(t)), "band", [1800, 7000]) * np.exp(-t / 0.004)
    x += np.sin(2 * np.pi * 1700 * t) * np.exp(-t / 0.006) * 0.3
    return stereo(x, (RNG.random() - 0.5) * 0.4)


def tap(dur=0.16):
    t = tt(dur)
    f = 110 + 90 * np.exp(-t / 0.02)
    x = chirp(f, dur) * np.exp(-t / 0.045)
    x += sos_filter(noise(len(t)), "low", 2500) * np.exp(-t / 0.006) * 0.5
    return stereo(x)


def impact(dur=1.4):
    t = tt(dur)
    f = 36 + 64 * np.exp(-t / 0.06)
    boom = chirp(f, dur) * np.exp(-t / 0.38)
    body = sos_filter(noise(len(t)), "low", 900) * np.exp(-t / 0.07) * 0.55
    snap = sos_filter(noise(len(t)), "high", 3000) * np.exp(-t / 0.012) * 0.22
    x = np.tanh(1.6 * (boom + body + snap)) / np.tanh(1.6)
    return stereo(x)


def riser(dur=0.32):
    t = tt(dur)
    x = sweep_bp(noise(len(t)), 400, 6500, q=1.4) * (t / dur) ** 2.2
    x += chirp(300 + 900 * (t / dur) ** 2, dur) * (t / dur) ** 3 * 0.18
    return stereo(x)


def bell(f, dur=1.3, tau=0.42):
    t = tt(dur)
    parts = [(1.0, 1.0, tau), (2.0, 0.32, tau * 0.55), (3.01, 0.14, tau * 0.35), (4.2, 0.07, tau * 0.25)]
    x = sum(a * np.sin(2 * np.pi * f * k * t) * np.exp(-t / tt_) for k, a, tt_ in parts)
    return x * (1 - np.exp(-t / 0.002))


def ding(dur=1.3):
    a, b = bell(1046.5, dur), bell(1568.0, dur)
    off = int(0.075 * SR)
    x = a.copy()
    x[off:] += b[:len(x) - off] * 0.9
    return stereo(x)


def msg(dur=0.16):
    t = tt(dur)
    x = chirp(620 + 900 * (t / dur), dur) * np.sin(np.pi * t / dur) ** 0.6 * np.exp(-t / 0.08)
    return stereo(x)


def msgin(dur=0.36):
    a = bell(880, dur, 0.08)
    b = bell(1318.5, dur, 0.1)
    off = int(0.085 * SR)
    x = a.copy()
    x[off:] += b[:len(x) - off]
    return stereo(x)


def charge(dur=0.58):
    t = tt(dur)
    f = 240 * (4.0 ** (t / dur))
    x = chirp(f * (1 + 0.012 * np.sin(2 * np.pi * 18 * t)), dur) * (0.3 + 0.7 * t / dur)
    x += sweep_bp(noise(len(t)), 500, 5000) * (t / dur) ** 2 * 0.6
    x *= np.minimum(1, (dur - t) / 0.02)
    return stereo(x)


def count(dur=0.8):
    """ticks that follow an ease-out counter (dense first, then slowing)"""
    out = np.zeros((int(dur * SR), 2))
    for k in range(1, 15):
        p = 1 - (1 - k / 14) ** (1 / 3)        # invert easeOut3
        i = int(p * 0.75 * SR)
        s = tick(0.03, 2300 + 40 * k)
        out[i:i + len(s)] += s[:len(out) - i] * (0.9 - k * 0.03)
    return out


def glitch(dur=0.44):
    """short bit-crushed digital bursts (noise / square blips), decaying"""
    n = int(dur * SR)
    out = np.zeros(n)
    g = np.random.default_rng(5)
    t0 = 0.0
    while t0 < dur - 0.03:
        L = g.uniform(0.018, 0.05)
        i, m = int(t0 * SR), int(L * SR)
        if g.random() < 0.6:
            seg = noise(m)
        else:
            seg = np.sign(np.sin(2 * np.pi * g.uniform(300, 1800) * np.arange(m) / SR))
        hold = int(g.integers(4, 18))
        seg = np.repeat(seg[::hold], hold)[:m]
        seg = np.round(seg * 6) / 6
        k = min(len(seg), n - i)                      # last burst may run past the end
        out[i:i + k] += seg[:k] * (1 - t0 / dur) * g.uniform(0.5, 1.0)
        t0 += L + g.uniform(0.0, 0.03)
    return stereo(sos_filter(out, "band", [300, 9000]))


def sting(dur=3.2):
    t = tt(dur)
    chord = [220.0, 277.18, 329.63, 415.30, 493.88, 659.26]          # A maj9 voicing
    L = np.zeros_like(t)
    R = np.zeros_like(t)
    for i, f in enumerate(chord):
        det = 2 ** (3 / 1200)                                          # +-3 cents chorus
        env = (1 - np.exp(-t / 0.03)) * np.exp(-t / (1.5 - i * 0.12))
        L += np.sin(2 * np.pi * f / det * t + i) * env / len(chord)
        R += np.sin(2 * np.pi * f * det * t + 2 * i) * env / len(chord)
    air = sos_filter(noise(len(t)), "band", [5000, 12000]) * np.exp(-t / 0.5) * 0.05
    hit = impact(dur)[:, 0] * 0.3
    return np.stack([L + air + hit, R + air + hit], 1)


# peak level (dBFS) of each effect before the bus gain; tuned so that, measured
# over 400 ms, whooshes/pops sit ~12-16 dB under the voice and impacts ~6-10 dB.
SOUNDS = {"whoosh": (whoosh, -13), "swell": (swell, -24), "pop": (pop, -17), "tick": (tick, -26), "key": (key, -25),
          "tap": (tap, -20), "impact": (impact, -16), "riser": (riser, -27), "ding": (ding, -18), "msg": (msg, -17),
          "msgin": (msgin, -17), "charge": (charge, -19), "count": (count, -20), "sting": (sting, -13),
          "glitch": (glitch, -18)}


# --------------------------------------------------------------- reverb
def reverb(x, seconds=1.6, decay=0.42, wet=0.2):
    t = tt(seconds)
    ir = np.stack([noise(len(t)), noise(len(t))], 1) * np.exp(-t / decay)[:, None]
    ir = signal.sosfilt(signal.butter(2, 6000, "low", fs=SR, output="sos"), ir, axis=0)
    ir /= np.sqrt(np.sum(ir ** 2, axis=0, keepdims=True))
    tail = np.stack([signal.fftconvolve(x[:, c], ir[:, c])[:len(x)] for c in range(2)], 1)
    return x + tail * wet


# ------------------------------------------------------------------- main
def main():
    voice_path, cues_path, out_path = sys.argv[1:4]
    import wave
    with wave.open(voice_path) as w:
        sr_in, ch = w.getframerate(), w.getnchannels()
        v = np.frombuffer(w.readframes(w.getnframes()), dtype=np.int16).astype(np.float64) / 32768
    if ch > 1:
        v = v.reshape(-1, ch).mean(1)
    if sr_in != SR:
        g = np.gcd(SR, sr_in)
        v = signal.resample_poly(v, SR // g, sr_in // g)
    dur = float(sys.argv[4]) if len(sys.argv) > 4 else len(v) / SR
    n = int(dur * SR)
    voice = np.zeros((n, 2))
    m = min(n, len(v))
    voice[:m] = v[:m, None]

    bus = np.zeros((n + SR * 4, 2))
    cues = json.load(open(cues_path))
    for c in cues:
        fn, level = SOUNDS[c["type"]]
        s = peak_norm(fn(), level) * c.get("gain", 1.0)
        i = int(c["t"] * SR)
        bus[i:i + len(s)] += s
    bus = reverb(bus)[:n] * 10 ** ((float(sys.argv[5]) if len(sys.argv) > 5 else 0.0) / 20)
    mix = voice + bus
    # gentle safety: soft-clip anything above -1 dBFS (the loudness pass in ffmpeg does the rest)
    lim = 10 ** (-1 / 20)
    mix = np.where(np.abs(mix) > lim, np.sign(mix) * (lim + (1 - lim) * np.tanh((np.abs(mix) - lim) / (1 - lim))), mix)
    import wave as wv
    with wv.open(out_path, "wb") as w:
        w.setnchannels(2)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes((np.clip(mix, -1, 1) * 32767).astype("<i2").tobytes())
    print(f"mixed {len(cues)} cues over {dur:.2f}s -> {out_path}")


if __name__ == "__main__":
    main()
