#!/usr/bin/env python3
"""Talking-head reel: a phone clip of someone talking to the camera, cut and dressed in the brand.

What it does to the clip:
  cut     keeps only the CUTS below (false starts, fillers and pauses go), 30 fps
  filter  the person in clean black and white, the street behind them in the red / black / pink print
  motion  punch-ins on the cuts, drawings behind the person that land on the words, the key words as captions
  world   for the last two sentences the street is replaced by the brand's flat red, then white paper
  sound   voice denoised, evened out and lifted, a light beat ducked under it, the logo sting at the end

The clip itself (somebody's face) and the finished reel stay out of the repository: pass --video and --out.

  python3 make_talk_reel.py --video CLIP.mp4 --fonts DIR --work DIR --out REEL.mp4 --step prep     # frames + sound
  python3 make_talk_reel.py ... --step matte --rvm rvm_resnet50_fp32.torchscript   # person mattes (needs torch)
  python3 make_talk_reel.py ... --step voice --denoiser deep-filter            # DeepFilterNet binary
  python3 make_talk_reel.py ... --step layers,comp,mux
"""
import argparse
import glob
import json
import math
import multiprocessing as mp
import os
import subprocess
import sys
import wave

import cv2
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import build as B  # noqa: E402
from build import (chat_bubble, disc, ease_back, ease_io, ease_out, page, ramp, reveal_lines,  # noqa: E402
                   rrect, svg_layer, text_width)
from kadash import (BLACK, RED, WHITE, Blob, P, arc, cubic, dots_svg, join, make_harm, path_d,  # noqa: E402
                    pencil_arc, seg, spray, stamp_parts, star_polygon, wobble)

W, H, FPS = 1080, 1920, 30
T0, LAST_SRC = 7.0, 384                                  # the extracted frames start here (s in the clip)
CUTS = [(7.42, 99), (11.32, 102), (15.09, 51), (17.50, 74)]     # (start in the clip, frames kept)
STARTS = [sum(n for _, n in CUTS[:k]) for k in range(len(CUTS) + 1)]
NF = STARTS[-1]
LEN = NF / FPS
FLAT = (2, 3)                                  # shots with the person as a cut-out on flat colour
CTA = 'احجز موعدك'                             # on the link


def o(src):
    """Clip time -> reel time."""
    for k, (a, n) in enumerate(CUTS):
        if src < a + n / FPS + 1e-6:
            return STARTS[k] / FPS + max(0.0, src - a)
    return LEN


def shot(f):
    k = int(np.searchsorted(STARTS, f, side='right') - 1)
    return min(k, len(CUTS) - 1)


def src_index(f):
    k = shot(f)
    return min(LAST_SRC, int(round((CUTS[k][0] - T0) * FPS)) + int(f - STARTS[k]))


# captions: only the words that matter, each when it is said in the clip; the last number is when they leave
CAPS = [([('صاحب', 7.68), ('مشروع', 7.92)], 8.60),
        ([('Website', 8.84)], 9.22),
        ([('Dashboard', 9.26)], 10.30),
        ([('تحجز', 11.55), ('موعد', 11.77)], 12.40),
        ([('نتناقش', 12.65)], 13.48),
        ([('فكرتك', 14.17)], 14.72),
        ([('Website', 16.00), ('خاص', 16.34), ('بيك', 16.58)], 16.79),
        ([('اللينك', 18.58), ('بالبايو', 19.18)], 19.72)]
CAP_SIZE, CAP_Y = 68, [1262, 1262, 1122, 1235]          # on the chest, clear of the hands, per shot

# the red print / black-and-white filter
BLK, REDC, PINKC = np.array([7, 7, 11.0]), np.array([38, 29, 217.0]), np.array([207, 211, 245.0])


# ---------------------------------------------------------------------------
# where the person is, and the virtual camera
def track():
    p = os.path.join(A.work, 'track.npz')
    if os.path.exists(p):
        z = np.load(p)
        return z['cx'], z['top'], z['body']
    from scipy.ndimage import gaussian_filter1d
    cx, top, body = [], [], []
    for q in sorted(glob.glob(os.path.join(A.work, 'src', '*.jpg'))):
        q = os.path.join(A.work, 'alpha', os.path.basename(q)[:-4] + '.png')
        if not os.path.exists(q):              # not used in the reel
            cx, top, body = cx + cx[-1:], top + top[-1:], body + body[-1:]
            continue
        a = cv2.imread(q, 0) > 127
        y0 = np.nonzero(a.sum(1) > 20)[0][0]
        xs = np.nonzero(a[y0:y0 + 130])[1]
        cx.append(np.median(xs))
        top.append(y0)
        xs = np.nonzero(a[y0 + 380:y0 + 480])[1]
        body.append((np.percentile(xs, 4) + np.percentile(xs, 96)) / 2)
    cx, top, body = np.array(cx, float), np.array(top, float), np.array(body, float)
    # smooth inside each shot only, so the cuts stay hard
    scx, stop, sb = cx.copy(), top.copy(), body.copy()
    for s_, n in CUTS:
        i0 = int(round((s_ - T0) * FPS))
        sl = slice(i0, min(len(cx), i0 + n))
        sb[sl] = gaussian_filter1d(body[sl], 9, mode='nearest')
        scx[sl], stop[sl] = gaussian_filter1d(cx[sl], 5, mode='nearest'), gaussian_filter1d(top[sl], 7, mode='nearest')
    np.savez(p, cx=scx, top=stop, body=sb)
    return scx, stop, sb


def camera(f):
    """Affine of the clip on the reel: (scale, tx, ty); screen = scale * clip + t."""
    t, k, i = f / FPS, shot(f), src_index(f)
    cx, top = CX[i], TOP[i]
    u = t - STARTS[k] / FPS
    if k == 0:                              # street: snap back from a close-up, then a slow push
        z = 1.12 + 0.34 * (1 - ease_out(ramp(u, 0, 0.42))) + 0.05 * ramp(u, 0.4, 3.4)
    elif k == 1:
        z = 1.20 + 0.14 * (1 - ease_out(ramp(u, 0, 0.30))) + 0.05 * ramp(u, 0.3, 3.4)
    if k <= 1:
        s = 1.5 * z
        tx = np.clip(560 - cx * s, W - 720 * s, 0)
        ty = np.clip(430 - top * s, H - 1280 * s, 0)
        return s, float(tx), float(ty)
    # flat worlds: the cut-out, held steady by its head
    if k == 2:
        s, hx, hy = 1.52, 372, 520
        g = ease_out(ramp(u, 0, 0.4))
        s0, hx0, hy0 = LAST_B
        s, hx, hy = s0 + (s - s0) * g, hx0 + (hx - hx0) * g, hy0 + (hy - hy0) * g
        s *= 1 + 0.03 * ramp(u, 0.4, 1.7)
    else:
        g = ease_out(ramp(u, 0, 0.4))
        s, hx, hy = 1.52 + (1.42 - 1.52) * g, 372 + (540 - 372) * g, 520 + (742 - 520) * g
        q = ramp(t, CARD[0] - 0.06, CARD[0] + 0.24)       # out of the way of the profile
        hy += 1300 * q ** 2.0
    return s, float(hx - CX_RAW(i) * s), float(hy - top * s)


def CX_RAW(i):
    return CX[i]


def chest(f):
    s, tx, _ = camera(f)
    return BODY[src_index(f)] * s + tx


def head(f):
    s, tx, ty = camera(f)
    i = src_index(f)
    return CX[i] * s + tx, TOP[i] * s + ty, s


# ---------------------------------------------------------------------------
# drawings: local coordinates round (0, 0); each returns a list of
# dict(d=points, w=stroke width or 0, c=colour, f=fill or None, g=group, closed=bool)
def ln(p, g=0, w=8.0, c=BLACK, f=None, closed=False):
    return dict(d=np.asarray(p, float), w=w, c=c, f=f, g=g, closed=closed)


def wob(p, rng, closed=False, amp=0.9):
    return wobble(np.asarray(p, float), rng, amp, 70.0, closed=closed, step=3.0)


