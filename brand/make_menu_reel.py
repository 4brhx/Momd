#!/usr/bin/env python3
"""Talking-head reel 2, «المنيو الإلكتروني»: the same treatment as make_talk_reel.py for a clip about
digital menus for restaurants. The cut, filter, captions, voice chain and mix come from there; this
file holds what belongs to this clip: the cuts, the words, the drawings and the sound cues.

  python3 make_menu_reel.py --video CLIP.mp4 --fonts DIR --work DIR --out REEL.mp4 --step prep,matte,voice,layers,comp,mux

The clip and the finished reel stay out of the repository: they show a person.
"""
import math
import os

import cv2
import numpy as np
from scipy.ndimage import gaussian_filter1d

import make_talk_reel as T
from make_talk_reel import FPS, H, W, ln, group, head, o, shot, src_index, svg_lines, wob
from build import disc, ease_back, ease_io, ease_out, ramp, reveal_lines, rrect, text_width
from kadash import (BLACK, PINK, RED, WHITE, Blob, P, arc, cubic, dots_svg, join, make_harm, path_d,
                    pencil_arc, seg, spray, stamp_parts, wobble)

# ---------------------------------------------------------------------------
# the cut: (start in the clip, frames). The last shot runs on over a muted, held frame.
T.T0, T.LAST_SRC = 3.0, 506
T.CUTS = [(3.17, 126), (7.64, 63), (13.44, 126), (17.74, 79)]
T.STARTS = [sum(n for _, n in T.CUTS[:k]) for k in range(len(T.CUTS) + 1)]
T.NF = T.STARTS[-1]
T.LEN = LEN = T.NF / FPS
T.VOICE_OFF = 19.80
T.FLAT = (1, 3)
S1, S2, S3 = (T.STARTS[k] / FPS for k in (1, 2, 3))

T.CAPS = [([('صاحب', 3.46), ('مطعم', 3.72)], 3.96),
          ([('المنيو', 4.00), ('الورقي', 4.24), ('يخسرك', 4.54)], 5.50),
          ([('المنيو', 6.42), ('الإلكتروني', 6.66)], 7.36),
          ([('الأصناف', 8.78), ('والأسعار', 9.30)], 9.70),
          ([('تغير', 14.80), ('الأسعار', 15.27)], 15.92),
          ([('بنفس', 16.24), ('الوقت', 16.48)], 16.90),
          ([('Dashboard', 17.08)], 17.50),
          ([('المنيو', 18.02), ('الرقمي', 18.26)], 18.46),
          ([('اللينك', 18.82), ('بالبايو', 19.25)], 99.0)]
T.CAP_Y = [1262, 1160, 1262, 1160]
T.CTA = 'اطلب المنيو'

# the scenes (reel seconds)
T.SITE_IN = T.LOGO = 99.0
T.CARD = CARD = (S3 + 0.80, S3 + 1.12)
T.LINK = S3 + 1.12
T.TAP = S3 + 1.62
T.WIDE = WIDE = (S3 - 0.27, S3 - 0.01)
T.FLOOD = FLOOD = (o(6.80), o(7.16))

# paper shapes: x, y, half width, half height, squareness, tilt
PLATE = (846, 548, 214, 206, 2.4, 0.02)
PAPER = (258, 566, 196, 268, 5.5, -0.03)
LOGO = (300, 330, 276, 196, 2.8, -0.02)
PHONE = (858, 566, 150, 264, 6.0, 0.02)
BIG = (800, 640, 240, 424, 8.0, 0.0)
STORE = (272, 556, 226, 214, 4.2, -0.02)
EDIT = (724, 296, 276, 172, 4.6, 0.02)
DASH = T.DASH
MOVES = {0: [(o(3.42), o(3.68), 'SUN', PLATE), (o(4.02), o(4.26), PLATE, PAPER),
             (o(5.50), o(5.74), PAPER, LOGO), (o(6.20), o(6.46), LOGO, PHONE)],
         2: [(o(13.50), o(13.74), 'SUN', STORE), (o(14.42), o(14.70), STORE, EDIT)]}
FOUR = [(152, 372), (938, 372), (152, 742), (938, 742)]          # everybody's phones
FOUR_T = (o(15.74), o(16.80))
FLIP = o(16.36)                                                   # "at the same time"


def world(f):
    t, k = f / FPS, shot(f)
    return 'red' if k == 1 else 'white' if k == 3 or t >= WIDE[1] else 'street'


# ---------------------------------------------------------------------------
# camera: the person walks up to the lens, so the scale follows the size of the head
HEAD_W = None


