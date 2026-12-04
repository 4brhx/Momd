#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
كدش (Kadash): logo system generator.

Same visual language as the shababeek reel: red / white / black, hand-drawn
lines that "boil", organic red blobs, black spray dots, pencil arcs and the
8-point star from the planter drawing.

The name is drawn as one bent iron bar: كـ with a long base rail running under
the د, and a ش whose bowl ends in a wrought-iron scroll. The three dots of ش are
diamonds, like the calligrapher's pen dot and the diamonds in the grilles.

Everything is built here as vector geometry and written as SVG; raster.js
renders PNGs with headless Chromium.
"""
import math

import numpy as np

# palette (sampled from the reel)
RED = '#D91D26'
WHITE = '#FFFFFF'
BLACK = '#0B0707'
PINK = '#F5D3CF'
ORANGE = '#E8361E'
DARKRED = '#A8121B'


# ---------------------------------------------------------------------------
# curves (screen coordinates: x right, y down; baseline of the name is y = 0)
def P(x, y):
    return np.array([x, y], float)


def cubic(p0, p1, p2, p3, n=80):
    t = np.linspace(0, 1, n)[:, None]
    return (1 - t) ** 3 * p0 + 3 * (1 - t) ** 2 * t * p1 + 3 * (1 - t) * t ** 2 * p2 + t ** 3 * p3


def seg(p0, p1, n=30):
    t = np.linspace(0, 1, n)[:, None]
    return (1 - t) * p0 + t * p1


def arc(c, r0, r1, a0, a1, n=80):
    a = np.linspace(a0, a1, n)
    r = np.linspace(r0, r1, n)
    return np.stack([c[0] + r * np.cos(a), c[1] + r * np.sin(a)], 1)


def join(*parts):
    out = [parts[0]]
    for p in parts[1:]:
        out.append(p[1:] if np.allclose(out[-1][-1], p[0], atol=1e-6) else p)
    return np.concatenate(out)


def resample(pts, step=2.0):
    d = np.r_[0, np.cumsum(np.hypot(*np.diff(pts, axis=0).T))]
    n = max(2, int(d[-1] / step) + 1)
    s = np.linspace(0, d[-1], n)
    return np.stack([np.interp(s, d, pts[:, 0]), np.interp(s, d, pts[:, 1])], 1), s


def smooth_noise(rng, s, wl):
    """1-D value noise along arc length s, knots every wl units."""
    x = np.asarray(s, float) / wl
    v = rng.normal(0, 1, int(x.max()) + 3)
    i = np.floor(x).astype(int)
    f = x - i
    f = (1 - np.cos(np.pi * f)) / 2
    return v[i] * (1 - f) + v[i + 1] * f


def wobble(pts, rng, amp=2.0, wl=90.0, jitter=0.0, step=2.0, closed=False):
    """Hand tremor: smooth sideways drift along the line."""
    if closed:
        pts = np.vstack([pts, pts[:1]])
    q, s = resample(pts, step)
    tan = np.gradient(q, axis=0)
    tan /= np.linalg.norm(tan, axis=1, keepdims=True) + 1e-9
    nrm = np.stack([-tan[:, 1], tan[:, 0]], 1)
    d = amp * (smooth_noise(rng, s, wl) + 0.35 * smooth_noise(rng, s, wl / 3.5))
    if jitter:
        d = d + rng.normal(0, jitter, len(s))
    if closed:  # keep the loop closed
        d = d - np.linspace(0, d[-1] - d[0], len(d))
    return q + nrm * d[:, None]


def path_d(pts, closed=False):
    s = 'M' + ' L'.join(f'{x:.1f} {y:.1f}' for x, y in pts)
    return s + ('Z' if closed else '')


def polylen(pts):
    return float(np.hypot(*np.diff(pts, axis=0).T).sum())


def truncate(pts, length):
    """First `length` units of a polyline (None when nothing is visible)."""
    if length <= 0:
        return None
    d = np.r_[0, np.cumsum(np.hypot(*np.diff(pts, axis=0).T))]
    if length >= d[-1]:
        return pts
    i = int(np.searchsorted(d, length))
    f = (length - d[i - 1]) / max(d[i] - d[i - 1], 1e-9)
    return np.vstack([pts[:i], pts[i - 1] + (pts[i] - pts[i - 1]) * f])


# ---------------------------------------------------------------------------
# the name
class Name:
    """Centre lines of كدش (in name units) + the three diamond dots."""

    def __init__(self, curl='in', kashida=1.0):
        self.curl = curl
        self.kashida = kashida

    def strokes(self):
        k = self.kashida
        dx = (k - 1.0) * 120           # stretch of the base rail moves ك right
        S = []
        # ك (diagonal + belly) running into the long base rail and the foot of د
        T, J = P(750 + dx, -300), P(600 + dx, -148)
        belly = cubic(J, P(720 + dx, -152), P(778 + dx, -6), P(700 + dx, 0), 90)
        S.append(join(seg(T, J, 60), belly, seg(P(700 + dx, 0), P(398, 0), 120)))
        # head of د rising from the rail
        S.append(cubic(P(465, -114), P(471, -76), P(489, -40), P(490, 0), 40))
        # ش: teeth as cups, the third tooth is the right arm of the bowl
        top, r = -94.0, 31.0
        x1, x2, x3 = 320.0, 258.0, 196.0
        S.append(join(seg(P(x1, top), P(x1, -r), 20), arc(P((x1 + x2) / 2, -r), r, r, 0, math.pi, 40),
                      seg(P(x2, -r), P(x2, top), 20)))
        S.append(arc(P((x2 + x3) / 2, -r), r, r, 0, math.pi, 40))
        bowl = join(seg(P(x3, top), P(x3, -12), 30),
                    cubic(P(x3, -12), P(x3, 104), P(2, 118), P(0, -34), 110))
        S.append(join(bowl, self._scroll(P(0, -34))))
        return S

    def _scroll(self, p):
        """Wrought-iron scroll at the end of the bowl (heading up at p)."""
        r0, r1 = 44.0, 20.0
        if self.curl == 'in':        # curls clockwise, into the bowl
            c = P(p[0] + r0, p[1])
            return arc(c, r0, r1, math.pi, math.pi + 1.38 * math.pi, 90)
        c = P(p[0] - r0, p[1])       # curls counter-clockwise, outward
        return arc(c, r0, r1, 0.0, -1.32 * math.pi, 90)

    def scroll_end(self):
        return self.strokes()[-1][-1]

    @staticmethod
    def dots():
        out = []
        for cx, cy in ((258, -206), (226, -153), (290, -153)):
            hx, hy = 17.0, 20.5
            out.append(np.array([[cx, cy - hy], [cx + hx, cy], [cx, cy + hy], [cx - hx, cy]], float))
        return out


def star_polygon(cx, cy, R, rot=0.0):
    """8-point star from two squares (outer radius R)."""
    pts = []
    for k in range(16):
        a = rot - math.pi / 2 + k * math.pi / 8
        rr = R if k % 2 == 0 else R * 0.7654
        pts.append((cx + rr * math.cos(a), cy + rr * math.sin(a)))
    return np.array(pts)


# ---------------------------------------------------------------------------
# blob (same shape model as the reel)
def make_harm(rng, amp=0.035, rough=0.004):
    h = [(k, amp * rng.uniform(0.35, 1.0) / k ** 0.5, rng.uniform(0, 2 * math.pi)) for k in range(2, 7)]
    h += [(k, rough * rng.uniform(0.5, 1.0), rng.uniform(0, 2 * math.pi)) for k in (11, 17, 29, 43)]
    return h


class Blob:
    def __init__(self, cx, cy, rx, ry, n=2.0, rot=0.0, harm=None):
        self.cx, self.cy, self.rx, self.ry, self.n, self.rot, self.harm = cx, cy, rx, ry, n, rot, harm or []

    def radius(self, th):
        ct = np.abs(np.cos(th)) + 1e-6
        st = np.abs(np.sin(th)) + 1e-6
        R = ((ct / self.rx) ** self.n + (st / self.ry) ** self.n) ** (-1.0 / self.n)
        w = 1.0
        for k, a, p in self.harm:
            w = w + a * np.cos(k * th + p)
        return R * w

    def point(self, th, d_extra=0.0, mult=1.0):
        th = np.asarray(th, float)
        R = self.radius(th) * mult + d_extra
        u, v = R * np.cos(th), R * np.sin(th)
        c, s = math.cos(self.rot), math.sin(self.rot)
        return self.cx + c * u - s * v, self.cy + s * u + c * v

    def outline(self, n=360):
        th = np.linspace(0, 2 * math.pi, n, endpoint=False)
        x, y = self.point(th)
        return np.stack([x, y], 1)


def spray(rng, blob, th_c, count, spread=0.28, dist=26.0, scale=1.0, rmax=2.8):
    """Black spray dots hugging the blob edge around angle th_c."""
    th = th_c + rng.normal(0, spread, count)
    d = np.abs(rng.normal(0, dist * scale, count)) + 2.0 * scale
    x, y = blob.point(th, d)
    r = np.minimum(0.55 + rng.exponential(0.5, count), rmax) * scale
    return list(zip(x, y, r))


def pencil_arc(rng, blob, th0, span, mult=1.07, jit=0.8, n=None):
    n = n or max(12, int(span * 50))
    th = np.linspace(th0, th0 + span, n)
    m = mult + 0.015 * np.sin(np.linspace(0, rng.uniform(2, 5), n))
    x, y = blob.point(th, 0.0, m)
    return np.stack([x + rng.normal(0, jit, n), y + rng.normal(0, jit, n)], 1)


def dots_svg(marks, color):
    return f'<g fill="{color}">' + ''.join(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="{r:.2f}"/>' for x, y, r in marks) + '</g>'


# ---------------------------------------------------------------------------
# name artwork (vector)
class NameArt:
    """The name placed in a canvas: scale s, origin (ox, oy) = baseline start of the bbox."""

    def __init__(self, seed=1, width=19.0, amp=1.2, double=False, curl='in', kashida=1.0):
        rng = np.random.default_rng(seed)
        self.name = Name(curl, kashida)
        self.width = width
        self.lines = [wobble(s, rng, amp, 170.0) for s in self.name.strokes()]
        self.ghost = [wobble(s, rng, amp * 1.25, 70.0) for s in self.name.strokes()] if double else []
        self.dia = []
        for d in self.name.dots():
            j = rng.normal(0, 0.8, 2)
            self.dia.append(wobble(d + j, rng, 0.35, 40.0, closed=True, step=1.5))
        self.ball = self.lines[-1][-1]
        allp = np.vstack(self.lines + self.dia)
        h = width / 2
        self.x0, self.y0 = allp[:, 0].min() - h, allp[:, 1].min() - h
        self.x1, self.y1 = allp[:, 0].max() + h, allp[:, 1].max() + h

    @property
    def size(self):
        return self.x1 - self.x0, self.y1 - self.y0

    def svg(self, color, transform='', ball=True, ghost_opacity=0.85, reveal=1.0, ndots=3):
        """reveal: fraction of the bar drawn so far (writing order: ك, د, ش);
        ndots: how many of the three diamonds are placed."""
        w = self.width
        lines = self.lines
        if reveal < 1.0:
            left = reveal * sum(polylen(p) for p in self.lines)
            lines = []
            for p in self.lines:
                q = truncate(p, left)
                left -= polylen(p)
                if q is not None and len(q) > 1:
                    lines.append(q)
            ball = False
        g = [f'<g transform="{transform}">' if transform else '<g>']
        g.append(f'<g fill="none" stroke="{color}" stroke-width="{w:.2f}" stroke-linecap="round" '
                 f'stroke-linejoin="round">')
        g += [f'<path d="{path_d(p)}"/>' for p in lines]
        g.append('</g>')
        if self.ghost:
            g.append(f'<g fill="none" stroke="{color}" stroke-width="{w * 0.62:.2f}" stroke-linecap="round" '
                     f'stroke-linejoin="round" opacity="{ghost_opacity}">')
            g += [f'<path d="{path_d(p)}"/>' for p in self.ghost]
            g.append('</g>')
        g.append(f'<g fill="{color}">' + ''.join(f'<path d="{path_d(d, True)}"/>' for d in self.dia[:ndots]))
        if ball:
            g.append(f'<circle cx="{self.ball[0]:.1f}" cy="{self.ball[1]:.1f}" r="{w * 0.78:.2f}"/>')
        g.append('</g></g>')
        return ''.join(g)


def svg_doc(w, h, body, bg=None, view=None):
    vb = view or f'0 0 {w} {h}'
    back = f'<rect x="-10%" y="-10%" width="120%" height="120%" fill="{bg}"/>' if bg else ''
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="{vb}">'
            f'{back}{body}</svg>')


# ---------------------------------------------------------------------------
# logo compositions
def fit(art, box_w, cx, cy, anchor_y=None):
    """transform placing the name with width box_w, centred at (cx, cy).
    anchor_y (name units) is put at cy instead of the bbox centre."""
    w, h = art.size
    s = box_w / w
    ay = (art.y0 + art.y1) / 2 if anchor_y is None else anchor_y
    tx = cx - (art.x0 + w / 2) * s
    ty = cy - ay * s
    return s, tx, ty


def stamp_parts(seed=7, size=1000, name_seed=3, guide=False, amp=1.2, blob_scale=1.0, reveal=1.0, ndots=3,
                spray_frac=1.0, arc_frac=1.0, boil=None, uid=None):
    """Primary logo: the name in white on a red blob; where the bar leaves the
    blob it turns black (the reel's rule). Returns (svg body, bbox).
    The extra arguments drive the animated version: blob_scale, reveal,
    ndots, spray_frac, arc_frac; boil = rng seed that jitters the blob shape."""
    rng = np.random.default_rng(seed)
    art = NameArt(seed=name_seed, amp=amp)
    s, tx, ty = fit(art, size * 0.80, size * 0.5, size * 0.5, anchor_y=-62)
    tr = f'translate({tx:.2f} {ty:.2f}) scale({s:.5f})'
    harm = make_harm(rng, 0.045, 0.0022)
    if boil is not None:
        br = np.random.default_rng(boil)
        harm = [(k, a * br.uniform(0.8, 1.2), p + br.normal(0, 0.12)) for k, a, p in harm]
    blob = Blob(size * 0.505, size * 0.505, size * 0.375 * blob_scale, size * 0.235 * blob_scale, 2.25, -0.04, harm)
    outline = blob.outline()
    cid = f'kb{uid if uid is not None else seed}'
    clip = f'<clipPath id="{cid}"><path d="{path_d(outline, True)}"/></clipPath>'
    parts = [f'<defs>{clip}</defs>', f'<path d="{path_d(outline, True)}" fill="{RED}"/>']
    pts = [outline]
    if guide:   # pencil baseline guide, like a calligrapher's ruled line
        g = wobble(np.array([[size * 0.03, ty + 3], [size * 0.97, ty - 2]]), rng, 1.2, 140.0)
        parts.append(f'<path d="{path_d(g)}" fill="none" stroke="{BLACK}" stroke-width="{size * 0.0022:.2f}" '
                     f'stroke-linecap="round"/>')
    if reveal > 0 or ndots > 0:
        parts.append(art.svg(BLACK, tr, reveal=reveal, ndots=ndots))
        parts.append(f'<g clip-path="url(#{cid})">{art.svg(WHITE, tr, reveal=reveal, ndots=ndots)}</g>')
    hw = art.width / 2
    pts.append(np.array([[art.x0 * s + tx, art.y0 * s + ty], [art.x1 * s + tx, art.y1 * s + ty]]))
    marks = spray(rng, blob, math.radians(200), 260, 0.30, 24, size / 1000) + \
        spray(rng, blob, math.radians(20), 150, 0.22, 18, size / 1000)
    if spray_frac < 1.0:
        keep = np.random.default_rng(seed + 99).random(len(marks)) < spray_frac
        marks = [m for m, k in zip(marks, keep) if k]
    if marks:
        parts.append(dots_svg(marks, BLACK))
        pts.append(np.array([[x - r, y - r] for x, y, r in marks] + [[x + r, y + r] for x, y, r in marks]))
    for th0, span, m in ((math.radians(215), 1.05, 1.09), (math.radians(-10), 0.75, 1.06)):
        a = pencil_arc(rng, blob, th0, span, m)
        if arc_frac < 1.0:
            a = truncate(a, polylen(a) * arc_frac)
        if a is not None and len(a) > 1:
            parts.append(f'<path d="{path_d(a)}" fill="none" stroke="{BLACK}" stroke-width="{size * 0.0024:.2f}" '
                         f'stroke-linecap="round"/>')
            pts.append(a)
    allp = np.vstack(pts)
    pad = hw * s + size * 0.01
    bbox = (allp[:, 0].min() - pad, allp[:, 1].min() - pad, allp[:, 0].max() + pad, allp[:, 1].max() + pad)
    return ''.join(parts), bbox


def stamp(seed=7, size=1000, name_seed=3, guide=False):
    return stamp_parts(seed, size, name_seed, guide)[0]


def symbol(seed=11, size=1000, catch=True, ring=True):
    """The eye / star: the planter's 8-point star as a black pupil in a red blob."""
    rng = np.random.default_rng(seed)
    c = size / 2
    blob = Blob(c, c, size * 0.37, size * 0.37, 2.0, 0.0, make_harm(rng, 0.05, 0.0022))
    outline = blob.outline()
    parts = [f'<path d="{path_d(outline, True)}" fill="{RED}"/>']
    st = wobble(star_polygon(c, c, size * 0.215, 0.0), rng, size * 0.0014, size * 0.06, closed=True, step=1.0)
    parts.append(f'<path d="{path_d(st, True)}" fill="{BLACK}"/>')
    if catch:
        parts.append(f'<circle cx="{c + size * 0.066:.1f}" cy="{c - size * 0.064:.1f}" r="{size * 0.024:.1f}" '
                     f'fill="{WHITE}"/>')
    parts.append(dots_svg(spray(rng, blob, math.radians(140), 230, 0.30, 24, size / 1000), BLACK))
    if ring:
        a = pencil_arc(rng, blob, math.radians(-75), 1.15, 1.08)
        parts.append(f'<path d="{path_d(a)}" fill="none" stroke="{BLACK}" stroke-width="{size * 0.0026:.2f}" '
                     f'stroke-linecap="round"/>')
    return ''.join(parts)


def wordmark(color, seed=3, height=None):
    """(svg body, w, h) of the bare name, tight box with a small margin."""
    art = NameArt(seed=seed)
    w, h = art.size
    m = 24.0
    body = art.svg(color, f'translate({m - art.x0:.2f} {m - art.y0:.2f})')
    return body, w + 2 * m, h + 2 * m


def lockup(color_word=RED, seed=3, sym_seed=11):
    """Horizontal lockup: the star (right, read first) + the name (left)."""
    art = NameArt(seed=seed)
    w, h = art.size
    sym_d = 1000.0                       # symbol drawn in a 1000 box
    k = (h * 1.18) / (sym_d * 0.80)      # symbol blob ~ name height
    gap = h * 0.22
    total_w = w + gap + sym_d * k
    total_h = max(h, sym_d * k)
    m = 30.0
    body = (art.svg(color_word, f'translate({m - art.x0:.2f} {m + (total_h - h) / 2 - art.y0:.2f})') +
            f'<g transform="translate({m + w + gap:.2f} {m:.2f}) scale({k:.5f})">{symbol(sym_seed)}</g>')
    return body, total_w + 2 * m, total_h + 2 * m


def avatar(seed=5, size=1080):
    """Profile picture: black star pupil on full red (reads in a circle crop)."""
    rng = np.random.default_rng(seed)
    c = size / 2
    parts = [f'<rect width="{size}" height="{size}" fill="{RED}"/>']
    ring = Blob(c, c, size * 0.33, size * 0.33, 2.0, 0.0, make_harm(rng, 0.04, 0.002))
    a = pencil_arc(rng, ring, math.radians(-80), 1.5, 1.0)
    parts.append(f'<path d="{path_d(a)}" fill="none" stroke="{BLACK}" stroke-width="{size * 0.0035:.2f}" '
                 f'stroke-linecap="round"/>')
    st = wobble(star_polygon(c, c, size * 0.255, 0.0), rng, size * 0.0014, size * 0.06, closed=True, step=1.0)
    parts.append(f'<path d="{path_d(st, True)}" fill="{BLACK}"/>')
    parts.append(f'<circle cx="{c + size * 0.078:.1f}" cy="{c - size * 0.076:.1f}" r="{size * 0.028:.1f}" '
                 f'fill="{WHITE}"/>')
    parts.append(dots_svg(spray(rng, ring, math.radians(135), 260, 0.33, 20, size / 1000), BLACK))
    return ''.join(parts)


# ---------------------------------------------------------------------------
# icon set (100 x 100 box), drawn with the same bar as the name
def _icons():
    I = {}
    I['star'] = dict(lines=[np.vstack([star_polygon(50, 50, 40), star_polygon(50, 50, 40)[:1]])], fills=[])
    win = join(seg(P(25, 88), P(25, 42)), arc(P(50, 42), 25, 25, math.pi, 2 * math.pi, 60), seg(P(75, 42), P(75, 88)))
    I['window'] = dict(lines=[win, seg(P(25, 88), P(75, 88)), seg(P(50, 17), P(50, 88)), seg(P(25, 60), P(75, 60))],
                       fills=[])
    door = join(seg(P(22, 92), P(22, 36)), arc(P(50, 36), 28, 28, math.pi, 2 * math.pi, 60), seg(P(78, 36), P(78, 92)))
    I['door'] = dict(lines=[door, seg(P(50, 8), P(50, 92)), seg(P(16, 92), P(84, 92))],
                     fills=[('circle', 42, 62, 4.2), ('circle', 58, 62, 4.2)])
    fence = [seg(P(8, 40), P(92, 40)), seg(P(8, 86), P(92, 86))]
    tips = []
    for x in (20, 40, 60, 80):
        fence.append(seg(P(x, 86), P(x, 24)))
        tips.append(('poly', [(x, 10), (x + 7, 21), (x, 27), (x - 7, 21)]))
    I['railing'] = dict(lines=fence, fills=tips)
    # S-scroll: two clockwise curls, point-symmetric about the centre
    c1 = P(62, 33)
    a0 = math.atan2(50 - c1[1], 50 - c1[0])
    r0 = math.hypot(50 - c1[0], 50 - c1[1])
    upper = arc(c1, r0, 6.5, a0, a0 + 1.7 * math.pi, 90)
    lower = 2 * P(50, 50) - upper
    I['scroll'] = dict(lines=[join(upper[::-1], lower)], fills=[('circle', *upper[-1], 4.6), ('circle', *lower[-1], 4.6)])
    body = [seg(P(30, 82), P(76, 36)), seg(P(18, 70), P(64, 24))]
    I['pencil'] = dict(lines=body + [seg(P(76, 36), P(64, 24)), seg(P(30, 82), P(12, 88)), seg(P(18, 70), P(12, 88)),
                                     seg(P(68, 28), P(80, 40))], fills=[('poly', [(12, 88), (16, 76), (24, 84)])])
    lid_t = cubic(P(8, 50), P(30, 18), P(70, 18), P(92, 50), 50)
    lid_b = cubic(P(8, 50), P(30, 82), P(70, 82), P(92, 50), 50)
    I['eye'] = dict(lines=[lid_t, lid_b], fills=[('star', 50, 50, 17)])
    return I


ICONS = _icons()
ICON_NAMES = ['star', 'window', 'door', 'railing', 'scroll', 'pencil', 'eye']


def icon_svg(name, color, stroke=7.0, seed=1, transform=''):
    rng = np.random.default_rng(seed)
    ic = ICONS[name]
    g = [f'<g transform="{transform}">' if transform else '<g>',
         f'<g fill="none" stroke="{color}" stroke-width="{stroke:.2f}" stroke-linecap="round" stroke-linejoin="round">']
    g += [f'<path d="{path_d(wobble(l, rng, 0.45, 40.0, step=0.8))}"/>' for l in ic['lines']]
    g.append(f'</g><g fill="{color}">')
    for f in ic['fills']:
        if f[0] == 'circle':
            g.append(f'<circle cx="{f[1]}" cy="{f[2]}" r="{f[3]}"/>')
        elif f[0] == 'poly':
            g.append(f'<path d="{path_d(np.array(f[1], float), True)}"/>')
        elif f[0] == 'star':
            g.append(f'<path d="{path_d(star_polygon(f[1], f[2], f[3]), True)}"/>')
    g.append('</g></g>')
    return ''.join(g)