def art_browser(rng):
    a = [ln(wob(seg(P(-232, -112), P(232, -112)), rng), 0)]
    a += [ln(disc(x, -150, 10), 0, 0, f=RED if k == 0 else BLACK, closed=True) for k, x in enumerate((-196, -160, -124))]
    a += [ln(wob(rrect(-80, -170, 205, -130, 19), rng, True, 0.5), 0, 6, closed=True)]
    a += [ln(wob(seg(P(205, -62), P(48, -62)), rng), 1, 17), ln(wob(seg(P(205, -20), P(92, -20)), rng), 1, 17),
          ln(wob(rrect(92, 22, 208, 72, 24), rng, True, 0.5), 2, 0, f=RED, closed=True)]
    a += [ln(wob(rrect(-205, -78, 12, 74, 14), rng, True, 0.6), 3, closed=True),
          ln(wob([[-196, 58], [-138, -18], [-100, 28], [-66, -8], [2, 60]], rng, amp=0.6), 3),
          ln(disc(-40, -42, 15), 3, 0, f=RED, closed=True)]
    a += [ln(wob(rrect(x, 104, x + 120, 158, 12), rng, True, 0.5), 4 + k, 7, closed=True)
          for k, x in enumerate((88, -60, -208))]
    return a


def art_dash(rng, grow=1.0):
    a = [ln(wob(seg(P(-215, 158), P(215, 158)), rng), 0)]
    for k, h in enumerate((70, 112, 92, 150, 196)):
        x = -190 + 62 * k
        hh = max(4.0, h * ease_back(min(1.0, max(0.0, grow * 1.9 - 0.18 * k))) if grow < 1 else h)
        a.append(ln(wob(rrect(x, 158 - hh, x + 40, 158, min(8, hh / 2)), rng, True, 0.5), 0, 0,
                    f=RED if k == 4 else BLACK, closed=True))
    a += [ln(wob(seg(P(210, -142), P(70, -142)), rng), 2, 17), ln(wob(seg(P(210, -102), P(120, -102)), rng), 2, 12)]
    line = wob([[-205, -40], [-140, -84], [-84, -58], [-16, -128], [30, -150]], rng, amp=0.6)
    a += [ln(line, 3, 9, RED), ln(np.array([[2, -156], [32, -151], [22, -122]], float), 4, 9, RED)]
    return a


def art_calendar(rng):
    a = [ln(wob(seg(P(-188, -84), P(188, -84)), rng), 0, 9)]
    a += [ln(wob(seg(P(x, -196), P(x, -146)), rng), 0, 13) for x in (-92, 92)]
    a += [ln(wob(seg(P(62, -115), P(-62, -115)), rng), 0, 13)]
    n = 0
    for r in range(4):
        for c in range(5):
            x, y = 140 - 70 * c, -38 + 60 * r
            if (r, c) in ((3, 4), (3, 3)):
                continue
            a.append(ln(disc(x, y, 11), 1 + r, 0, f=BLACK, closed=True))
            n += 1
    b = Blob(0, 22, 50, 46, 2.0, 0.1, make_harm(rng, 0.05, 0.002))
    a.append(ln(b.outline(60), 6, 0, f=RED, closed=True))
    a.append(ln(wob([[22, 6], [-5, 38], [-24, 20]][::-1], rng, amp=0.4), 7, 11, WHITE))
    return a


def art_bulb(rng):
    c = P(0, -34)
    glass = join(seg(P(-34, 74), P(-40, 52)), arc(c, 92, 92, math.radians(116), math.radians(424), 80),
                 seg(P(40, 52), P(34, 74)))
    a = [ln(wob(glass, rng), 0, 9)]
    a += [ln(wob(seg(P(-34, 92), P(34, 92)), rng), 1, 10), ln(wob(seg(P(-26, 114), P(26, 114)), rng), 1, 10)]
    a += [ln(wob(star_polygon(0, -36, 50), rng, True, 0.4), 2, 0, f=RED, closed=True)]
    return a


# the site sketched on the red, then built (screen coordinates)
SITE = (540, 800, 452, 512, 6.5, 0.0)
SX0, SY0, SX1, SY1 = 96, 296, 984, 1306


def art_site(rng):
    """[(line, group)] of the big page the person stands in; groups come in one after the other."""
    a = [ln(wob(seg(P(SX0 + 44, 398), P(SX1 - 40, 398)), rng), 0, 9)]
    a += [ln(disc(x, 348, 13), 0, 0, f=RED if k == 0 else BLACK, closed=True) for k, x in enumerate((164, 206, 248))]
    a += [ln(wob(rrect(310, 322, 925, 374, 25), rng, True, 0.6), 0, 7, closed=True)]
    a += [ln(wob(seg(P(925, 478), P(610, 478)), rng), 1, 26), ln(wob(seg(P(925, 540), P(690, 540)), rng), 1, 26),
          ln(wob(seg(P(925, 604), P(640, 604)), rng), 2, 11), ln(wob(seg(P(925, 640), P(700, 640)), rng), 2, 11)]
    a += [ln(wob(rrect(694, 690, 930, 772, 40), rng, True, 0.7), 3, 0, f=RED, closed=True),
          ln(wob(seg(P(870, 731), P(754, 731)), rng, amp=0.5), 3, 13, WHITE)]
    a += [ln(wob(rrect(770, 850, 932, 1006, 18), rng, True, 0.7), 4, 9, closed=True),
          ln(wob([[782, 990], [826, 926], [858, 962], [884, 936], [922, 992]], rng, amp=0.5), 4, 8),
          ln(disc(886, 892, 13), 4, 0, f=RED, closed=True)]
    a += [ln(wob(rrect(770, 1040, 932, 1196, 18), rng, True, 0.7), 5, 9, closed=True),
          ln(wob(star_polygon(851, 1118, 46), rng, True, 0.4), 5, 0, f=RED, closed=True)]
    return a


def svg_lines(items, times=None, t=0.0, pop=True, dur=0.22, reveal=None):
    """Items as SVG; groups pop in at times[g] (or all shown), reveal = fraction drawn."""
    out = []
    for q in items:
        d, k = q['d'], 1.0
        if times is not None:
            tg = times[min(q['g'], len(times) - 1)]
            p = ramp(t, tg, tg + dur)
            if p <= 0:
                continue
            if q['f'] is None and not q['closed']:
                r = reveal_lines([d], ease_out(p))
                if not r:
                    continue
                d = r[0]
            else:
                k = ease_back(p) if pop else 1.0
        c = d.mean(0)
        if k != 1.0:
            d = c + (d - c) * k
        st = (f'stroke="{q["c"]}" stroke-width="{q["w"]:.1f}" stroke-linecap="round" stroke-linejoin="round"'
              if q['w'] else 'stroke="none"')
        out.append(f'<path d="{path_d(d, q["closed"])}" fill="{q["f"] or "none"}" {st}/>')
    return ''.join(out)


def group(inner, cx, cy, k=1.0, rot=0.0):
    return f'<g transform="translate({cx:.1f} {cy:.1f}) rotate({rot:.2f}) scale({k:.4f})">{inner}</g>' if k > 0.01 else ''


# ---------------------------------------------------------------------------
# the white paper shape that travels from drawing to drawing behind the person
BROWSER = (748, 566, 300, 236, 5.0, 0.02)
DASH = (312, 566, 290, 240, 5.0, -0.02)
CAL = (272, 540, 236, 246, 5.0, -0.03)
TALK = (766, 520, 262, 160, 3.4, 0.02)
BULB = (270, 520, 186, 186, 2.0, 0.0)
MOVES = [(o(8.42), o(8.76), 'SUN', BROWSER), (o(9.14), o(9.46), BROWSER, DASH),
         (o(11.32), o(11.62), DASH, CAL), (o(12.36), o(12.70), CAL, TALK), (o(13.56), o(13.88), TALK, BULB)]
ARTS = [('browser', o(8.70), o(9.12)), ('dash', o(9.40), o(11.30)), ('cal', o(11.56), o(12.34)),
        ('talk', o(12.62), o(13.52)), ('bulb', o(13.82), o(15.16))]