def head_width():
    w = []
    for i in range(int((T.CUTS[0][0] - T.T0) * FPS) + T.CUTS[0][1] + 2):       # the first shot
        a = cv2.imread(os.path.join(T.A.work, 'alpha', f'{i + 1:04d}.png'), 0)
        rows = (a > 127).sum(1)
        y0 = np.nonzero(rows > 20)[0][0]
        x = 80.0
        for _ in range(4):                     # widest row of the hat and face, above the shoulders
            x = float(np.percentile(rows[y0:y0 + int(1.15 * x)], 90))
        w.append(x)
    return gaussian_filter1d(np.array(w), 14, mode='nearest')


def camera(f):
    global HEAD_W
    if HEAD_W is None:
        HEAD_W = head_width()
    t, k, i = f / FPS, shot(f), src_index(f)
    cx, top = T.CX[i], T.TOP[i]
    u = t - T.STARTS[k] / FPS
    if k in (0, 2):                            # street: snap back from a close-up, then a slow push
        s = (292 / HEAD_W[i] if k == 0 else 1.60) * (1 + (0.24 if k == 0 else 0.14) * (1 - ease_out(ramp(u, 0, 0.40))) + 0.05 * ramp(u, 0.4, 4.0))
        return s, float(np.clip(540 - cx * s, W - 720 * s, 0)), float(np.clip(430 - top * s, H - 1280 * s, 0))
    if k == 1:                                 # beside the big phone
        j = T.STARTS[1] - 1                    # from where the street shot left the head
        s0, x0, y0 = camera(j)
        x0, y0 = T.CX[src_index(j)] * s0 + x0, T.TOP[src_index(j)] * s0 + y0
        g = ease_out(ramp(u, 0, 0.36))
        s, hx, hy = s0 + (1.47 - s0) * g, x0 + (316 - x0) * g, y0 + (520 - y0) * g
        s *= 1 + 0.03 * ramp(u, 0.4, 2.1)
    else:                                      # white: a word, then out of the way of the profile
        s, hx, hy = 1.52, 316, 520
        hy += 1450 * ramp(t, CARD[0] - 0.10, CARD[0] + 0.20) ** 2.0
    return s, float(hx - cx * s), float(hy - top * s)


def fix_matte(i, al):
    """A black ring painted on the wall sticks to the head for a moment as it passes behind it."""
    if not 6 <= i <= 24:
        return al
    y, x = int(T.TOP[i]), int(T.CX[i])
    hw = int(0.56 * HEAD_W[i])
    al = al.copy()
    box = al[y - 20:y + int(1.32 * HEAD_W[i]), :x - 20].astype(np.float32) / 255
    box = T.sstep(box, 0.80, 0.99)                                # near the head only solid pixels stay
    box[:, :max(0, x - hw - 14)] = 0                              # further out nothing does
    al[y - 20:y - 20 + box.shape[0], :x - 20] = (box * 255).astype(np.uint8)
    return al


# ---------------------------------------------------------------------------
# drawings
def art_plate(rng):
    a = [ln(wob(disc(0, 0, 112), rng, True), 0, 9, closed=True), ln(wob(disc(0, 0, 74), rng, True), 1, 7, closed=True)]
    a += [ln(wob(seg(P(-158, 112), P(-158, -20)), rng), 2, 13), ln(wob(cubic(P(-186, -112), P(-190, -30), P(-126, -30), P(-130, -112)), rng), 2, 9),
          ln(wob(seg(P(-158, -108), P(-158, -30)), rng), 2, 9)]
    a += [ln(wob(seg(P(158, 112), P(158, -10)), rng), 3, 13),
          ln(wob(join(seg(P(158, -8), P(158, -112)), cubic(P(158, -112), P(196, -90), P(194, -30), P(160, -8))), rng, True, 0.5),
             3, 0, f=BLACK, closed=True)]
    a += [ln(Blob(0, 0, 46, 42, 2.2, 0.2, make_harm(rng, 0.05, 0.002)).outline(60), 4, 0, f=RED, closed=True)]
    return a


