#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Hand-drawn red / white / black reel built from "photo + line drawing" cards.

Look & structure follow a reference reel: frame-by-frame animation on twos
(12 drawings per second inside a 24 fps file), boiling hand-drawn lines,
organic red blobs, black spray dots, hand-lettered words and an infinite-zoom
loop (the video ends by zooming into the "pupil" it starts from).

Each input image is a 4:5 card: photo on the top half, line drawing (dark
lines on cream paper) on the bottom half. Image 1 must be the planter with the
8-point star (it plays the "eye"); images 2-11 are shown in the given order.

Needs numpy, scipy, Pillow (with libraqm for Arabic shaping) and two Google
Fonts in FONT_DIR: Marhey.ttf and Vibes.ttf.

usage:
  python3 make_reel.py --images 1.jpg ... 11.jpg --fonts FONT_DIR --out OUT_DIR
          [--units 0-119] [--cache CACHE_DIR]
Writes OUT_DIR/u_000.png ... (one PNG per drawing; each is held for 2 frames).
See render.sh for the full pipeline (frames + soundtrack + MP4).
"""
import argparse
import math
import os

import numpy as np
from PIL import Image, ImageDraw, ImageFont
from scipy import ndimage as ndi

# --------------------------------------------------------------------------
# format / timing
W, H = 1080, 1920
UPB = 5                     # drawings per beat (144 BPM, on twos @ 24 fps)
N_BEATS = 24                # 6 bars of 4/4 -> exactly 10.0 s, loops
N_UNITS = UPB * N_BEATS     # 120 drawings = 240 frames
SEED = 1405

# palette sampled from the reference
RED = np.array([217, 29, 38], np.float32)
WHITE = np.array([255, 255, 255], np.float32)
BLACK = np.array([11, 7, 7], np.float32)
PINK = np.array([245, 211, 207], np.float32)
ORANGE = np.array([232, 54, 30], np.float32)
DARKRED = np.array([168, 18, 27], np.float32)

YY, XX = np.mgrid[0:H, 0:W].astype(np.float32)

# words (Arabic, hand-lettered)
TITLE_PARTS = ["شبا", "بيك"]     # = "شبابيك", split where the letters don't join
WORD_A = "حديد"
WORD_B = "ذاكرة"

# where the ironwork sits inside each photo: (center x, center y, width) in px
PHOTO_META = {
    0: (1195, 895, 740),
    1: (920, 680, 1080),
    2: (1024, 720, 1800),
    3: (1010, 700, 740),
    4: (1040, 650, 1000),
    5: (970, 950, 820),
    6: (1000, 640, 840),
    7: (960, 670, 1040),
    8: (1040, 560, 1440),
    9: (1024, 760, 1900),
    10: (1024, 620, 1900),
}


# --------------------------------------------------------------------------
# helpers
def ease_in_out(t):
    return 3 * t * t - 2 * t * t * t


def smooth_noise(rng, cell, h=H, w=W):
    """Unit-variance smooth noise with feature size ~cell px."""
    cell = max(2, int(cell))
    gh = int(math.ceil(h / cell)) + 3
    gw = int(math.ceil(w / cell)) + 3
    g = rng.standard_normal((gh, gw)).astype(np.float32)
    big = np.asarray(Image.fromarray(g).resize((gw * cell, gh * cell), Image.BICUBIC), np.float32)
    oy = int(rng.integers(0, cell))
    ox = int(rng.integers(0, cell))
    out = big[oy:oy + h, ox:ox + w]
    return out / (out.std() + 1e-6)


def disp_field(rng, a_lo, a_hi, c_lo=250, c_hi=60):
    dx = a_lo * smooth_noise(rng, c_lo) + a_hi * smooth_noise(rng, c_hi)
    dy = a_lo * smooth_noise(rng, c_lo) + a_hi * smooth_noise(rng, c_hi)
    return dx, dy


class Layer:
    """Float alpha image with a mip pyramid for clean down-scaling."""

    def __init__(self, arr):
        arr = np.ascontiguousarray(arr, np.float32)
        self.h, self.w = arr.shape
        self.mips = [arr]
        cur = arr
        while min(cur.shape) > 16:
            nw, nh = max(1, cur.shape[1] // 2), max(1, cur.shape[0] // 2)
            cur = np.asarray(Image.fromarray(cur).resize((nw, nh), Image.BOX), np.float32)
            self.mips.append(cur)


def place(layer, cx, cy, s, rot=0.0, sx=1.0, sy=1.0, disp=None, pivot=None):
    """Full-canvas alpha of `layer`; src point `pivot` (default centre) lands on
    canvas (cx, cy); scale s (canvas px per src px) * (sx, sy); rotation rot."""
    out = np.zeros((H, W), np.float32)
    smin = s * min(sx, sy)
    if smin <= 1e-4:
        return out
    k = 0 if smin >= 0.6 else int(math.ceil(math.log2(0.6 / smin)))
    k = min(k, len(layer.mips) - 1)
    arr = layer.mips[k]
    fy = arr.shape[0] / layer.h
    fx = arr.shape[1] / layer.w
    px, py = (layer.w / 2.0, layer.h / 2.0) if pivot is None else pivot
    c, sn = math.cos(rot), math.sin(rot)
    xs, ys = [], []
    for (u, v) in ((0, 0), (layer.w, 0), (0, layer.h), (layer.w, layer.h)):
        X = (u - px) * s * sx
        Y = (v - py) * s * sy
        xs.append(cx + c * X - sn * Y)
        ys.append(cy + sn * X + c * Y)
    m = 8 + (24 if disp is not None else 0)
    x0 = max(0, int(min(xs)) - m)
    x1 = min(W, int(max(xs)) + m + 1)
    y0 = max(0, int(min(ys)) - m)
    y1 = min(H, int(max(ys)) + m + 1)
    if x1 <= x0 or y1 <= y0:
        return out
    gx = XX[y0:y1, x0:x1] - cx
    gy = YY[y0:y1, x0:x1] - cy
    if disp is not None:
        gx = gx + disp[0][y0:y1, x0:x1]
        gy = gy + disp[1][y0:y1, x0:x1]
    U = (c * gx + sn * gy) / (s * sx) + px
    V = (-sn * gx + c * gy) / (s * sy) + py
    out[y0:y1, x0:x1] = ndi.map_coordinates(arr, [V * fy, U * fx], order=1, mode='constant',
                                            cval=0.0, prefilter=False)
    return out


def comp(canvas, alpha, color):
    """canvas = canvas*(1-a) + color*a   (color: (3,) or (H,W,3))."""
    a = alpha[..., None]
    canvas *= (1.0 - a)
    canvas += a * color


def lerp_color(c0, c1, t):
    return c0 + (c1 - c0) * t[..., None]


# ----- organic blobs -------------------------------------------------------
def make_harm(rng, amp=0.035, rough=0.004):
    h = [(k, amp * rng.uniform(0.35, 1.0) / k ** 0.5, rng.uniform(0, 2 * math.pi)) for k in range(2, 7)]
    h += [(k, rough * rng.uniform(0.5, 1.0), rng.uniform(0, 2 * math.pi)) for k in (11, 17, 29, 43)]
    return h


def blob_radius(th, rx, ry, n=2.0, harm=None):
    ct = np.abs(np.cos(th)) + 1e-6
    st = np.abs(np.sin(th)) + 1e-6
    R = ((ct / rx) ** n + (st / ry) ** n) ** (-1.0 / n)
    if harm:
        w = 1.0
        for k, a, p in harm:
            w = w + a * np.cos(k * th + p)
        R = R * w
    return R


class Blob:
    def __init__(self, cx, cy, rx, ry, n=2.0, rot=0.0, harm=None):
        self.cx, self.cy, self.rx, self.ry, self.n, self.rot, self.harm = cx, cy, rx, ry, n, rot, harm

    def scaled(self, f, cx=None, cy=None):
        return Blob(self.cx if cx is None else cx, self.cy if cy is None else cy,
                    self.rx * f, self.ry * f, self.n, self.rot, self.harm)

    def alpha(self, grow=0.0):
        out = np.zeros((H, W), np.float32)
        ext = max(self.rx, self.ry) * 1.3 + grow + 4
        x0 = max(0, int(self.cx - ext))
        x1 = min(W, int(self.cx + ext) + 1)
        y0 = max(0, int(self.cy - ext))
        y1 = min(H, int(self.cy + ext) + 1)
        if x1 <= x0 or y1 <= y0:
            return out
        dx = XX[y0:y1, x0:x1] - self.cx
        dy = YY[y0:y1, x0:x1] - self.cy
        c, s = math.cos(self.rot), math.sin(self.rot)
        u = c * dx + s * dy
        v = -s * dx + c * dy
        th = np.arctan2(v, u)
        rp = np.hypot(u, v)
        R = blob_radius(th, self.rx, self.ry, self.n, self.harm) + grow
        out[y0:y1, x0:x1] = np.clip((R - rp) / 1.3 + 0.5, 0, 1)
        return out

    def point(self, th, d_extra=0.0, mult=1.0):
        R = blob_radius(np.asarray(th, np.float64), self.rx, self.ry, self.n, self.harm) * mult + d_extra
        u = R * np.cos(th)
        v = R * np.sin(th)
        c, s = math.cos(self.rot), math.sin(self.rot)
        return self.cx + c * u - s * v, self.cy + s * u + c * v


# ----- ink (supersampled marks: spray dots, sketch strokes) -----------------
class Ink:
    SS = 2

    def __init__(self):
        self.im = Image.new('L', (W * self.SS, H * self.SS), 0)
        self.d = ImageDraw.Draw(self.im)
        self.used = False

    def dot(self, x, y, r):
        S = self.SS
        self.d.ellipse([(x - r) * S, (y - r) * S, (x + r) * S, (y + r) * S], fill=255)
        self.used = True

    def line(self, pts, width):
        S = self.SS
        p = [(float(x) * S, float(y) * S) for x, y in pts]
        if len(p) >= 2:
            self.d.line(p, fill=255, width=max(1, int(round(width * S))), joint='curve')
            self.used = True

    def alpha(self):
        if not self.used:
            return np.zeros((H, W), np.float32)
        return np.asarray(self.im.reduce(self.SS), np.float32) / 255.0


def spray_cluster(ink, rng, x, y, count, spread_x, spread_y, rmax=2.6):
    xs = x + rng.normal(0, spread_x, count)
    ys = y + rng.normal(0, spread_y, count)
    rs = np.minimum(0.55 + rng.exponential(0.5, count), rmax)
    for a, b, r in zip(xs, ys, rs):
        if -10 < a < W + 10 and -10 < b < H + 10:
            ink.dot(a, b, r)


def spray_blob(ink, rng, blob, clusters=3, count=(90, 240), spread=0.28, dist=26.0, scale=1.0):
    for _ in range(clusters):
        thc = rng.uniform(0, 2 * math.pi)
        cnt = int(rng.integers(count[0], count[1]) * min(1.0, max(scale, 0.15)))
        th = thc + rng.normal(0, spread, cnt)
        d = np.abs(rng.normal(0, dist * scale, cnt)) + 2.0 * scale
        xs, ys = blob.point(th, d)
        rs = np.minimum(0.55 + rng.exponential(0.5, cnt), 2.8) * max(0.6, min(1.0, scale * 1.5))
        for a, b, r in zip(xs, ys, rs):
            if -10 < a < W + 10 and -10 < b < H + 10:
                ink.dot(a, b, r)


def sketch_arc(ink, rng, blob, width=2.0, off=(1.03, 1.12), span=(0.6, 1.8), jit=1.6):
    th0 = rng.uniform(0, 2 * math.pi)
    sp = rng.uniform(*span)
    n = max(8, int(sp * 40))
    th = np.linspace(th0, th0 + sp, n)
    mult = rng.uniform(*off) + 0.015 * np.sin(np.linspace(0, rng.uniform(2, 5), n))
    xs, ys = blob.point(th, 0.0, mult)
    xs = xs + rng.normal(0, jit, n)
    ys = ys + rng.normal(0, jit, n)
    ink.line(list(zip(xs, ys)), width)


def wobbly_line(ink, rng, x0, y0, x1, y1, width=2.0, wob=3.0, n=30):
    t = np.linspace(0, 1, n)
    nx, ny = -(y1 - y0), (x1 - x0)
    L = math.hypot(nx, ny) + 1e-6
    nx, ny = nx / L, ny / L
    bend = rng.normal(0, wob * 3) * np.sin(np.pi * t) + rng.normal(0, wob * 0.35, n)
    xs = x0 + (x1 - x0) * t + nx * bend
    ys = y0 + (y1 - y0) * t + ny * bend
    ink.line(list(zip(xs, ys)), width)


# ----- textures --------------------------------------------------------------
def streak_tex(rng, density=0.22, vcell=80, hcell=3, mod=0.9):
    gh = H // vcell + 3
    gw = W // hcell + 3
    g = rng.standard_normal((gh, gw)).astype(np.float32)
    big = np.asarray(Image.fromarray(g).resize((gw * hcell, gh * vcell), Image.BICUBIC), np.float32)
    oy = int(rng.integers(0, vcell))
    big = big[oy:oy + H, :W]
    big = big / (big.std() + 1e-6)
    v = big + mod * smooth_noise(rng, 230)
    thr = np.quantile(v[::4, ::4], 1 - density)
    return np.clip((v - thr) / 0.3, 0, 1)


def rough_edges(alpha, rng, amount=0.45, cell=5, sharp=2.4):
    n = smooth_noise(rng, cell)
    return np.clip((alpha - 0.5) * sharp + 0.5 + amount * n * (alpha > 0.02), 0, 1)


# --------------------------------------------------------------------------
# assets
def extract_card(path):
    im = Image.open(path).convert('RGB')
    a = np.asarray(im).astype(np.float32)
    split = a.shape[0] // 2
    photo = a[:split - 2]
    d = a[split + 3:]
    L = d @ np.array([0.299, 0.587, 0.114], np.float32)
    small = L[::16, ::16]
    paper_s = ndi.percentile_filter(small, 75, size=61)
    paper = ndi.zoom(paper_s, (L.shape[0] / small.shape[0], L.shape[1] / small.shape[1]), order=1)
    paper = paper[:L.shape[0], :L.shape[1]]
    alpha = np.clip((paper - L - 30.0) / 75.0, 0, 1)
    lab, n = ndi.label(alpha > 0.35)
    sizes = ndi.sum(np.ones_like(alpha), lab, index=np.arange(1, n + 1))
    keep = np.zeros(n + 1, bool)
    keep[1:] = sizes >= 40
    alpha = alpha * ndi.binary_dilation(keep[lab], iterations=2)
    ys, xs = np.where(alpha > 0.3)
    pad = 24
    y0, y1 = max(0, ys.min() - pad), min(alpha.shape[0], ys.max() + pad + 1)
    x0, x1 = max(0, xs.min() - pad), min(alpha.shape[1], xs.max() + pad + 1)
    return photo.astype(np.uint8), alpha[y0:y1, x0:x1].astype(np.float32)


def posterize(rgb, seed):
    rng = np.random.default_rng(seed)
    a = rgb.astype(np.float32)
    L = a @ np.array([0.299, 0.587, 0.114], np.float32)
    small = np.asarray(Image.fromarray(L).resize((L.shape[1] // 8, L.shape[0] // 8), Image.BOX), np.float32)
    bl = ndi.gaussian_filter(small, 5)
    bl = np.asarray(Image.fromarray(bl).resize((L.shape[1], L.shape[0]), Image.BILINEAR), np.float32)
    hp = L - bl
    v = (L - L.mean()) / (L.std() + 1e-6) * 0.55 + hp / (hp.std() + 1e-6) * 0.65
    g1 = rng.standard_normal(L.shape).astype(np.float32)
    g2 = ndi.gaussian_filter(rng.standard_normal(L.shape).astype(np.float32), 3)
    g2 /= g2.std() + 1e-6
    v = v + 0.20 * g1 + 0.30 * g2
    q = np.quantile(v[::3, ::3], [0.12, 0.42, 0.80])
    out = np.empty(a.shape, np.uint8)
    out[:] = WHITE.astype(np.uint8)
    out[v < q[2]] = PINK.astype(np.uint8)
    out[v < q[1]] = RED.astype(np.uint8)
    out[v < q[0]] = BLACK.astype(np.uint8)
    return out


class Assets:
    def __init__(self, image_paths, font_dir, cache_dir):
        os.makedirs(cache_dir, exist_ok=True)
        self.lines, self.photo_rgb = [], []
        for i, p in enumerate(image_paths):
            cp = os.path.join(cache_dir, f"card_{i:02d}.npz")
            if os.path.exists(cp):
                z = np.load(cp)
                photo, alpha = z['photo'], z['alpha']
            else:
                photo, alpha = extract_card(p)
                np.savez_compressed(cp, photo=photo, alpha=alpha)
            self.photo_rgb.append(photo)
            self.lines.append(Layer(alpha))
        self._poster = {}
        self.cache_dir = cache_dir
        # planter (card 0): split outline / star, build fill
        a0 = self.lines[0].mips[0]
        lab, n = ndi.label(a0 > 0.4)
        best, best_score = None, -1
        cy0, cx0 = a0.shape[0] / 2, a0.shape[1] / 2
        for k in range(1, n + 1):
            ys, xs = np.where(lab == k)
            area = len(xs)
            fillr = area / ((np.ptp(xs) + 1) * (np.ptp(ys) + 1))
            dist = math.hypot(xs.mean() - cx0, ys.mean() - cy0 * 0.9)
            score = fillr * area / (1 + dist / 50)
            if score > best_score:
                best, best_score = k, score
        star_mask = ndi.binary_dilation(lab == best, iterations=3)
        star = a0 * star_mask
        box = a0 * (~star_mask)
        fill = ndi.binary_fill_holes(box > 0.3).astype(np.float32)
        fill = ndi.gaussian_filter(fill, 1.0)
        ys, xs = np.where(lab == best)
        self.star_c = (float(xs.mean()), float(ys.mean()))
        self.star_r = float(max(np.ptp(xs), np.ptp(ys)) / 2)
        yb, xb = np.where(box > 0.4)
        self.box_bounds = (float(xb.min()), float(yb.min()), float(xb.max()), float(yb.max()))
        self.p_star, self.p_box, self.p_fill = Layer(star), Layer(box), Layer(fill)
        self.p_size = (a0.shape[1], a0.shape[0])
        # words
        tm, gaps, gy = self._title_mask(TITLE_PARTS, os.path.join(font_dir, 'Marhey.ttf'), 300, 270, 6.5)
        self.title = Layer(tm)
        self.title_gap = (gaps[0], gy)
        rows = np.nonzero(tm.max(1) > 0.3)[0]
        self.title_mid = float(rows.min() + rows.max()) / 2.0
        self.word_a = self._text(WORD_A, os.path.join(font_dir, 'Marhey.ttf'), 260)
        self.word_b = self._text(WORD_B, os.path.join(font_dir, 'Vibes.ttf'), 260)

    @staticmethod
    def _title_mask(parts, font_path, size, gap, k, dot_k=1.25):
        """Word split in parts (RTL order) with a gap for the blob; the letter
        bodies are stretched tall (k) while the dots keep their shape."""
        ft = ImageFont.truetype(font_path, size, layout_engine=ImageFont.Layout.RAQM)
        tmp = ImageDraw.Draw(Image.new('L', (8, 8)))
        boxes = [tmp.textbbox((0, 0), p, font=ft, anchor='ls', direction='rtl', language='ar') for p in parts]
        asc = -min(b[1] for b in boxes)
        desc = max(b[3] for b in boxes)
        pad = 24
        Wt = sum(b[2] - b[0] for b in boxes) + gap * (len(parts) - 1) + 2 * pad
        Ht = asc + desc + 2 * pad
        im = Image.new('L', (Wt, Ht), 0)
        d = ImageDraw.Draw(im)
        x, gaps = pad, []
        for idx, (p, b) in enumerate(reversed(list(zip(parts, boxes)))):
            d.text((x - b[0], pad + asc), p, font=ft, anchor='ls', fill=255, direction='rtl', language='ar')
            x += b[2] - b[0]
            if idx < len(parts) - 1:
                gaps.append(x + gap / 2)
                x += gap
        m = np.asarray(im, np.float32) / 255.0
        lab, n = ndi.label(m > 0.3)
        areas = ndi.sum(np.ones_like(m), lab, index=np.arange(1, n + 1))
        big_ids = [i + 1 for i, a in enumerate(areas) if a > 0.12 * areas.max()]
        body = m * ndi.binary_dilation(np.isin(lab, big_ids), iterations=2)
        # baseline band = rows where the connecting strokes run across the word
        cov = body.sum(1)
        band = np.nonzero(cov > 0.5 * cov.max())[0]
        b0, b1 = float(band.min()), float(band.max() + 1)
        kA, kB, kC = k, 1.15, 1.6

        def fwd(y):  # source row -> output row
            y = np.asarray(y, np.float64)
            return np.where(y < b0, y * kA,
                            np.where(y < b1, b0 * kA + (y - b0) * kB,
                                     b0 * kA + (b1 - b0) * kB + (y - b1) * kC))
        Hs = int(math.ceil(float(fwd(Ht))))
        Y = np.arange(Hs, dtype=np.float64)
        A0 = b0 * kA
        A1 = A0 + (b1 - b0) * kB
        ysrc = np.where(Y < A0, Y / kA, np.where(Y < A1, b0 + (Y - A0) / kB, b1 + (Y - A1) / kC))
        yy, xx = np.meshgrid(ysrc, np.arange(Wt, dtype=np.float64), indexing='ij')
        out = ndi.map_coordinates(body, [yy, xx], order=1, mode='constant', cval=0.0).astype(np.float32)
        for i in range(n):
            if (i + 1) in big_ids:
                continue
            ys, xs = ndi.find_objects((lab == i + 1).astype(np.int32))[0]
            y0, y1 = max(0, ys.start - 3), min(Ht, ys.stop + 3)
            x0, x1 = max(0, xs.start - 3), min(Wt, xs.stop + 3)
            crop = m[y0:y1, x0:x1] * ndi.binary_dilation(lab[y0:y1, x0:x1] == i + 1, iterations=2)
            ch = int(round((y1 - y0) * dot_k))
            crop = np.asarray(Image.fromarray(crop).resize((x1 - x0, ch), Image.BICUBIC), np.float32)
            ny0 = int(round(float(fwd((y0 + y1) / 2)) - ch / 2))
            ny0 = max(0, min(Hs - ch, ny0))
            out[ny0:ny0 + ch, x0:x1] = np.maximum(out[ny0:ny0 + ch, x0:x1], crop)
        out = np.clip(out, 0, 1)
        body_cy = float((np.arange(Hs) * out.sum(1)).sum() / (out.sum() + 1e-6))
        return out, gaps, body_cy

    @staticmethod
    def _text(word, font_path, size, pad=30):
        ft = ImageFont.truetype(font_path, size, layout_engine=ImageFont.Layout.RAQM)
        tmp = ImageDraw.Draw(Image.new('L', (8, 8)))
        bb = tmp.textbbox((0, 0), word, font=ft, direction='rtl', language='ar')
        w = bb[2] - bb[0] + 2 * pad
        h = bb[3] - bb[1] + 2 * pad
        im = Image.new('L', (w, h), 0)
        ImageDraw.Draw(im).text((pad - bb[0], pad - bb[1]), word, font=ft, fill=255,
                                direction='rtl', language='ar')
        return Layer(np.asarray(im, np.float32) / 255.0)

    def poster(self, i, variant):
        key = (i, variant)
        if key not in self._poster:
            cp = os.path.join(self.cache_dir, f"poster_{i:02d}_{variant}.png")
            if os.path.exists(cp):
                img = Image.open(cp).convert('RGB')
            else:
                img = Image.fromarray(posterize(self.photo_rgb[i], 7000 + i * 13 + variant))
                img.save(cp)
            self._poster[key] = img
        return self._poster[key]


def place_photo(img, pcx, pcy, cx, cy, s, rot=0.0):
    """Canvas (cx,cy) shows photo point (pcx,pcy); s = canvas px per photo px."""
    c, sn = math.cos(rot), math.sin(rot)
    a, b = c / s, sn / s
    d, e = -sn / s, c / s
    data = (a, b, pcx - a * cx - b * cy, d, e, pcy - d * cx - e * cy)
    resample = Image.BILINEAR if s > 0.75 else Image.BICUBIC
    if s < 0.45:  # pre-shrink to avoid aliasing
        f = max(0.05, s / 0.6)
        small = img.resize((max(1, int(img.width * f)), max(1, int(img.height * f))), Image.BOX)
        return place_photo(small, pcx * f, pcy * f, cx, cy, s / f, rot)
    out = img.transform((W, H), Image.AFFINE, data, resample=resample, fillcolor=(255, 255, 255))
    return np.asarray(out, np.float32)


# --------------------------------------------------------------------------
# drawing a line layer with boil + double stroke
def draw_lines(canvas, layer, cx, cy, s, rng, inside=None, color_in=WHITE, color_out=BLACK,
               rot=0.0, sx=1.0, sy=1.0, boil=(4.0, 1.3), double=0.85, pivot=None):
    d1 = disp_field(rng, boil[0], boil[1])
    a = place(layer, cx, cy, s, rot, sx, sy, d1, pivot)
    if double > 0:
        e = disp_field(rng, boil[0] * 0.55, boil[1] * 0.9, 170, 40)
        d2 = (d1[0] + e[0], d1[1] + e[1])
        a2 = place(layer, cx, cy, s, rot, sx, sy, d2, pivot)
        a = np.maximum(a, a2 * double)
    if inside is None:
        comp(canvas, a, color_in)
    else:
        comp(canvas, a, lerp_color(color_out, color_in, inside))
    return a


# --------------------------------------------------------------------------
# segment renderers
class Reel:
    def __init__(self, assets):
        self.A = assets

    # ---------------- planter "eye" (beats 0-7) --------------------------------
    def eye(self, u, rng):
        A = self.A
        canvas = np.empty((H, W, 3), np.float32)
        canvas[:] = RED
        ink = Ink()
        dark = Ink()
        k = u
        # zoom-out from the star (beat 0)
        z_tab = [6.2, 2.9, 1.6, 1.15, 1.0]
        z = z_tab[k] if k < 5 else 1.0
        s0 = 1.1
        focus = (A.star_c[0], A.star_c[1] + 18)
        jit = (rng.normal(0, 4), rng.normal(0, 4))
        base_c = (540 + jit[0], 920 + jit[1])
        s = s0 * z * (1 + rng.normal(0, 0.008))

        # pupil (star) choreography: offsets in src px, squash for blink
        poses = {
            # beat 1: look left
            5: (-90, 0), 6: (-200, 0), 7: (-235, 0), 8: (-235, 2), 9: (-230, 0),
            # beat 2: look right
            10: (-80, -4), 11: (120, -12), 12: (222, -20), 13: (235, -20), 14: (235, -18),
            # beat 3: up-left, back
            15: (150, -30), 16: (0, -60), 17: (-110, -92), 18: (-120, -95), 19: (-60, -50),
            # beat 4: blink (center)
            20: (0, 0), 21: (0, 0), 22: (0, 0), 23: (0, 0), 24: (0, 0),
            # beat 5: down-right
            25: (60, 30), 26: (170, 70), 27: (200, 84), 28: (200, 84), 29: (190, 78),
            # beat 6: back to centre
            30: (100, 40), 31: (0, 0), 32: (0, 0), 33: (0, 0), 34: (0, 0),
        }
        sq_tab = {20: 0.55, 21: 0.07, 22: 0.07, 23: 0.42, 24: 0.9}
        sq = sq_tab.get(k, 1.0)
        off = poses.get(k, (0, 0))
        star_scale = {32: 0.92, 33: 0.82, 34: 0.72}.get(k, 1.0)

        bx0, by0, bx1, by1 = A.box_bounds
        box_cy_src = A.p_size[1] / 2.0

        def to_canvas(px, py):
            # planter src -> canvas (with blink squash about the box centre)
            return (base_c[0] + (px - focus[0]) * s,
                    base_c[1] + ((py - box_cy_src) * sq + (box_cy_src - focus[1])) * s)

        cxp, cyp = to_canvas(A.p_size[0] / 2, A.p_size[1] / 2)
        # faint dark-red sketch strokes on the red background
        if z < 1.5:
            for _ in range(int(rng.integers(3, 6))):
                x0 = rng.uniform(-100, W + 100)
                y0 = rng.uniform(-100, H + 100)
                ang = rng.uniform(0, math.pi)
                Lr = rng.uniform(250, 700)
                wobbly_line(dark, rng, x0, y0, x0 + math.cos(ang) * Lr, y0 + math.sin(ang) * Lr,
                            width=rng.uniform(1.4, 2.6), wob=6)
        comp(canvas, dark.alpha() * 0.9, DARKRED)

        # white box (sclera)
        dfill = disp_field(rng, 3.0, 1.0)
        fill = place(A.p_fill, cxp, cyp, s, 0.0, 1.0, sq, dfill)
        fill = rough_edges(fill, rng, 0.25, 4, 3.0)
        comp(canvas, fill, WHITE)
        # lid lines above / under the box
        if z < 1.3 and sq > 0.3:
            xl, yt = to_canvas(bx0, by0)
            xr, _ = to_canvas(bx1, by0)
            _, yb = to_canvas(bx0, by1)
            for j in range(int(rng.integers(2, 4))):
                o = -14 - 16 * j + rng.normal(0, 4)
                wobbly_line(ink, rng, xl - 30 + rng.normal(0, 12), yt + o + 10, xr + 25 + rng.normal(0, 12),
                            yt + o + rng.normal(0, 6), width=rng.uniform(1.6, 3.2), wob=4)
            for j in range(int(rng.integers(1, 3))):
                o = 22 + 18 * j + rng.normal(0, 5)
                wobbly_line(ink, rng, xl + rng.uniform(0, 120), yb + o, xr - rng.uniform(0, 120),
                            yb + o + rng.normal(0, 5), width=rng.uniform(1.2, 2.2), wob=3)
            spray_cluster(ink, rng, xl - 12, (yt + yb) / 2 + rng.normal(0, 60), int(rng.integers(140, 280)), 26, 90)
            spray_cluster(ink, rng, xr + 12, yb - rng.uniform(0, 140), int(rng.integers(50, 130)), 20, 50)
            wl = Ink()
            for j in range(int(rng.integers(2, 4))):
                o = 70 + 26 * j + rng.normal(0, 6)
                wobbly_line(wl, rng, xl + rng.uniform(40, 200), yb + o, xr - rng.uniform(40, 200),
                            yb + o + rng.normal(0, 6), width=rng.uniform(1.3, 2.4), wob=4)
            comp(canvas, wl.alpha(), WHITE)
        # box outline
        draw_lines(canvas, A.p_box, cxp, cyp, s, rng, color_in=BLACK, sy=sq, boil=(3.0, 1.1), double=0.7)
        # the star (pupil)
        if sq > 0.2:
            scx, scy = to_canvas(A.star_c[0] + off[0], A.star_c[1] + off[1])
            col = BLACK
            st = place(A.p_star, scx, scy, s * star_scale, 0.0, 1.0, sq, disp_field(rng, 2.5, 1.0),
                       pivot=A.star_c)
            st = rough_edges(st, rng, 0.2, 4, 3.0)
            comp(canvas, st, col)
            if k >= 32:  # red scribble growing inside the pupil
                grow = (k - 31) / 3.0
                tex = streak_tex(rng, density=0.25 + 0.35 * grow, vcell=60, hcell=4)
                comp(canvas, st * tex * grow, RED)
            # catch-light
            if z < 2:
                hl = Ink()
                r_hl = 0.12 * A.star_r * s * star_scale
                hx = scx + 0.32 * A.star_r * s * star_scale
                hy = scy - 0.30 * A.star_r * s * star_scale * sq
                hl.dot(hx, hy, max(2.0, r_hl * 0.55))
                comp(canvas, hl.alpha(), WHITE)
        else:
            # closed: a couple of lash strokes
            xl, yt = to_canvas(bx0, box_cy_src)
            xr, _ = to_canvas(bx1, box_cy_src)
            for j in range(3):
                wobbly_line(ink, rng, xl + rng.normal(0, 20), yt + rng.normal(0, 8), xr + rng.normal(0, 20),
                            yt + rng.normal(0, 8), width=rng.uniform(2, 3.5), wob=5)
        comp(canvas, ink.alpha(), BLACK)
        return canvas

    # ---------------- white take-over + tiny star (beat 7) ---------------------
    def takeover(self, k, rng):
        """k = 0..4 within beat 7."""
        A = self.A
        canvas = np.empty((H, W, 3), np.float32)
        canvas[:] = RED
        ink = Ink()
        s0 = 1.1
        zt = [1.35, 2.4, 5.0, 14.0, 14.0][k]
        star_sc = [0.6, 0.42, 0.3, 0.0, 0.0][k]
        cx, cy = 540 + rng.normal(0, 4), 900 + rng.normal(0, 4)
        fcx = cx + (A.p_size[0] / 2 - A.star_c[0]) * s0 * zt
        fcy = cy + (A.p_size[1] / 2 - A.star_c[1] - 18) * s0 * zt
        if k <= 2:
            fill = place(A.p_fill, fcx, fcy, s0 * zt, 0, 1, 1, disp_field(rng, 3, 1))
            comp(canvas, rough_edges(fill, rng, 0.25, 4, 3.0), WHITE)
            draw_lines(canvas, A.p_box, fcx, fcy, s0 * zt, rng, color_in=BLACK, boil=(3, 1.1))
            st = place(A.p_star, cx, cy - 20, s0 * star_sc, 0, 1, 1, disp_field(rng, 2, 1), pivot=A.star_c)
            comp(canvas, rough_edges(st, rng, 0.2, 4, 3.0), RED)
            draw_lines(canvas, A.p_star, cx, cy - 20, s0 * star_sc, rng, color_in=BLACK, boil=(2, 0.8),
                       double=0.0, pivot=A.star_c)
            spray_cluster(ink, rng, cx - 60, cy, 80, 30, 40)
        else:
            canvas[:] = WHITE
            # tiny red blob with a white mini planter, needle line through it
            bx, by = 540 + rng.normal(0, 6), 930 + rng.normal(0, 6)
            b = Blob(bx, by, 42 + rng.normal(0, 2), 56 + rng.normal(0, 2), 2.0, rng.normal(0, 0.1), make_harm(rng, 0.05))
            comp(canvas, b.alpha(), RED)
            draw_lines(canvas, A.p_box, bx, by + 6, 0.075, rng, color_in=WHITE, boil=(0.8, 0.4), double=0)
            st = place(A.p_star, bx, by - 3, 0.075, 0, 1, 1, None, pivot=A.star_c)
            comp(canvas, st, WHITE)
            wobbly_line(ink, rng, bx + 3, by - 330, bx - 4, by + 320, width=2.0, wob=1.5)
            spray_cluster(ink, rng, bx - 70, by - 30, 110, 14, 60)
            red = Ink()
            pts = []
            for t in np.linspace(0, 1, 40):
                pts.append((bx - 150 + 160 * t + rng.normal(0, 1), by + 70 - 40 * math.sin(t * 5.5) * (1 - t) + rng.normal(0, 1)))
            red.line(pts, 2.2)
            comp(canvas, red.alpha(), RED)
        comp(canvas, ink.alpha(), BLACK)
        return canvas

    # ---------------- title (beats 8-9) -----------------------------------------
    def title(self, k, rng):
        """k = 0..9"""
        A = self.A
        canvas = np.empty((H, W, 3), np.float32)
        canvas[:] = WHITE
        t = A.title
        # beat 8: hold (slight drift); beat 9: push into the blob in the gap
        if k < 5:
            g = 1.0 + 0.01 * k
        else:
            g = 1.05 + 0.75 * ((k - 4) / 5.0) ** 2
        s = 1040.0 / t.w * g
        gx, gy = A.title_gap
        # word centred vertically in the frame; the push-in is centred on the blob
        bx = 540 + rng.normal(0, 4)
        by = 960 - (A.title_mid - gy) * (1040.0 / t.w) + rng.normal(0, 4)
        cx = bx - (gx - t.w / 2) * s + rng.normal(0, 3)
        cy = by - (gy - t.h / 2) * s + rng.normal(0, 3)
        a = place(t, cx, cy, s, rng.normal(0, 0.006), 1.0, 1.0, disp_field(rng, 8, 2.6, 300, 45))
        a = rough_edges(a, rng, 0.5, 4, 2.6)
        # small red blob sitting in the gap between the two halves of the word
        b = Blob(bx, by, 92 * g, 124 * g, 2.0, rng.normal(0, 0.06), make_harm(rng, 0.05))
        halo = b.alpha(grow=14)
        a = a * (1 - halo)
        # brush texture: orange/red with black streaks + pale scratches
        base = lerp_color(RED, ORANGE, np.clip(0.5 + 0.5 * smooth_noise(rng, 200), 0, 1))
        blk = streak_tex(rng, density=0.24, vcell=90, hcell=3, mod=1.1)
        col = lerp_color(base, BLACK, blk)
        scr = streak_tex(rng, density=0.05, vcell=120, hcell=2, mod=0.2)
        col = lerp_color(col, PINK, scr * 0.85)
        comp(canvas, a, col)
        comp(canvas, b.alpha(), RED)
        sc = 0.17 * g
        draw_lines(canvas, A.p_box, bx, by + 8 * g, sc, rng, color_in=WHITE, boil=(1.0, 0.5), double=0.6)
        st = place(A.p_star, bx, by - 6 * g, sc, 0, 1, 1, disp_field(rng, 1, 0.5), pivot=A.star_c)
        comp(canvas, st, WHITE)
        ink = Ink()
        spray_blob(ink, rng, b, clusters=2, count=(40, 100), dist=14)
        comp(canvas, ink.alpha(), BLACK)
        return canvas

    # ---------------- drawing cards (beats 10-21) -------------------------------
    BLOCKS = [
        dict(img=1, beats=1, mode='normal', width=900, off=(-25, -30), tilt=-0.03, punch=3),
        dict(img=2, beats=1, mode='pan', width=1640, pan=(260, -260)),
        dict(img=3, beats=2, mode='normal', width=820, off=(15, -150), tilt=0.02, word='a', punch=7),
        dict(img=4, beats=1, mode='close', width=1380, off=(0, 20)),
        dict(img=5, beats=1, mode='normal', width=760, off=(45, 90), tilt=0.04, punch=3),
        dict(img=6, beats=1, mode='normal', width=940, off=(-35, -25), tilt=-0.02),
        dict(img=7, beats=2, mode='fullred', width=1120, word='b', punch=6),
        dict(img=8, beats=1, mode='pan', width=1760, pan=(-300, 300)),
        dict(img=9, beats=1, mode='normal', width=860, off=(35, 70), tilt=0.03, punch=2),
        dict(img=10, beats=1, mode='normal', width=900, off=(0, -10)),
    ]

    def block_at(self, beat):
        b0 = 10
        for blk in self.BLOCKS:
            if b0 <= beat < b0 + blk['beats']:
                return blk, b0
            b0 += blk['beats']
        return None, None

    def card_geometry(self, blk, j, n, rng_block):
        A = self.A
        L = A.lines[blk['img']]
        s = blk['width'] / L.w
        dw, dh = L.w * s, L.h * s
        ox, oy = blk.get('off', (0, 0))
        cx, cy = 540.0 + ox, 930.0 + oy
        mode = blk['mode']
        if mode == 'pan':
            p0, p1 = blk['pan']
            t = j / max(1, n - 1)
            cx += p0 + (p1 - p0) * ease_in_out(t)
            rx, ry = dw * 0.56, max(dh * 0.95, 380)
            nexp = 2.6
        elif mode == 'close':
            rx, ry = dw * 0.52, dh * 0.75
            nexp = 2.2
        elif mode == 'fullred':
            rx, ry = 2000, 2000
            nexp = 2.0
        else:
            rx = dw * 0.55
            ry = max(dh * 0.68, rx * 1.18)
            nexp = 2.3
        return s, cx, cy, rx, ry, nexp

    def card(self, beat, k, rng):
        A = self.A
        blk, b0 = self.block_at(beat)
        n = blk['beats'] * UPB
        j = (beat - b0) * UPB + k
        rng_block = np.random.default_rng(SEED + 31 * blk['img'])
        harm_block = make_harm(rng_block, 0.04)
        s, cx, cy, rx, ry, nexp = self.card_geometry(blk, j, n, rng_block)
        mode = blk['mode']
        # per-drawing jitter, slow push-in and little scale pops
        pops = [1.0, 1.03, 0.985, 1.045, 1.01]
        push = (1.0 + 0.055 * j / max(1, n - 1)) * pops[j % 5]
        jx, jy = rng.normal(0, 8), rng.normal(0, 8)
        rot = blk.get('tilt', 0.0) + rng.normal(0, 0.008)
        harm = [(kk, a * rng.uniform(0.75, 1.25), p + rng.normal(0, 0.22)) for kk, a, p in harm_block]
        blob_base = Blob(cx + jx, cy + jy, rx * push, ry * push, nexp, rot, harm)
        punch = (j == blk.get('punch', -1))
        if punch:
            # close-up on a detail: the blob swallows the frame
            fx, fy = rng.uniform(-0.25, 0.25), rng.uniform(-0.2, 0.2)
            push *= 1.9
            L = A.lines[blk['img']]
            jx -= fx * L.w * s * (push - 1)
            jy -= fy * L.h * s * (push - 1)
        blob = Blob(cx + jx, cy + jy, rx * push * (1 + rng.normal(0, 0.025)), ry * push * (1 + rng.normal(0, 0.025)),
                    nexp, rot + rng.normal(0, 0.04), harm)
        n_photo = 1 if blk['beats'] == 1 else 2
        canvas = np.empty((H, W, 3), np.float32)
        canvas[:] = RED if mode == 'fullred' else WHITE
        B = np.ones((H, W), np.float32) if mode == 'fullred' else blob.alpha()
        ink = Ink()
        if j < n_photo:
            # photo flash inside the blob
            pcx, pcy, pw = PHOTO_META[blk['img']]
            img = A.poster(blk['img'], j % 2)
            sp = blk['width'] / pw * push
            if mode != 'fullred':
                sp = max(sp, 2 * blob.rx / img.width * 1.04, 2 * blob.ry / img.height * 1.04)
            else:
                sp = max(sp, W / img.width * 1.04, H / img.height * 1.04)
            # keep the photo covering the blob / frame
            hx = (blob.rx if mode != 'fullred' else W / 2) / sp
            hy = (blob.ry if mode != 'fullred' else H / 2) / sp
            pcx = min(max(pcx, hx), img.width - hx) if img.width > 2 * hx else img.width / 2
            pcy = min(max(pcy, hy), img.height - hy) if img.height > 2 * hy else img.height / 2
            ph = place_photo(img, pcx, pcy, blob.cx, blob.cy, sp, rot)
            comp(canvas, B, ph)
        else:
            if mode != 'fullred':
                comp(canvas, B, RED)
            draw_lines(canvas, A.lines[blk['img']], cx + jx, cy + jy, s * push * (1 + rng.normal(0, 0.006)), rng,
                       inside=B, rot=rot)
        # spray + sketch marks
        if mode != 'fullred':
            spray_blob(ink, rng, blob, clusters=int(rng.integers(2, 4)), count=(80, 220), dist=24)
            for _ in range(int(rng.integers(1, 3))):
                sketch_arc(ink, rng, blob, width=rng.uniform(1.6, 2.6))
        else:
            for _ in range(2):
                spray_cluster(ink, rng, rng.uniform(0, W), rng.uniform(0, H), int(rng.integers(60, 160)), 40, 40)
        if rng.random() < 0.45:
            # drafting line through the frame
            yv = rng.uniform(300, H - 300)
            wobbly_line(ink, rng, -20, yv, W + 20, yv + rng.normal(0, 30), width=1.6, wob=2)
        comp(canvas, ink.alpha(), BLACK)
        # words
        if blk.get('word') == 'a' and j >= 3:
            self.word_a(canvas, rng, blob_base, B, j)
        if blk.get('word') == 'b' and j >= 3:
            self.word_b(canvas, rng, j)
        return canvas

    def word_a(self, canvas, rng, blob, B, j):
        t = self.A.word_a
        pop = 1.0 if j > 3 else 0.9
        tw = 760 * pop
        s = tw / t.w
        cx = 540 + rng.normal(0, 5)
        cy = blob.cy + blob.ry * 0.93 + rng.normal(0, 5)
        a = place(t, cx, cy, s, rng.normal(-0.06, 0.01), 1.0, 1.2, disp_field(rng, 6, 2.0, 220, 40))
        a = rough_edges(a, rng, 0.4, 4, 2.6)
        blk = streak_tex(rng, density=0.16, vcell=60, hcell=3)
        pnk = streak_tex(rng, density=0.08, vcell=50, hcell=3)
        out_col = lerp_color(lerp_color(RED, ORANGE, np.clip(0.5 + 0.5 * smooth_noise(rng, 150), 0, 1)), BLACK, blk)
        in_col = lerp_color(BLACK, PINK, pnk * 0.9)
        comp(canvas, a, lerp_color(out_col, in_col, B))

    def word_b(self, canvas, rng, j):
        t = self.A.word_b
        tw = 560 * (1.0 if j > 3 else 0.92)
        s = tw / t.w
        cx = 330 + rng.normal(0, 5)
        cy = 1610 + rng.normal(0, 5)
        a = place(t, cx, cy, s, rng.normal(-0.04, 0.01), 1.0, 1.0, disp_field(rng, 4, 1.5, 200, 40))
        a2 = place(t, cx + rng.normal(0, 2), cy + rng.normal(0, 2), s, rng.normal(-0.04, 0.01), 1.0, 1.0,
                   disp_field(rng, 4, 1.5, 200, 40))
        comp(canvas, np.maximum(a, a2 * 0.8), WHITE)

    # ---------------- outro (beats 22-23) -----------------------------------------
    def shrink(self, k, rng):
        A = self.A
        blk = self.BLOCKS[-1]
        canvas = np.empty((H, W, 3), np.float32)
        canvas[:] = WHITE
        f = [0.62, 0.36, 0.19, 0.095, 0.05][k]
        rng_block = np.random.default_rng(SEED + 31 * blk['img'])
        harm = make_harm(rng_block, 0.04)
        s, cx, cy, rx, ry, nexp = self.card_geometry(blk, 0, 5, rng_block)
        cx += 30 * (1 - f) + rng.normal(0, 4)
        cy += 40 * (1 - f) + rng.normal(0, 4)
        blob = Blob(cx, cy, rx * f, ry * f, nexp, rng.normal(0, 0.03), harm)
        B = blob.alpha()
        comp(canvas, B, RED)
        draw_lines(canvas, A.lines[blk['img']], cx, cy, s * f, rng, inside=B,
                   boil=(4.0 * max(f, 0.3), 1.3 * max(f, 0.3)), double=0.85 if f > 0.2 else 0.0)
        ink = Ink()
        spray_blob(ink, rng, blob, clusters=2, count=(80, 200), dist=24, scale=max(f, 0.12) * 1.4)
        if f > 0.15:
            sketch_arc(ink, rng, blob, width=2.0)
        comp(canvas, ink.alpha(), BLACK)
        return canvas

    def zoom_in(self, k, rng):
        """Zoom into the planter photo; the star becomes the pupil the loop starts from."""
        A = self.A
        canvas = np.empty((H, W, 3), np.float32)
        canvas[:] = WHITE
        pcx, pcy, _ = PHOTO_META[0]
        sp = [0.16, 0.36, 0.75, 1.45, 2.6][k]
        cx, cy = 540 + rng.normal(0, 4), 900 + rng.normal(0, 4)
        rx = [95, 210, 430, 900, 1700][k]
        blob = Blob(cx, cy, rx, rx * 1.32, 2.0, rng.normal(0, 0.05), make_harm(rng, 0.05))
        B = blob.alpha()
        img = A.poster(0, k % 2)
        ph = place_photo(img, pcx, pcy, cx, cy, sp)
        comp(canvas, B, ph)
        # the black star (pupil) over the photo's star
        star_px = 160.0  # tip radius of the star in the photo (px)
        s_star = sp * star_px / A.star_r * [0.0, 0.55, 0.8, 0.95, 1.05][k]
        if s_star > 0:
            st = place(A.p_star, cx, cy, s_star, 0, 1, 1, disp_field(rng, 3, 1.2), pivot=A.star_c)
            comp(canvas, rough_edges(st, rng, 0.25, 4, 3.0), BLACK)
        ink = Ink()
        if k < 3:
            spray_blob(ink, rng, blob, clusters=2, count=(80, 200), dist=22, scale=max(0.3, rx / 400))
            sketch_arc(ink, rng, blob, width=2.0)
        else:
            spray_cluster(ink, rng, 120, 1700, 220, 90, 70)
        comp(canvas, ink.alpha(), BLACK)
        return canvas

    # ----------------------------------------------------------------------------
    def render(self, u):
        rng = np.random.default_rng(SEED * 1000 + u)
        beat, k = divmod(u, UPB)
        if beat <= 6:
            c = self.eye(u, rng)
        elif beat == 7:
            c = self.takeover(k, rng)
        elif beat <= 9:
            c = self.title((beat - 8) * UPB + k, rng)
        elif beat <= 21:
            c = self.card(beat, k, rng)
        elif beat == 22:
            c = self.shrink(k, rng)
        else:
            c = self.zoom_in(k, rng)
        return Image.fromarray(np.clip(c, 0, 255).astype(np.uint8))


def parse_units(spec):
    if not spec:
        return list(range(N_UNITS))
    out = []
    for part in spec.split(','):
        if '-' in part:
            a, b = part.split('-')
            out += list(range(int(a), int(b) + 1))
        else:
            out.append(int(part))
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--images', nargs='+', required=True)
    ap.add_argument('--fonts', required=True)
    ap.add_argument('--out', required=True)
    ap.add_argument('--cache', default=None)
    ap.add_argument('--units', default='')
    args = ap.parse_args()
    os.makedirs(args.out, exist_ok=True)
    assets = Assets(args.images, args.fonts, args.cache or os.path.join(args.out, '_cache'))
    reel = Reel(assets)
    for u in parse_units(args.units):
        reel.render(u).save(os.path.join(args.out, f"u_{u:03d}.png"), compress_level=1)
        print('unit', u, flush=True)


if __name__ == '__main__':
    main()