SCALE = dict(browser=1.14, dash=1.12, cal=1.10, talk=1.1)
FLOOD = (o(14.36), o(14.70))                   # "your idea": the bulb warms the street
SITE_IN = o(15.98)                             # "Website": the sketch becomes a page
WIDE = (o(16.72), o(16.72) + 0.28)             # the page fills the screen
LOGO = o(17.66)
CARD = (o(18.06), o(18.42))                    # the logo becomes the profile picture
LINK = o(18.56)
TAP = o(19.22)


def sun(f):
    x, y, s = head(f)
    return (x, y + 150 * s / 1.7, 318, 306, 2.0, 0.0)


def lerp_shape(a, b, p):
    g = ease_io(p)
    q = [u + (v - u) * g for u, v in zip(a, b)]
    m = math.sin(math.pi * p)                  # stretch along the way
    d = np.array([b[0] - a[0], b[1] - a[1]], float)
    n = np.linalg.norm(d) + 1e-6
    q[2] *= 1 + 0.22 * m * abs(d[0]) / n
    q[3] *= 1 - 0.22 * m * abs(d[0]) / n
    return q


def paper_shape(f):
    t = f / FPS
    pop = ease_back(ramp(t, -0.10, 0.24), 1.4)
    cur = sun(f)
    if t < MOVES[0][0]:
        c = list(cur)
        c[2] *= max(0.0, pop)
        c[3] *= max(0.0, pop)
        return c
    for a, b, s0, s1 in MOVES:
        if t >= a:
            cur = lerp_shape(sun(f) if s0 == 'SUN' else s0, s1, ramp(t, a, b))
    return cur