def art_store(rng):
    a = []
    for k in range(5):                         # awning
        x = -170 + 68 * k
        p = np.vstack([seg(P(x, -118), P(x + 68, -118), 8), seg(P(x + 68, -118), P(x + 68, -52), 8),
                       arc(P(x + 34, -52), 34, 30, 0, math.pi, 16)])
        a.append(ln(wob(p, rng, True, 0.4), 0, 8, f=RED if k % 2 == 0 else WHITE, closed=True))
    a += [ln(wob(np.array([[-150, -14], [-150, 140], [150, 140], [150, -14]], float), rng), 1, 9)]
    a += [ln(wob(rrect(30, 20, 112, 140, 8), rng, True, 0.5), 2, 8, closed=True), ln(disc(50, 84, 7), 2, 0, f=BLACK, closed=True)]
    a += [ln(wob(rrect(-118, 20, 2, 96, 8), rng, True, 0.5), 3, 8, closed=True), ln(wob(seg(P(-58, 20), P(-58, 96)), rng), 3, 7)]
    return a


def dish(name, rng):
    """Small food icons, about 90 px."""
    if name == 'كباب':
        a = [ln(wob(seg(P(-46, 40), P(48, -42)), rng), 0, 7)]
        for x, y in ((-20, 17), (4, -4), (28, -25)):
            b = Blob(x, y, 19, 14, 2.3, -0.75, make_harm(rng, 0.05, 0.002))
            a.append(ln(b.outline(40), 0, 6, f=RED, closed=True))
        return a
    if name == 'بيتزا':
        a = [ln(wob(np.array([[-40, -28], [0, 46], [40, -28]], float), rng), 0, 7),
             ln(wob(cubic(P(-46, -28), P(-22, -48), P(22, -48), P(46, -28)), rng), 0, 13)]
        return a + [ln(disc(x, y, 7.5), 0, 0, f=RED, closed=True) for x, y in ((-14, -12), (13, -8), (0, 15))]
    if name == 'عصير':
        return [ln(np.array([[-22, -8], [22, -8], [16, 42], [-16, 42]], float), 0, 0, f=RED, closed=True),
                ln(wob(np.array([[-28, -30], [-18, 44], [18, 44], [28, -30]], float), rng, True, 0.4), 0, 7, closed=True),
                ln(wob(np.array([[4, 10], [14, -52], [32, -56]], float), rng, amp=0.4), 0, 7)]
    glass = np.vstack([cubic(P(-24, -44), P(-22, -16), P(-10, -12), P(-14, 2), 12), cubic(P(-14, 2), P(-24, 18), P(-20, 34), P(-12, 34), 12),
                       cubic(P(12, 34), P(20, 34), P(24, 18), P(14, 2), 12), cubic(P(14, 2), P(10, -12), P(22, -16), P(24, -44), 12)])
    tea = glass[(glass[:, 1] > -24)]
    return [ln(tea, 0, 0, f=RED, closed=True), ln(wob(glass, rng, True, 0.3), 0, 6.5, closed=True),
            ln(wob(seg(P(-40, 46), P(40, 46)), rng), 0, 8)]


DISHES = [('كباب', '8,000'), ('بيتزا', '10,000'), ('عصير', '3,000'), ('شاي', '1,000')]
ROW_Y = [464, 602, 740, 878]


def wrap(harm, shp, ink=None):
    d = path_d(Blob(*shp[:6], harm).outline(), True)
    return f'<path d="{d}" fill="{WHITE}"' + (f' stroke="{ink}" stroke-width="10"/>' if ink else '/>')


def label(txt, x, y, size, wt, col, k=1.0, rot=0.0, op=1.0):
    """Centred live text."""
    if k <= 0.02 or op <= 0.02:
        return ''
    return (f'<div class="abs" style="left:{x - 400:.1f}px;top:{y - size:.1f}px;width:800px;height:{2 * size}px;line-height:{2 * size}px;'
            f'text-align:center;white-space:nowrap;font-size:{size}px;font-weight:{wt};color:{col};opacity:{op:.2f};'
            f'transform:rotate({rot:.2f}deg) scale({k:.3f})">{txt}</div>')


def right(txt, x, y, size, wt, col, k):
    if k <= 0.02:
        return ''
    return (f'<div class="abs" style="right:{W - x:.1f}px;top:{y - size:.1f}px;height:{2 * size}px;line-height:{2 * size}px;'
            f'white-space:nowrap;font-size:{size}px;font-weight:{wt};color:{col};transform-origin:right center;transform:scale({k:.3f})">{txt}</div>')


def strike(x0, x1, y, p, seed, w=11):
    q = wobble(np.array([[x0, y + 9], [x0 + (x1 - x0) * 0.5, y - 4], [x1, y - 11]], float), np.random.default_rng(seed), 1.2, 60, step=3.0)
    return ''.join(f'<path d="{path_d(z)}" fill="none" stroke="{RED}" stroke-width="{w}" stroke-linecap="round"/>' for z in reveal_lines([q], p))