def layer_back(f, st):
    """Everything behind the person (transparent where the street shows)."""
    t, k = f / FPS, shot(f)
    v = (f // 3) % 3
    harm, art = st[v]['harm'], st[v]['art']
    out = ''
    if k <= 1:
        shp = paper_shape(f)
        if t >= FLOOD[0] and A.street == 'print':     # the red runs out of the bulb
            r = 60 + 1900 * ease_io(ramp(t, *FLOOD)) ** 1.15
            out += f'<path d="{path_d(Blob(shp[0], shp[1], r, r, 2.0, 0.0, harm).outline(), True)}" fill="{RED}"/>'
        if shp[2] > 8:
            bl = Blob(*shp[:6], harm)
            rng = np.random.default_rng(40 + v)
            m = spray(rng, bl, math.radians(205), 90, 0.30, 26, 1.7) + spray(rng, bl, math.radians(20), 60, 0.25, 22, 1.7)
            out += dots_svg(m, BLACK)
            out += f'<path d="{path_d(bl.outline(), True)}" fill="{WHITE}"/>'
            if t < MOVES[0][0]:
                for a0, sp, mu in ((math.radians(200), 1.1, 1.10), (math.radians(-60), 0.8, 1.08)):
                    pa = pencil_arc(rng, bl, a0, sp * ramp(t, 0.25, 0.6) + 0.01, mu)
                    out += f'<path d="{path_d(pa)}" fill="none" stroke="{WHITE}" stroke-width="5" stroke-linecap="round"/>'
        for name, a, b in ARTS:
            if not a <= t < b:
                continue
            ko = 1 - ramp(t, b - 0.10, b) if name != 'bulb' else 1.0
            sw = 1.6 * math.sin(2.3 * t)
            if name == 'browser':
                inner = svg_lines(art['browser'], [a + 0.03 * g for g in range(7)], t, dur=0.16)
            elif name == 'dash':
                inner = svg_lines(art_dash(np.random.default_rng(300 + v), ramp(t, a, a + 0.75)),
                                  [a, a + 0.12, a + 0.05, a + 0.35, a + 0.6], t, dur=0.25)
            elif name == 'cal':
                inner = svg_lines(art['cal'], [a, a + 0.03, a + 0.07, a + 0.11, a + 0.15, a, o(11.84), o(11.92)], t, dur=0.16)
            elif name == 'talk':
                inner = ''
                for j in range(3):
                    y = -26 * max(0.0, math.sin(2 * math.pi * (1.7 * (t - a) - 0.16 * j)))
                    kk = ease_back(ramp(t, a + 0.05 * j, a + 0.05 * j + 0.18))
                    inner += f'<circle cx="{84 - 84 * j}" cy="{y:.1f}" r="{25 * max(0, kk):.1f}" fill="{RED if j == 0 else BLACK}"/>'
            else:
                inner = svg_lines(art['bulb'], [a, a + 0.12, o(14.21)], t, dur=0.2)
            out += group(inner, shp[0], shp[1], max(0.0, ko) * SCALE.get(name, 1.0), sw)
        # the first bubble's tail, and the answer
        if o(12.62) <= t < o(13.56):
            g = ease_out(ramp(t, o(12.62), o(12.78))) * (1 - ramp(t, o(13.46), o(13.56)))
            x, y = TALK[0] + 130, TALK[1] + 122
            tail = np.array([[x - 62, y], [x + 40, y - 34], [x + 20 + 34 * g, y + 78 * g]])
            out += f'<path d="{path_d(wobble(tail, np.random.default_rng(60 + v), 0.8, 60, closed=True), True)}" fill="{WHITE}"/>'
            g2 = ease_back(ramp(t, o(13.06), o(13.28))) * (1 - ramp(t, o(13.44), o(13.56)))
            if g2 > 0.02:
                b2 = chat_bubble(-150, -62, 150, 62, 'l', np.random.default_rng(70 + v))
                inner = f'<path d="{path_d(b2, True)}" fill="{RED}" stroke="{WHITE}" stroke-width="9" stroke-linejoin="round"/>'
                rg = np.random.default_rng(80 + v)
                inner += svg_lines([ln(wob(seg(P(104, -18), P(-60, -18)), rg), 0, 13, WHITE),
                                    ln(wob(seg(P(104, 20), P(10, 20)), rg), 0, 13, WHITE)])
                out += group(inner, 846, 792, 1.15 * g2, 3)
        if o(14.21) <= t:                      # the bulb lights up
            p = ramp(t, o(14.21), o(14.45))
            for j in range(12):
                th = 2 * math.pi * j / 12 + 0.12
                r0, r1 = 214 + 26 * ease_out(p), 214 + 26 * ease_out(p) + 54 * math.sin(math.pi * min(1, 0.25 + 0.6 * p))
                q = wob(seg(P(shp[0] + r0 * math.cos(th), shp[1] + r0 * math.sin(th)),
                            P(shp[0] + r1 * math.cos(th), shp[1] + r1 * math.sin(th))), np.random.default_rng(90 + v + j))
                out += f'<path d="{path_d(q)}" fill="none" stroke="{WHITE}" stroke-width="10" stroke-linecap="round"/>'
        return out
    if k == 2 or t < WIDE[1]:                  # the idea is sketched on the street, then it is a site
        t2 = STARTS[2] / FPS
        g = ease_io(ramp(t, t2 + 0.04, t2 + 0.32))
        if g < 1:                              # the bulb flies into the page
            r = BULB[2] * (1 - g)
            x, y = BULB[0] + (700 - BULB[0]) * g, BULB[1] + (560 - BULB[1]) * g
            bl = Blob(x, y, max(r, 1), max(r, 1), 2.0, 0.0, harm)
            out += f'<path d="{path_d(bl.outline(), True)}" fill="{WHITE}"/>'
            out += group(svg_lines(art['bulb']), x, y, 1 - g)
        frame = [ln(wob(rrect(SX0, SY0, SX1, SY1, 60), np.random.default_rng(500 + v), True), closed=False)]
        sk = [q['d'] if not q['closed'] else np.vstack([q['d'], q['d'][:1]]) for q in frame + art['site']]
        if t < SITE_IN + 0.12:                 # dashed white sketch
            for q in reveal_lines(sk, ease_io(ramp(t, t2 + 0.06, SITE_IN - 0.10)) ** 0.8):
                out += (f'<path d="{path_d(q)}" fill="none" stroke="{WHITE}" stroke-width="8" stroke-linecap="round" '
                        f'stroke-dasharray="20 24 28 22 14 26"/>')
        p = ramp(t, SITE_IN - 0.02, SITE_IN + 0.24)
        if p > 0:
            e = ease_back(p, 1.3)
            w = ease_io(ramp(t, *WIDE))
            bl = Blob(540, 800 + 160 * w, SITE[2] * e * (1 + 2.2 * w), SITE[3] * e * (1 + 2.6 * w), SITE[4], 0.0, harm)
            out += f'<path d="{path_d(bl.outline(), True)}" fill="{WHITE}"/>'
            if w < 1:
                tm = [SITE_IN + 0.10 + 0.07 * j for j in range(7)]
                inner = svg_lines(art['site'], tm, t, dur=0.2)
                kk = 1 + 1.1 * w
                out += (f'<g opacity="{1 - ramp(w, 0.1, 0.7):.3f}" transform="translate({540 * (1 - kk):.1f} {800 * (1 - kk):.1f}) '
                        f'scale({kk:.4f})">{inner}</g>')
        if t < WIDE[1]:
            return out
    # white paper: the logo, then the profile with the link
    out = f'<rect width="{W}" height="{H}" fill="{WHITE}"/>'
    end = 1 - ease_io(ramp(t, LEN - 0.28, LEN - 0.05))
    if t >= CARD[1] and end <= 0.01:
        return out
    k, dy = card_place(t)
    return out + (f'<g transform="translate({540 * (1 - k):.2f} {470 * (1 - k) + dy:.2f}) scale({k:.4f})">'
                  f'{logo_and_card(t, v, harm, end)}</g>')


def card_place(t):
    """(scale, drop) of the logo / profile: from above the head to the middle of the page."""
    g = ease_io(ramp(t, CARD[0] - 0.02, CARD[1] + 0.02))
    return 1 + 0.13 * g, 330 * g


def logo_and_card(t, v, harm, end):
    out = ''
    c = ease_io(ramp(t, *CARD))
    if t >= LOGO and c < 1:                    # the stamp, writing itself
        u = t - LOGO
        body, _ = stamp_parts(blob_scale=max(0.02, ease_back(ramp(u, 0, 0.22), 1.6)) if c == 0 else 1.0,
                              reveal=ramp(u, 0.02, 0.26), ndots=int(3 * ramp(u, 0.2, 0.34) + 0.01),
                              spray_frac=ramp(u, 0.16, 0.3) * (c == 0), arc_frac=ramp(u, 0.16, 0.3) * (c == 0),
                              boil=100 + v, name_seed=300 + v, amp=1.5, uid=900 + v)
        k = 1.06 + (0.20 - 1.06) * c
        x, y = 540 + (836 - 540) * c, 470 + (372 - 470) * c
        out += (f'<g opacity="{1 - ramp(c, 0.55, 0.95):.3f}" transform="translate({x - 500 * k:.1f} {y - 500 * k:.1f}) '
                f'scale({k:.4f})">{body}</g>')
    if t < CARD[0] + 0.08:
        return out
    rng = np.random.default_rng(700 + v)
    inner = ''
    cp = ease_out(ramp(t, CARD[0] + 0.05, CARD[1] + 0.02))
    frame = wob(rrect(116, 246, 964, 690, 54), rng, True)
    frame = np.vstack([frame, frame[:1]])
    for q in reveal_lines([frame], cp):
        inner += f'<path d="{path_d(q)}" fill="none" stroke="{BLACK}" stroke-width="9" stroke-linecap="round" stroke-linejoin="round"/>'
    ap = ease_back(ramp(t, CARD[0] + 0.20, CARD[1] + 0.06), 1.4)
    if ap > 0.02:                              # the profile picture: the star on red
        bl = Blob(836, 372, 88 * ap, 88 * ap, 2.0, 0.0, harm)
        inner += f'<path d="{path_d(bl.outline(), True)}" fill="{RED}"/>'
        inner += f'<path d="{path_d(star_polygon(836, 372, 54 * ap, 0.25 * math.sin(3 * t)), True)}" fill="{BLACK}"/>'
        inner += f'<circle cx="{836 + 16 * ap:.1f}" cy="{372 - 16 * ap:.1f}" r="{6 * ap:.1f}" fill="{WHITE}"/>'
    p = ease_back(ramp(t, LINK, LINK + 0.22), 1.5)
    if p > 0.02:                               # the link
        press = 1 - 0.06 * math.sin(math.pi * ramp(t, TAP - 0.03, TAP + 0.17))
        r = wob(rrect(-366, -62, 366, 62, 58), rng, True)
        lk = f'<path d="{path_d(r, True)}" fill="{RED}"/>'
        for s_ in (-1, 1):                     # chain
            q = wob(rrect(-24, -13, 24, 13, 13), rng, True, 0.3)
            lk += (f'<g transform="translate({-268 + 17 * s_} {-9 * s_}) rotate(-32)"><path d="{path_d(q, True)}" fill="none" '
                   f'stroke="{WHITE}" stroke-width="9" stroke-linejoin="round"/></g>')
        inner += group(lk, 540, 584, p * press)
    r = ramp(t, TAP, TAP + 0.42)
    if 0 < r < 1:
        inner += (f'<circle cx="262" cy="592" r="{26 + 130 * ease_out(r):.1f}" fill="none" stroke="{BLACK}" '
                  f'stroke-width="{12 * (1 - r) + 1:.1f}"/>')
    return out + group(f'<g transform="translate(-540 -470)">{inner}</g>', 540, 470, end)


def texts_back(f):
    """Live text that sits on the profile card."""
    t = f / FPS
    if t < CARD[0]:
        return ''
    end = 1 - ease_io(ramp(t, LEN - 0.28, LEN - 0.05))
    h = ''

    def put(txt, right, y, size, wt, col, t0, width=600, align='right', ltr=False):
        p = ramp(t, t0, t0 + 0.2)
        if p <= 0 or end < 0.05:
            return ''
        kc, dy = card_place(t)
        k = ease_back(p) * end * kc
        x = 540 + (right - 540) * end * kc
        yy = 470 + dy + (y - 470) * end * kc
        return (f'<div class="abs" style="right:{W - x:.1f}px;top:{yy - size:.1f}px;height:{2 * size}px;line-height:{2 * size}px;'
                f'width:{width}px;text-align:{align};white-space:nowrap;font-size:{size}px;font-weight:{wt};color:{col};'
                f'{"direction:ltr;" if ltr else ""}transform-origin:{align} center;transform:scale({k:.3f})">{txt}</div>')
    h += put('kadash.iq', 716, 340, 62, 700, BLACK, CARD[0] + 0.24, ltr=True)
    h += put('مواقع ومتاجر وأنظمة', 716, 412, 38, 400, BLACK, CARD[0] + 0.32)
    h += put(CTA, 540 + 300, 580, 56, 700, WHITE, LINK + 0.05)
    return h


CURSOR = np.array([[0, 0], [0, 74], [19, 57], [32, 88], [47, 81], [34, 52], [58, 50]], float)


def layer_front(f, st):
    """Captions, and the cursor on the site."""
    t, k = f / FPS, shot(f)
    v = (f // 3) % 3
    harm = st[v]['harm']
    svg, html = '', ''
    ct = (SITE_IN + 0.18, SITE_IN + 0.52)
    if ct[0] <= t < WIDE[0] + 0.1:             # the cursor comes to the button
        g = ease_out(ramp(t, *ct))
        x, y = 1010 + (838 - 1010) * g, 1010 + (752 - 1010) * g
        press = 1 - 0.18 * math.sin(math.pi * ramp(t, ct[1], ct[1] + 0.14))
        svg += group(f'<path d="{path_d(CURSOR, True)}" fill="{BLACK}" stroke="{WHITE}" stroke-width="7" stroke-linejoin="round"/>',
                     x, y, 1.15 * press)
        r = ramp(t, ct[1] + 0.04, ct[1] + 0.34)
        if 0 < r < 1:
            svg += (f'<circle cx="838" cy="752" r="{20 + 90 * ease_out(r):.1f}" fill="none" stroke="{BLACK}" '
                    f'stroke-width="{10 * (1 - r) + 1:.1f}"/>')
    if TAP - 0.36 <= t < LEN - 0.20:           # and to the link
        g = ease_out(ramp(t, TAP - 0.36, TAP - 0.02))
        kc, dy = card_place(t)
        x, y = 540 + (262 - 540) * kc, 470 + dy + (596 - 470) * kc
        x, y = 40 + (x - 40) * g, 1330 + (y - 1330) * g
        press = 1 - 0.18 * math.sin(math.pi * ramp(t, TAP - 0.02, TAP + 0.14))
        svg += group(f'<path d="{path_d(CURSOR, True)}" fill="{BLACK}" stroke="{WHITE}" stroke-width="7" stroke-linejoin="round"/>',
                     x, y, 1.3 * press * (1 - ramp(t, LEN - 0.28, LEN - 0.20)))
    for n_, (words, off) in enumerate(CAPS):
        t_in, t_out = o(words[0][1]) - 0.04, o(off) if n_ < len(CAPS) - 1 else LEN - 0.24
        if not t_in <= t < t_out + 0.08:
            continue
        paper = t_in + 0.1 >= CARD[0]          # black on the white page, a little bigger
        size = 88 if paper else CAP_SIZE
        gap = 0.30 * size
        ws = [text_width(w, size, 700) for w, _ in words]
        total = sum(ws) + gap * (len(ws) - 1)
        cx = W / 2 if paper else min(max(chest(f), 80 + total / 2), W - 80 - total / 2)
        cy = 1235 if paper else CAP_Y[shot(int(max(t_in, 0) * FPS) + 1)]        # stays put across a cut
        leave = 1 - ease_io(ramp(t, t_out, t_out + 0.08))
        x = cx + total / 2                     # right edge of each word
        spans, said = '', 0.0
        for (w, a), ww in zip(words, ws):
            p = ramp(t, o(a) - 0.04, o(a) + 0.14)
            if p > 0:
                spans += (f'<span class="abs" style="right:{W - x:.1f}px;top:{26 * (1 - ease_out(p)):.1f}px;'
                          f'transform:scale({ease_back(p, 2.0):.3f});transform-origin:center">{w}</span>')
            said += (ww + (gap if x < cx + total / 2 else 0)) * ease_out(ramp(t, o(a), o(a) + 0.20))
            x -= ww + gap
        html += (f'<div class="abs {"cap2" if paper else "cap"}" style="left:0;width:{W}px;top:{cy - size}px;height:{2 * size}px;'
                 f'opacity:{leave:.2f}">{spans}</div>')
        # a red marker stroke under the words, drawn as they are said
        q = said / total
        rng = np.random.default_rng(850 + 10 * n_ + v)
        x0, x1, y = cx + total / 2 + 8, cx - total / 2 - 8, cy + 0.82 * size
        line = wobble(cubic(P(x0, y + 3), P(x0 + (x1 - x0) * 0.35, y - 9), P(x0 + (x1 - x0) * 0.7, y + 9), P(x1, y - 4)),
                      rng, 1.6, 90.0, step=3.0)
        for st_ in reveal_lines([line], q):
            for col, wd in (((RED, 16),) if paper else ((BLACK, 26), (RED, 14))):
                svg += (f'<path d="{path_d(st_)}" fill="none" stroke="{col}" stroke-width="{wd}" stroke-linecap="round" '
                        f'opacity="{leave:.2f}"/>')
    return svg, html


CSS = (f'.cap span{{color:{WHITE};font-size:{CAP_SIZE}px;font-weight:700;line-height:{2 * CAP_SIZE}px;white-space:nowrap;'
       f'-webkit-text-stroke:16px {BLACK};paint-order:stroke fill;stroke-linejoin:round}}'
       f'.cap2 span{{color:{BLACK};font-size:88px;font-weight:700;line-height:176px;white-space:nowrap}}')


def boil_states():
    st = []
    for v in range(3):
        rng = np.random.default_rng(200 + v)
        base = make_harm(np.random.default_rng(170), 0.032, 0.0022)
        br = np.random.default_rng(180 + v)
        st.append(dict(harm=[(k, a * br.uniform(0.85, 1.15), p + br.normal(0, 0.1)) for k, a, p in base],
                       art=dict(browser=art_browser(rng), cal=art_calendar(rng), bulb=art_bulb(rng), site=art_site(rng))))
    return st


def write_layers(frames):
    st, jobs = boil_states(), []
    d = os.path.join(A.work, 'layers')
    os.makedirs(d, exist_ok=True)
    for f in frames:
        back = svg_layer(W, H, layer_back(f, st)) + texts_back(f)
        svg, html = layer_front(f, st)
        for name, body in (('b', back), ('f', svg_layer(W, H, svg) + html)):
            p = os.path.join(d, f'{name}_{f:04d}')
            with open(p + '.html', 'w', encoding='utf-8') as fh:
                fh.write(page(W, H, body, CSS))
            jobs.append(dict(src=p + '.html', out=p + '.png', w=W, h=H, bg=False))
    chunks = [jobs[k::A.jobs] for k in range(A.jobs)]
    procs = []
    for k, c in enumerate(chunks):
        jp = os.path.join(d, f'jobs_{k}.json')
        json.dump(c, open(jp, 'w'))
        procs.append(subprocess.Popen(['node', os.path.join(HERE, 'raster.js'), jp]))
    if any(p.wait() for p in procs):
        raise SystemExit('raster failed')


# ---------------------------------------------------------------------------
# the filter and the composite
def curve(g, pts):
    xs, ys = zip(*pts)
    return np.interp(g, xs, ys).astype(np.float32)


def sstep(x, a, b):
    x = np.clip((x - a) / (b - a), 0, 1)
    return x * x * (3 - 2 * x)


def noise(seed, sigma):
    n = np.random.default_rng(seed).standard_normal((H // 2, W // 2)).astype(np.float32)
    n = cv2.resize(cv2.GaussianBlur(n, (0, 0), sigma / 2), (W, H), interpolation=cv2.INTER_LINEAR)
    return n / n.std()


def ell(r):
    return cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (2 * r + 1, 2 * r + 1))


def grade_person(im, gr):
    g = (0.15 * im[..., 0] + 0.40 * im[..., 1] + 0.45 * im[..., 2]) / 255
    g = np.clip(g + 0.32 * (g - cv2.GaussianBlur(g, (0, 0), 22)) + 0.5 * (g - cv2.GaussianBlur(g, (0, 0), 1.8)), 0, 1)
    g = curve(g, [(0, .0), (.05, .05), (.16, .20), (.33, .48), (.55, .76), (.8, .94), (1, 1)])
    g = np.clip(g + 0.022 * gr, 0, 1)[..., None]
    return BLK + (np.array([250, 251, 255.0]) - BLK) * g


def tie(im, gr):
    """The person with a red tie on (suit_up.py): black and white, and the tie in the brand red."""
    b, n, r = im[..., 0], im[..., 1], im[..., 2]
    red = r - np.maximum(b, n)
    core = (cv2.GaussianBlur(red / np.maximum(r, 1), (0, 0), 2.0) > 0.51) & (r > 60)              # skin stays below 0.48
    _, lab, st, _ = cv2.connectedComponentsWithStats(cv2.morphologyEx(core.astype(np.uint8), cv2.MORPH_OPEN, ell(3)))
    if len(st) < 2:
        return grade_person(im, gr)
    core = np.isin(lab, 1 + np.nonzero(st[1:, 4] > 0.08 * st[1:, 4].max())[0]).astype(np.uint8)  # a hand may cut it in two
    cv2.drawContours(core, cv2.findContours(core, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)[0], -1, 1, -1)       # a glint is red too
    full = cv2.GaussianBlur(cv2.dilate(red * core, ell(9)), (0, 0), 4)
    m = np.maximum(sstep(red / np.maximum(full, 40), 0.12, 0.88) * cv2.dilate(core, ell(6)), cv2.erode(core, ell(3))).astype(np.float32)
    # shirt and jacket drawn in under its edge, or the edge would turn into a black line
    q = (m < 0.05).astype(np.float32)
    w = cv2.GaussianBlur(q, (0, 0), 4)[..., None]
    under = np.where(w > 0.02, np.clip(m * 3, 0, 1)[..., None], 0)
    g = grade_person(im * (1 - under) + cv2.GaussianBlur(im * q[..., None], (0, 0), 4) / np.maximum(w, 1e-3) * under, gr)
    c = REDC * np.clip(0.30 + 0.75 * np.clip(r / 200, 0, 1.15), 0, 1.1)[..., None]
    return g * (1 - m[..., None]) + c * m[..., None]


def grade_street(im, gr, red=0.0):
    """The real place: muted, a little darker than the person; `red` washes it towards the brand red."""
    lum = (0.2 * im[..., 0] + 0.5 * im[..., 1] + 0.3 * im[..., 2]) / 255
    g = np.clip(lum + 0.35 * (lum - cv2.GaussianBlur(lum, (0, 0), 30)), 0, 1)
    q = curve(g, [(0, 0), (.1, .115), (.25, .32), (.5, .60), (1, .90)])[..., None]
    c = np.clip(im / np.maximum(lum[..., None] * 255, 8) * q * 255, 0, 255)
    c = 0.58 * c + 0.42 * q * np.array([228, 236, 255.0])
    m = curve(g, [(0, 0), (.1, .13), (.25, .36), (.5, .68), (1, 1)])
    duo = np.stack([curve(m, [(0, BLK[n]), (.5, (30, 24, 150)[n]), (.8, (66, 56, 212)[n]), (1, PINKC[n])]) for n in range(3)], -1)
    return c + (duo - c) * red + 5.0 * gr[..., None]


def grade_print(im, gr):
    """The street as a red / black / pink print."""
    g = (0.2 * im[..., 0] + 0.5 * im[..., 1] + 0.3 * im[..., 2]) / 255
    g = curve(cv2.GaussianBlur(g, (0, 0), 3.0), [(0, 0), (.1, .18), (.25, .45), (.5, .8), (1, 1)]) + 0.085 * gr
    r, w = sstep(g, .29, .37)[..., None], sstep(g, .86, .94)[..., None]
    c = BLK + (REDC - BLK) * r
    return c + (PINKC - c) * w


PLATE_F = 221                                  # a frame of shot 2 where the street fills the screen


def make_plate():
    """plate.png: the street of shot 2 as a still, without the person (the cut-out stands in front of it)."""
    s, tx, ty = camera(PLATE_F)
    i = src_index(PLATE_F) + 1
    M = np.array([[s, 0, tx], [0, s, ty]], np.float32) * 0.5
    im = cv2.warpAffine(cv2.imread(os.path.join(A.work, 'src', f'{i:04d}.jpg')), M, (W // 2, H // 2), borderMode=cv2.BORDER_REFLECT_101)
    al = cv2.warpAffine(cv2.imread(os.path.join(A.work, 'alpha', f'{i:04d}.png'), 0), M, (W // 2, H // 2))
    m = cv2.dilate((al > 8).astype(np.uint8), np.ones((25, 25), np.uint8))
    q = cv2.inpaint(cv2.resize(im, None, fx=0.25, fy=0.25, interpolation=cv2.INTER_AREA),
                    cv2.resize(m, None, fx=0.25, fy=0.25, interpolation=cv2.INTER_NEAREST), 5, cv2.INPAINT_TELEA)
    q = cv2.GaussianBlur(cv2.resize(q, (W // 2, H // 2), interpolation=cv2.INTER_CUBIC), (0, 0), 4).astype(np.float32)
    a = cv2.GaussianBlur(m.astype(np.float32), (0, 0), 5)[..., None]
    out = im.astype(np.float32) * (1 - a) + q * a
    cv2.imwrite(os.path.join(A.work, 'plate.png'), cv2.resize(np.clip(out, 0, 255).astype(np.uint8), (W, H), interpolation=cv2.INTER_CUBIC))


def plate(f):
    u = (f - STARTS[2]) / FPS
    z = 1.10 + 0.20 * (1 - ease_out(ramp(u, 0, 0.4))) + 0.05 * ramp(u, 0.3, 2.0)
    M = np.array([[z, 0, 372 * (1 - z)], [0, z, 520 * (1 - z)]], np.float32)
    return cv2.warpAffine(cv2.imread(os.path.join(A.work, 'plate.png')), M, (W, H), flags=cv2.INTER_CUBIC,
                          borderMode=cv2.BORDER_REFLECT_101).astype(np.float32)


def street(f, im, gr):
    """Natural at first; "your idea" sends a light red out of the bulb, over the same street."""
    t = f / FPS
    calm = grade_street(im, gr, 0.10)
    if t < FLOOD[0]:
        return calm
    warm = grade_street(im, gr, 0.38) * 0.84
    if t >= FLOOD[1]:
        return warm
    e = ease_io(ramp(t, *FLOOD)) ** 1.15
    d = np.hypot(*np.meshgrid(np.arange(W) - BULB[0], np.arange(H) - BULB[1])).astype(np.float32)
    a = sstep(-d, -(60 + 1950 * e) - 90, -(60 + 1950 * e) + 90)[..., None]
    return calm + (warm - calm) * a


def over(base, png):
    """Alpha-composite an RGBA layer from Chromium on the frame."""
    if png.shape[2] == 3:                      # a full page of colour is saved without alpha
        return png.astype(np.float32)
    a = png[..., 3:].astype(np.float32) / 255
    return base * (1 - a) + png[..., :3].astype(np.float32) * a


def world(f):
    """What is behind the person: the street, flat red or white paper."""
    return 'white' if f / FPS >= WIDE[1] else 'street' if shot(f) <= 1 else 'red'


def fix_matte(i, al):
    """A place for a clip's own repairs to the matte of source frame i."""
    return al


def comp_frame(f):
    k, i, w = shot(f), src_index(f), world(f)
    s, tx, ty = camera(f)
    M = np.array([[s, 0, tx], [0, s, ty]], np.float32)
    im = cv2.imread(os.path.join(A.work, 'src', f'{i + 1:04d}.jpg'))
    al = cv2.imread(os.path.join(A.work, 'alpha', f'{i + 1:04d}.png'), 0)
    im = cv2.warpAffine(im, M, (W, H), flags=cv2.INTER_CUBIC, borderMode=cv2.BORDER_REFLECT_101).astype(np.float32)
    al = fix_matte(i, al)
    n, lab, box, _ = cv2.connectedComponentsWithStats((al > 20).astype(np.uint8))      # drop loose specks
    for j in range(1, n):
        if box[j, cv2.CC_STAT_AREA] < 0.01 * box[1:, cv2.CC_STAT_AREA].max():
            al[lab == j] = 0
    al = cv2.warpAffine(al, M, (W, H), flags=cv2.INTER_CUBIC, borderValue=0).astype(np.float32) / 255
    al = sstep(al, 0.12, 0.92).astype(np.float32)
    d = os.path.join(A.work, 'layers')
    back = cv2.imread(os.path.join(d, f'b_{f:04d}.png'), cv2.IMREAD_UNCHANGED)
    front = cv2.imread(os.path.join(d, f'f_{f:04d}.png'), cv2.IMREAD_UNCHANGED)
    fine = noise(1000 + f, 1.0)
    if w == 'white':
        base = np.full((H, W, 3), 255, np.float32)
    elif A.street == 'real':
        base = street(f, im if k <= 1 else plate(f), fine)
    else:
        base = grade_print(im, noise(5000 + f // 3, 2.2)) if w == 'street' else np.full((H, W, 3), REDC, np.float32)
    c = over(base, back)
    if k in FLAT:                              # the cut-out gets a paper edge
        e = cv2.GaussianBlur(cv2.dilate(al, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (23, 23))), (0, 0), 1.6)
        e = sstep(e, 0.35, 0.65)[..., None]
        c = c * (1 - e) + 255.0 * e
    c = c * (1 - al[..., None]) + (tie if A.tie else grade_person)(im, fine) * al[..., None]
    c = over(c, front)
    cv2.imwrite(os.path.join(A.work, 'comp', f'{f:04d}.png'), np.clip(c, 0, 255).astype(np.uint8),
                [cv2.IMWRITE_PNG_COMPRESSION, 1])


def init(a, cx, top, body, last):
    global A, CX, TOP, BODY, LAST_B
    A, CX, TOP, BODY, LAST_B = a, cx, top, body, last
    B.A = a
    cv2.setNumThreads(1)


def comp(frames):
    os.makedirs(os.path.join(A.work, 'comp'), exist_ok=True)
    with mp.Pool(A.jobs, init, (A, CX, TOP, BODY, LAST_B)) as pool:
        pool.map(comp_frame, frames, chunksize=4)


# ---------------------------------------------------------------------------
# preparation: frames, matte, clean voice
def run(*a):
    subprocess.run([str(x) for x in a], check=True)


def prep():
    d = os.path.join(A.work, 'src')
    os.makedirs(d, exist_ok=True)
    run('ffmpeg', '-v', 'error', '-y', '-ss', T0, '-t', (LAST_SRC + 2) / FPS, '-i', A.video, '-vf', f'fps={FPS}', '-q:v', 2, f'{d}/%04d.jpg')
    run('ffmpeg', '-v', 'error', '-y', '-i', A.video, '-ac', 1, '-ar', 48000, os.path.join(A.work, 'a48.wav'))


def matte():
    """alpha/%04d.png with Robust Video Matting (github.com/PeterL1n/RobustVideoMatting, torchscript)."""
    import torch
    torch.set_num_threads(A.jobs)
    d = os.path.join(A.work, 'alpha')
    os.makedirs(d, exist_ok=True)
    m = torch.jit.load(A.rvm, map_location='cpu').eval()

    def load(q):
        return torch.from_numpy(cv2.imread(q)[:, :, ::-1].copy()).permute(2, 0, 1)[None].float() / 255
    fs, rec = sorted(glob.glob(os.path.join(A.work, 'src', '*.jpg'))), [None] * 4
    with torch.no_grad():
        for q in [fs[0]] * 4 + fs:             # the first frame a few times, to settle the memory
            _, a, *rec = m(load(q), *rec, 0.4)
            cv2.imwrite(os.path.join(d, os.path.basename(q)[:-4] + '.png'), (a[0, 0].numpy() * 255).round().astype(np.uint8))


def read_wav(p):
    with wave.open(p) as w:
        x = np.frombuffer(w.readframes(w.getnframes()), np.int16).astype(np.float64) / 32767
        return x.reshape(-1, w.getnchannels()), w.getframerate()


def write_wav(p, x, sr):
    x = np.atleast_2d(x.T).T
    with wave.open(p, 'wb') as w:
        w.setnchannels(x.shape[1])
        w.setsampwidth(2)
        w.setframerate(sr)
        w.writeframes((np.clip(x, -1, 1) * 32767).astype(np.int16).tobytes())


VOICE_OFF = 19.60                              # someone shouts behind the camera after this


def voice():
    """voice.wav: DeepFilterNet, then the cuts, then tone, compression and level."""
    dn = os.path.join(A.work, 'dn')
    run(A.denoiser, '-o', dn, os.path.join(A.work, 'a48.wav'))
    x, sr = read_wav(os.path.join(dn, 'a48.wav'))
    x, parts = x[:, 0], []
    for a, n in CUTS:
        y = x[int(a * sr):int(a * sr) + n * sr // FPS].copy()
        y = np.pad(y, (0, n * sr // FPS - len(y)))
        if a + n / FPS > VOICE_OFF:
            y[int((VOICE_OFF - a) * sr):] = 0
        h = int(0.012 * sr)
        y[:h] *= np.linspace(0, 1, h)
        y[-h:] *= np.linspace(1, 0, h)
        parts.append(y)
    raw, wet = os.path.join(A.work, 'cut.wav'), os.path.join(A.work, 'voice.wav')
    y = np.concatenate(parts)
    write_wav(raw, y / np.abs(y).max() * 0.7, sr)
    run('ffmpeg', '-v', 'error', '-y', '-i', raw, '-af',
        'highpass=f=85,equalizer=f=260:t=q:w=1.1:g=-3,equalizer=f=3000:t=q:w=0.9:g=4,treble=g=3:f=7500,'
        'acompressor=threshold=-26dB:ratio=3.2:attack=6:release=110:makeup=6', '-ar', sr, wet)
    y, _ = read_wav(wet)
    y = y[:, 0]
    loud = np.abs(y) > 0.02
    y = y * 10 ** (-15.5 / 20) / np.sqrt(np.mean(y[loud] ** 2))
    write_wav(wet, np.tanh(y / 0.9) * 0.9, sr)


# ---------------------------------------------------------------------------
# music and effects
def bed(kit, beat, bars, hold):
    """Chords, keys, bass and drums; `hold` = (first, last) beat where the drums hold their breath."""
    au, sr, pad, key, sub = kit.au, kit.SR, kit.pad, kit.key, kit.sub
    total = LEN + 3.0
    N = int(total * sr) + 3 * sr
    mus, mwet, drums, fx, fwet = (au.Bus(N) for _ in range(5))
    for j, (c0, bm, pm, arp) in enumerate(bars):
        c1 = bars[j + 1][0] if j + 1 < len(bars) else total
        q = pad(pm, c1 - c0, 0.12)
        mus.add(q, c0, 0.11)
        mwet.add(q, c0, 0.08)
        for k in range(int(round((c1 - c0) / (beat / 2))) if arp else 0):
            t0 = c0 + k * beat / 2
            if t0 >= LEN - 0.15:
                break
            ky = key(arp[k % 4], 1.4)
            g = 0.10 if k % 2 == 0 else 0.065
            mus.add(ky, t0, g, -0.3 + 0.6 * (k % 2))
            mwet.add(ky, t0, g * 0.5)
            if k in (0, 3, 6) and not (hold[0] - 1) * beat <= t0 < hold[1] * beat - 0.01:     # bass
                mus.add(sub(bm, 0.30), t0, 0.26)
    k = 0
    while k * beat < LEN - 0.3:
        t0 = k * beat
        if not hold[0] <= k < hold[1]:
            if k % 2 == 0:
                drums.add(au.kick(0.4, 125, 46), t0, 0.40)
            else:
                drums.add(au.clap(0.25), t0, 0.11, 0.08)
            drums.add(au.hat(0.05), t0 + beat / 2, 0.05, 0.3)
            if k % 4 == 3:
                drums.add(au.kick(0.3, 115, 46), t0 + beat / 2, 0.24)
        k += 1
    return mus, mwet, drums, fx, fwet


def audio(path):
    """109 bpm in D major: the cuts fall on the beat (3.30 s, 6.60 s), a drop for "your idea", the
    logo on the downbeat; pops, pencil and bells on the drawings; the voice on top; the sting."""
    kit = B.audio_kit(71)
    au = kit.au
    hz, bloop, swish = kit.hz, kit.bloop, kit.swish
    beat = 0.55
    bars = [(0.0, 38, [54, 57, 61, 64], [74, 78, 81, 78]), (4 * beat, 47, [54, 57, 61, 62], [71, 74, 78, 74]),
            (8 * beat, 43, [55, 59, 62, 66], [67, 71, 74, 78]), (12 * beat, 38, [54, 57, 61, 64], [74, 78, 81, 86]),
            (16 * beat, 43, [55, 59, 62, 66], [67, 74, 78, 74]), (LEN, 38, [54, 57, 61, 64], [])]
    mus, mwet, drums, fx, fwet = bed(kit, beat, bars, hold=(11, 12))

    def bell(m, t0, g, pan=0.0, d=1.6):
        q = au.bell(hz(m), d)
        fx.add(q, t0, g, pan)
        fwet.add(q, t0, g, pan)
    fx.add(swish(0.45, 500, 3200), 0.0, 0.14, -0.2)                   # the turn
    fx.add(bloop(420, 160, 0.3), 0.04, 0.14)
    for (a, b, *_), pan in zip(MOVES, (0.4, -0.4, -0.4, 0.4, -0.4)):  # the paper travels and lands
        fx.add(swish(b - a + 0.08, 700, 2600), a, 0.09, pan)
        fx.add(bloop(560, 210, 0.22), b - 0.05, 0.12, pan)
    fx.add(kit.pencil_noise(0.35), ARTS[0][1], 0.06, 0.4)
    for j in range(5):                                                # the bars grow
        fx.add(bloop(420 + 90 * j, 260 + 60 * j, 0.12), ARTS[1][1] + 0.08 + 0.075 * j, 0.06, -0.4)
    fx.add(au.tek(0.06, 1.3), o(11.84), 0.08, -0.3)
    bell(86, o(11.92), 0.09, -0.3)                                    # the date is booked
    for j in range(3):
        fx.add(bloop(700 + 60 * j, 420, 0.1), ARTS[3][1] + 0.08 * j, 0.05, 0.4)
    fx.add(bloop(520, 240, 0.2), o(13.08), 0.11, 0.4)
    for j, m in enumerate((81, 86, 90)):                              # the idea
        bell(m, o(14.21) + 0.05 * j, 0.07, -0.3)
    fx.add(au.whoosh(FLOOD[1] - FLOOD[0] + 0.12, 250, 4200, rise=True), FLOOD[0] - 0.08, 0.17)
    fx.add(au.kick(0.9, 92, 36), 12 * beat, 0.30)
    t2 = STARTS[2] / FPS
    fx.add(kit.pencil_noise(0.55), t2 + 0.06, 0.07, 0.1)              # the sketch
    fx.add(bloop(460, 150, 0.32), SITE_IN, 0.17)                      # the page
    fx.add(au.kick(0.6, 110, 42), SITE_IN + 0.04, 0.20)
    for j in range(6):
        fx.add(bloop(800 + 70 * j, 520, 0.09), SITE_IN + 0.12 + 0.07 * j, 0.045, 0.4)
    fx.add(au.tek(0.05, 1.5), SITE_IN + 0.52, 0.12, 0.3)
    bell(90, SITE_IN + 0.56, 0.06, 0.3)
    fx.add(swish(0.36, 500, 3400), WIDE[0] - 0.04, 0.13)
    fx.add(au.kick(0.7, 130, 44), LOGO + 0.06, 0.32)                  # the logo
    fx.add(kit.pencil_noise(0.26), LOGO + 0.03, 0.09)
    bell(81, LOGO + 0.24, 0.07, -0.1)
    bell(86, LOGO + 0.31, 0.06, 0.1)
    fx.add(swish(0.36, 2600, 700), CARD[0], 0.08, 0.2)
    fx.add(kit.pencil_noise(0.32), CARD[0] + 0.06, 0.05)
    fx.add(bloop(640, 260, 0.2), LINK + 0.03, 0.13)
    fx.add(au.tek(0.05, 1.6), TAP, 0.14, -0.2)
    bell(93, TAP + 0.03, 0.08, -0.1)
    fx.add(swish(0.34, 2600, 350), LEN - 0.32, 0.12)
    mixdown(path, kit, mus, mwet, drums, fx, fwet)


def mixdown(path, kit, mus, mwet, drums, fx, fwet):
    """The voice on top of the bed and the effects, then the logo sting."""
    from scipy import signal
    au, sr = kit.au, kit.SR
    total = LEN + 3.0
    n = int(total * sr)
    irL, irR = au.reverb_ir(1.8, 0.6)
    L = mus.L[:n] + 0.8 * signal.fftconvolve(mwet.L, irL)[:n]
    R = mus.R[:n] + 0.8 * signal.fftconvolve(mwet.R, irR)[:n]
    t = np.arange(n) / sr
    env = np.clip(1 - 0.55 * np.clip((t - LEN + 0.15) / 0.3, 0, 1), 0, 1) * np.clip((total - t) / 1.6, 0, 1)
    music = np.stack([L * env, R * env], 1) + np.stack([drums.L[:n], drums.R[:n]], 1)
    effects = np.stack([fx.L[:n] + 0.8 * signal.fftconvolve(fwet.L, irL)[:n], fx.R[:n] + 0.8 * signal.fftconvolve(fwet.R, irR)[:n]], 1)
    music = au.highpass(music.T, 32, 2).T
    peak = np.abs(music).max()
    music, effects = music / peak * 0.36, effects / peak * 0.42
    v, vsr = read_wav(os.path.join(A.work, 'voice.wav'))
    assert vsr == sr
    v = np.pad(v[:, 0], (0, max(0, n - len(v))))[:n]
    e = np.sqrt(signal.fftconvolve(v ** 2, np.ones(int(0.06 * sr)) / int(0.06 * sr), mode='same').clip(0))
    duck = np.clip(e / 0.05, 0, 1)
    kr = np.hanning(int(0.30 * sr))
    duck = np.clip(signal.fftconvolve(duck, kr / kr.sum(), mode='same') * 1.15, 0, 1)
    x = music * (1 - 0.58 * duck)[:, None] + effects * (1 - 0.35 * duck)[:, None] + v[:, None]
    sw = os.path.join(A.work, 'sting.wav')
    B.sting_audio(sw)
    st, _ = read_wav(sw)
    i0 = int(LEN * sr)
    m = min(len(st), n - i0)
    x[i0:i0 + m] += 0.62 * st[:m]
    write_wav(path, np.tanh(x * 1.1) / np.tanh(1.1) * 0.80, sr)


def mux():
    wav = os.path.join(A.work, 'mix.wav')
    audio(wav)
    run('ffmpeg', '-v', 'error', '-y', '-framerate', FPS, '-i', os.path.join(A.work, 'comp', '%04d.png'),
        '-i', os.path.join(HERE, 'motion', 'kadash-logo-sting-9x16.mp4'), '-i', wav, '-filter_complex',
        f'[0:v]scale=out_color_matrix=bt709:out_range=tv,format=yuv420p,setsar=1[a];'
        f'[1:v]fps={FPS},scale=in_color_matrix=bt601:out_color_matrix=bt709,format=yuv420p,setsar=1[b];'
        '[a][b]concat=n=2:v=1:a=0[v]', '-map', '[v]', '-map', '2:a',
        '-c:v', 'libx264', '-preset', 'medium', '-crf', A.crf, '-profile:v', 'high', '-tag:v', 'avc1',
        '-colorspace', 'bt709', '-color_primaries', 'bt709', '-color_trc', 'bt709', '-color_range', 'tv',
        '-c:a', 'aac', '-b:a', '192k', '-ar', 48000, '-t', f'{LEN + 3.0:.3f}', '-movflags', '+faststart', A.out)


# ---------------------------------------------------------------------------
def setup():
    """The person's track, and where they stand on the last street frame."""
    global CX, TOP, BODY, LAST_B
    CX, TOP, BODY = track()
    LAST_B = None
    f = int(STARTS[2]) - 1
    x, y, s = head(f)
    LAST_B = (s, x, y)


def main():
    global A
    ap = argparse.ArgumentParser()
    ap.add_argument('--video')
    ap.add_argument('--fonts', required=True)
    ap.add_argument('--work', required=True)
    ap.add_argument('--out')
    ap.add_argument('--rvm')
    ap.add_argument('--denoiser')
    ap.add_argument('--street', default='print', choices=('print', 'real'), help='the background: the red print, or the place itself')
    ap.add_argument('--tie', action='store_true', help='the person wears a red tie: keep it red')
    ap.add_argument('--crf', type=int, default=21, help='lower: sharper and larger')
    ap.add_argument('--jobs', type=int, default=4)
    ap.add_argument('--frames', default=None, help='only these reel frames, e.g. 0,30,60')
    ap.add_argument('--step', default='layers,comp,mux')
    A = B.A = ap.parse_args()
    steps = A.step.split(',')
    for name in ('prep', 'matte', 'voice'):
        if name in steps:
            globals()[name]()
    if 'layers' in steps or 'comp' in steps:
        setup()
        fr = [int(x) for x in A.frames.split(',')] if A.frames else list(range(NF))
        if 'layers' in steps:
            write_layers(fr)
        if 'comp' in steps:
            cv2.setNumThreads(1)               # opencv threads and the fork below do not mix
            if A.street == 'real':
                make_plate()
            comp(fr)
    if 'mux' in steps:
        mux()


if __name__ == '__main__':
    main()