# ---------------------------------------------------------------------------
def big_phone(t, v, harm, t_in, t_dish, t_price, ink=None, shp=BIG, k=1.0):
    """The menu on a phone, person-high: (svg, html). Rows appear as skeletons, then dishes, then prices."""
    rng = np.random.default_rng(420 + v)
    x, y, hw, hh = shp[:4]
    out = wrap(harm, shp, ink)
    inner, html = '', ''
    p = ease_out(ramp(t, t_in + 0.10, t_in + 0.30))
    if p > 0:
        inner += svg_lines([ln(wob(seg(P(BIG[0] + 44, 252), P(BIG[0] - 44, 252)), rng, amp=0.4), 0, 14),
                            ln(wob(seg(P(BIG[0] + 178, 384), P(BIG[0] - 178, 384)), rng), 0, 8)], [t_in + 0.12], t)
        html += label('المنيو', BIG[0], 322, 60, 700, BLACK, ease_back(ramp(t, t_in + 0.14, t_in + 0.34)))
    for j, ((name, price), yy) in enumerate(zip(DISHES, ROW_Y)):
        r = np.random.default_rng(440 + 10 * j + v)
        a = t_in + 0.24 + 0.06 * j
        d = ease_back(ramp(t, t_dish + 0.09 * j, t_dish + 0.09 * j + 0.2), 1.8)
        c = ease_back(ramp(t, t_price + 0.07 * j, t_price + 0.07 * j + 0.2), 1.8)
        q = ramp(t, a, a + 0.18)
        if q > 0 and j:
            inner += svg_lines([ln(wob(seg(P(BIG[0] + 178, yy - 69), P(BIG[0] - 178, yy - 69)), r, amp=0.5), 0, 4)], [a], t)
        if d <= 0.02 and q > 0:                # skeleton
            inner += svg_lines([ln(wob(rrect(918, yy - 40, 992, yy + 40, 16), r, True, 0.5), 0, 6, closed=True),
                                ln(wob(seg(P(886, yy), P(800, yy)), r, amp=0.5), 0, 13)], [a], t)
        if d > 0.02:
            inner += group(svg_lines(dish(name, r)), 950, yy, 1.18 * d)
            html += right(name, 888, yy - 2, 46, 600, BLACK, d)
        if c > 0.02:
            pw = text_width(price, 38, 700) / 2 + 22
            pill = wob(rrect(-pw, -34, pw, 34, 30), r, True, 0.5)
            inner += group(f'<path d="{path_d(pill, True)}" fill="{RED}"/>', 664, yy, c)
            html += label(price, 664, yy - 2, 38, 700, WHITE, c)
    if k < 1 or shp is not BIG:
        sx = hw / BIG[2]
        inner = f'<g transform="translate({x - BIG[0] * sx:.1f} {y - BIG[1] * sx:.1f}) scale({sx:.4f})">{inner}</g>'
    return out + inner, html


def shape_at(f):
    t, k = f / FPS, shot(f)
    x, y, s = head(f)
    sun = (x, y + 165, 318, 306, 2.0, 0.0)
    u = t - T.STARTS[k] / FPS
    cur = sun
    if t < MOVES[k][0][0]:
        g = max(0.0, ease_back(ramp(u, -0.10 if k == 0 else -0.04, 0.24), 1.4))
        return (sun[0], sun[1], sun[2] * g, sun[3] * g, 2.0, 0.0)
    for a, b, s0, s1 in MOVES[k]:
        if t >= a:
            cur = T.lerp_shape(sun if s0 == 'SUN' else s0, s1, ramp(t, a, b))
    return cur


def paper_menu(t, v, shp):
    """The printed menu: every new price is another reprint."""
    x, y = shp[0], shp[1]
    rng = np.random.default_rng(460 + v)
    a = o(4.20)
    ko = 1 - ramp(t, o(5.46), o(5.56))
    if not a <= t or ko <= 0:
        return '', ''
    out, html = '', label('المنيو', x, y - 196, 48, 700, BLACK, ease_back(ramp(t, a, a + 0.18)) * ko, -1.7)
    it = [ln(wob(seg(P(120, -140), P(-120, -140)), rng), 0, 7)]
    for j, yy in enumerate((-96, -52)):
        it += [ln(wob(seg(P(124, yy), P(20, yy)), rng), 1 + j, 12), ln(wob(seg(P(-66, yy), P(-124, yy)), rng), 1 + j, 12, RED)]
    out += group(svg_lines(it, [a + 0.05, a + 0.12, a + 0.18], t, dur=0.16), x, y, ko, -1.7)
    ts = (o(4.44), o(5.08), o(5.28))
    for j, (pr, t0) in enumerate(zip(('5,000', '6,000', '7,000'), ts)):
        yy = y + 18 + 88 * j
        html += label(pr, x, yy, 66, 700, BLACK, ease_back(ramp(t, t0, t0 + 0.14), 2.0) * ko, -1.7)
        if j < 2:
            out += strike(x - 108, x + 108, yy + 4, ease_out(ramp(t, ts[j + 1] - 0.12, ts[j + 1] + 0.02)) * (ko > 0.99), 470 + 10 * j + v)
    return out, html


def coins(t, v, shp):
    """Money leaving the paper."""
    out, t0 = '', o(4.50)
    for j in range(7):
        u = t - t0 - 0.075 * j
        if not 0 < u < 1.1:
            continue
        r = np.random.default_rng(480 + j)
        x = shp[0] - 110 + 220 * ((3 * j) % 7) / 6 + (-300 + 600 * ((3 * j) % 7) / 6 + r.uniform(-40, 40)) * u
        y = shp[1] - 150 - 1250 * u + 2300 * u * u
        w = abs(math.cos(5 * u + j)) * 0.75 + 0.25
        rr = 46 * min(1, u / 0.05)
        c = disc(0, 0, rr) * np.array([w, 1.0])
        c2 = disc(0, 0, rr * 0.52) * np.array([w, 1.0])
        out += group(f'<path d="{path_d(c, True)}" fill="{WHITE}" stroke="{BLACK}" stroke-width="8"/>'
                     f'<path d="{path_d(c2, True)}" fill="{RED}"/>', x, y, 1.0, 12 * math.sin(4 * u + j))
    return out


def layer(f, st):
    """(svg, html) behind the person."""
    t, k = f / FPS, shot(f)
    v = (f // 3) % 3
    harm = st[v]['harm']
    out, html = '', ''
    if k == 1:                                 # flat red: what the customer sees
        g = ease_io(ramp(t, S1 + 0.02, S1 + 0.30))
        shp = [a + (b - a) * g for a, b in zip(PHONE, BIG)]
        if g < 1:
            return wrap(harm, shp), ''
        return big_phone(t, v, harm, S1 + 0.22, o(8.74), o(9.26))
    if k == 3:                                 # white: the phone, then the profile and its link
        end = 1 - ease_io(ramp(t, LEN - 0.28, LEN - 0.05))
        if t < CARD[0] + 0.06:
            p = ease_back(ramp(t, S3 - 0.02, S3 + 0.20), 1.2) * (1 - ease_io(ramp(t, CARD[0] - 0.14, CARD[0] + 0.05)))
            if p > 0.03:
                shp = (BIG[0], BIG[1], BIG[2] * p, BIG[3] * p, BIG[4], 0.0)
                a, h = big_phone(t, v, harm, S3 - 9, S3 - 9, S3 - 9, BLACK, shp, p)
                out += a
                html += (f'<div class="abs" style="left:0;top:0;width:{W}px;height:{H}px;transform-origin:{BIG[0]}px {BIG[1]}px;'
                         f'transform:scale({p:.4f})">{h}</div>')
        if t >= CARD[0] and end > 0.01:
            kc, dy = T.card_place(t)
            out += (f'<g transform="translate({540 * (1 - kc):.2f} {470 * (1 - kc) + dy:.2f}) scale({kc:.4f})">'
                    f'{T.logo_and_card(t, v, harm, end)}</g>')
            html += TEXTS_CARD(f)
        return out, html
    # the street
    if k == 0 and t >= FLOOD[0]:               # the phone lights the street red
        r = 60 + 1900 * ease_io(ramp(t, *FLOOD)) ** 1.15
        out += f'<path d="{path_d(Blob(PHONE[0], PHONE[1], r, r, 2.0, 0.0, harm).outline(), True)}" fill="{RED}"/>'
    shp = shape_at(f)
    four = k == 2 and FOUR_T[0] - 0.02 <= t
    rng = np.random.default_rng(40 + v)
    if k == 0:                                 # out from behind the paper
        out += coins(t, v, shp)
    if shp[2] > 8 and not four:
        bl = Blob(*shp[:6], harm)
        out += dots_svg(spray(rng, bl, math.radians(205), 90, 0.30, 26, 1.7) + spray(rng, bl, math.radians(20), 60, 0.25, 22, 1.7), BLACK)
        out += f'<path d="{path_d(bl.outline(), True)}" fill="{WHITE}"/>'
        if k == 0 and t < MOVES[0][0][0]:
            pa = pencil_arc(rng, bl, math.radians(200), 1.1 * ramp(t, 0.15, 0.42) + 0.01, 1.10)
            out += f'<path d="{path_d(pa)}" fill="none" stroke="{WHITE}" stroke-width="5" stroke-linecap="round"/>'
    sw = 1.6 * math.sin(2.3 * t)

    def art(items, a, b, times, sc):
        if not a <= t < b:
            return ''
        return group(svg_lines(items, times, t, dur=0.16), shp[0], shp[1], sc * (1 - ramp(t, b - 0.08, b)), sw)
    if k == 0:
        a = o(3.62)
        out += art(st[v]['plate'], a, o(4.07), [a, a + 0.02, a + 0.04, a + 0.06, a + 0.05], 0.98)
        x1, h1 = paper_menu(t, v, shp)
        out += x1
        html += h1
        a = o(5.70)                            # «إحنا كدش»
        if a <= t < o(6.26):
            u = t - a
            body, _ = stamp_parts(blob_scale=max(0.02, ease_back(ramp(u, 0, 0.18), 1.6)), reveal=ramp(u, 0.02, 0.24),
                                  ndots=int(3 * ramp(u, 0.16, 0.28) + 0.01), spray_frac=0, arc_frac=ramp(u, 0.14, 0.26),
                                  boil=100 + v, name_seed=300 + v, amp=1.5, uid=900 + v)
            z = 0.56 * (1 - ramp(t, o(6.16), o(6.25)))
            if z > 0.02:
                out += f'<g transform="translate({shp[0] - 500 * z:.1f} {shp[1] - 500 * z:.1f}) scale({z:.4f})">{body}</g>'
        a = o(6.42)                            # the phone
        if a <= t:
            rg = np.random.default_rng(490 + v)
            it = [ln(wob(seg(P(28, -226), P(-28, -226)), rg, amp=0.4), 0, 11), ln(wob(seg(P(96, -186), P(-20, -186)), rg), 0, 18)]
            for j in range(4):
                y = -122 + 88 * j
                it += [ln(wob(rrect(52, y - 28, 108, y + 28, 12), rg, True, 0.4), 1 + j, 6, closed=True),
                       ln(wob(seg(P(28, y - 10), P(-36, y - 10)), rg, amp=0.4), 1 + j, 10),
                       ln(wob(seg(P(-66, y + 10), P(-106, y + 10)), rg, amp=0.4), 1 + j, 15, RED)]
            out += group(svg_lines(it, [a + 0.05 * j for j in range(5)], t, dur=0.16), shp[0], shp[1], 1.0, -1.1)
        return out, html
    a = o(13.70)
    out += art(st[v]['store'], a, o(14.48), [a, a + 0.08, a + 0.14, a + 0.18], 1.06)
    if o(14.66) <= t < FOUR_T[0]:              # the owner types a new price
        a = o(14.66)
        z = 1 - ramp(t, FOUR_T[0] - 0.09, FOUR_T[0])
        old, new = '5,000', '4,500'
        t_del, t_new = o(15.02), o(15.27)
        n0 = 5 - int(round(5 * ramp(t, t_del, t_del + 0.18)))
        n1 = int(round(5 * ramp(t, t_new, t_new + 0.22)))
        txt = old[:n0] if t < t_new else new[:n1]
        rg = np.random.default_rng(510 + v)
        out += group(svg_lines([ln(wob(rrect(-196, -92, 196, 40, 26), rg, True, 0.7), 0, 8, closed=True),
                                ln(wob(rrect(-86, 66, 86, 130, 30), rg, True, 0.6), 1, 0, f=RED, closed=True),
                                ln(wob(np.array([[24, 84], [-6, 114], [-26, 97]], float), rg, amp=0.4), 2, 11, WHITE)],
                               [a, a + 0.10, o(15.52)], t, dur=0.18), shp[0], shp[1], z)
        html += label(txt, shp[0], shp[1] - 30, 92, 700, BLACK if t < t_new else RED, ease_back(ramp(t, a + 0.02, a + 0.2)) * z)
        if int(t * 5) % 2 == 0 or t_del < t < t_new + 0.24:                      # caret
            cw = (text_width(txt, 92, 700) if txt else 0) / 2 + 14
            out += (f'<path d="M{shp[0] + cw:.1f} {shp[1] - 66:.1f}V{shp[1] + 12:.1f}" stroke="{BLACK}" stroke-width="{7 * z:.1f}" '
                    f'stroke-linecap="round"/>')
    if four:
        back = ease_io(ramp(t, FOUR_T[1] - 0.02, FOUR_T[1] + 0.22))      # everything gathers in the dashboard
        for j, (x, y) in enumerate(FOUR):
            a = FOUR_T[0] + 0.05 * j
            z = ease_back(ramp(t, a, a + 0.22), 1.7)
            if j == 0 and t < a + 0.22:        # the first grows out of the editor's paper
                z = ramp(t, a, a + 0.18)
            z *= 1 - back
            if z <= 0.03:
                continue
            x, y = x + (DASH[0] - x) * back, y + (DASH[1] - y) * back
            hot = t >= FLIP
            kick = 1 + 0.13 * math.sin(math.pi * ramp(t, FLIP, FLIP + 0.24))
            rg = np.random.default_rng(530 + 7 * j + v)
            r = ramp(t, FLIP, FLIP + 0.42)
            if 0 < r < 1:
                out += (f'<circle cx="{x}" cy="{y}" r="{120 + 120 * ease_out(r):.1f}" fill="none" stroke="{WHITE}" '
                        f'stroke-width="{16 * (1 - r) + 1:.1f}"/>')
            inner = wrap(harm, (0, 0, 106, 166, 6.0, 0.0))
            inner += svg_lines([ln(wob(seg(P(18, -140), P(-18, -140)), rg, amp=0.3), 0, 9),
                                ln(wob(seg(P(66, 122), P(-66, 122)), rg, amp=0.4), 0, 9), ln(wob(seg(P(66, 96), P(0, 96)), rg, amp=0.4), 0, 9)])
            inner += group(svg_lines(dish(DISHES[j][0], rg)), 0, -66, 1.08)
            pill = wob(rrect(-84, 4, 84, 72, 30), rg, True, 0.5)
            inner += f'<path d="{path_d(pill, True)}" fill="{RED if hot else PINK}"/>'
            out += group(inner, x, y, z * kick)
            html += label('4,500' if hot else '5,000', x, y + 36 * z * kick, 44, 700, WHITE if hot else BLACK, z * kick)
        a = FOUR_T[1] + 0.02
        p = ramp(t, a, a + 0.24)
        if p > 0:                              # the dashboard, which then fills the page
            w = ease_io(ramp(t, *WIDE))
            e = ease_back(p, 1.3)
            d = (DASH[0] + (540 - DASH[0]) * w, DASH[1] + (900 - DASH[1]) * w, DASH[2] * e * (1 + 2.6 * w), DASH[3] * e * (1 + 5.6 * w), DASH[4], 0.0)
            out += wrap(harm, d)
            if w < 0.7:
                out += (f'<g opacity="{1 - ramp(w, 0.05, 0.6):.2f}">' + group(svg_lines(
                    T.art_dash(np.random.default_rng(300 + v), ramp(t, a + 0.08, a + 0.60)),
                    [a + 0.08, a + 0.16, a + 0.12, a + 0.28, a + 0.44], t, dur=0.2), d[0], d[1], 1.12 * (1 + 0.7 * w), sw) + '</g>')
    return out, html


# ---------------------------------------------------------------------------
# sound
def audio(path):
    """114 bpm: every cut falls on a beat (8, 12 and 20 beats in)."""
    kit = T.B.audio_kit(83)
    au, hz, bloop, swish = kit.au, kit.hz, kit.bloop, kit.swish
    beat = 0.525
    bars = [(0.0, 38, [54, 57, 61, 64], [74, 78, 81, 78]), (4 * beat, 47, [54, 57, 61, 62], [71, 74, 78, 74]),
            (8 * beat, 43, [55, 59, 62, 66], [67, 71, 74, 78]), (12 * beat, 45, [57, 61, 64, 66], [69, 73, 76, 81]),
            (16 * beat, 47, [54, 57, 61, 62], [71, 74, 78, 81]), (20 * beat, 43, [55, 59, 62, 66], [67, 74, 78, 83]),
            (LEN, 38, [54, 57, 61, 64], [])]
    mus, mwet, drums, fx, fwet = T.bed(kit, beat, bars, hold=(7, 8))

    def bell(m, t0, g, pan=0.0, d=1.6):
        q = au.bell(hz(m), d)
        fx.add(q, t0, g, pan)
        fwet.add(q, t0, g, pan)
    fx.add(swish(0.45, 500, 3200), 0.0, 0.14, -0.2)
    fx.add(bloop(420, 160, 0.3), 0.04, 0.14)
    for (a, b, *_), pan in zip(MOVES[0] + MOVES[2], (0.4, -0.4, 0.4, -0.4, -0.4, 0.4)):
        fx.add(swish(b - a + 0.08, 700, 2600), a, 0.09, pan)
        fx.add(bloop(560, 210, 0.22), b - 0.05, 0.12, pan)
    bell(83, o(3.70), 0.05, 0.3, 0.8)                                 # the plate
    fx.add(kit.pencil_noise(0.35), o(4.32), 0.06, -0.4)
    for j in range(7):                                                # coins
        bell(95 - 2 * j, o(4.50) + 0.075 * j, 0.035, -0.4, 0.5)
    for a in (o(5.08), o(5.28)):                                      # crossed out
        fx.add(kit.pencil_noise(0.13), a - 0.12, 0.13, -0.4)
        fx.add(au.tek(0.05, 1.2), a, 0.08, -0.4)
    fx.add(au.kick(0.6, 130, 44), o(5.72), 0.24)                      # the stamp
    fx.add(kit.pencil_noise(0.24), o(5.72), 0.07, 0.4)
    for j in range(4):
        fx.add(bloop(700 + 70 * j, 480, 0.09), o(6.46) + 0.05 * j, 0.05, -0.4)
    fx.add(au.whoosh(FLOOD[1] - FLOOD[0] + 0.12, 250, 4200, rise=True), FLOOD[0] - 0.08, 0.17)
    fx.add(au.kick(0.9, 92, 36), S1, 0.30)
    fx.add(bloop(460, 150, 0.32), S1 + 0.14, 0.15, 0.3)               # the big phone
    for j in range(4):                                                # dishes, prices
        fx.add(bloop(520 + 90 * j, 380 + 60 * j, 0.12), o(8.74) + 0.09 * j, 0.09, 0.4)
        bell(81 + (0, 2, 5, 9)[j], o(9.26) + 0.07 * j, 0.045, 0.4, 0.9)
    fx.add(au.kick(0.7, 120, 42), S2, 0.24)
    for j in range(4):                                                # typing
        fx.add(au.tek(0.04, 1.5), o(15.02) + 0.045 * j, 0.07, 0.3)
        fx.add(au.tek(0.04, 1.8), o(15.27) + 0.055 * j, 0.09, 0.3)
    bell(86, o(15.52), 0.08, 0.3)
    for j in range(4):                                                # four phones, then all at once
        fx.add(bloop(480 + 70 * j, 240, 0.18), FOUR_T[0] + 0.05 * j, 0.09, (-0.5, 0.5)[j % 2])
    for m in (81, 86, 90):
        bell(m, FLIP, 0.06)
    fx.add(au.kick(0.6, 130, 44), FLIP, 0.22)
    fx.add(swish(0.30, 2400, 700), FOUR_T[1], 0.09, -0.3)
    for j in range(5):
        fx.add(bloop(420 + 90 * j, 260 + 60 * j, 0.12), FOUR_T[1] + 0.12 + 0.06 * j, 0.06, -0.4)
    fx.add(swish(0.34, 500, 3400), WIDE[0] - 0.04, 0.13)
    fx.add(au.kick(0.7, 130, 44), S3, 0.28)
    fx.add(swish(0.36, 2600, 700), CARD[0] - 0.06, 0.08, 0.2)
    fx.add(kit.pencil_noise(0.32), CARD[0] + 0.06, 0.05)
    fx.add(bloop(640, 260, 0.2), T.LINK + 0.03, 0.13)
    fx.add(au.tek(0.05, 1.6), T.TAP, 0.14, -0.2)
    bell(93, T.TAP + 0.03, 0.08, -0.1)
    fx.add(swish(0.34, 2600, 350), LEN - 0.32, 0.12)
    T.mixdown(path, kit, mus, mwet, drums, fx, fwet)


# ---------------------------------------------------------------------------
def boil_states():
    st = T_states()
    for v, q in enumerate(st):
        rng = np.random.default_rng(600 + v)
        q.update(plate=art_plate(rng), store=art_store(rng))
    return st


def layer_back(f, st):
    out, HTML[f] = layer(f, st)
    return out


HTML = {}
T_states, TEXTS_CARD = T.boil_states, T.texts_back
T.boil_states, T.layer_back, T.texts_back = boil_states, layer_back, HTML.pop
T.world, T.camera, T.audio, T.fix_matte = world, camera, audio, fix_matte

if __name__ == '__main__':
    T.main()
