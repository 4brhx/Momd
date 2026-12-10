#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Build every asset of the كدش identity: logos, icons, social templates, print
mock-ups, a brand board, the launch posts, the "why a website" posts and two
reels about it (a silent one and a story with a calm score), the "شكد السعر؟" reel,
the animated logo (with sound) and the brand guide (PDF).

usage:
  python3 build.py --fonts FONT_DIR --cache REEL_CACHE --frames REEL_FRAMES [--work DIR] [--only a,b]
    FONT_DIR     ReadexPro-400/600/700.ttf and PlaypenSansArabic-700.ttf (Google Fonts, OFL)
    REEL_CACHE   the reel's cache (card_XX.npz, poster_XX_V.png), see ../reel/make_reel.py --cache
    REEL_FRAMES  the reel's drawings (u_000.png ...) used in the profile preview
    --only       any of: logos, drawings, icons, templates, print, profile, board, launch, why, motion, promo,
                 story, dm, guide
Needs numpy, scipy, Pillow, node + playwright (raster.js) and ffmpeg.
"""
import argparse
import json
import math
import os
import shutil
import subprocess
import sys
import tempfile

import numpy as np
from PIL import Image, ImageFilter
from scipy import ndimage as ndi

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from kadash import (BLACK, ICON_NAMES, PINK, RED, WHITE, Blob, NameArt, P, arc, avatar, cubic,  # noqa: E402
                    dots_svg, icon_svg, join, lockup, make_harm, path_d, pencil_arc, polylen, seg, smooth_noise,
                    spray, stamp, stamp_parts, star_polygon, svg_doc, symbol, truncate, wobble, wordmark)

# where the ironwork sits in each photo (centre x, centre y, width), from the reel
PHOTO_META = {0: (1195, 895, 740), 1: (920, 680, 1080), 2: (1024, 720, 1800), 3: (1010, 700, 740),
              4: (1040, 650, 1000), 5: (970, 950, 820), 6: (1000, 640, 840), 7: (960, 670, 1040),
              8: (1040, 560, 1440), 9: (1024, 760, 1900), 10: (1024, 620, 1900)}
HIGHLIGHTS = [('star', 'عن كدش'), ('window', 'شبابيك'), ('door', 'أبواب'), ('railing', 'محجّرات'),
              ('scroll', 'زخارف')]

A = None  # parsed args


def out(*p):
    path = os.path.join(HERE, *p)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    return path


def work(*p):
    path = os.path.join(A.work, *p)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    return path


def raster(jobs):
    jp = work(f'jobs_{abs(hash(json.dumps(jobs))) % 10 ** 8}.json')
    with open(jp, 'w') as f:
        json.dump(jobs, f)
    subprocess.run(['node', os.path.join(HERE, 'raster.js'), jp], check=True)


def write(path, text):
    with open(path, 'w', encoding='utf-8') as f:
        f.write(text)


def ink_bbox(png):
    a = np.asarray(Image.open(png).convert('RGBA'))[..., 3]
    ys, xs = np.nonzero(a > 0)
    return xs.min(), ys.min(), xs.max() + 1, ys.max() + 1


# ---------------------------------------------------------------------------
# logos
def build_logos():
    items = [('kadash-stamp', stamp(), 1000.0, 1000.0, 2400)]
    for c, n in ((RED, 'red'), (BLACK, 'black'), (WHITE, 'white')):
        b, w, h = wordmark(c)
        items.append((f'kadash-wordmark-{n}', b, w, h, 2400))
    items.append(('kadash-symbol', symbol(), 1000.0, 1000.0, 1600))
    b, w, h = lockup()
    items.append(('kadash-lockup', b, w, h, 2400))
    # pass 1: find the ink box of each mark
    jobs = []
    for name, body, w, h, _ in items:
        pw, ph = 1000, int(round(1000 * h / w))
        write(work('logo1', name + '.svg'), svg_doc(pw, ph, body, view=f'0 0 {w:.2f} {h:.2f}'))
        jobs.append(dict(src=work('logo1', name + '.svg'), out=work('logo1', name + '.png'), w=pw, h=ph, bg=False))
    raster(jobs)
    # pass 2: tight view box, final svg + png
    jobs = []
    for name, body, w, h, png_w in items:
        x0, y0, x1, y1 = ink_bbox(work('logo1', name + '.png'))
        k = w / 1000.0
        pad = 0.03 * max(x1 - x0, y1 - y0) * k
        vx, vy = x0 * k - pad, y0 * k - pad
        vw, vh = (x1 - x0) * k + 2 * pad, (y1 - y0) * k + 2 * pad
        view = f'{vx:.2f} {vy:.2f} {vw:.2f} {vh:.2f}'
        write(out('logo', name + '.svg'), svg_doc(round(vw), round(vh), body, view=view))
        ph = int(round(png_w * vh / vw))
        write(work('logo2', name + '.svg'), svg_doc(png_w, ph, body, view=view))
        jobs.append(dict(src=work('logo2', name + '.svg'), out=out('logo', name + '.png'), w=png_w, h=ph, bg=False))
    write(out('logo', 'kadash-avatar.svg'), svg_doc(1080, 1080, avatar()))
    jobs.append(dict(src=out('logo', 'kadash-avatar.svg'), out=out('logo', 'kadash-avatar.png'), w=1080, h=1080,
                     bg=True))
    raster(jobs)
    build_logo_grounds()


LOGO_GROUNDS = [('kadash-stamp', WHITE), ('kadash-wordmark-red', WHITE), ('kadash-wordmark-black', WHITE),
                ('kadash-wordmark-white', RED), ('kadash-symbol', WHITE), ('kadash-lockup', WHITE)]


def build_logo_grounds():
    """The transparent logo PNGs again on a solid ground with clear space around them (phones
    show transparent PNGs on black): white, and the white wordmark on red."""
    for name, ground in LOGO_GROUNDS:
        im = Image.open(out('logo', name + '.png')).convert('RGBA')
        pad = round(0.12 * max(im.size))
        bg = Image.new('RGBA', (im.width + 2 * pad, im.height + 2 * pad), ground)
        bg.alpha_composite(im, (pad, pad))
        tag = 'on-red' if ground == RED else 'on-white'
        bg.convert('RGB').save(out('logo', f'{name}-{tag}.png'), optimize=True)


# ---------------------------------------------------------------------------
# the drawings (line art from the reel's cache), white and black on transparent
def build_drawings():
    for i in range(11):
        a = np.load(os.path.join(A.cache, f'card_{i:02d}.npz'))['alpha']
        al = (np.clip(a, 0, 1) * 255).astype(np.uint8)
        for name, rgb in (('white', (255, 255, 255)), ('black', (11, 7, 7))):
            im = np.zeros(a.shape + (4,), np.uint8)
            im[..., :3] = rgb
            im[..., 3] = al
            Image.fromarray(im).save(out('drawings', f'drawing-{i:02d}-{name}.png'), optimize=True)
        shutil.copy(os.path.join(A.cache, f'poster_{i:02d}_0.png'), work('photos', f'riso-{i:02d}.png'))


def drawing_size(i):
    return Image.open(out('drawings', f'drawing-{i:02d}-white.png')).size


def file_url(p):
    return 'file://' + os.path.abspath(p)


# ---------------------------------------------------------------------------
# icons + highlight covers
def build_icons():
    jobs = []
    for i, n in enumerate(ICON_NAMES):
        for col, cn in ((BLACK, 'black'), (WHITE, 'white'), (RED, 'red')):
            write(out('icons', f'icon-{n}-{cn}.svg'), svg_doc(100, 100, icon_svg(n, col, 7.0, i)))
        write(work('icons', f'icon-{n}.svg'), svg_doc(512, 512, icon_svg(n, BLACK, 7.0, i), view='0 0 100 100'))
        jobs.append(dict(src=work('icons', f'icon-{n}.svg'), out=out('icons', f'icon-{n}-black.png'), w=512, h=512,
                         bg=False))
    for i, (n, _) in enumerate(HIGHLIGHTS):
        body = f'<rect width="1080" height="1080" fill="{RED}"/>' + \
            icon_svg(n, WHITE, 6.4, ICON_NAMES.index(n), 'translate(270 270) scale(5.4)')
        write(work('hl', f'{n}.svg'), svg_doc(1080, 1080, body))
        jobs.append(dict(src=work('hl', f'{n}.svg'), out=out('templates', f'highlight-{n}.png'), w=1080, h=1080, bg=True))
    raster(jobs)


# ---------------------------------------------------------------------------
# templates
FONT_CSS = ''


def font_css():
    f = A.fonts
    return ''.join([
        f"@font-face{{font-family:'Readex Pro';src:url('{file_url(os.path.join(f, 'ReadexPro-400.ttf'))}');font-weight:400}}",
        f"@font-face{{font-family:'Readex Pro';src:url('{file_url(os.path.join(f, 'ReadexPro-600.ttf'))}');font-weight:600}}",
        f"@font-face{{font-family:'Readex Pro';src:url('{file_url(os.path.join(f, 'ReadexPro-700.ttf'))}');font-weight:700}}",
        f"@font-face{{font-family:'Playpen Sans Arabic';src:url('{file_url(os.path.join(f, 'PlaypenSansArabic-700.ttf'))}');"
        f"font-weight:700}}"])


def page(W, H, body, css='', bg='transparent'):
    return (f'<!doctype html><html dir="rtl" lang="ar"><head><meta charset="utf-8"><style>{font_css()}'
            f'html,body{{margin:0;width:{W}px;height:{H}px;overflow:hidden;background:{bg}}}'
            f'body{{position:relative;font-family:"Readex Pro",sans-serif}}'
            f'.abs{{position:absolute}} svg.abs{{left:0;top:0}} {css}</style></head><body>{body}</body></html>')


def svg_layer(W, H, inner):
    return f'<svg class="abs" xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}">{inner}</svg>'


def drawing_in_blob(i, blob, cx, cy, width, cid):
    w0, h0 = drawing_size(i)
    h = width * h0 / w0
    x, y = cx - width / 2, cy - h / 2
    blk = file_url(out('drawings', f'drawing-{i:02d}-black.png'))
    wht = file_url(out('drawings', f'drawing-{i:02d}-white.png'))
    outline = path_d(blob.outline(), True)
    return (f'<defs><clipPath id="{cid}"><path d="{outline}"/></clipPath></defs>'
            f'<path d="{outline}" fill="{RED}"/>'
            f'<image href="{blk}" x="{x:.1f}" y="{y:.1f}" width="{width:.1f}" height="{h:.1f}"/>'
            f'<g clip-path="url(#{cid})"><image href="{wht}" x="{x:.1f}" y="{y:.1f}" width="{width:.1f}" '
            f'height="{h:.1f}"/></g>')


def photo_in_blob(i, blob, gate_width, cid):
    pcx, pcy, pw = PHOTO_META[i]
    im = Image.open(work('photos', f'riso-{i:02d}.png'))
    s = gate_width / pw
    s = max(s, 2.1 * blob.rx / im.width, 2.1 * blob.ry / im.height)
    w, h = im.width * s, im.height * s
    x, y = blob.cx - pcx * s, blob.cy - pcy * s
    x = min(0.0 + blob.cx - blob.rx * 1.05, max(x, blob.cx + blob.rx * 1.05 - w)) if w > 2 * blob.rx else x
    y = min(blob.cy - blob.ry * 1.05, max(y, blob.cy + blob.ry * 1.05 - h)) if h > 2 * blob.ry else y
    outline = path_d(blob.outline(), True)
    return (f'<defs><clipPath id="{cid}"><path d="{outline}"/></clipPath></defs>'
            f'<g clip-path="url(#{cid})"><image href="{file_url(work("photos", f"riso-{i:02d}.png"))}" '
            f'x="{x:.1f}" y="{y:.1f}" width="{w:.1f}" height="{h:.1f}" preserveAspectRatio="none"/></g>')


def marks(rng, blob, clusters, arcs, scale=1.0, width=2.4):
    m = []
    for deg, cnt, spread, dist in clusters:
        m += spray(rng, blob, math.radians(deg), cnt, spread, dist, scale)
    s = dots_svg(m, BLACK)
    for deg, span, mult in arcs:
        a = pencil_arc(rng, blob, math.radians(deg), span, mult)
        s += f'<path d="{path_d(a)}" fill="none" stroke="{BLACK}" stroke-width="{width}" stroke-linecap="round"/>'
    return s


def signature(color, x, y, width):
    """Small wordmark (the reel's corner signature), top-left at (x, y)."""
    art = NameArt(seed=3)
    w, h = art.size
    s = width / w
    return art.svg(color, f'translate({x - art.x0 * s:.1f} {y - art.y0 * s:.1f}) scale({s:.4f})'), h * s


def sig_bottom_left(color, W, H, width=170, margin=48):
    art = NameArt(seed=3)
    w, h = art.size
    return signature(color, margin, H - margin - h * width / w, width)[0]


def build_templates():
    jobs = []

    def add(name, W, H, html, bg=True):
        write(work('tpl', name + '.html'), html)
        jobs.append(dict(src=work('tpl', name + '.html'), out=out('templates', name + '.png'), w=W, h=H, bg=bg))

    W, H = 1080, 1350
    # 1. drawing post (slide 2 of a carousel)
    rng = np.random.default_rng(61)
    blob = Blob(540, 640, 455, 525, 2.3, 0.02, make_harm(rng, 0.045, 0.0022))
    inner = (f'<rect width="{W}" height="{H}" fill="{WHITE}"/>' + drawing_in_blob(6, blob, 540, 650, 900, 'c1') +
             marks(rng, blob, [(215, 260, 0.3, 26), (35, 160, 0.25, 20)], [(200, 1.0, 1.06), (-20, 0.7, 1.05)]) +
             sig_bottom_left(BLACK, W, H))
    add('post-drawing', W, H, page(W, H, svg_layer(W, H, inner)))
    # 2. photo post (slide 1 of the same carousel): riso photo in the blob
    rng = np.random.default_rng(62)
    blob = Blob(540, 640, 455, 525, 2.3, -0.02, make_harm(rng, 0.045, 0.0022))
    inner = (f'<rect width="{W}" height="{H}" fill="{WHITE}"/>' + photo_in_blob(6, blob, 900, 'c2') +
             marks(rng, blob, [(150, 240, 0.3, 26), (-30, 150, 0.25, 20)], [(160, 0.9, 1.06), (10, 0.8, 1.05)]) +
             sig_bottom_left(BLACK, W, H))
    add('post-photo', W, H, page(W, H, svg_layer(W, H, inner)))
    # 3. text post: headline on full red + the star
    rng = np.random.default_rng(63)
    cx, cy, R = 790, 1010, 300
    ring = Blob(cx, cy, R * 1.22, R * 1.22, 2.0, 0, make_harm(rng, 0.03, 0.002))
    st = wobble(star_polygon(cx, cy, R), rng, 1.6, 70.0, closed=True, step=1.0)
    inner = (f'<rect width="{W}" height="{H}" fill="{RED}"/>'
             f'<path d="{path_d(st, True)}" fill="{BLACK}"/>'
             f'<circle cx="{cx + R * 0.31:.0f}" cy="{cy - R * 0.3:.0f}" r="{R * 0.11:.0f}" fill="{WHITE}"/>' +
             marks(rng, ring, [(160, 300, 0.35, 24)], [(-100, 1.3, 1.0)], 1.2, 3.0) +
             sig_bottom_left(WHITE, W, H))
    txt = ('<div class="abs" style="right:84px;top:118px;width:900px;color:#fff">'
           '<div style="font:700 150px/1.02 \'Readex Pro\';letter-spacing:-1px">شبّاك جديد</div>'
           '<div style="font:700 46px/1.4 \'Playpen Sans Arabic\';margin-top:26px">رسم باليد · حبر على ورق</div></div>')
    add('post-text', W, H, page(W, H, svg_layer(W, H, inner) + txt))
    # 4. story / reel cover: full red, white lattice, wordmark low in the safe zone
    W2, H2 = 1080, 1920
    rng = np.random.default_rng(64)
    w0, h0 = drawing_size(7)
    dw = 1000
    dh = dw * h0 / w0
    ring = Blob(540, 900, 520, 470, 2.4, 0, make_harm(rng, 0.03, 0.002))
    sig, sh = signature(WHITE, 540 - 150, 1480, 300)
    inner = (f'<rect width="{W2}" height="{H2}" fill="{RED}"/>'
             f'<image href="{file_url(out("drawings", "drawing-07-white.png"))}" x="{540 - dw / 2:.0f}" '
             f'y="{900 - dh / 2:.0f}" width="{dw}" height="{dh:.0f}"/>' +
             marks(rng, ring, [(210, 300, 0.25, 30), (30, 200, 0.25, 26)], [], 1.3) + sig)
    add('story', W2, H2, page(W2, H2, svg_layer(W2, H2, inner)))
    raster(jobs)


# ---------------------------------------------------------------------------
# print: business card + stickers (flat files and a mock-up)
def build_print():
    jobs = []
    CW, CH = 1050, 600                      # 3.5 x 2 in @ 300 dpi
    body, bb = stamp_parts()
    x0, y0, x1, y1 = bb
    s = 560 / (x1 - x0)
    front_svg = (f'<rect width="{CW}" height="{CH}" fill="{WHITE}"/>'
                 f'<g transform="translate({330 - (x0 + x1) / 2 * s:.1f} {300 - (y0 + y1) / 2 * s:.1f}) '
                 f'scale({s:.4f})">{body}</g>')
    front_txt = ('<div class="abs" style="right:70px;top:226px;text-align:right;color:#0B0707">'
                 '<div style="font:600 34px/1.3 \'Readex Pro\'">رسم باليد</div>'
                 '<div style="font:400 30px/1.5 \'Readex Pro\';direction:ltr;unicode-bidi:isolate">@kadash</div>'
                 '</div>')
    write(work('print', 'card-front.html'), page(CW, CH, svg_layer(CW, CH, front_svg) + front_txt))
    rng = np.random.default_rng(71)
    cx, cy, R = 525, 300, 150
    ring = Blob(cx, cy, R * 1.35, R * 1.35, 2.0, 0, make_harm(rng, 0.03, 0.002))
    st = wobble(star_polygon(cx, cy, R), rng, 1.0, 60.0, closed=True, step=1.0)
    back_svg = (f'<rect width="{CW}" height="{CH}" fill="{RED}"/><path d="{path_d(st, True)}" fill="{BLACK}"/>'
                f'<circle cx="{cx + R * 0.31:.0f}" cy="{cy - R * 0.3:.0f}" r="{R * 0.11:.0f}" fill="{WHITE}"/>' +
                marks(rng, ring, [(150, 220, 0.35, 18)], [(-90, 1.2, 1.0)], 0.9, 2.2))
    write(work('print', 'card-back.html'), page(CW, CH, svg_layer(CW, CH, back_svg)))
    for n in ('card-front', 'card-back'):
        jobs.append(dict(src=work('print', n + '.html'), out=out('print', f'business-{n}.png'), w=CW, h=CH, bg=True))
    raster(jobs)

    # mock-up: both cards on pink paper
    bgc = (245, 211, 207)
    board = Image.new('RGB', (1600, 1100), bgc)

    def drop(im, angle, xy):
        im = im.convert('RGBA').rotate(angle, resample=Image.BICUBIC, expand=True)
        sh = Image.new('RGBA', im.size, (60, 20, 20, 0))
        sh.putalpha(im.split()[3].point(lambda v: int(v * 0.35)))
        sh = sh.filter(ImageFilter.GaussianBlur(14))
        board.paste(sh, (xy[0] + 10, xy[1] + 22), sh)
        board.paste(im, xy, im)
    drop(Image.open(out('print', 'business-card-back.png')), 7, (700, 120))
    drop(Image.open(out('print', 'business-card-front.png')), -4, (140, 420))
    board.save(out('print', 'business-cards-mockup.png'), optimize=True)

    # stickers: die-cut marks with a white border
    sheet = Image.new('RGB', (1600, 1100), bgc)

    def sticker(im, size, xy, angle=0):
        im = im.convert('RGBA')
        im.thumbnail((size, size), Image.LANCZOS)
        pad = 40
        canvas = Image.new('RGBA', (im.width + 2 * pad, im.height + 2 * pad), (0, 0, 0, 0))
        canvas.paste(im, (pad, pad), im)
        # die line: a round offset of the ink, smoothed so spray dots do not make it jagged
        ink = np.asarray(canvas)[..., 3] > 8
        rad = 0.022 * max(im.size)
        m = ndi.gaussian_filter((ndi.distance_transform_edt(~ink) <= rad).astype(np.float32), 0.45 * rad) > 0.5
        m = ndi.binary_fill_holes(m)
        a = Image.fromarray((ndi.gaussian_filter(m.astype(np.float32), 0.8) * 255).astype(np.uint8))
        st = Image.new('RGBA', canvas.size, (255, 255, 255, 0))
        st.putalpha(a)
        st.alpha_composite(canvas)
        st = st.rotate(angle, resample=Image.BICUBIC, expand=True)
        sh = Image.new('RGBA', st.size, (60, 20, 20, 0))
        sh.putalpha(st.split()[3].point(lambda v: int(v * 0.3)))
        sh = sh.filter(ImageFilter.GaussianBlur(10))
        sheet.paste(sh, (xy[0] + 6, xy[1] + 14), sh)
        sheet.paste(st, xy, st)
    sticker(Image.open(out('logo', 'kadash-stamp.png')), 760, (80, 90), 4)
    av = Image.open(out('logo', 'kadash-avatar.png')).convert('RGBA')
    mask = Image.new('L', av.size, 0)
    from PIL import ImageDraw
    ImageDraw.Draw(mask).ellipse([0, 0, av.width - 1, av.height - 1], fill=255)
    av.putalpha(mask)
    sticker(av, 420, (1040, 80), -8)
    sticker(Image.open(out('logo', 'kadash-wordmark-red.png')), 560, (930, 620), 6)
    sticker(Image.open(out('logo', 'kadash-symbol.png')), 330, (200, 680), -10)
    sheet.save(out('print', 'stickers-mockup.png'), optimize=True)


# ---------------------------------------------------------------------------
# profile preview: avatar, highlights and a grid that mixes templates and reel drawings
def build_profile():
    W, H = 1080, 1920
    cells = [out('templates', 'post-text.png'), out('templates', 'post-photo.png'), out('templates', 'post-drawing.png')]
    for u in (87, 44, 57, 66, 107, 25):
        im = Image.open(os.path.join(A.frames, f'u_{u:03d}.png')).convert('RGB')
        top = (im.height - 1350) // 2
        p = work('grid', f'u_{u:03d}.png')
        im.crop((0, top, 1080, top + 1350)).save(p)
        cells.append(p)
    gw = (W - 2 * 6) / 3
    gh = gw * 1350 / 1080
    grid = ''.join(f'<img class="abs" src="{file_url(c)}" style="right:{(k % 3) * (gw + 6):.1f}px;'
                   f'top:{560 + (k // 3) * (gh + 6):.1f}px;width:{gw:.1f}px;height:{gh:.1f}px">' for k, c in enumerate(cells))
    hl = ''.join(f'<div class="abs" style="right:{40 + k * 205}px;top:330px;width:150px;text-align:center">'
                 f'<img src="{file_url(out("templates", f"highlight-{n}.png"))}" style="width:132px;height:132px;'
                 f'border-radius:50%;border:3px solid #fff;outline:2px solid #e3d0cd"><div style="font:400 24px/1.6 '
                 f'\'Readex Pro\';color:#0B0707;margin-top:6px">{label}</div></div>' for k, (n, label) in enumerate(HIGHLIGHTS))
    head = (f'<img class="abs" src="{file_url(out("logo", "kadash-avatar.png"))}" style="right:40px;top:60px;'
            f'width:210px;height:210px;border-radius:50%">'
            '<div class="abs" style="right:290px;top:78px;color:#0B0707">'
            '<div style="font:700 54px/1.1 \'Readex Pro\'">كدش</div>'
            '<div style="font:400 30px/1.5 \'Readex Pro\';margin-top:10px">رسومات حديد الشبابيك والأبواب</div>'
            '<div style="font:700 28px/1.5 \'Playpen Sans Arabic\';color:#D91D26">حبر على ورق</div></div>')
    html = page(W, H, head + hl + grid, bg='#ffffff')
    write(work('profile.html'), html)
    raster([dict(src=work('profile.html'), out=out('mockups', 'profile-preview.png'), w=W, h=H, bg=True)])


# ---------------------------------------------------------------------------
# brand board: one image that sums the identity up
def build_board():
    W, H = 1600, 2440
    sw = [('أحمر كدش', '#D91D26', '#fff'), ('حبر', '#0B0707', '#fff'), ('ورق', '#FFFFFF', '#0B0707'),
          ('وردي', '#F5D3CF', '#0B0707'), ('برتقالي', '#E8361E', '#0B0707'), ('أحمر غامق', '#A8121B', '#fff')]
    swatches = ''.join(
        f'<div style="flex:{3 if k == 0 else 1};background:{c};color:{t};padding:18px 20px;min-height:190px;'
        f'{"border:2px solid #0B0707;" if c == "#FFFFFF" else ""}box-sizing:border-box;display:flex;flex-direction:column;'
        f'justify-content:flex-end"><div style="font:600 28px/1.2 \'Readex Pro\'">{n}</div>'
        f'<div style="font:400 22px/1.4 \'Readex Pro\';direction:ltr;text-align:right">{c}</div></div>'
        for k, (n, c, t) in enumerate(sw))
    icons = ''.join(f'<img src="{file_url(out("icons", f"icon-{n}-black.png"))}" style="width:120px;height:120px">'
                    for n in ICON_NAMES)
    edge = 'box-shadow:0 0 0 1px #EAD6D3'          # shows where white posts end on the white board
    apps = ''.join(f'<img src="{file_url(out("templates", f"{n}.png"))}" style="width:347px;height:434px;{edge}">'
                   for n in ('post-photo', 'post-drawing', 'post-text'))
    circles = [out('logo', 'kadash-avatar.png')] + [out('templates', f'highlight-{n}.png') for n, _ in HIGHLIGHTS]
    circles = ''.join(f'<img src="{file_url(c)}" style="width:110px;height:110px;border-radius:50%">' for c in circles)
    body = f'''
<img class="abs" src="{file_url(out("logo", "kadash-stamp.png"))}" style="right:80px;top:70px;width:900px">
<div class="abs" style="left:80px;top:100px;width:480px;display:flex;flex-direction:column;align-items:center;gap:30px">
  <img src="{file_url(out("logo", "kadash-symbol.png"))}" style="width:260px">
  <img src="{file_url(out("logo", "kadash-wordmark-red.png"))}" style="width:360px">
</div>
<div class="abs" style="right:80px;left:80px;top:650px;display:flex;gap:16px">{swatches}</div>
<div class="abs" style="right:80px;top:910px;width:690px;color:#0B0707">
  <div style="font:700 92px/1.05 'Readex Pro';letter-spacing:-1px">Readex Pro</div>
  <div style="font:400 34px/1.5 'Readex Pro';margin-top:14px">للعناوين والنصوص: أبجد هوز حطي كلمن ١٢٣</div>
  <div style="font:700 50px/1.3 'Playpen Sans Arabic';color:#D91D26;margin-top:22px">Playpen Sans Arabic</div>
  <div style="font:700 32px/1.5 'Playpen Sans Arabic';margin-top:4px">لملاحظات بخط اليد فقط</div>
</div>
<div class="abs" style="left:80px;top:920px;width:690px;display:flex;flex-wrap:wrap;gap:34px 50px;justify-content:center">{icons}</div>
<img class="abs" src="{file_url(out("templates", "story.png"))}" style="left:80px;top:1250px;width:320px;height:569px">
<div class="abs" style="right:80px;top:1250px;display:flex;gap:20px">{apps}</div>
<div class="abs" style="right:80px;top:1708px;display:flex;gap:24px">{circles}</div>
<img class="abs" src="{file_url(out("print", "business-cards-mockup.png"))}" style="right:80px;top:1880px;width:700px">
<img class="abs" src="{file_url(out("print", "stickers-mockup.png"))}" style="left:80px;top:1880px;width:700px">
'''
    write(work('board.html'), page(W, H, body, bg='#ffffff'))
    raster([dict(src=work('board.html'), out=out('mockups', 'brand-board.png'), w=W, h=H, bg=True)])


# ---------------------------------------------------------------------------
# launch: three posts that join into one picture at the top of the profile grid.
# "From the idea to the screen": above each blob the drawing is still a dashed
# black sketch with a handwritten note (the idea); inside the red blob the same
# lines are solid white (built). A red river with the white bar crosses every
# post edge at the same heights, so the posts join in any order (the grid runs
# right-to-left when Instagram is in Arabic) and under the grid's 3:4 crop.
LW, LH = 1080, 1350
SEAM_TOP, SEAM_BOTTOM, SEAM_RAIL = 905.0, 1135.0, 1020.0   # where the river and the bar cross the edges
SEAM_FLAT, SEAM_RAMP = 120.0, 180.0                       # flat zone at each edge, then ease in
BAR = 18.0                                                 # one line weight for every drawing
SKETCH_DASH = '14 34 22 30 10 36'                          # hand-uneven dashes for the unbuilt parts
LAUNCH = [   # publishing order: 1 first, 3 last (3 is the newest, the first post of the grid)
    dict(n=1, kind='system', seed=91, blob=(515, 885, 425, 280, 2.05, -0.06), dip=(26, 600, 260),
         spray=[(206, 220, 0.26, 22), (338, 120, 0.2, 18)], arcs=[(192, 0.9, 1.08), (326, 0.42, 1.06)],
         title=('أنظمة', 'الإدارة'), sub='لوحات التحكّم · قواعد البيانات · التقارير',
         note=dict(text='مؤشرات الأداء', x=802, y=582, arrow=((850, 580), (842, 520), (790, 492)))),
    dict(n=2, kind='shop', seed=92, blob=(540, 872, 452, 292, 2.2, 0.03), dip=(18, 470, 280),
         spray=[(214, 220, 0.26, 22), (330, 140, 0.22, 18)], arcs=[(200, 0.85, 1.07), (318, 0.5, 1.05)],
         title=('المتاجر', 'الإلكترونية'), sub='وقوائم الطعام الرقمية للمطاعم',
         note=dict(text='تصميم متجاوب', x=118, y=470, arrow=((240, 528), (300, 560), (372, 548)))),
    dict(n=3, kind='site', seed=93, blob=(545, 880, 440, 285, 2.1, 0.05), dip=(30, 560, 300),
         spray=[(208, 240, 0.28, 24), (332, 130, 0.22, 18)], arcs=[(196, 0.95, 1.08), (318, 0.5, 1.06)],
         title=('من الفكرة', 'إلى الشاشة'), sub='تصميم وبرمجة المواقع الإلكترونية',
         note=dict(text='شريط التنقّل', x=118, y=398, arrow=((228, 452), (262, 500), (318, 552)))),
]


def seam_fade(x):
    """0 near both edges (so any post can sit next to any other), 1 in the middle."""
    def ss(t):
        t = np.clip(t, 0.0, 1.0)
        return t * t * (3 - 2 * t)
    return ss((x - SEAM_FLAT) / SEAM_RAMP) * ss((LW - SEAM_FLAT - x) / SEAM_RAMP)


def outlines(field, x0, y0, step):
    """Marching squares: closed outlines of {field < 0}; field[j, i] sits at (x0 + i*step, y0 + j*step)."""
    F = np.array(field, float)
    F[0, :] = F[-1, :] = F[:, 0] = F[:, -1] = 1.0        # close every shape inside the grid
    ins = F < 0
    case = ins[:-1, :-1] * 1 | ins[:-1, 1:] * 2 | ins[1:, 1:] * 4 | ins[1:, :-1] * 8
    table = {1: [('L', 'T')], 2: [('T', 'R')], 3: [('L', 'R')], 4: [('R', 'B')], 6: [('T', 'B')], 7: [('L', 'B')],
             8: [('B', 'L')], 9: [('T', 'B')], 11: [('R', 'B')], 12: [('R', 'L')], 13: [('T', 'R')], 14: [('L', 'T')]}

    def key(e, j, i):
        return {'T': ('h', j, i), 'B': ('h', j + 1, i), 'L': ('v', j, i), 'R': ('v', j, i + 1)}[e]

    def point(k):
        o, j, i = k
        if o == 'h':
            t = F[j, i] / (F[j, i] - F[j, i + 1])
            return x0 + (i + t) * step, y0 + j * step
        t = F[j, i] / (F[j, i] - F[j + 1, i])
        return x0 + i * step, y0 + (j + t) * step
    adj = {}
    for j, i in zip(*np.nonzero((case > 0) & (case < 15))):
        c = int(case[j, i])
        if c in (5, 10):   # saddles: decide by the centre of the cell
            centre_in = F[j:j + 2, i:i + 2].mean() < 0
            pairs = [('T', 'R'), ('B', 'L')] if (c == 5) == centre_in else [('L', 'T'), ('R', 'B')]
        else:
            pairs = table[c]
        for a, b in pairs:
            ka, kb = key(a, j, i), key(b, j, i)
            adj.setdefault(ka, []).append(kb)
            adj.setdefault(kb, []).append(ka)
    loops, seen = [], set()
    for start in adj:
        if start in seen:
            continue
        loop, prev, cur = [start], None, start
        seen.add(start)
        while True:
            nxt = [k for k in adj[cur] if k != prev and k not in seen]
            if not nxt:
                break
            prev, cur = cur, nxt[0]
            seen.add(cur)
            loop.append(cur)
        if len(loop) > 8:
            loops.append(np.array([point(k) for k in loop]))
    return loops


def river_field(rng, blob, dip, k=85.0, step=2.0):
    """Signed field of the red river (a band at the seam heights) with the post's blob fused on
    (smooth union): < 0 inside. Returns (field, xs, ys)."""
    xs = np.arange(-40.0, LW + 40.0 + step / 2, step)
    ys = np.arange(-20.0, LH + 20.0 + step / 2, step)
    X, Y = np.meshgrid(xs, ys)
    f = seam_fade(xs)
    amp, xc, wd = dip
    top = SEAM_TOP + f * 4.0 * smooth_noise(rng, xs + 40, 150.0)
    bot = SEAM_BOTTOM + f * (4.0 * smooth_noise(rng, xs + 40, 150.0) + amp * np.exp(-((xs - xc) / wd) ** 2))
    d = np.maximum(top[None, :] - Y, Y - bot[None, :])
    c, s = math.cos(blob.rot), math.sin(blob.rot)
    dx, dy = X - blob.cx, Y - blob.cy
    u, v = c * dx + s * dy, -s * dx + c * dy
    db = np.hypot(u, v) - blob.radius(np.arctan2(v, u))
    h = np.clip(0.5 + 0.5 * (db - d) / k, 0.0, 1.0)
    u = db + (d - db) * h - k * h * (1.0 - h)
    edge = np.clip((xs - 60.0) / 60.0, 0, 1) * np.clip((LW - 60.0 - xs) / 60.0, 0, 1)
    d = d + edge[None, :] ** 2 * (3 - 2 * edge[None, :]) * (u - d)   # only the band within 60 px of an edge
    return d, xs, ys


def launch_marks(rng, blob, clusters, arcs, paper, lo=110.0, hi=LW - 110.0):
    """Spray and pencil arcs like marks(), only on white paper (paper(x, y) is True there)
    and away from the post edges."""
    m = []
    for deg, cnt, spread, dist in clusters:
        m += [d for d in spray(rng, blob, math.radians(deg), cnt, spread, dist) if lo < d[0] < hi and paper(d[0], d[1])]
    s = dots_svg(m, BLACK)
    for deg, span, mult in arcs:
        a = pencil_arc(rng, blob, math.radians(deg), span, mult)
        ok = np.r_[False, (a[:, 0] > lo) & (a[:, 0] < hi) & paper(a[:, 0], a[:, 1]), False].astype(int)
        starts, ends = np.nonzero(np.diff(ok) == 1)[0], np.nonzero(np.diff(ok) == -1)[0]
        if len(starts):
            i = int(np.argmax(ends - starts))
            a = a[starts[i]:ends[i]]
            if len(a) > 1:
                s += f'<path d="{path_d(a)}" fill="none" stroke="{BLACK}" stroke-width="2.6" stroke-linecap="round"/>'
    return s


def launch_rail(rng):
    xs = np.arange(-40.0, LW + 41.0, 3.0)
    return np.stack([xs, SEAM_RAIL + seam_fade(xs) * 3.0 * smooth_noise(rng, xs + 40, 240.0)], 1)


def diamond(rng, cx, cy, hx, hy):
    d = np.array([[cx, cy - hy], [cx + hx, cy], [cx, cy + hy], [cx - hx, cy]], float)
    return wobble(d + rng.normal(0, 0.6, 2), rng, 0.35, 40.0, closed=True, step=1.5)


def disc(cx, cy, r, n=24):
    t = np.linspace(0, 2 * math.pi, n, endpoint=False)
    return np.stack([cx + r * np.cos(t), cy + r * np.sin(t)], 1)


def rrect(x0, y0, x1, y1, r, n=16):
    """Closed rounded rectangle."""
    return join(seg(P(x0 + r, y0), P(x1 - r, y0)), arc(P(x1 - r, y0 + r), r, r, -math.pi / 2, 0, n),
                seg(P(x1, y0 + r), P(x1, y1 - r)), arc(P(x1 - r, y1 - r), r, r, 0, math.pi / 2, n),
                seg(P(x1 - r, y1), P(x0 + r, y1)), arc(P(x0 + r, y1 - r), r, r, math.pi / 2, math.pi, n),
                seg(P(x0, y1 - r), P(x0, y0 + r)), arc(P(x0 + r, y0 + r), r, r, math.pi, 1.5 * math.pi, n))


def standing_frame(x0, x1, y0, r):
    """Sides and rounded top of a screen that stands on the rail (the rail is its bottom edge)."""
    y = SEAM_RAIL
    return join(seg(P(x0, y), P(x0, y0 + r)), arc(P(x0 + r, y0 + r), r, r, math.pi, 1.5 * math.pi, 30),
                seg(P(x0 + r, y0), P(x1 - r, y0)), arc(P(x1 - r, y0 + r), r, r, 1.5 * math.pi, 2 * math.pi, 30),
                seg(P(x1, y0 + r), P(x1, y)))


def launch_drawing(kind, rng):
    """(lines, filled shapes) for one post, in post pixels. Outside the blob they are
    drawn as a dashed sketch, inside as solid white."""
    def hand(*parts):
        return wobble(join(*[np.asarray(p, float) for p in parts]), rng, 1.3, 130.0, step=2.0)
    y = SEAM_RAIL
    if kind == 'site':                     # browser: sketched chrome, built page
        x0, x1, y0 = 240.0, 840.0, 478.0
        lines = [hand(standing_frame(x0, x1, y0, 36.0)), hand(seg(P(x0, y0 + 82), P(x1, y0 + 82)))]
        fills = [diamond(rng, x1 - 50 - k * 44, y0 + 41, 11.0, 14.0) for k in range(3)]
        lines.append(hand(rrect(292, 690, 492, 905, 18)))                       # image block with the star
        fills.append(wobble(star_polygon(392, 797, 60.0), rng, 0.8, 60.0, closed=True, step=1.0))
        lines += [hand(seg(P(790, 712), P(560, 712))), hand(seg(P(790, 770), P(626, 770)))]   # heading lines
        lines.append(hand(rrect(648, 834, 790, 900, 33)))                       # call-to-action button
        return lines, fills
    if kind == 'shop':                     # phone with a digital menu, a QR code and a shopping bag
        px0, px1, py0 = 392.0, 688.0, 452.0
        cx = (px0 + px1) / 2
        lines = [hand(standing_frame(px0, px1, py0, 46.0)), hand(seg(P(cx - 38, py0 + 36), P(cx + 38, py0 + 36)))]
        fills = []
        for k in range(3):                 # dish, dotted leader, price
            yk = 668 + 86 * k
            lines += [hand(seg(P(px1 - 40, yk), P(px1 - 128, yk))), hand(seg(P(px0 + 76, yk), P(px0 + 40, yk)))]
            fills += [disc(x, yk, 6.5) for x in (px1 - 154, px1 - 178, px1 - 202)]
        lines.append(hand(rrect(px0 + 42, 912, px1 - 42, 968, 28)))         # order button
        bx, by0, by1 = 238.0, 864.0, 990.0
        lines.append(hand(seg(P(bx - 62, by0), P(bx + 62, by0)), seg(P(bx + 62, by0), P(bx + 72, by1)),
                          seg(P(bx + 72, by1), P(bx - 72, by1)), seg(P(bx - 72, by1), P(bx - 62, by0))))
        lines.append(hand(arc(P(bx, by0), 32, 32, math.pi, 2 * math.pi, 40)))
        qx, qy, q = 752.0, 778.0, 164.0    # QR: three finder squares, diamond modules
        for fx, fy in ((qx, qy), (qx + q - 60, qy), (qx, qy + q - 60)):
            lines.append(hand(rrect(fx, fy, fx + 60, fy + 60, 10)))
            fills.append(diamond(rng, fx + 30, fy + 30, 12.0, 12.0))
        pitch = q / 6
        for i in range(6):
            for j in range(6):
                if (i < 2 and j < 2) or (i > 3 and j < 2) or (i < 2 and j > 3) or rng.random() < 0.5:
                    continue
                fills.append(diamond(rng, qx + (i + 0.5) * pitch, qy + (j + 0.5) * pitch, 9.0, 11.0))
        return lines, fills
    # system: a chart rising from the rail; the unbuilt tops are the forecast, the star the target
    xs, tops = (300.0, 410.0, 520.0, 630.0, 740.0), (860.0, 790.0, 700.0, 600.0, 525.0)
    lines = [hand(seg(P(x, y), P(x, t))) for x, t in zip(xs, tops)]
    fills = [diamond(rng, x, t - 30, 19.0, 24.0) for x, t in zip(xs[:-1], tops[:-1])]
    fills.append(wobble(star_polygon(xs[-1], tops[-1] - 44, 44.0), rng, 0.8, 60.0, closed=True, step=1.0))
    return lines, fills


def pencil_arrow_parts(rng, p0, c, p1):
    """Thin hand-drawn arrow (quadratic curve) for the sketch notes: [shaft, head, head]."""
    t = np.linspace(0, 1, 40)[:, None]
    p0, c, p1 = (np.asarray(v, float) for v in (p0, c, p1))
    pts = wobble((1 - t) ** 2 * p0 + 2 * (1 - t) * t * c + t ** 2 * p1, rng, 0.8, 60.0, step=2.0)
    d = (p1 - c) / (np.linalg.norm(p1 - c) + 1e-9)
    heads = []
    for a in (0.5, -0.5):
        ca, sa = math.cos(a), math.sin(a)
        back = np.array([d[0] * ca - d[1] * sa, d[0] * sa + d[1] * ca])
        heads.append(np.array([p1, p1 - 24 * back]))
    return [pts] + heads


def pencil_svg(parts):
    return ''.join(f'<path d="{path_d(q)}" fill="none" stroke="{BLACK}" stroke-width="3.2" stroke-linecap="round" '
                   f'stroke-linejoin="round"/>' for q in parts)


def pencil_arrow(rng, p0, c, p1):
    return pencil_svg(pencil_arrow_parts(rng, p0, c, p1))


def river(rng, blob, dip):
    """The river with the post's blob fused on: (outline path, paper(x, y) predicate that is True
    on white paper clear of the red)."""
    field, fx, fy = river_field(rng, blob, dip)
    outline = ' '.join(path_d(lp, True) for lp in outlines(field, fx[0], fy[0], fx[1] - fx[0]))

    def paper(x, y):
        i = np.clip(np.round((np.asarray(x) - fx[0]) / (fx[1] - fx[0])).astype(int), 0, len(fx) - 1)
        j = np.clip(np.round((np.asarray(y) - fy[0]) / (fy[1] - fy[0])).astype(int), 0, len(fy) - 1)
        return field[j, i] > 4.0
    return outline, paper


def river_svg(outline, outside, inside, k, box=(-60, -60, LW + 60, LH + 60)):
    """The red river and a drawing on it: `outside` is clipped to the paper (box minus the red),
    `inside` to the red."""
    x0, y0, x1, y1 = box
    return (f'<defs><clipPath id="in{k}"><path d="{outline}" clip-rule="evenodd"/></clipPath>'
            f'<clipPath id="out{k}"><path d="M{x0:g} {y0:g}H{x1:g}V{y1:g}H{x0:g}Z {outline}" clip-rule="evenodd"/>'
            f'</clipPath></defs>'
            f'<path d="{outline}" fill="{RED}" fill-rule="evenodd"/>'
            f'<g clip-path="url(#out{k})">{outside}</g>'
            f'<g clip-path="url(#in{k})">{inside}</g>')


def launch_post(cfg):
    rng = np.random.default_rng(cfg['seed'])
    cx, cy, rx, ry, n, rot = cfg['blob']
    blob = Blob(cx, cy, rx, ry, n, rot, make_harm(rng, 0.065, 0.0022))
    outline, paper = river(rng, blob, cfg['dip'])
    lines, fills = launch_drawing(cfg['kind'], rng)
    lines = [launch_rail(rng)] + lines

    def ink(color, dash=''):
        da = f' stroke-dasharray="{dash}"' if dash else ''
        return (f'<g fill="none" stroke="{color}" stroke-width="{BAR}" stroke-linecap="round" stroke-linejoin="round"{da}>'
                + ''.join(f'<path d="{path_d(p)}"/>' for p in lines) + f'</g><g fill="{color}">'
                + ''.join(f'<path d="{path_d(p, True)}"/>' for p in fills) + '</g>')
    k = cfg['n']
    nt = cfg['note']
    inner = (f'<rect width="{LW}" height="{LH}" fill="{WHITE}"/>' + river_svg(outline, ink(BLACK, SKETCH_DASH), ink(WHITE), k) +
             launch_marks(rng, blob, cfg['spray'], cfg['arcs'], paper) + pencil_arrow(rng, *nt['arrow']))
    if cfg['kind'] == 'site':
        inner += sig_bottom_left(BLACK, LW, LH, 160, 84)
    t1, t2 = cfg['title']
    txt = ('<div class="abs" style="right:92px;top:86px;text-align:right">'
           f'<div style="font:700 112px/1.06 \'Readex Pro\';letter-spacing:-1px;color:{BLACK}">{t1}</div>'
           f'<div style="font:700 112px/1.06 \'Readex Pro\';letter-spacing:-1px;color:{RED}">{t2}</div>'
           f'<div style="font:400 36px/1.4 \'Readex Pro\';color:{BLACK};margin-top:14px">{cfg["sub"]}</div></div>'
           f'<div class="abs" style="left:{nt["x"]}px;top:{nt["y"]}px;white-space:nowrap;'
           f'font:700 32px/1.3 \'Playpen Sans Arabic\';color:{BLACK}">{nt["text"]}</div>')
    return page(LW, LH, svg_layer(LW, LH, inner) + txt)


def grid_preview(sections, name):
    """Profile grid preview, posts/<name>.png: sections = [(label, rows)], each row three post
    PNGs (names in posts/) from left to right, shown with the grid's 3:4 crop and thin gutters."""
    gap, cw = 4, (LW - 80 - 2 * 4) / 3
    ch, crop = cw * 4 / 3, (LW - LH * 3 / 4) / 2          # the grid shows the middle 1012.5 px of each post
    k = cw / (LW - 2 * crop)

    def row(files, top):
        cells = ''.join(f'<div style="width:{cw:.2f}px;height:{ch:.2f}px;overflow:hidden;flex:none">'
                        f'<img src="{file_url(out("posts", f))}" style="display:block;width:{LW * k:.2f}px;'
                        f'height:{LH * k:.2f}px;margin-left:{-crop * k:.2f}px"></div>' for f in files)
        return f'<div class="abs" style="left:40px;top:{top}px;display:flex;gap:{gap}px;direction:ltr">{cells}</div>'
    lab = 'font:600 30px/1 \'Readex Pro\';color:#0B0707'
    body, top = '', 96
    for i, (label, rows) in enumerate(sections):
        body += f'<div class="abs" style="right:40px;top:{top - 56:.0f}px;{lab}">{label}</div>'
        for j, files in enumerate(rows):
            body += row(files, top + j * (ch + gap))
        top += len(rows) * ch + (len(rows) - 1) * gap + 112
    H = int(top - 112 + 40)
    write(work('preview', name + '.html'), page(LW, H, body, bg='#ffffff'))
    raster([dict(src=work('preview', name + '.html'), out=out('posts', name + '.png'), w=LW, h=H, bg=True)])


def build_launch():
    jobs = []
    for cfg in LAUNCH:
        src = work('launch', f'launch-{cfg["n"]}.html')
        write(src, launch_post(cfg))
        jobs.append(dict(src=src, out=out('posts', f'launch-{cfg["n"]}.png'), w=LW, h=LH, bg=True))
    raster(jobs)
    # preview: the top row of the profile grid in both reading directions
    posts = [f'launch-{n}.png' for n in (1, 2, 3)]
    grid_preview([('انستغرام بالعربي', [posts]), ('انستغرام بالإنجليزي', [posts[::-1]])], 'launch-grid-preview')


# ---------------------------------------------------------------------------
# "why a website" posts: a second connected row in the launch row's layout: the
# headline and two lines in Iraqi dialect, then one big drawing on a hill of the
# red river (white on the red, black where it leaves it). The river crosses every
# edge at the launch row's heights, so the three join in any order.
# Publish 3 first and 1 last: 1 is then the newest (first in the feed) and the row
# reads 1-2-3 in both grids (right-to-left in Arabic, left-to-right in English).
NBSP = ' '
WHY = [
    dict(n=1, kind='clock', seed=111, blob=(560, 880, 410, 270, 2.1, -0.05), dip=(22, 690, 230), at=(560, 815, 225),
         spray=[(332, 160, 0.22, 20)], arcs=[(312, 0.42, 1.08)],
         title=('مشروعك', 'ما يسدّ'),
         body=(f'الـ{NBSP}<b>Website</b> يشتغل ٢٤ ساعة،', 'والزبون يطلب حتى وانت نايم.'),
         note=dict(text='حتى بنص الليل', x=96, y=470, arrow=((200, 530), (262, 600), (372, 646)))),
    dict(n=2, kind='badge', seed=112, blob=(540, 880, 420, 270, 2.0, 0.02), dip=(18, 840, 200), at=(540, 845, 255),
         spray=[(334, 160, 0.22, 20)], arcs=[(306, 0.42, 1.08)],
         title=('الزبون', 'يثق بيك'),
         body=(f'من يكون عندك <b>Website</b> خاص بيك،', 'الزبون يشوفك محترف ويرتاح يتعامل وياك.'),
         note=dict(text='شكل محترف', x=96, y=470, arrow=((190, 530), (246, 600), (336, 648)))),
    dict(n=3, kind='search', seed=113, blob=(500, 880, 400, 255, 2.1, 0.05), dip=(24, 300, 220), at=(450, 770, 180),
         spray=[(336, 150, 0.2, 18)], arcs=[(300, 0.5, 1.07)],
         title=('زبائن جدد', 'من Google'),
         body=(f'اللي يدوّر على شغلك بـ{NBSP}Google', f'يوصل للـ{NBSP}<b>Website</b> مالتك مباشرة.'),
         note=dict(text='لگاك!', x=110, y=470, arrow=((150, 530), (190, 600), (290, 630)))),
]


def crescent(cx, cy, r, off=(0.42, -0.3), k=0.86, n=48):
    """Closed crescent moon: a disc minus a smaller disc shifted by off * r."""
    o1 = np.array([cx, cy], float)
    o2 = o1 + r * np.asarray(off, float)
    r2, d = k * r, float(np.hypot(*(r * np.asarray(off, float))))
    al = math.acos((r * r - r2 * r2 + d * d) / (2 * d * r))
    t0 = math.atan2(o2[1] - o1[1], o2[0] - o1[0])
    outer = arc(o1, r, r, t0 + al, t0 + 2 * math.pi - al, n)
    b0 = math.atan2(*(outer[-1] - o2)[::-1])
    b1 = math.atan2(*(outer[0] - o2)[::-1])
    for b1 in (b1 + 2 * math.pi * m for m in (-1, 0, 1)):  # the inner arc runs through the side facing o1
        mid = o2 + r2 * np.array([math.cos((b0 + b1) / 2), math.sin((b0 + b1) / 2)])
        if abs(b1 - b0) < 2 * math.pi and np.hypot(*(mid - o1)) < r:
            break
    return np.vstack([outer, arc(o2, r2, r2, b0, b1, n)[1:-1]])


def why_drawing(kind, rng, cx, cy, R, moon=(190.0, 232.0)):
    """(lines, heavy lines, filled shapes) for one post, in post pixels, centred at (cx, cy), size R
    (for 'browser': half the width). moon: where the clock's moon hangs."""
    def hand(pts, closed=False):
        return wobble(np.asarray(pts, float), rng, 1.3, 130.0, step=2.0, closed=closed)
    if kind == 'clock':                     # open all night: the dial at ten to twelve, the moon in the sky
        def at(h, r):                       # point on the dial at hour h (12 at the top)
            a = h / 12 * 2 * math.pi
            return cx + r * math.sin(a), cy - r * math.cos(a)
        lines = [hand(disc(cx, cy, R, 120), True), hand(seg(P(cx, cy), P(*at(10, 0.64 * R)))),
                 hand(seg(P(cx, cy), P(*at(11 + 50 / 60, 0.46 * R))))]
        fills = [diamond(rng, *at(h, 0.8 * R), *((12.0, 15.0) if h % 6 == 0 else (15.0, 12.0))) for h in (12, 3, 6, 9)]
        fills += [disc(*at(h, 0.8 * R), 5.5, 16) for h in (1, 2, 4, 5, 7, 8, 10, 11)]
        mx, my = moon
        fills += [disc(cx, cy, 19.0), wobble(crescent(mx, my, 56.0), rng, 0.5, 60.0, closed=True, step=1.5),
                  diamond(rng, mx + 108, my - 56, 7.0, 9.0), diamond(rng, mx + 96, my + 60, 5.0, 6.5)]
        return lines, [], fills
    if kind == 'ask':                       # a big Arabic question mark (the Latin one mirrored), diamond dot
        def q(x, y):
            return P(cx - x * R, cy + y * R)
        curve = join(cubic(q(-0.6, -0.42), q(-0.6, -0.8), q(-0.33, -1.0), q(0, -1.0), 50),
                     cubic(q(0, -1.0), q(0.33, -1.0), q(0.6, -0.8), q(0.6, -0.42), 50),
                     cubic(q(0.6, -0.42), q(0.6, -0.06), q(0, -0.08), q(0, 0.26), 60), seg(q(0, 0.26), q(0, 0.42), 12))
        return [], [hand(curve)], [diamond(rng, *q(0, 0.78), 0.12 * R, 0.15 * R)]
    if kind == 'browser':                   # the site we hand over: chrome, image with the star, text, button
        x0, x1, y0, y1 = cx - R, cx + R, cy - 0.68 * R, cy + 0.66 * R
        lines = [hand(rrect(x0, y0, x1, y1, 34), True), hand(seg(P(x0, y0 + 80), P(x1, y0 + 80)))]
        fills = [diamond(rng, x1 - 50 - k * 44, y0 + 40, 11.0, 14.0) for k in range(3)]
        ix0, iy0 = x0 + 50, y0 + 124
        lines.append(hand(rrect(ix0, iy0, ix0 + 196, iy0 + 196, 18), True))
        lines += [hand(seg(P(x1 - 50, iy0 + 26), P(x1 - 280, iy0 + 26))),
                  hand(seg(P(x1 - 50, iy0 + 84), P(x1 - 214, iy0 + 84)))]
        lines.append(hand(rrect(x1 - 194, iy0 + 134, x1 - 50, iy0 + 196, 31), True))
        fills.append(wobble(star_polygon(ix0 + 98, iy0 + 98, 60.0), rng, 0.8, 60.0, closed=True, step=1.0))
        tx, ty = x1 - 96, iy0 + 168                 # a cursor clicking the button
        fills.append(wobble(np.array([[tx, ty], [tx + 6, ty + 62], [tx + 20, ty + 46], [tx + 36, ty + 74],
                                      [tx + 48, ty + 68], [tx + 34, ty + 40], [tx + 56, ty + 38]], float),
                            rng, 0.4, 40.0, closed=True, step=1.5))
        return lines, [], fills
    if kind == 'badge':                     # the brand star as a verified badge
        s = R / 225.0
        lines = [hand(star_polygon(cx, cy, R), True)]
        heavy = [hand(join(seg(P(cx - 96 * s, cy + 2 * s), P(cx - 28 * s, cy + 70 * s)),
                           seg(P(cx - 28 * s, cy + 70 * s), P(cx + 104 * s, cy - 72 * s))))]
        return lines, heavy, []
    # search: a magnifier that found the star
    lines = [hand(disc(cx, cy, R, 110), True),
             hand(arc(P(cx, cy), 0.72 * R, 0.72 * R, math.radians(196), math.radians(246), 28))]
    a = math.radians(45)
    heavy = [hand(seg(P(cx + (R + 2) * math.cos(a), cy + (R + 2) * math.sin(a)),
                      P(cx + 3.1 * R * math.cos(a), cy + 3.1 * R * math.sin(a))))]
    fills = [wobble(star_polygon(cx, cy, 0.39 * R), rng, 0.8, 60.0, closed=True, step=1.0)]
    return lines, heavy, fills


def why_ink(color, lines, heavy, fills):
    """A drawing in one colour: lines at the bar weight, heavy lines thicker, filled shapes."""
    return (f'<g fill="none" stroke="{color}" stroke-linecap="round" stroke-linejoin="round">'
            + ''.join(f'<path d="{path_d(p)}" stroke-width="{BAR}"/>' for p in lines)
            + ''.join(f'<path d="{path_d(p)}" stroke-width="{1.7 * BAR}"/>' for p in heavy)
            + f'</g><g fill="{color}">' + ''.join(f'<path d="{path_d(p, True)}"/>' for p in fills) + '</g>')


def why_post(cfg):
    rng = np.random.default_rng(cfg['seed'])
    cx, cy, rx, ry, n, rot = cfg['blob']
    blob = Blob(cx, cy, rx, ry, n, rot, make_harm(rng, 0.05, 0.0022))
    outline, paper = river(rng, blob, cfg['dip'])
    lines, heavy, fills = why_drawing(cfg['kind'], rng, *cfg['at'])

    def ink(color):
        return why_ink(color, lines, heavy, fills)
    k = cfg['n']
    inner = (f'<rect width="{LW}" height="{LH}" fill="{WHITE}"/>' + river_svg(outline, ink(BLACK), ink(WHITE), f'w{k}')
             + launch_marks(rng, blob, cfg['spray'], cfg['arcs'], paper) + pencil_arrow(rng, *cfg['note']['arrow']))
    if k == 1:                              # one signature for the row, on the newest post
        inner += sig_bottom_left(BLACK, LW, LH, 150, 90)
    t1, t2 = cfg['title']
    nt = cfg['note']
    txt = ('<div class="abs" style="right:92px;top:86px;text-align:right">'      # the launch row's text block
           f'<div style="font:700 112px/1.06 \'Readex Pro\';letter-spacing:-1px;color:{BLACK}">{t1}</div>'
           f'<div style="font:700 112px/1.06 \'Readex Pro\';letter-spacing:-1px;color:{RED}">{t2}</div>'
           f'<div style="font:400 36px/1.45 \'Readex Pro\';color:{BLACK};margin-top:20px;white-space:nowrap">'
           + ''.join(f'<div>{t}</div>' for t in cfg['body']) + '</div></div>'
           f'<div class="abs" style="left:{nt["x"]}px;top:{nt["y"]}px;white-space:nowrap;'
           f'font:700 32px/1.3 \'Playpen Sans Arabic\';color:{BLACK}">{nt["text"]}</div>')
    return page(LW, LH, svg_layer(LW, LH, inner) + txt, css='b{font-weight:600}')


def build_why():
    jobs = []
    for cfg in WHY:
        src = work('why', f'why-{cfg["n"]}.html')
        write(src, why_post(cfg))
        jobs.append(dict(src=src, out=out('posts', f'why-website-{cfg["n"]}.png'), w=LW, h=LH, bg=True))
    raster(jobs)
    # the profile once these three go up after the launch row
    why = [f'why-website-{n}.png' for n in (3, 2, 1)]
    launch = [f'launch-{n}.png' for n in (1, 2, 3)]
    grid_preview([('انستغرام بالعربي', [why, launch]), ('انستغرام بالإنجليزي', [why[::-1], launch[::-1]])],
                 'why-website-grid-preview')


# ---------------------------------------------------------------------------
# "why a website" reel (9:16, silent): the camera travels along the red river of the
# posts, one hill per scene: the question, the three reasons, the offer; then the
# animated logo. Text only, no sound. Each scene is the post layout, zoomed PZ about the
# hill: post row PYC lands on reel row PYS; the text sits at PTOP.
PW, PH, FPS = 1080, 1920, 24
PZ, PYC, PYS, PTOP = 1.1, 880.0, 1200.0, 300
PROMO = [   # scene 0 is the rightmost; the camera moves left, so the next scene comes in from the left
    dict(kind='ask', seed=120, blob=(540, 880, 400, 265, 2.1, 0.0), dip=(20, 560, 220), at=(540, 812, 232),
         spray=[(334, 150, 0.22, 20)], arcs=[(310, 0.42, 1.08)],
         title=('ليش مشروعك', 'يحتاج Website؟'), body=('ثلاث أسباب بسيطة،', 'وكلها لمصلحة شغلك.'), note=None),
    *WHY,
    dict(kind='browser', seed=124, blob=(540, 880, 430, 275, 2.1, 0.03), dip=(22, 380, 240), at=(540, 790, 300),
         spray=[(334, 160, 0.22, 20)], arcs=[(312, 0.42, 1.08)],
         title=('احنا نسويلك', f'الـ{NBSP}Website'),
         body=('تصميم وبرمجة، من الفكرة للشاشة.', 'دزلنا رسالة ونبدي بمشروعك.'),
         note=dict(text='على ذوقك', x=96, y=470, arrow=((176, 530), (196, 590), (222, 640)))),
]
PROMO_PAN = [4.0, 9.4, 14.8, 20.2]           # the camera moves to the next hill (1 s each)
PROMO_ARRIVE = [0.0] + [t + 1.0 for t in PROMO_PAN]
PROMO_END = 26.0                             # then 0.5 s to white and the logo sting


def ramp(t, a, b):
    return min(1.0, max(0.0, (t - a) / (b - a))) if b > a else float(t >= a)


def ease_io(p):
    return 4 * p ** 3 if p < 0.5 else 1 - (-2 * p + 2) ** 3 / 2


def ease_out(p):
    return 1 - (1 - p) ** 3


def ease_back(p, c=1.7):
    return 1 + (c + 1) * (p - 1) ** 3 + c * (p - 1) ** 2


def smin(a, b, k):
    h = np.clip(0.5 + 0.5 * (b - a) / k, 0.0, 1.0)
    return b + (a - b) * h - k * h * (1.0 - h)


def reveal_lines(paths, p):
    """The first fraction p of a set of polylines, drawn one after another."""
    if p >= 1.0:
        return list(paths)
    left, outp = p * sum(polylen(q) for q in paths), []
    for q in paths:
        r = truncate(q, left)
        left -= polylen(q)
        if r is not None and len(r) > 1:
            outp.append(r)
    return outp


def promo_world():
    """Three boil states of the whole landscape (river edges, hills, drawings, arrows), in post
    pixels with scene i shifted by -PW * i; the reel shows them on twos, cycling (line boil)."""
    x0w, x1w = -PW * (len(PROMO) - 1) - 120.0, PW + 120.0
    xw = np.arange(x0w, x1w + 1, 2.0)
    states = []
    for v in range(3):
        rng = np.random.default_rng(500 + v)
        top = SEAM_TOP + 4.0 * smooth_noise(rng, xw - x0w, 150.0)
        bot = SEAM_BOTTOM + 4.0 * smooth_noise(rng, xw - x0w, 150.0)
        scenes = []
        for i, cfg in enumerate(PROMO):
            wx = -PW * i
            amp, xc, wd = cfg['dip']
            bot = bot + amp * np.exp(-((xw - xc - wx) / wd) ** 2)
            cx, cy, rx, ry, n, rot = cfg['blob']
            harm = make_harm(np.random.default_rng(cfg['seed']), 0.05, 0.0022)
            br = np.random.default_rng(1000 * v + i)
            harm = [(k, a * br.uniform(0.85, 1.15), p + br.normal(0, 0.1)) for k, a, p in harm]
            dr = np.random.default_rng(10 * cfg['seed'] + v)
            dcx, dcy, R = cfg['at']
            lines, heavy, fills = why_drawing(cfg['kind'], dr, dcx + wx, dcy, R, moon=(190.0 + wx, 232.0))
            nt = cfg['note']
            arrow = pencil_arrow_parts(dr, *[(x + wx, y) for x, y in nt['arrow']]) if nt else []
            scenes.append(dict(wx=wx, blob=(cx + wx, cy, rx, ry, n, rot, harm), lines=lines, heavy=heavy,
                               fills=fills, arrow=arrow))
        states.append(dict(xw=xw, top=top, bot=bot, scenes=scenes))
    return states


def promo_times(i, sc):
    """When each part of scene i appears."""
    ta = PROMO_ARRIVE[i]
    if i == 0:   # the intro: the river flows in, the hill rises, then the question mark
        txt, d0 = [0.35, 0.5, 0.95, 1.1], 1.3
    else:
        txt, d0 = [ta + 0.05, ta + 0.17, ta + 0.55, ta + 0.7], ta + 0.35
    total = sum(polylen(q) for q in sc['lines'])
    L = (d0, d0 + (min(1.6, max(1.0, total / 2600.0)) if sc['lines'] else 0.0))
    H = (L[1] - 0.1 if sc['lines'] else d0, (L[1] - 0.1 if sc['lines'] else d0) + (0.6 if sc['heavy'] else 0.0))
    F0 = H[1] if sc['heavy'] else L[1]
    stagger = min(0.06, 0.5 / max(1, len(sc['fills'])))
    A0 = F0 + 0.1
    return dict(txt=txt, L=L, H=H, F0=F0, stagger=stagger, A=(A0, A0 + 0.45), note=(A0 + 0.15, A0 + 0.75),
                marks=(1.3, 1.8) if i == 0 else (-1.0, -0.5))


def promo_frame(f, states):
    t = f / FPS
    st = states[(f // 2) % 3]
    camx = -PW * sum(ease_io(ramp(t, t0, t0 + 1.0)) for t0 in PROMO_PAN)
    # the river (and the hills fused on it) in the camera window
    hw = PW / 2 / PZ + 40.0
    xs = np.arange(camx + PW / 2 - hw, camx + PW / 2 + hw + 1.0, 2.0)
    ys = np.arange(540.0, 1241.0, 2.0)
    X, Y = np.meshgrid(xs, ys)
    top, bot = np.interp(xs, st['xw'], st['top'])[None, :], np.interp(xs, st['xw'], st['bot'])[None, :]
    d = np.maximum(top - Y, Y - bot)
    if t < 1.2:   # the intro: the river flows in from the right edge, its middle leading
        front = 1160.0 - 1300.0 * ease_io(ramp(t, 0.1, 1.15))
        mid, half = (top + bot) / 2, (bot - top) / 2
        d = -smin(-d, -(front + 60.0 * ((Y - mid) / half) ** 2 - X), 30.0)
    hills = []
    for i, sc in enumerate(st['scenes']):
        s = ease_back(ramp(t, 0.7, 1.3)) if i == 0 else 1.0
        if s < 0.03 or abs(sc['wx'] - camx) > PW + 200:
            continue
        cx, cy, rx, ry, n, rot, harm = sc['blob']
        blob = Blob(cx, cy, rx * s, ry * s, n, rot, harm)
        c, sn = math.cos(rot), math.sin(rot)
        dx, dy = X - cx, Y - cy
        u, w = c * dx + sn * dy, -sn * dx + c * dy
        d = smin(d, np.hypot(u, w) - blob.radius(np.arctan2(w, u)), 85.0)
        hills.append((i, blob))
    outline = ' '.join(path_d(lp, True) for lp in outlines(d, xs[0], ys[0], 2.0))

    def paper(x, y):
        ii = np.clip(np.round((np.asarray(x) - xs[0]) / 2.0).astype(int), 0, len(xs) - 1)
        jj = np.clip(np.round((np.asarray(y) - ys[0]) / 2.0).astype(int), 0, len(ys) - 1)
        out_of = (np.asarray(x) < xs[0]) | (np.asarray(x) > xs[-1])
        return (d[jj, ii] > 4.0) & ~out_of
    # the drawings, as far as they are drawn
    lines, heavy, fills, pencil, notes, texts = [], [], [], '', '', ''
    for i, sc in enumerate(st['scenes']):
        if abs(sc['wx'] - camx) > PW + 60:
            continue
        cfg, tm = PROMO[i], promo_times(i, states[0]['scenes'][i])
        lines += reveal_lines(sc['lines'], ease_io(ramp(t, *tm['L'])))
        heavy += reveal_lines(sc['heavy'], ease_io(ramp(t, *tm['H'])))
        for k, q in enumerate(sc['fills']):
            a = tm['F0'] + k * tm['stagger']
            g = ease_back(ramp(t, a, a + 0.3))
            if g > 0.02:
                c = q.mean(0)
                fills.append(c + (q - c) * g)
        if sc['arrow']:
            pa = ease_io(ramp(t, *tm['A']))
            parts = reveal_lines(sc['arrow'][:1], pa)
            if pa >= 1.0:
                hg = ease_out(ramp(t, tm['A'][1], tm['A'][1] + 0.15))
                parts += [h[:1] + (h - h[:1]) * hg for h in sc['arrow'][1:]] if hg > 0 else []
            pencil += pencil_svg(parts)
            nt, pn = cfg['note'], ease_out(ramp(t, *tm['note']))
            if pn > 0:
                nx, ny = PZ * (nt['x'] + sc['wx'] - camx - PW / 2) + PW / 2, PZ * (nt['y'] - PYC) + PYS - 8
                notes += (f'<div class="abs note" style="left:{nx:.1f}px;top:{ny:.1f}px;'
                          f'clip-path:inset(0 0 0 {100 * (1 - pn):.1f}%)">{nt["text"]}</div>')
        # spray and pencil arcs on the white around the hill
        hb = next((b for j, b in hills if j == i), None)
        if hb is not None:
            sf, af = (ramp(t, *tm['marks']), ramp(t, tm['marks'][0] + 0.1, tm['marks'][1] + 0.1))
            mr = np.random.default_rng(7 * cfg['seed'])   # same dots each drawing; they move with the hill
            for deg, cnt, spread, dist in cfg['spray']:
                dots = spray(mr, hb, math.radians(deg), cnt, spread, dist)
                keep = np.random.default_rng(cfg['seed']).random(len(dots)) < sf
                pencil += dots_svg([p for p, kp in zip(dots, keep) if kp and paper(p[0], p[1])], BLACK)
            for deg, span, mult in cfg['arcs']:
                a = pencil_arc(mr, hb, math.radians(deg), span, mult)
                ok = np.r_[False, paper(a[:, 0], a[:, 1]), False].astype(int)
                s0, s1 = np.nonzero(np.diff(ok) == 1)[0], np.nonzero(np.diff(ok) == -1)[0]
                if len(s0) and af > 0:
                    j = int(np.argmax(s1 - s0))
                    a = truncate(a[s0[j]:s1[j]], polylen(a[s0[j]:s1[j]]) * af)
                    if a is not None and len(a) > 1:
                        pencil += (f'<path d="{path_d(a)}" fill="none" stroke="{BLACK}" stroke-width="2.6" '
                                   f'stroke-linecap="round"/>')
        # the scene's text: in on arrival, out with the camera
        lines_txt = [(cfg['title'][0], 't1', BLACK), (cfg['title'][1], 't1', RED)] + [(b, 'bd', BLACK) for b in cfg['body']]
        rows = ''
        for (txt, cls, col), a in zip(lines_txt, tm['txt']):
            p = ease_out(ramp(t, a, a + 0.6))
            rows += (f'<div class="{cls}" style="color:{col};opacity:{p:.3f};'
                     f'transform:translateY({34 * (1 - p):.1f}px)">{txt}</div>')
        texts += (f'<div class="abs blk" style="right:92px;top:{PTOP}px;'
                  f'transform:translateX({PZ * (sc["wx"] - camx):.1f}px)">{rows}</div>')
    inner = (f'<g transform="translate({PW / 2:g} {PYS:g}) scale({PZ:g}) translate({-camx - PW / 2:.2f} {-PYC:g})">'
             + river_svg(outline, why_ink(BLACK, lines, heavy, fills), why_ink(WHITE, lines, heavy, fills), 'p',
                         (round(camx) - 80, -400, round(camx) + PW + 80, 1800))
             + pencil + '</g>')
    fade = ramp(t, PROMO_END, PROMO_END + 0.5)
    cover = f'<div class="abs" style="inset:0;background:{WHITE};opacity:{fade:.3f}"></div>' if fade > 0 else ''
    css = ('b{font-weight:600} .blk{text-align:right;white-space:nowrap}'
           ".t1{font:700 116px/1.06 'Readex Pro';letter-spacing:-1px}"
           ".bd{font:400 44px/1.45 'Readex Pro'} .t1+.bd{margin-top:22px}"
           f".note{{white-space:nowrap;padding:8px 0;font:700 36px/1.3 'Playpen Sans Arabic';color:{BLACK}}}")
    return page(PW, PH, svg_layer(PW, PH, f'<rect width="{PW}" height="{PH}" fill="{WHITE}"/>' + inner)
                + texts + notes + cover, css=css, bg=WHITE)


def build_promo(frames=None):
    """motion/kadash-why-website-reel.mp4: the reel, then the logo sting, no sound."""
    states = promo_world()
    n = int(round((PROMO_END + 0.5) * FPS))
    jobs = []
    for f in (frames if frames is not None else range(n)):
        src = work('promo', f'p_{f:04d}.html')
        write(src, promo_frame(f, states))
        jobs.append(dict(src=src, out=work('promo', f'p_{f:04d}.png'), w=PW, h=PH, bg=True))
    raster(jobs)
    if frames is not None:
        return
    sting = out('motion', 'kadash-logo-sting-9x16.mp4')
    if not os.path.exists(sting):
        build_motion()
    subprocess.run(['ffmpeg', '-v', 'error', '-y', '-framerate', str(FPS), '-i', work('promo', 'p_%04d.png'),
                    '-i', sting, '-filter_complex',
                    '[0:v]format=yuv420p,setsar=1[a];[1:v]fps=24,format=yuv420p,setsar=1[b];[a][b]concat=n=2:v=1:a=0[v]',
                    '-map', '[v]', '-an', '-c:v', 'libx264', '-preset', 'slow', '-crf', '18', '-profile:v', 'high',
                    '-tag:v', 'avc1', '-movflags', '+faststart', out('motion', 'kadash-why-website-reel.mp4')],
                   check=True)


# ---------------------------------------------------------------------------
# "why a website" story reel (9:16, with a calm score): one red blob in the middle of
# the frame becomes each part of the story: a shop that closes at night, a phone that
# keeps taking orders, a list of search results, a trusted badge; then it floods the
# frame for the offer and shrinks into the logo sting. 90 bpm (one beat = 16 frames);
# the morphs fall on the chord changes.
SW, SH = PW, PH
STORY_END = 28.0                              # (script time) then the logo sting (3 s, with its own sound)
STORY_CUT = (6.5, 6.5 - 4 * 2 / 3)           # the opening (script 0-6.5 s) plays in 3.83 s, the rest 4 beats earlier


def story_script(t):
    """Real time (s) -> script time (the times written below)."""
    a, b = STORY_CUT
    return t * a / b if t < b else t + a - b


def story_real(s):
    a, b = STORY_CUT
    return s * b / a if s < a else s - (a - b)


STORY_LEN = story_real(STORY_END)
SHAPES = dict(dot=(540, 1090, 0, 0, 2.4, -0.02), shop=(540, 1090, 440, 330, 2.4, -0.02),
              phone=(540, 1080, 255, 420, 3.6, 0.0), list=(540, 1090, 430, 310, 3.0, 0.02),
              badge=(540, 1060, 330, 330, 2.05, 0.0), full=(540, 960, 1500, 1500, 2.0, 0.0),
              end=(545, 965, 0, 0, 2.0, 0.0))
MORPHS = [(0.0, 0.7, 'dot', 'shop'), (6.5, 7.2, 'shop', 'phone'), (11.9, 12.6, 'phone', 'list'),
          (17.2, 17.9, 'list', 'badge'), (22.5, 23.3, 'badge', 'full'), (27.3, 28.0, 'full', 'end')]
STORY_TEXT = [   # [(text, h = headline / b = body, colour, in)], out, top
    ([('محلك يسدّ', 'h', BLACK, 0.15), ('بالليل…', 'h', RED, 0.45)], 6.15, 330),
    ([(f'بس الـ{NBSP}Website', 'h', BLACK, 7.05), ('ما يسدّ أبد', 'h', RED, 7.35),
      ('الزبون يطلب حتى وانت نايم.', 'b', BLACK, 7.85)], 11.55, 330),
    ([(f'يدوّرون بـ{NBSP}Google', 'h', BLACK, 12.45), ('ويوصلولك انت', 'h', RED, 12.75),
      ('زبائن جدد ما كانوا يعرفونك.', 'b', BLACK, 13.25)], 16.85, 330),
    ([('والزبون', 'h', BLACK, 17.75), ('يثق بيك', 'h', RED, 18.05),
      ('شكل محترف يريّحه ويخلّيه يرجعلك.', 'b', BLACK, 18.55)], 22.15, 330),
    ([('احنا نسويلك', 'h', WHITE, 23.2), (f'الـ{NBSP}Website', 'h', WHITE, 23.5),
      ('تصميم وبرمجة، من الفكرة للشاشة.', 'b', WHITE, 24.0), ('دزلنا رسالة ونبدي.', 'b', WHITE, 24.3)], 26.9, 410),
]
SHUTTER = (3.7, 5.0)
CARDS = (8.6, 9.5, 10.4)
LENS = [(13.8, (1250.0, 700.0)), (14.6, (600.0, 900.0)), (15.0, (600.0, 900.0)), (15.6, (515.0, 1075.0)),
        (16.85, (515.0, 1075.0)), (17.3, (1300.0, 1600.0))]
FOUND = 15.7
RATING = [19.8 + 0.28 * k for k in range(5)]


def story_blob(t, harm):
    params = np.array(SHAPES['dot'], float)
    for t0, t1, a, b in MORPHS:
        if t >= t0:
            p = ramp(t, t0, t1)
            e = ease_back(p, 1.2) if a == 'dot' else ease_io(p)
            A, B = np.array(SHAPES[a], float), np.array(SHAPES[b], float)
            params = A + (B - A) * e
    cx, cy, rx, ry, n, rot = params
    return Blob(cx, cy, rx, ry, n, rot, harm) if rx > 2 else None


def story_parts(v):
    """The drawings of every scene for boil state v (screen pixels)."""
    rng = np.random.default_rng(900 + v)

    def hand(pts, closed=False):
        return wobble(np.asarray(pts, float), rng, 1.3, 130.0, step=2.0, closed=closed)
    d = {}
    # 1. the shop: awning with scallops, walls, a counter with ironwork pieces and a lamp, the shutter
    sc = [arc(P(250 + 72.5 * k + 36.25, 900), 36.25, 36.25, math.pi, 0, 20) for k in range(8)]
    d['shop'] = [hand(join(seg(P(250, 900), P(300, 830)), seg(P(300, 830), P(780, 830)), seg(P(780, 830), P(830, 900)))),
                 hand(join(*sc)), hand(seg(P(300, 945), P(300, 1300))), hand(seg(P(780, 945), P(780, 1300))),
                 hand(seg(P(220, 1300), P(860, 1300))), hand(seg(P(335, 962), P(745, 962)))]
    d['display'] = [hand(seg(P(345, 1210), P(735, 1210))), hand(seg(P(540, 962), P(540, 1020)))]
    d['display_f'] = [disc(540, 1036, 16.0, 20)] + [diamond(rng, x, 1166, 16.0, 22.0) for x in (430, 540, 650)]
    d['slats'] = [hand(seg(P(345, 0), P(735, 0))) for _ in range(14)]
    d['moon'] = [wobble(crescent(170, 720, 48.0), rng, 0.5, 60.0, closed=True, step=1.5),
                 diamond(rng, 262, 668, 7.0, 9.0), diamond(rng, 120, 640, 5.0, 6.5)]
    # 2. the phone: notch, home bar, a page header, then the orders coming in
    d['phone'] = [hand(seg(P(505, 712), P(575, 712))), hand(seg(P(490, 1452), P(590, 1452))),
                  hand(seg(P(345, 812), P(735, 812))), hand(seg(P(720, 862), P(470, 862))),
                  hand(seg(P(720, 906), P(560, 906)))]
    d['phone_f'] = [diamond(rng, 712 - 34 * k, 772, 9.0, 12.0) for k in range(3)]
    d['card'] = [dict(box=hand(rrect(350, y, 730, y + 112, 24), True), dot=diamond(rng, 690, y + 56, 13.0, 16.0),
                      line=hand(seg(P(648, y + 82), P(470, y + 82))), y=y) for y in (958, 1098, 1238)]
    # 3. the search results and the magnifier (drawn around (0, 0), moved along LENS)
    d['rows'] = []
    for y in (900, 1075, 1250):
        d['rows'] += [hand(rrect(735, y - 52, 840, y + 52, 16), True), hand(seg(P(695, y - 22), P(300, y - 22))),
                      hand(seg(P(695, y + 28), P(400, y + 28)))]
    R = 72.0
    d['lens'] = [hand(disc(0, 0, R, 80), True), hand(arc(P(0, 0), 0.68 * R, 0.68 * R, math.radians(196),
                                                         math.radians(250), 20))]
    a = math.radians(45)
    d['handle'] = [hand(seg(P((R + 2) * math.cos(a), (R + 2) * math.sin(a)), P(2.7 * R * math.cos(a), 2.7 * R * math.sin(a))))]
    d['found'] = [wobble(star_polygon(787, 1075, 34.0), rng, 0.6, 50.0, closed=True, step=1.0),
                  diamond(rng, 880, 1010, 8.0, 10.0), diamond(rng, 890, 1138, 6.0, 7.5)]
    # 4. the badge and five rating diamonds under the blob
    s = 215.0 / 225.0
    d['badge'] = [hand(star_polygon(540, 1060, 215.0), True)]
    d['check'] = [hand(join(seg(P(540 - 96 * s, 1062), P(540 - 28 * s, 1060 + 70 * s)),
                            seg(P(540 - 28 * s, 1060 + 70 * s), P(540 + 104 * s, 1060 - 72 * s))))]
    d['rating'] = [diamond(rng, 540 + 80 * (k - 2), 1478, 17.0, 22.0) for k in range(5)]
    # 5. the offer: the site we hand over, white on the flooded red
    d['site'], _, d['site_f'] = why_drawing('browser', rng, 540, 1225, 270)
    return d


def pop(q, g, dy=0.0):
    c = q.mean(0)
    return c + (q - c) * g + np.array([0.0, dy])


def story_frame(f, states):
    t = story_script(f / FPS)
    st = states[(f // 2) % 3]
    D = st['parts']
    blob = story_blob(t, st['harm'])
    layers = []   # ('ink', lines, heavy, fills, texts), ('group', transform, lines, fills, texts), ('cover', svg)

    def ink(lines=(), heavy=(), fills=(), texts=''):
        layers.append(('ink', list(lines), list(heavy), list(fills), texts))

    def shown(a, b, out, dur=0.4):
        return min(ease_io(ramp(t, a, b)), 1.0 - ease_io(ramp(t, out, out + dur)))

    def popped(a, out, dur=0.3):
        return ease_back(ramp(t, a, a + dur)) * (1.0 - ease_io(ramp(t, out, out + 0.3)))
    # 1. shop
    if t < 6.7:
        ink(reveal_lines(D['display'], shown(2.0, 2.4, 6.15)),
            fills=[pop(q, g) for k, q in enumerate(D['display_f']) if (g := popped(2.4 + 0.12 * k, 6.15)) > 0.02])
        p = ease_io(ramp(t, *SHUTTER))
        if p > 0:
            bottom = 962 + p * (1298 - 962)
            e = shown(-1, 0, 6.15)
            layers.append(('cover', f'<rect x="338" y="962" width="404" height="{bottom - 962:.1f}" fill="{RED}"/>'
                           if e > 0 else ''))
            ys = [bottom - 28 * k for k in range(len(D['slats'])) if bottom - 28 * k > 978]
            sl = [q + np.array([0.0, y]) for q, y in zip(D['slats'], ys)]
            ink(reveal_lines(sl[1:], e), reveal_lines(sl[:1], e))
        ink(reveal_lines(D['shop'], shown(0.6, 2.4, 6.15)))
    if 5.0 < t < 12.0:
        ink(fills=[pop(q, g) for k, q in enumerate(D['moon']) if (g := popped(5.1 + 0.25 * k, 11.55)) > 0.02])
    # 2. phone
    if 7.0 < t < 12.1:
        ink(reveal_lines(D['phone'], shown(7.2, 8.2, 11.55)),
            fills=[pop(q, g) for k, q in enumerate(D['phone_f']) if (g := popped(8.1 + 0.1 * k, 11.55)) > 0.02])
        for c, t0 in zip(D['card'], CARDS):
            g = popped(t0, 11.55, 0.45)
            if g <= 0.02:
                continue
            dy = 30 * (1 - ease_out(ramp(t, t0, t0 + 0.45)))
            cy = c['y'] + 56
            tr = f'translate(540 {cy + dy:.1f}) scale({g:.3f}) translate(-540 {-cy})'
            txt = (f'<text x="642" y="{c["y"] + 52}" text-anchor="start" direction="rtl" font-family="Readex Pro" '
                   f'font-weight="600" font-size="34">طلب جديد</text>')
            layers.append(('group', tr, [c['box'], c['line']], [c['dot']], txt))
    # 3. search results
    if 12.4 < t < 17.4:
        ink(reveal_lines(D['rows'], shown(12.6, 13.8, 16.85)),
            fills=[pop(q, g) for k, q in enumerate(D['found']) if (g := popped(FOUND + 0.15 * k, 16.85, 0.35)) > 0.02])
        if t >= LENS[0][0]:
            pos = LENS[0][1]
            for (ta, pa), (tb, pb) in zip(LENS, LENS[1:]):
                if t >= ta:
                    e = ease_io(ramp(t, ta, tb))
                    pos = (pa[0] + (pb[0] - pa[0]) * e, pa[1] + (pb[1] - pa[1]) * e)
            off = np.array(pos)
            ink([q + off for q in D['lens']], [q + off for q in D['handle']])
    # 4. badge
    if 17.6 < t < 22.7:
        ink(reveal_lines(D['badge'], shown(18.0, 19.1, 22.15)), reveal_lines(D['check'], shown(19.0, 19.5, 22.15)),
            fills=[pop(q, g) for k, q in enumerate(D['rating']) if (g := popped(RATING[k], 22.15)) > 0.02])
    # 5. offer
    if 23.0 < t < 27.5:
        ink(reveal_lines(D['site'], shown(24.4, 25.6, 26.9)),
            fills=[pop(q, g) for k, q in enumerate(D['site_f']) if (g := popped(25.6 + 0.1 * k, 26.9)) > 0.02])

    def render(color, inside):
        s = ''
        for L in layers:
            if L[0] == 'cover':
                s += L[1] if inside else ''
                continue
            if L[0] == 'group':         # a card: everything under one pop transform
                s += (f'<g transform="{L[1]}">' + why_ink(color, L[2], [], L[3])
                      + L[4].replace('<text ', f'<text fill="{color}" ') + '</g>')
                continue
            s += why_ink(color, L[1], L[2], L[3]) + L[4].replace('<text ', f'<text fill="{color}" ')
        return s
    inner = f'<rect width="{SW}" height="{SH}" fill="{WHITE}"/>'
    if blob is not None:
        outline = path_d(blob.outline(720), True)
        inner += (f'<defs><clipPath id="in"><path d="{outline}"/></clipPath>'
                  f'<clipPath id="out"><path d="M-10 -10H{SW + 10}V{SH + 10}H-10Z {outline}" clip-rule="evenodd"/>'
                  f'</clipPath></defs><path d="{outline}" fill="{RED}"/>'
                  f'<g clip-path="url(#out)">{render(BLACK, False)}</g><g clip-path="url(#in)">{render(WHITE, True)}</g>')
        sf = ramp(t, 0.5, 1.1) * (1.0 - ramp(t, 22.5, 22.8))
        if sf > 0:
            mr = np.random.default_rng(77)
            dots = spray(mr, blob, math.radians(205), 220, 0.30, 24) + spray(mr, blob, math.radians(25), 140, 0.22, 18)
            keep = np.random.default_rng(78).random(len(dots)) < sf
            inner += dots_svg([p for p, k in zip(dots, keep) if k], BLACK)
            for th0, span, m in ((math.radians(215), 1.05, 1.09), (math.radians(-10), 0.75, 1.06)):
                a = pencil_arc(mr, blob, th0, span, m)
                a = truncate(a, polylen(a) * ramp(t, 0.7, 1.3) * (1.0 - ramp(t, 22.5, 22.8)))
                if a is not None and len(a) > 1:
                    inner += (f'<path d="{path_d(a)}" fill="none" stroke="{BLACK}" stroke-width="2.6" '
                              f'stroke-linecap="round"/>')
    else:
        inner += render(BLACK, False)
    # the words
    rows, top = '', 330
    for lines_, out_t, top_ in STORY_TEXT:
        if t > out_t + 0.4 or t < lines_[0][3]:
            continue
        top = top_
        o = 1.0 - ease_io(ramp(t, out_t, out_t + 0.35))
        ry = -20 * ease_io(ramp(t, out_t, out_t + 0.35))
        for txt, cls, col, a in lines_:
            p = ease_out(ramp(t, a, a + 0.6)) * o
            if p > 0.001:
                rows += (f'<div class="{cls}" style="color:{col};opacity:{p:.3f};'
                         f'transform:translateY({34 * (1 - ease_out(ramp(t, a, a + 0.6))) + ry:.1f}px)">{txt}</div>')
            else:
                rows += f'<div class="{cls}" style="opacity:0">{txt}</div>'
    css = ('.blk{left:0;right:0;text-align:center;white-space:nowrap}'
           ".h{font:700 100px/1.1 'Readex Pro';letter-spacing:-1px}"
           ".b{font:400 44px/1.45 'Readex Pro'} .h+.b{margin-top:22px}")
    return page(SW, SH, svg_layer(SW, SH, inner) + f'<div class="abs blk" style="top:{top}px">{rows}</div>',
                css=css, bg=WHITE)


def audio_kit(seed):
    """Shared synths for the reels' scores: make_audio's instruments plus a soft pad, felt-piano
    keys, a sub, a soft pop, an airy swish and pencil noise (all drawing on one rng)."""
    sys.path.insert(0, os.path.join(HERE, '..', 'reel'))
    import make_audio as au
    from types import SimpleNamespace
    SR = au.SR
    rng = np.random.default_rng(seed)

    def hz(m):
        return 440.0 * 2 ** ((m - 69) / 12.0)

    def tt(dur):
        return np.arange(int(dur * SR)) / SR

    def pad(midis, dur, att=1.2, rel=1.8):
        t = tt(dur + rel)
        x = np.zeros(len(t))
        for m in midis:
            for det in (-0.0018, 0.0018):
                ph = rng.uniform(0, 2 * np.pi)
                for h, a in ((1, 1.0), (2, 0.32), (3, 0.12), (4, 0.05)):
                    x += a * np.sin(2 * np.pi * hz(m) * (1 + det) * h * t + ph * h)
        x = au.lowpass(x, 1500)
        env = np.where(t < att, np.sin(np.pi / 2 * t / att) ** 2, 1.0)
        env *= np.where(t > dur, np.cos(np.pi / 2 * np.clip((t - dur) / rel, 0, 1)) ** 2, 1.0)
        x *= env * (1 + 0.05 * np.sin(2 * np.pi * 0.23 * t))
        return x / (np.abs(x).max() + 1e-9)

    def key(m, dur=2.6):
        t, f = tt(dur), hz(m)
        x = (np.sin(2 * np.pi * f * t) + 0.4 * np.exp(-t / 0.5) * np.sin(2 * np.pi * 2 * f * t)
             + 0.14 * np.exp(-t / 0.25) * np.sin(2 * np.pi * 3 * f * t)
             + 0.05 * np.exp(-t / 0.15) * np.sin(2 * np.pi * 4.02 * f * t))
        x *= (1 - np.exp(-t / 0.006)) * np.exp(-t / 1.1)
        x += 0.04 * au.lowpass(rng.standard_normal(len(t)), 1500) * np.exp(-t / 0.012)
        x = au.lowpass(x, 4000)
        return x / (np.abs(x).max() + 1e-9)

    def sub(m, dur):
        t = tt(dur + 0.8)
        x = np.sin(2 * np.pi * hz(m) * t)
        env = np.minimum(1, t / 0.4) * np.where(t > dur, np.clip(1 - (t - dur) / 0.8, 0, 1), 1.0)
        return x * env

    def bloop(f0=380.0, f1=150.0, dur=0.28):
        t = tt(dur)
        f = f1 + (f0 - f1) * np.exp(-t / 0.035)
        x = np.sin(2 * np.pi * np.cumsum(f) / SR) * (1 - np.exp(-t / 0.003)) * np.exp(-t / 0.08)
        return au.lowpass(x, 2000)

    def swish(dur, f0, f1):
        t = np.linspace(0, 1, int(dur * SR))
        x = rng.standard_normal(len(t))
        out_ = np.zeros(len(t))
        blk = 1024
        for i in range(0, len(t), blk):
            fc = f0 * (f1 / f0) ** t[min(i + blk // 2, len(t) - 1)]
            seg_ = au.bandpass(x[max(0, i - 2048):i + blk], max(60, fc * 0.6), min(SR / 2 - 100, fc * 1.5), 2)
            out_[i:i + blk] = seg_[-len(out_[i:i + blk]):]
        return out_ * np.sin(np.pi * t) ** 1.6 / (np.abs(out_).max() + 1e-9)

    def pencil_noise(dur):
        n = int(dur * SR)
        x = au.bandpass(rng.standard_normal(n), 1500, 5000, 2)
        s_ = np.linspace(0, 1, n)
        env = np.sin(np.pi * s_) ** 0.6 * (0.6 + 0.4 * np.abs(np.sin(2 * np.pi * 5.5 * s_ * dur)))
        return x * env / (np.abs(x).max() + 1e-9)

    return SimpleNamespace(au=au, SR=SR, rng=rng, hz=hz, tt=tt, pad=pad, key=key, sub=sub, bloop=bloop,
                           swish=swish, pencil_noise=pencil_noise)


def story_audio(path):
    """A calm score in the sting's key: soft pad and felt-piano arpeggios on Bm9 - Gmaj9 - D/F# -
    Asus4 - A - Dmaj9, gentle sound effects on the story's events, then the sting's own sound."""
    kit = audio_kit(31)
    au, SR, rng = kit.au, kit.SR, kit.rng
    hz, tt, pad, key, sub, bloop, swish = kit.hz, kit.tt, kit.pad, kit.key, kit.sub, kit.bloop, kit.swish
    R = story_real
    total = STORY_LEN + 3.0
    N = int((total + 3.0) * SR)
    mus, mwet, fx, fwet = au.Bus(N), au.Bus(N), au.Bus(N), au.Bus(N)
    beat = 2.0 / 3.0

    def pencil(t0, t1, gain=0.028):
        fx.add(kit.pencil_noise(t1 - t0), t0, gain, -0.1)

    def bell(m, t0, gain, pan=0.0, dur=2.2):
        b_ = au.bell(hz(m), dur)
        fx.add(b_, t0, gain, pan)
        fwet.add(b_, t0, gain * 1.1, pan)

    # music: (start, end, bass, pad, arpeggio)
    chords = [(0.0, 6.67, 47, [54, 57, 61, 62], [71, 78, 74, 73]),       # Bm9
              (6.67, 12.0, 43, [54, 57, 59, 62], [67, 74, 71, 69]),      # Gmaj9
              (12.0, 17.33, 42, [57, 62, 64, 66], [69, 76, 74, 78]),     # D/F#
              (17.33, 20.0, 45, [57, 62, 64], [69, 76, 74, 71]),         # Asus4
              (20.0, 22.67, 45, [57, 61, 64], [69, 76, 73, 71]),         # A
              (22.67, STORY_END + 3.0, 38, [54, 57, 61, 64], [74, 81, 78, 76])]    # Dmaj9
    for c0, c1, bm, pm, arp in chords:          # (script times)
        t0, t1 = R(c0), R(c1)
        p_ = pad(pm, t1 - t0, 0.5 if t0 == 0 else 0.9)
        mus.add(p_, t0, 0.16)
        mwet.add(p_, t0, 0.10)
        mus.add(sub(bm, t1 - t0), t0, 0.10)
        k = 0
        bt = t0
        while bt < min(t1, R(27.3)) - 0.01:
            nt = arp[k % 4] + (12 if c0 >= 22.67 and k % 8 == 7 else 0)
            ky = key(nt)
            g = 0.11 if k % 4 == 0 else 0.075
            if c0 >= 22.67:
                g *= 1.25
            mus.add(ky, bt, g, -0.25 + 0.5 * (k % 2))
            mwet.add(ky, bt, g * 0.8)
            if c0 >= 22.67 and k % 2 == 1:              # the offer: a soft eighth-note answer
                ky2 = key(arp[(k + 2) % 4] + 12, 1.6)
                mus.add(ky2, bt + beat / 2, 0.04, 0.3)
                mwet.add(ky2, bt + beat / 2, 0.05)
            k += 1
            bt += beat
    # effects on the story's events
    fx.add(bloop(), R(MORPHS[0][0]), 0.32)
    for t0, t1, a, b_ in MORPHS[1:4]:
        t0, t1 = R(t0), R(t1)
        fx.add(swish(t1 - t0 + 0.2, 500, 1800), t0 - 0.05, 0.07, 0.15)
        fx.add(bloop(260, 120, 0.3), t1 - 0.12, 0.12)
    for t0, t1 in ((0.6, 2.4), (2.0, 2.4), (7.2, 8.2), (12.6, 13.8), (18.0, 19.1), (19.0, 19.5), (24.4, 25.6)):
        pencil(R(t0), R(t1))
    s0, s1 = R(SHUTTER[0]), R(SHUTTER[1])                                  # the shutter rolling down, then the thud
    for c in np.arange(s0, s1, 0.05):
        fx.add(au.tek(0.05, 0.55), c + rng.uniform(-0.008, 0.008), 0.035 * (0.6 + 0.4 * math.sin(math.pi * (c - s0) / (s1 - s0))), 0.1)
    rum = au.bandpass(rng.standard_normal(int((s1 - s0) * SR)), 150, 900, 2)
    fx.add(rum * np.sin(np.linspace(0, np.pi, len(rum))) / (np.abs(rum).max() + 1e-9), s0, 0.05)
    fx.add(au.dum(0.4), s1 - 0.02, 0.14)
    for k, m in enumerate((90, 93, 97)):              # moon and stars
        bell(m, R(5.1 + 0.25 * k), 0.045 - 0.006 * k, -0.4 + 0.2 * k)
    for k, c in enumerate(map(R, CARDS)):             # new orders: a soft two-note ding
        fx.add(bloop(620, 300, 0.2), c, 0.06)
        bell(83, c + 0.05, 0.085, -0.3 + 0.3 * k)
        bell(88, c + 0.17, 0.07, -0.3 + 0.3 * k)
    fx.add(swish(0.9, 400, 1400), R(LENS[0][0]), 0.06, 0.4)  # the magnifier glides in, moves on, leaves
    fx.add(swish(0.7, 500, 1200), R(LENS[2][0]), 0.045)
    fx.add(swish(0.55, 1200, 400), R(LENS[4][0]), 0.045, 0.4)
    for k, m in enumerate((81, 86, 90)):              # found
        bell(m, R(FOUND + 0.15 * k), 0.11 - 0.02 * k, -0.2 + 0.2 * k)
    for k, m in enumerate((81, 83, 85, 88, 93)):      # five rating diamonds
        bell(m, R(RATING[k]), 0.07, -0.4 + 0.2 * k, 1.8)
    t0, t1 = map(R, MORPHS[4][:2])                    # the red floods the frame
    fx.add(au.whoosh(t1 - t0, 250, 2600, rise=True), t0, 0.11)
    fx.add(au.kick(0.9, 90, 36), t1 - 0.06, 0.22)
    t0, t1 = map(R, MORPHS[5][:2])                    # and shrinks into the logo
    fx.add(swish(t1 - t0 + 0.1, 2400, 300), t0, 0.08)
    irL, irR = au.reverb_ir(2.4, 0.75)
    from scipy import signal
    n = int(total * SR)

    def mixdown(dry, wet, w=0.9):
        return (dry.L[:n] + w * signal.fftconvolve(wet.L, irL)[:n], dry.R[:n] + w * signal.fftconvolve(wet.R, irR)[:n])
    mL, mR = mixdown(mus, mwet)
    eL, eR = mixdown(fx, fwet)
    t = np.arange(n) / SR                             # the music steps back for the sting and fades out
    env = np.clip(1 - 0.45 * np.clip((t - STORY_LEN + 0.2) / 0.4, 0, 1), 0, 1) * \
        np.clip(1 - np.clip((t - total + 1.6) / 1.6, 0, 1), 0, 1)
    env *= np.clip(t / 0.15, 0, 1)
    x = np.stack([mL * env + eL, mR * env + eR], 1)
    x = au.highpass(x.T, 30, 2).T
    x = x / (np.abs(x).max() + 1e-9) * 0.72
    sw = work('story', 'sting.wav')
    sting_audio(sw)
    import wave
    with wave.open(sw) as w:
        st_ = np.frombuffer(w.readframes(w.getnframes()), np.int16).reshape(-1, 2) / 32767.0
    i0 = int(STORY_LEN * SR)
    m = min(len(st_), n - i0)
    x[i0:i0 + m] += 0.78 * st_[:m]
    x = np.tanh(x * 1.2) / np.tanh(1.2) * 0.9
    with wave.open(path, 'wb') as w:
        w.setnchannels(2)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes((x * 32767).astype(np.int16).tobytes())


def build_story(frames=None):
    """motion/kadash-why-website-story.mp4: the story reel, then the logo sting, with a calm score."""
    states = []
    for v in range(3):
        harm = make_harm(np.random.default_rng(130), 0.045, 0.0022)
        br = np.random.default_rng(140 + v)
        harm = [(k, a * br.uniform(0.85, 1.15), p + br.normal(0, 0.1)) for k, a, p in harm]
        states.append(dict(harm=harm, parts=story_parts(v)))
    jobs = []
    for f in (frames if frames is not None else range(int(round(STORY_LEN * FPS)))):
        src = work('story', f's_{f:04d}.html')
        write(src, story_frame(f, states))
        jobs.append(dict(src=src, out=work('story', f's_{f:04d}.png'), w=SW, h=SH, bg=True))
    raster(jobs)
    if frames is None:
        story_mux()


def story_mux():
    """The score, and the frames + the logo sting + the score into the MP4."""
    wav = work('story', 'story.wav')
    story_audio(wav)
    sting = out('motion', 'kadash-logo-sting-9x16.mp4')
    if not os.path.exists(sting):
        build_motion()
    subprocess.run(['ffmpeg', '-v', 'error', '-y', '-framerate', str(FPS), '-i', work('story', 's_%04d.png'),
                    '-i', sting, '-i', wav, '-filter_complex',
                    '[0:v]format=yuv420p,setsar=1[a];[1:v]fps=24,format=yuv420p,setsar=1[b];[a][b]concat=n=2:v=1:a=0[v]',
                    '-map', '[v]', '-map', '2:a', '-c:v', 'libx264', '-preset', 'slow', '-crf', '18', '-profile:v', 'high',
                    '-tag:v', 'avc1', '-c:a', 'aac', '-b:a', '192k', '-ar', '48000', '-t', f'{STORY_LEN + 3.0:.3f}',
                    '-movflags', '+faststart', out('motion', 'kadash-why-website-story.mp4')], check=True)


# ---------------------------------------------------------------------------
# "شكد السعر؟" reel (9:16, with sound): a phone (the red blob) fills up with the same
# customer questions, faster and faster, until it shakes and the questions spill out;
# everything freezes; the website answers each question; the red floods the frame for
# the offer ("tag a shop owner"), then the logo sting.
DM_PHONE = (540, 1110, 250, 420, 3.6, 0.0)                 # the phone while the questions pile up
DM_PHONE2 = (690, 1120, 235, 400, 3.6, 0.0)                # moved right for the answers
DM_BH, DM_FS = 78.0, 36                                     # bubble height, its text size
DM_FULL = (540, 960, 1500, 1500, 2.0, 0.0)
DM_END_SHAPE = (545, 965, 0, 0, 2.0, 0.0)
DM_QS = ['شكد السعر؟', 'وين مكانكم؟', 'عندكم توصيل؟', 'شكد السعر؟؟', 'متى تفتحون؟', 'عندكم صور؟',
         'السعر لو سمحت', 'وين المحل بالضبط؟', 'توصلون للبصرة؟', 'شكد؟', 'مفتوحين هسه؟', 'السعر؟',
         'اكو توصيل؟', 'وين صرتوا؟', 'شكد سعره؟', '؟؟', 'رد علينا', 'شكد؟؟', 'متى الدوام؟', 'السعر؟؟']
DM_CHAT = 12                                   # the first 12 land in the chat, the rest spill out
DM_FREEZE = 6.15                               # everything stops here
DM_ROWS = [7.8, 8.6, 9.4, 10.2]                # the site answers: price, place, delivery, hours
DM_KEYS = ['شكد السعر؟', 'وين مكانكم؟', 'عندكم توصيل؟', 'متى تفتحون؟']
DM_ROW_Y = [930, 1070, 1210, 1350]
DM_LABELS = ['الأسعار', 'موقعنا', 'التوصيل', 'أوقات الدوام']
DM_FLOOD = (12.0, 12.8)
DM_SHRINK = (16.6, 17.3)
DM_END = 17.3                                  # then the logo sting
DM_TEXT = [  # [(text, class, colour, in)], out, top
    ([('كل يوم', 'h', BLACK, 0.1), ('نفس السؤال؟', 'h', RED, 0.3)], DM_FREEZE + 0.1, 300),
    ([(f'الـ{NBSP}Website', 'h', BLACK, 6.75), ('يجاوب عنك', 'h', RED, 6.95)], 11.8, 300),
    ([('احنا نسويلك', 'h', WHITE, 12.6), (f'الـ{NBSP}Website', 'h', WHITE, 12.85),
      ('يرد على زبائنك ٢٤ ساعة.', 'b', WHITE, 13.35)], 16.25, 380),
]
_FONTS = {}


def text_width(text, size, weight=600):
    """Shaped advance of an Arabic line in Readex Pro (px)."""
    from PIL import ImageFont
    k = (size, weight)
    if k not in _FONTS:
        _FONTS[k] = ImageFont.truetype(os.path.join(A.fonts, f'ReadexPro-{weight}.ttf'), size,
                                       layout_engine=ImageFont.Layout.RAQM)
    return _FONTS[k].getlength(text, direction='rtl')


def dm_times():
    """When each question arrives: slow at first, then a flood."""
    t, gap, out_ = 0.15, 0.85, []
    while t < DM_FREEZE - 0.05:
        out_.append(t)
        t += gap
        gap = max(0.085, gap * 0.8)
    return out_


def chat_bubble(x0, y0, x1, y1, side, rng):
    """Closed outline of a chat bubble with its tail at the bottom right ('r') or left ('l')."""
    r = min(26.0, (y1 - y0) / 2)
    top = join(seg(P(x0 + r, y0), P(x1 - r, y0)), arc(P(x1 - r, y0 + r), r, r, -math.pi / 2, 0, 10))
    if side == 'r':
        pts = join(top, seg(P(x1, y0 + r), P(x1, y1 - 0.5 * r)), seg(P(x1, y1 - 0.5 * r), P(x1 + 14, y1 + 9)),
                   seg(P(x1 + 14, y1 + 9), P(x1 - r - 2, y1)), seg(P(x1 - r - 2, y1), P(x0 + r, y1)),
                   arc(P(x0 + r, y1 - r), r, r, math.pi / 2, math.pi, 10), seg(P(x0, y1 - r), P(x0, y0 + r)),
                   arc(P(x0 + r, y0 + r), r, r, math.pi, 1.5 * math.pi, 10))
    else:
        pts = join(top, seg(P(x1, y0 + r), P(x1, y1 - r)), arc(P(x1 - r, y1 - r), r, r, 0, math.pi / 2, 10),
                   seg(P(x1 - r, y1), P(x0 + r + 2, y1)), seg(P(x0 + r + 2, y1), P(x0 - 14, y1 + 9)),
                   seg(P(x0 - 14, y1 + 9), P(x0, y1 - 0.5 * r)), seg(P(x0, y1 - 0.5 * r), P(x0, y0 + r)),
                   arc(P(x0 + r, y0 + r), r, r, math.pi, 1.5 * math.pi, 10))
    return wobble(pts, rng, 0.7, 80.0, closed=True, step=2.0)


def dm_world(v):
    """Everything drawn for boil state v."""
    rng = np.random.default_rng(700 + v)
    lay = np.random.default_rng(7)                # positions stay put across boil states
    H = DM_BH
    bubbles = []
    for i, t0 in enumerate(dm_times()):
        q = DM_QS[i % len(DM_QS)]
        w = text_width(q, DM_FS) + 50
        if i < DM_CHAT:                           # incoming, on the right of the chat
            x1, side, rot, y0 = 762.0, 'r', 0.0, 0.0
            x0 = x1 - w
        else:                                     # spilled around the phone
            side = 'l' if lay.random() < 0.5 else 'r'
            cx = lay.choice([lay.uniform(36 + w / 2, 300), lay.uniform(780, 1044 - w / 2)]) \
                if lay.random() < 0.8 else lay.uniform(380, 700)
            cy = lay.uniform(680, 1650)
            x0, x1, y0, rot = cx - w / 2, cx + w / 2, cy - H / 2, lay.uniform(-8, 8)
        bubbles.append(dict(t=t0, q=q, side=side, rot=rot, x0=x0, x1=x1, y0=y0,
                            shape=chat_bubble(0, 0, x1 - x0, H, side, rng)))

    def hand(pts, closed=False):
        return wobble(np.asarray(pts, float), rng, 0.9, 90.0, step=2.0, closed=closed)
    keys = []
    for k, (q, y) in enumerate(zip(DM_KEYS, DM_ROW_Y)):
        w = text_width(q, DM_FS) + 50 + 52       # room for the check on the left
        x0, y0 = 36.0, y - H / 2
        lab_left = 822 - text_width(DM_LABELS[k], 34)
        keys.append(dict(q=q, side='r', x0=x0, x1=x0 + w, y0=y0, shape=chat_bubble(0, 0, w, H, 'r', rng),
                         check=hand([[x0 + 16, y + 2], [x0 + 30, y + 16], [x0 + 56, y - 16]]),
                         arrow=pencil_arrow_parts(rng, (x0 + w + 26, y + 18), ((x0 + w + lab_left) / 2 + 20, y + 44),
                                                  (lab_left - 16, y + 6))))
    site = dict(head=[hand(seg(P(655, 762), P(725, 762))), hand(seg(P(505, 826), P(875, 826))),
                      hand(seg(P(640, 1490), P(740, 1490)))],
                head_f=[diamond(rng, 858 - 30 * k, 795, 8.0, 10.0) for k in range(3)], rows=[])
    for k, y in enumerate(DM_ROW_Y):
        ix, iy = 862.0, float(y)
        if k == 0:     # price tag
            icon = [hand(join(seg(P(ix + 26, iy - 18), P(ix - 8, iy - 18)), seg(P(ix - 8, iy - 18), P(ix - 26, iy)),
                              seg(P(ix - 26, iy), P(ix - 8, iy + 18)), seg(P(ix - 8, iy + 18), P(ix + 26, iy + 18)),
                              seg(P(ix + 26, iy + 18), P(ix + 26, iy - 18))))]
            dots = [disc(ix - 6, iy, 5.0, 12)]
        elif k == 1:   # map pin
            icon = [hand(join(arc(P(ix, iy - 8), 19, 19, math.radians(150), math.radians(390), 30),
                              seg(P(ix + 16.5, iy + 1.5), P(ix, iy + 28)), seg(P(ix, iy + 28), P(ix - 16.5, iy + 1.5))))]
            dots = [disc(ix, iy - 8, 6.0, 12)]
        elif k == 2:   # delivery van
            icon = [hand(join(seg(P(ix - 28, iy + 12), P(ix - 28, iy - 16)), seg(P(ix - 28, iy - 16), P(ix + 6, iy - 16)),
                              seg(P(ix + 6, iy - 16), P(ix + 6, iy + 12)))),
                    hand(join(seg(P(ix + 6, iy - 6), P(ix + 20, iy - 6)), seg(P(ix + 20, iy - 6), P(ix + 28, iy + 4)),
                              seg(P(ix + 28, iy + 4), P(ix + 28, iy + 12)))),
                    hand(seg(P(ix - 30, iy + 12), P(ix + 30, iy + 12)))]
            dots = [disc(ix - 16, iy + 16, 7.0, 14), disc(ix + 18, iy + 16, 7.0, 14)]
        else:          # clock
            icon = [hand(disc(ix, iy, 21, 40), True),
                    hand(join(seg(P(ix, iy - 13), P(ix, iy)), seg(P(ix, iy), P(ix + 10, iy + 6))))]
            dots = []
        site['rows'].append(dict(y=y, icon=icon, dots=dots, line=hand(seg(P(818, y + 32), P(826 - text_width(DM_LABELS[k], 34), y + 32)))))
    big = dict(shape=wobble(chat_bubble(300, 900, 780, 1150, 'r', rng), rng, 1.0, 120.0, closed=True, step=2.0),
               check=hand(join(seg(P(452, 1028), P(518, 1090)), seg(P(518, 1090), P(632, 962)))),
               line=hand(seg(P(330, 1262), P(750, 1258))))
    return dict(bubbles=bubbles, keys=keys, site=site, big=big)


def dm_blob(t, harm):
    if t < 6.45:
        s_ = ease_back(ramp(t, 0.0, 0.35), 1.2)
        cx, cy, rx, ry, n, rot = DM_PHONE
        return Blob(cx, cy, rx * s_, ry * s_, n, rot, harm) if s_ > 0.01 else None
    if t < DM_FLOOD[0]:
        a, b, p = DM_PHONE, DM_PHONE2, ease_io(ramp(t, 6.45, 7.0))
    elif t < DM_SHRINK[0]:
        a, b, p = DM_PHONE2, DM_FULL, ease_io(ramp(t, *DM_FLOOD))
    else:
        a, b, p = DM_FULL, DM_END_SHAPE, ease_io(ramp(t, *DM_SHRINK))
    cx, cy, rx, ry, n, rot = np.array(a, float) + (np.array(b, float) - np.array(a, float)) * p
    return Blob(cx, cy, rx, ry, n, rot, harm) if rx > 2 else None


def dm_frame(f, states):
    t = f / FPS
    st = states[(f // 2) % 3]
    W = st['world']
    blob = dm_blob(t, st['harm'])
    cx, cy = DM_PHONE[:2]
    # the phone shakes harder as the questions pile up, and stops dead at the freeze
    amp = 2.4 * ramp(t, 2.8, 5.9) if t < DM_FREEZE else 0.0
    ang = amp * math.sin(2 * math.pi * 13 * t)
    dx = 6 * amp / 2.4 * math.sin(2 * math.pi * 17 * t + 1.0)
    shake = f'translate({dx:.2f} 0) rotate({ang:.3f} {cx} {cy})'
    outline = None
    if blob is not None:
        pts = blob.outline(720)
        c, s_ = math.cos(math.radians(ang)), math.sin(math.radians(ang))
        pts = np.stack([cx + c * (pts[:, 0] - cx) - s_ * (pts[:, 1] - cy) + dx,
                        cy + s_ * (pts[:, 0] - cx) + c * (pts[:, 1] - cy)], 1)
        outline = path_d(pts, True)
    H = DM_BH

    def bubble_svg(b, x0, y0, g, color, fill, rot=0.0, extra=''):
        """A bubble (local shape at x0, y0), popped by g about its tail."""
        ax = x0 + (b['x1'] - b['x0'] if b['side'] == 'r' else 0.0)
        ay = y0 + H
        tr = f'{extra} rotate({rot:.2f} {x0 + (b["x1"] - b["x0"]) / 2:.1f} {y0 + H / 2:.1f}) ' \
             f'translate({ax:.1f} {ay:.1f}) scale({g:.3f}) translate({-ax:.1f} {-ay:.1f}) translate({x0:.1f} {y0:.1f})'
        return (f'<g transform="{tr}"><path d="{path_d(b["shape"], True)}" fill="{fill}" stroke="{color}" stroke-width="5.5" '
                f'stroke-linejoin="round"/><text x="{b["x1"] - b["x0"] - 25:.1f}" y="{H / 2 + 13:.1f}" fill="{color}" '
                f'text-anchor="start" direction="rtl" font-family="Readex Pro" font-weight="600" font-size="{DM_FS}">'
                f'{b["q"]}</text></g>')
    arrived = [b for b in W['bubbles'] if t >= b['t']]
    gone = ease_io(ramp(t, 6.45, 6.85))                      # the flood of questions clears after the freeze

    def pop_in(t0, dur=0.2):
        return ease_back(ramp(t, t0, t0 + dur), 1.8)
    # the chat (inside the phone, white on red), scrolled so the newest sits at the bottom
    chat = ''
    chat_list = [b for b in arrived if W['bubbles'].index(b) < DM_CHAT]
    for j, b in enumerate(chat_list):
        later = [c for c in chat_list[j + 1:]]
        dy = sum(ease_out(ramp(t, c['t'], c['t'] + 0.14)) * (H + 16) for c in later)
        y0 = 1440 - H - dy
        g = pop_in(b['t']) * (1 - gone)
        if g > 0.01 and y0 > 700:
            chat += bubble_svg(b, b['x0'], y0, g, WHITE, RED)
    spill_in, spill_out = '', ''
    for k, b in enumerate([b for b in arrived if W['bubbles'].index(b) >= DM_CHAT]):
        g = pop_in(b['t']) * (1 - ease_io(ramp(t, 6.45 + 0.012 * k, 6.65 + 0.012 * k)))
        if g > 0.01:
            spill_out += bubble_svg(b, b['x0'], b['y0'], g, BLACK, WHITE, b['rot'])
            spill_in += bubble_svg(b, b['x0'], b['y0'], g, WHITE, RED, b['rot'])
    # the four questions the site answers, with their checks
    keys_in, keys_out = '', ''
    site_lines, site_fills, site_text = [], [], ''
    if 6.8 < t < 12.4:
        S = W['site']
        out_p = ease_io(ramp(t, 11.85, 12.2))
        for k, b in enumerate(W['keys']):
            g = pop_in(6.95 + 0.15 * k, 0.25) * (1 - ease_io(ramp(t, 11.85 + 0.05 * k, 12.1 + 0.05 * k)))
            if g > 0.01:
                keys_out += bubble_svg(b, b['x0'], b['y0'], g, BLACK, WHITE)
                keys_in += bubble_svg(b, b['x0'], b['y0'], g, WHITE, RED)
            pa = ease_io(ramp(t, DM_ROWS[k] + 0.25, DM_ROWS[k] + 0.6))
            arr = reveal_lines(b['arrow'][:1], min(pa, 1 - out_p))
            if pa >= 1 and out_p < 1:
                hg = ease_out(ramp(t, DM_ROWS[k] + 0.6, DM_ROWS[k] + 0.72)) * (1 - out_p)
                arr += [h[:1] + (h - h[:1]) * hg for h in b['arrow'][1:]]
            for q in arr:
                keys_out += (f'<path d="{path_d(q)}" fill="none" stroke="{BLACK}" stroke-width="4.5" '
                             f'stroke-linecap="round" stroke-linejoin="round"/>')
                keys_in += (f'<path d="{path_d(q)}" fill="none" stroke="{WHITE}" stroke-width="4.5" '
                            f'stroke-linecap="round" stroke-linejoin="round"/>')
            ck = truncate(b['check'], polylen(b['check']) * ease_out(ramp(t, DM_ROWS[k] + 0.6, DM_ROWS[k] + 0.85)))
            if ck is not None and len(ck) > 1 and g > 0.5:
                keys_out += (f'<path d="{path_d(ck)}" fill="none" stroke="{BLACK}" stroke-width="10" '
                             f'stroke-linecap="round" stroke-linejoin="round"/>')
        site_lines += reveal_lines(S['head'], min(ease_io(ramp(t, 7.0, 7.6)), 1 - out_p))
        site_fills += [pop(q, g) for k, q in enumerate(S['head_f'])
                       if (g := ease_back(ramp(t, 7.5 + 0.08 * k, 7.8 + 0.08 * k)) * (1 - out_p)) > 0.02]
        for k, row in enumerate(S['rows']):
            p = min(ease_io(ramp(t, DM_ROWS[k], DM_ROWS[k] + 0.4)), 1 - out_p)
            site_lines += reveal_lines(row['icon'], p) + reveal_lines([row['line']], min(ease_io(ramp(
                t, DM_ROWS[k] + 0.2, DM_ROWS[k] + 0.55)), 1 - out_p))
            site_fills += [pop(q, g) for q in row['dots'] if (g := ease_back(ramp(t, DM_ROWS[k] + 0.3, DM_ROWS[k] + 0.55))
                                                               * (1 - out_p)) > 0.02]
            o = ease_out(ramp(t, DM_ROWS[k] + 0.1, DM_ROWS[k] + 0.4)) * (1 - out_p)
            if o > 0.01:
                site_text += (f'<text x="822" y="{row["y"] + 12:.0f}" fill="{WHITE}" opacity="{o:.3f}" text-anchor="start" '
                              f'direction="rtl" font-family="Readex Pro" font-weight="600" font-size="34">{DM_LABELS[k]}</text>')
    # the offer: a big answered bubble on the flooded red
    big = ''
    if 12.7 < t < 16.7:
        B = W['big']
        out_p = ease_io(ramp(t, 16.25, 16.6))
        sh = reveal_lines([B['shape']], min(ease_io(ramp(t, 12.9, 13.8)), 1 - out_p))
        ck = reveal_lines([B['check']], min(ease_out(ramp(t, 13.7, 14.05)), 1 - out_p))
        ln = reveal_lines([B['line']], min(ease_io(ramp(t, 14.6, 15.1)), 1 - out_p))
        big = ''.join(f'<path d="{path_d(q)}" fill="none" stroke="{WHITE}" stroke-width="14" stroke-linecap="round" '
                      f'stroke-linejoin="round"/>' for q in sh) + \
            ''.join(f'<path d="{path_d(q)}" fill="none" stroke="{WHITE}" stroke-width="26" stroke-linecap="round" '
                    f'stroke-linejoin="round"/>' for q in ck) + \
            ''.join(f'<path d="{path_d(q)}" fill="none" stroke="{WHITE}" stroke-width="4" stroke-linecap="round"/>'
                    for q in ln)
    # buzz marks and the unread counter
    over = ''
    if 2.8 < t < DM_FREEZE and amp > 0.5:
        for side in (0.0, math.pi):
            for k, R in enumerate((302.0, 334.0)):
                a0 = side - 0.17 + 0.02 * ((f // 2) % 2)
                q = arc(P(cx, cy), R + 4 * ((f // 2) % 2), R + 4 * ((f // 2) % 2), a0, a0 + 0.34, 16)
                q = np.stack([cx + (q[:, 0] - cx) * 0.86, q[:, 1]], 1)
                over += (f'<path d="{path_d(q)}" fill="none" stroke="{BLACK}" stroke-width="5" stroke-linecap="round" '
                         f'transform="{shake}"/>')
    n_ = len(arrived)
    if n_ and t < 6.9:
        shown_n = n_ if n_ <= DM_CHAT else min(99, DM_CHAT + (n_ - DM_CHAT) * 4)
        lab = '٩٩+' if shown_n >= 99 else ar(shown_n)
        g = ease_back(ramp(t, arrived[-1]['t'], arrived[-1]['t'] + 0.15), 2.5) * (1 - ease_io(ramp(t, 6.5, 6.8)))
        g = 0.85 + 0.15 * g if t < 6.5 else g
        bx, by = 772.0, 760.0
        over += (f'<g transform="{shake} translate({bx} {by}) scale({g:.3f})"><circle r="{40 if len(lab) < 3 else 48}" '
                 f'fill="{BLACK}"/><text y="12" fill="{WHITE}" text-anchor="middle" font-family="Readex Pro" '
                 f'font-weight="700" font-size="34">{lab}</text></g>')
    inner = f'<rect width="{PW}" height="{PH}" fill="{WHITE}"/>'
    if outline is not None:
        site = (f'<g transform="{shake}">' + why_ink(WHITE, [], [], site_fills)
                + ''.join(f'<path d="{path_d(q)}" fill="none" stroke="{WHITE}" stroke-width="8" stroke-linecap="round" '
                          f'stroke-linejoin="round"/>' for q in site_lines) + site_text + '</g>')
        inner += (f'<defs><clipPath id="in"><path d="{outline}"/></clipPath>'
                  f'<clipPath id="out"><path d="M-10 -10H{PW + 10}V{PH + 10}H-10Z {outline}" clip-rule="evenodd"/></clipPath>'
                  f'<clipPath id="chat"><rect x="290" y="790" width="500" height="676" transform="{shake}"/></clipPath>'
                  f'</defs><path d="{outline}" fill="{RED}"/>'
                  f'<g clip-path="url(#in)"><g clip-path="url(#chat)"><g transform="{shake}">{chat}</g></g>'
                  f'{site}{spill_in}{keys_in}</g>'
                  f'<g clip-path="url(#out)">{spill_out}{keys_out}</g>{big}{over}')
        sf = ramp(t, 0.3, 0.8) * (1.0 - ramp(t, DM_FLOOD[0], DM_FLOOD[0] + 0.3))
        if sf > 0:
            mr = np.random.default_rng(91)
            dots = spray(mr, blob, math.radians(205), 160, 0.28, 22) + spray(mr, blob, math.radians(25), 110, 0.22, 18)
            keep = np.random.default_rng(92).random(len(dots)) < sf
            inner += f'<g transform="{shake}">' + dots_svg([p for p, k in zip(dots, keep) if k], BLACK) + '</g>'
    # the words
    rows, top = '', 300
    for lines_, out_t, top_ in DM_TEXT:
        if t > out_t + 0.4 or t < lines_[0][3]:
            continue
        top = top_
        o = 1.0 - ease_io(ramp(t, out_t, out_t + 0.3))
        ry = -20 * ease_io(ramp(t, out_t, out_t + 0.3))
        for txt, cls, col, a in lines_:
            p = ease_out(ramp(t, a, a + 0.45))
            rows += (f'<div class="{cls}" style="color:{col};opacity:{p * o:.3f};'
                     f'transform:translateY({30 * (1 - p) + ry:.1f}px)">{txt}</div>')
    note = ''
    pn = ease_out(ramp(t, 13.9, 14.6)) * (1 - ease_io(ramp(t, 16.25, 16.55)))
    if pn > 0:
        note = (f'<div class="abs note" style="left:0;right:0;top:1180px;text-align:center;'
                f'clip-path:inset(0 0 0 {100 * (1 - min(1, pn * 1.0)):.1f}%)">سوّي تاگ لصاحب محل يحتاجه</div>')
    css = ('.blk{left:0;right:0;text-align:center;white-space:nowrap}'
           ".h{font:700 104px/1.1 'Readex Pro';letter-spacing:-1px}"
           ".b{font:400 46px/1.45 'Readex Pro'} .h+.b{margin-top:22px}"
           f".note{{white-space:nowrap;padding:8px 0;font:700 48px/1.3 'Playpen Sans Arabic';color:{WHITE}}}")
    return page(PW, PH, svg_layer(PW, PH, inner) + f'<div class="abs blk" style="top:{top}px">{rows}</div>' + note,
                css=css, bg=WHITE)


def dm_audio(path):
    """A darbuka-and-oud groove (D Hijaz, 120 bpm) that tightens with the questions and stops like a tape
    at the freeze; then the calm D major of the story reel while the site answers; the sting's sound."""
    kit = audio_kit(47)
    au, SR, rng = kit.au, kit.SR, kit.rng
    hz, pad, key, sub, bloop, swish = kit.hz, kit.pad, kit.key, kit.sub, kit.bloop, kit.swish
    total = DM_END + 3.0
    N = int((total + 3.0) * SR)
    groove, mus, mwet, fx, fwet = au.Bus(N), au.Bus(N), au.Bus(N), au.Bus(N), au.Bus(N)
    # 1. the groove (0 - freeze): maqsum on the darbuka, oud riff, bass, a riser and the phone's buzz
    e8 = 0.25
    riff = ['D4', 'F#4', 'G4', 'A4', 'Bb4', 'A4', 'G4', 'F#4', 'G4', 'F#4', 'Eb4', 'D4', 'Eb4', 'F#4', 'D4', 'A3']
    k, t = 0, 0.0
    while t < DM_FREEZE + 0.5:
        lift = 0.6 + 0.4 * ramp(t, 0.5, DM_FREEZE)
        pos = k % 8
        if pos in (0, 4):
            groove.add(au.dum(0.35), t, 0.36 * lift)
            groove.add(au.kick(0.4, 120, 45), t, 0.20 * lift)
        if pos in (1, 3, 6):
            groove.add(au.tek(0.1), t, 0.14 * lift, 0.3)
        if pos in (2, 5, 7) and t > 2.0:
            groove.add(au.tek(0.06, 1.3), t, 0.06 * lift, -0.3)
        if t >= 1.0:
            p_ = au.pluck(au.NOTE[riff[k % 16]], 0.6, 0.6, 0.993)
            groove.add(p_, t, 0.13 * lift, -0.2)
        if pos == 0:
            groove.add(au.bass(au.NOTE['D2'], 0.9), t, 0.24 * lift)
        k += 1
        t += e8
    groove.add(au.whoosh(DM_FREEZE - 3.4, 300, 6000, rise=True), 3.4, 0.16)
    groove.add(au.sweep(DM_FREEZE - 3.4, 200, 900, 1.6), 3.4, 0.05)
    bt = 2.8
    while bt < DM_FREEZE:                                 # the phone vibrating on the table
        n = int(0.32 * SR)
        tt_ = np.arange(n) / SR
        bz = np.sin(2 * np.pi * 150 * tt_) * (0.5 + 0.5 * np.sign(np.sin(2 * np.pi * 32 * tt_))) * np.sin(np.pi * tt_ / 0.32)
        groove.add(au.lowpass(bz, 700), bt, 0.05 + 0.06 * ramp(bt, 2.8, 5.8))
        bt += 0.5
    # the tape stop: the groove slows to a halt in 0.45 s, then silence
    i0, n_stop = int(DM_FREEZE * SR), int(0.45 * SR)
    rate = (1 - np.linspace(0, 1, n_stop)) ** 1.5
    pos = i0 + np.cumsum(rate)
    gL = groove.L.copy()
    gR = groove.R.copy()
    for arr in (gL, gR):
        src = arr.copy()
        arr[i0:i0 + n_stop] = np.interp(pos, np.arange(len(src)), src) * np.linspace(1, 0, n_stop) ** 0.5
        arr[i0 + n_stop:] = 0.0
    # 2. the questions arriving: a soft two-note blip each, a little higher as they pile up
    for k, t0 in enumerate(dm_times()):
        g = 0.10 if k < DM_CHAT else 0.06
        up = 1 + 0.004 * k
        for j, (f0, d) in enumerate(((1175.0, 0.0), (1568.0, 0.055))):
            n = int(0.12 * SR)
            tt_ = np.arange(n) / SR
            b_ = np.sin(2 * np.pi * f0 * up * tt_) * (1 - np.exp(-tt_ / 0.002)) * np.exp(-tt_ / 0.035)
            fx.add(b_, t0 + d, g * (0.8 if j == 0 else 1.0), float(rng.uniform(-0.4, 0.4)))
    for k in range(40):                                   # the spilled questions popping away
        fx.add(bloop(900, 500, 0.12), 6.45 + 0.012 * k + 0.1, 0.035, float(rng.uniform(-0.6, 0.6)))
    # 3. the calm part: D major, 90 bpm, from the answer to the sting
    beat = 2.0 / 3.0
    t2 = 6.6
    chords = [(t2, t2 + 4 * beat, 38, [54, 57, 61, 64], [74, 81, 78, 76]),             # Dmaj9
              (t2 + 4 * beat, t2 + 8 * beat, 47, [54, 57, 61, 62], [71, 78, 74, 73]),  # Bm9
              (t2 + 8 * beat, t2 + 12 * beat, 43, [54, 57, 59, 62], [67, 74, 71, 69]),  # Gmaj9
              (t2 + 12 * beat, DM_END, 45, [57, 61, 64], [69, 76, 73, 71]),            # A
              (DM_END, total, 38, [54, 57, 61, 64], [74, 81, 78, 76])]                 # Dmaj9 under the sting
    for c0, c1, bm, pm, arp in chords:
        p_ = pad(pm, c1 - c0, 0.6)
        mus.add(p_, c0, 0.15)
        mwet.add(p_, c0, 0.10)
        mus.add(sub(bm, c1 - c0), c0, 0.10)
        k, bt = 0, c0
        while bt < min(c1, DM_SHRINK[0]) - 0.01:
            ky = key(arp[k % 4])
            g = 0.11 if k % 4 == 0 else 0.075
            mus.add(ky, bt, g, -0.25 + 0.5 * (k % 2))
            mwet.add(ky, bt, g * 0.8)
            k += 1
            bt += beat

    def bell(m, t0, gain, pan=0.0, dur=2.0):
        b_ = au.bell(hz(m), dur)
        fx.add(b_, t0, gain, pan)
        fwet.add(b_, t0, gain * 1.1, pan)
    for k in range(4):                                    # the questions come back, one per answer
        fx.add(bloop(700, 360, 0.18), 6.95 + 0.15 * k, 0.06, -0.5)
    fx.add(kit.pencil_noise(0.6), 7.0, 0.025)
    for k, (t0, m) in enumerate(zip(DM_ROWS, (74, 76, 78, 81))):
        fx.add(kit.pencil_noise(0.45), t0, 0.022)
        bell(m, t0 + 0.15, 0.085, -0.2 + 0.13 * k)
        fx.add(au.tek(0.06, 1.2), t0 + 0.6, 0.05, -0.5)
    t0, t1 = DM_FLOOD
    fx.add(au.whoosh(t1 - t0, 250, 2600, rise=True), t0, 0.11)
    fx.add(au.kick(0.9, 90, 36), t1 - 0.06, 0.22)
    fx.add(kit.pencil_noise(0.9), 12.9, 0.025)
    fx.add(bloop(500, 220, 0.25), 13.72, 0.10)
    bell(86, 13.8, 0.10)
    bell(90, 13.95, 0.07)
    fx.add(kit.pencil_noise(0.7), 13.9, 0.03)
    t0, t1 = DM_SHRINK
    fx.add(swish(t1 - t0 + 0.1, 2400, 300), t0, 0.08)
    # mix: reverb on the calm part, master, then the sting
    from scipy import signal
    irL, irR = au.reverb_ir(2.4, 0.75)
    n = int(total * SR)
    L = gL[:n] + mus.L[:n] + 0.9 * signal.fftconvolve(mwet.L, irL)[:n] + fx.L[:n] + 0.9 * signal.fftconvolve(fwet.L, irL)[:n]
    R = gR[:n] + mus.R[:n] + 0.9 * signal.fftconvolve(mwet.R, irR)[:n] + fx.R[:n] + 0.9 * signal.fftconvolve(fwet.R, irR)[:n]
    t = np.arange(n) / SR
    env = np.ones(n)                                      # the calm part steps back for the sting
    calm = t >= 6.55
    env[calm] = np.clip(1 - 0.45 * np.clip((t[calm] - DM_END + 0.2) / 0.4, 0, 1), 0, 1) * \
        np.clip(1 - np.clip((t[calm] - total + 1.6) / 1.6, 0, 1), 0, 1)
    x = np.stack([L * env, R * env], 1)
    x = au.highpass(x.T, 30, 2).T
    x = x / (np.abs(x).max() + 1e-9) * 0.74
    sw = work('dm', 'sting.wav')
    sting_audio(sw)
    import wave
    with wave.open(sw) as w:
        st_ = np.frombuffer(w.readframes(w.getnframes()), np.int16).reshape(-1, 2) / 32767.0
    i0 = int(DM_END * SR)
    m = min(len(st_), n - i0)
    x[i0:i0 + m] += 0.78 * st_[:m]
    x = np.tanh(x * 1.2) / np.tanh(1.2) * 0.9
    with wave.open(path, 'wb') as w:
        w.setnchannels(2)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes((x * 32767).astype(np.int16).tobytes())


def build_dm(frames=None):
    """motion/kadash-price-question-reel.mp4: the "شكد السعر؟" reel, then the logo sting, with sound."""
    states = []
    for v in range(3):
        harm = make_harm(np.random.default_rng(150), 0.04, 0.0022)
        br = np.random.default_rng(160 + v)
        harm = [(k, a * br.uniform(0.85, 1.15), p + br.normal(0, 0.1)) for k, a, p in harm]
        states.append(dict(harm=harm, world=dm_world(v)))
    jobs = []
    for f in (frames if frames is not None else range(int(round(DM_END * FPS)))):
        src = work('dm', f'd_{f:04d}.html')
        write(src, dm_frame(f, states))
        jobs.append(dict(src=src, out=work('dm', f'd_{f:04d}.png'), w=PW, h=PH, bg=True))
    raster(jobs)
    if frames is None:
        dm_mux()


def dm_mux():
    wav = work('dm', 'dm.wav')
    dm_audio(wav)
    sting = out('motion', 'kadash-logo-sting-9x16.mp4')
    if not os.path.exists(sting):
        build_motion()
    subprocess.run(['ffmpeg', '-v', 'error', '-y', '-framerate', str(FPS), '-i', work('dm', 'd_%04d.png'),
                    '-i', sting, '-i', wav, '-filter_complex',
                    '[0:v]format=yuv420p,setsar=1[a];[1:v]fps=24,format=yuv420p,setsar=1[b];[a][b]concat=n=2:v=1:a=0[v]',
                    '-map', '[v]', '-map', '2:a', '-c:v', 'libx264', '-preset', 'slow', '-crf', '18', '-profile:v', 'high',
                    '-tag:v', 'avc1', '-c:a', 'aac', '-b:a', '192k', '-ar', '48000', '-t', f'{DM_END + 3.0:.3f}',
                    '-movflags', '+faststart', out('motion', 'kadash-price-question-reel.mp4')], check=True)

# ---------------------------------------------------------------------------
# "من فكرة لموقع شغّال" ad (9:16, with sound, made to be promoted): a pencil sketches a site
# (dashed: not built yet); the red fills the sketch into a phone and the site comes alive
# (built lines are solid white on the red); the red becomes a marker that hops down the four
# steps of the work on the beat; it holds the three things we make; it floods the frame for
# the call to action (a paper plane: send us a message), then the logo sting. The times below
# are script times: the opening (script -0.3 - 1.9 s) plays slower, in 2.5 s, so the hook can be
# read; after it real time = script time + 0.6 s. 100 bpm, the beat grid starts at -0.2 s (real),
# and the main events sit on it.
ID_PHONE = (540, 1110, 270, 440, 3.6, 0.0)
ID_STEP_X, ID_STEP_Y, ID_DOT_R = 710, [780, 990, 1200, 1410], 92.0
ID_BAND = (540, 1140, 450, 340, 2.6, 0.0)
ID_SKETCH = (-0.3, 1.9)                # the pencil (already drawing on the first frame)
ID_FILL = (2.05, 2.65)                 # the red fills the sketch (the beat comes in at real 2.8)
ID_TAP, ID_TOAST = 3.4, 4.0            # a tap on the button, an order comes in
ID_TO_STEPS = (5.2, 5.8)
ID_STEPS = [5.8, 6.4, 7.0, 7.6]        # the marker lands on each step
ID_TO_BAND = (8.5, 9.1)
ID_ROWS = [9.4, 10.0, 10.6]
ID_FLOOD = (11.2, 11.8)
ID_PLANE = (12.2, 13.0)
ID_SHRINK = (14.5, 15.2)
ID_END = 15.2                          # then the logo sting
ID_DASH = '10 22 16 20 8 24'           # the sketch's hand-uneven dashes at the video's line weight
ID_TEXT = [  # [(text, class, colour, in)], out, top
    ([('عندك', 'h', BLACK, -0.6), ('مشروع؟', 'h', RED, -0.45), ('والفكرة بعدها على ورق؟', 'b', BLACK, 0.3)], 1.95, 270),
    ([('نحوّلها', 'h', BLACK, 2.3), (f'لـ{NBSP}Website شغّال', 'h', RED, 2.5)], 5.0, 300),
    ([('ويّاك', 'h', BLACK, 5.35), ('خطوة بخطوة', 'h', RED, 5.55)], 8.35, 300),
    ([('نسويلك', 'h', BLACK, 8.75), ('اللي يناسب شغلك', 'h', RED, 8.95)], 11.0, 300),
    ([('دز رسالة', 'h', WHITE, 11.85), ('وابدي', 'h', WHITE, 12.05)], 14.2, 330),
]
ID_STEP_TXT = ['نسمع فكرتك', 'نصمم', 'نبني', 'نطلقه']
ID_ROW_Y = [980, 1140, 1300]
ID_ROW_TXT = ['موقع تعريفي', 'متجر إلكتروني', 'نظام إدارة']
ID_CUT = (1.9, 2.5)                    # script 1.9 s plays at real 2.5 s


def idea_script(t):
    """Real time (s) -> script time (the times written above)."""
    a, b = ID_CUT
    return t * a / b if t < b else t - (b - a)


def idea_real(s):
    a, b = ID_CUT
    return s * b / a if s < a else s + (b - a)


ID_LEN = idea_real(ID_END)
ID_VO = [0.1, 3.05, 6.18, 10.05, 12.45] # real start (s) of each voice-over line: audio/vo/idea_{i}.wav
                                       # (lines 2 and 3 put their words on the steps and the rows)


def idea_vo_paths():
    """The voice-over clips (made by make_voiceover.py), or None when they are not there."""
    paths = [os.path.join(HERE, 'audio', 'vo', f'idea_{i}.wav') for i in range(len(ID_VO))]
    return paths if all(os.path.exists(p) for p in paths) else None


def idea_vo(n, SR):
    """The voice-over (mono, n samples at SR) and the 0-1 curve that ducks the music under it."""
    import wave
    from scipy import signal
    paths = idea_vo_paths()
    v, duck = np.zeros(n), np.zeros(n)
    t = np.arange(n) / SR
    for p, t0 in zip(paths, ID_VO):
        with wave.open(p) as w:
            sr = w.getframerate()
            y = np.frombuffer(w.readframes(w.getnframes()), np.int16) / 32767.0
        if sr != SR:
            y = signal.resample_poly(y, SR, sr)
        i0 = int(t0 * SR)
        y = y[:n - i0]
        v[i0:i0 + len(y)] += y
        t1 = t0 + len(y) / SR                     # duck 0.15 s before the line, release 0.35 s after
        d = np.clip((t - t0 + 0.15) / 0.15, 0, 1) * np.clip((t1 + 0.35 - t) / 0.35, 0, 1)
        duck = np.maximum(duck, 0.5 - 0.5 * np.cos(np.pi * d))
    return v, duck


def idea_world(v):
    """Everything drawn for boil state v."""
    rng = np.random.default_rng(800 + v)

    def hand(pts, closed=False, amp=0.9):
        return wobble(np.asarray(pts, float), rng, amp, 90.0, step=2.0, closed=closed)

    def loop(pts):                      # a closed shape as one open stroke, for the pencil
        q = hand(pts, True)
        return np.vstack([q, q[:1]])
    W = {}
    # 1. the sketch, in drawing order: (stroke, where) - 'out' strokes are the sketch only
    # (the phone's outline, the image placeholder's cross, the logo's circle), 'both' get built
    o = Blob(*ID_PHONE).outline(400)
    W['sketch'] = [(loop(o), 'out'), (hand(seg(P(505, 712), P(575, 712))), 'both'),
                   (loop(disc(700, 758, 21, 40)), 'out'), (hand(seg(P(440, 758), P(372, 758))), 'out'),
                   (hand(seg(P(340, 800), P(740, 800))), 'both'), (loop(rrect(360, 840, 720, 1060, 22)), 'both'),
                   (hand(np.array([[384, 1036], [470, 930], [530, 1000], [580, 950], [696, 1036]], float)), 'out'),
                   (loop(disc(640, 892, 22, 36)), 'out'),
                   (hand(seg(P(720, 1115), P(420, 1115))), 'both'), (hand(seg(P(720, 1165), P(520, 1165))), 'both'),
                   (loop(rrect(520, 1225, 720, 1300, 37)), 'both')]
    W['sketch'] += [(loop(rrect(x, 1350, x + 100, 1450, 16)), 'both') for x in (610, 490, 370)]
    W['sketch'] += [(hand(seg(P(490, 1505), P(590, 1505))), 'both')]
    lens = np.cumsum([polylen(q) for q, _ in W['sketch']])
    W['label_at'] = lens[10] / lens[-1]           # the button (stroke 10) is drawn: its label shows
    # what only the built site has, with the time each pops (as the red reaches it)
    fills = [wobble(star_polygon(700, 758, 26.0), rng, 0.5, 50.0, closed=True, step=1.0)]
    fills += [diamond(rng, x, 758, 8.0, 10.5) for x in (440, 408, 376)]
    fills += [wobble(star_polygon(540, 950, 66.0), rng, 0.6, 60.0, closed=True, step=1.0)]
    fills += [diamond(rng, x + 50, 1400, 13.0, 17.0) for x in (610, 490, 370)]
    W['built'] = [(q, ID_FILL[0] + 0.1 + 0.42 * min(1.0, math.hypot((q.mean(0)[0] - 540) / 270, (q.mean(0)[1] - 1110) / 440)))
                  for q in fills]
    W['button'] = hand(rrect(520, 1225, 720, 1300, 37), True)
    W['toast'] = hand(rrect(352, 790, 728, 872, 28), True)
    W['toast_ck'] = hand(join(seg(P(666, 832), P(682, 848)), seg(P(682, 848), P(702, 816))))
    W['cursor'] = wobble(np.array([[0, 0], [6, 62], [20, 46], [36, 74], [48, 68], [34, 40], [56, 38]], float),
                         rng, 0.4, 40.0, closed=True, step=1.5)
    # 2. the steps: an icon at each stop, dashed links between them
    W['steps'] = []
    for k, y in enumerate(ID_STEP_Y):
        x = float(ID_STEP_X)
        if k == 0:     # listening: a chat bubble with three dots
            lines = [hand(chat_bubble(x - 44, y - 34, x + 40, y + 24, 'r', rng), True)]
            fills = [disc(x - 22 + 20 * j, y - 5, 5.5, 14) for j in range(3)]
        elif k == 1:   # designing: a pencil
            a = math.radians(-50)
            d, n = np.array([math.cos(a), math.sin(a)]), np.array([-math.sin(a), math.cos(a)])
            tip = np.array([x - 30, y + 36])

            def at(u, w):
                return tip + u * d + w * n
            lines = [loop(np.array([at(0, 0), at(26, -12), at(92, -12), at(92, 12), at(26, 12)])),
                     hand(np.array([at(78, -12), at(78, 12)]))]
            fills = [np.array([at(0, 0), at(10, -4.6), at(10, 4.6)])]
        elif k == 2:   # building: </>
            lines = [hand(join(seg(P(x - 18, y - 28), P(x - 44, y)), seg(P(x - 44, y), P(x - 18, y + 28)))),
                     hand(join(seg(P(x + 18, y - 28), P(x + 44, y)), seg(P(x + 44, y), P(x + 18, y + 28)))),
                     hand(seg(P(x + 9, y - 34), P(x - 9, y + 34)))]
            fills = []
        else:          # launching: the brand star
            lines = []
            fills = [wobble(star_polygon(x, y, 46.0), rng, 0.6, 50.0, closed=True, step=1.0)]
        link = hand(seg(P(x, y + 62), P(x, ID_STEP_Y[k + 1] - 62))) if k < 3 else None
        W['steps'].append(dict(lines=lines, fills=fills, link=link))
    W['burst'] = [diamond(rng, 0, 0, 9.0, 12.0) for _ in range(8)]
    # 3. the three things we make
    W['rows'] = []
    for k, y in enumerate(ID_ROW_Y):
        ix, iy = 780.0, float(y)
        if k == 0:     # a site
            lines = [loop(rrect(ix - 48, iy - 38, ix + 48, iy + 38, 10)), hand(seg(P(ix - 48, iy - 14), P(ix + 48, iy - 14))),
                     hand(seg(P(ix + 26, iy + 12), P(ix - 22, iy + 12)))]
            fills = [diamond(rng, ix + 32 - 14 * j, iy - 26, 4.0, 5.0) for j in range(2)]
        elif k == 1:   # a shopping bag
            lines = [loop(np.array([[ix - 36, iy - 18], [ix + 36, iy - 18], [ix + 44, iy + 40], [ix - 44, iy + 40]])),
                     hand(arc(P(ix, iy - 18), 19, 22, math.pi, 2 * math.pi, 30))]
            fills = [disc(ix, iy + 12, 6.0, 14)]
        else:          # a system: a chart that climbs to the star
            lines = [hand(seg(P(ix - 32, iy + 40), P(ix - 32, iy + 12))), hand(seg(P(ix, iy + 40), P(ix, iy - 6))),
                     hand(seg(P(ix + 32, iy + 40), P(ix + 32, iy - 22)))]
            fills = [wobble(star_polygon(ix + 32, iy - 44, 15.0), rng, 0.4, 40.0, closed=True, step=1.0)]
        W['rows'].append(dict(lines=lines, fills=fills))
    # 4. the paper plane (nose along +x) and the note's underline
    W['plane'] = loop(np.array([[118, 0], [-102, -88], [-50, 0], [-102, 88]], float))
    W['fold'] = hand(seg(P(-50, 0), P(34, 0)))
    W['under'] = hand(seg(P(340, 1362), P(740, 1358)))
    W['idea_arrow'] = pencil_arrow_parts(rng, (160, 1012), (178, 1092), (256, 1120))   # "فكرتك" -> the sketch
    return W


def idea_bez(s):
    """The plane's flight: a cubic from below the frame's left edge to its centre."""
    p0, p1, p2, p3 = (np.array(p, float) for p in ((-170, 1180), (150, 1330), (330, 1110), (540, 1010)))
    pt = (1 - s) ** 3 * p0 + 3 * (1 - s) ** 2 * s * p1 + 3 * (1 - s) * s ** 2 * p2 + s ** 3 * p3
    d = 3 * (1 - s) ** 2 * (p1 - p0) + 6 * (1 - s) * s * (p2 - p1) + 3 * s ** 2 * (p3 - p2)
    return pt, math.atan2(d[1], d[0])


def idea_blob(t, harm):
    dot = [(ID_STEP_X, y, ID_DOT_R, ID_DOT_R, 2.0, 0.0) for y in ID_STEP_Y]
    if t < ID_FILL[0]:
        return None
    if t < ID_TO_STEPS[0]:
        s_ = ease_back(ramp(t, *ID_FILL), 1.3)
        cx, cy, rx, ry, n, rot = ID_PHONE
        return Blob(cx, cy, rx * s_, ry * s_, n, rot, harm) if s_ > 0.01 else None
    if t < ID_STEPS[0]:
        a, b, p = ID_PHONE, dot[0], ease_io(ramp(t, *ID_TO_STEPS))
    elif t < ID_TO_BAND[0]:
        k = max([0] + [j for j in range(1, 4) if t >= ID_STEPS[j] - 0.3])   # the step it is on, or hopping to
        if t >= ID_STEPS[k]:                           # landed: a small squash
            a = b = dot[k]
            p, sq = 0.0, -0.5 * math.sin(math.pi * ramp(t, ID_STEPS[k], ID_STEPS[k] + 0.16))
        else:                                          # hopping: stretched along the way
            a, b, p = dot[k - 1], dot[k], ease_io(ramp(t, ID_STEPS[k] - 0.3, ID_STEPS[k]))
            sq = math.sin(math.pi * p)
        cx, cy, rx, ry, n, rot = np.array(a, float) + (np.array(b, float) - np.array(a, float)) * p
        return Blob(cx, cy, rx * (1 - 0.12 * sq), ry * (1 + 0.24 * sq), n, rot, harm)
    elif t < ID_FLOOD[0]:
        a, b, p = dot[3], ID_BAND, ease_io(ramp(t, *ID_TO_BAND))
    elif t < ID_SHRINK[0]:
        a, b, p = ID_BAND, DM_FULL, ease_io(ramp(t, *ID_FLOOD))
    else:
        a, b, p = DM_FULL, DM_END_SHAPE, ease_io(ramp(t, *ID_SHRINK))
    cx, cy, rx, ry, n, rot = np.array(a, float) + (np.array(b, float) - np.array(a, float)) * p
    return Blob(cx, cy, rx, ry, n, rot, harm) if rx > 2 else None


def idea_reveal(strokes, p):
    """The first fraction p of [(stroke, tag)], drawn one after another: [(stroke so far, tag)]."""
    total = sum(polylen(q) for q, _ in strokes)
    left, outp = p * total, []
    for q, tag in strokes:
        r = q if p >= 1.0 else truncate(q, left)
        left -= polylen(q)
        if r is not None and len(r) > 1:
            outp.append((r, tag))
    return outp


def idea_frame(f, states):
    t = idea_script(f / FPS)
    st = states[(f // 2) % 3]
    W = st['world']
    blob = idea_blob(t, st['harm'])
    items = []     # ('l', points, width, dash, where, opacity) / ('f', points, where) / ('s', fn(color, inside), where)

    def line(q, w=8.0, where='both', dash=None, op=1.0):
        """dash: None (solid), 'out' (dashed outside the red: the unbuilt sketch), 'all', 'dots'."""
        items.append(('l', q, w, dash, where, op))

    def fill(q, where='both'):
        items.append(('f', q, where))
    # 1. the sketch, then the site it becomes; it rubs out before the red moves on
    site_out = ease_io(ramp(t, 5.0, 5.3))
    if t < ID_TO_STEPS[0] + 0.2:
        p = ramp(t, *ID_SKETCH)
        drawn = idea_reveal(W['sketch'], 1.0 - site_out if site_out > 0 else p)
        frame_op = 1.0 - ease_io(ramp(t, 2.45, 2.8))         # the phone's pencil outline gives way to the red
        for i, (q, tag) in enumerate(drawn):
            if i == 0:
                line(q, 8.0, 'out', 'all', frame_op)
            else:
                line(q, 8.0, tag, 'out' if tag == 'both' else 'all')
        idea_o = 1.0 - ease_io(ramp(t, ID_FILL[0], ID_FILL[0] + 0.3))   # the "your idea" note, gone with the red
        arrow = reveal_lines(W['idea_arrow'][:1], ease_io(ramp(t, 0.95, 1.3)))
        if t >= 1.3:
            arrow += W['idea_arrow'][1:]
        for q in arrow if idea_o > 0 else []:
            line(q, 4.5, 'both', None, idea_o)
        for q, t0 in W['built']:
            g = ease_back(ramp(t, t0, t0 + 0.25), 2.0) * (1 - site_out)
            if g > 0.02:
                fill(pop(q, g), 'in')
        # the button's label, a tap, the order coming in
        pressed = ease_back(ramp(t, ID_TAP, ID_TAP + 0.2), 2.0) * (1 - site_out)
        if pressed > 0.02:
            fill(pop(W['button'], pressed), 'in')
        if p >= W['label_at'] and site_out < 0.99:
            def label(color, inside, o=1 - site_out):
                c = RED if inside and t >= ID_TAP + 0.08 else color
                return (f'<text x="620" y="1275" fill="{c}" opacity="{o:.3f}" text-anchor="middle" font-family="Readex Pro" '
                        f'font-weight="700" font-size="34">اطلب</text>')
            items.append(('s', label, 'both'))
        rp = ramp(t, ID_TAP, ID_TAP + 0.45)
        if 0 < rp < 1:
            ring = disc(620, 1262, 30 + 110 * ease_out(rp), 60)
            line(np.vstack([ring, ring[:1]]), 6.0 * (1 - rp) + 1, 'in', None, 1 - rp)
        ty = -210 * (1 - ease_out(ramp(t, ID_TOAST, ID_TOAST + 0.3))) - 210 * ease_io(ramp(t, 4.85, 5.1))
        if t > ID_TOAST and ty > -209:                      # slides down out of the phone's top
            off = np.array([0.0, ty])

            def toast(color, inside, off=off):
                if not inside:
                    return ''
                return (f'<path d="{path_d(W["toast"] + off, True)}" fill="{WHITE}"/>'
                        f'<path d="{path_d(W["toast_ck"] + off)}" fill="none" stroke="{RED}" stroke-width="9" '
                        f'stroke-linecap="round" stroke-linejoin="round"/>'
                        f'<text x="650" y="{844 + ty:.1f}" fill="{RED}" text-anchor="start" direction="rtl" '
                        f'font-family="Readex Pro" font-weight="600" font-size="34">وصلك طلب جديد</text>')
            items.append(('s', toast, 'in'))
        # the cursor: in from the bottom right, clicks, leaves
        cp = ease_io(ramp(t, 2.95, ID_TAP - 0.02))
        lv = ease_io(ramp(t, 3.85, 4.35))
        if cp > 0 and lv < 1:
            x = 960 + (606 - 960) * cp + 420 * lv
            y = 1700 + (1250 - 1700) * cp + 380 * lv
            sc = 1.0 - 0.15 * math.sin(math.pi * ramp(t, ID_TAP - 0.04, ID_TAP + 0.14))
            q = W['cursor'] * sc + np.array([x, y])

            def cursor(color, inside, q=q):
                edge = RED if inside else WHITE
                return (f'<path d="{path_d(q, True)}" fill="{color}" stroke="{edge}" stroke-width="5" '
                        f'stroke-linejoin="round"/>')
            items.append(('s', cursor, 'both'))
    # 2. the steps
    texts = ''
    if ID_TO_STEPS[1] - 0.4 < t < ID_TO_BAND[1]:
        gone = ease_io(ramp(t, 8.3, 8.6))
        for k, S in enumerate(W['steps']):
            t0 = ID_STEPS[k]
            p = min(ease_out(ramp(t, t0 - 0.32, t0 + 0.02)), 1 - gone)
            for q in reveal_lines(S['lines'], p):
                line(q, 8.0)
            for q in S['fills']:
                g = ease_back(ramp(t, t0 - 0.2, t0 + 0.08), 2.0) * (1 - gone)
                if g > 0.02:
                    fill(pop(q, g))
            if S['link'] is not None:
                lp = min(ease_io(ramp(t, ID_STEPS[k + 1] - 0.5, ID_STEPS[k + 1] - 0.25)), 1 - gone)
                for q in reveal_lines([S['link']], lp):
                    line(q, 6.0, 'both', 'all')
            o = ease_out(ramp(t, t0, t0 + 0.3)) * (1 - gone)
            if o > 0.01:
                texts += (f'<text x="{ID_STEP_X - ID_DOT_R - 50 + 30 * (1 - o):.1f}" y="{ID_STEP_Y[k] + 22}" fill="{BLACK}" '
                          f'opacity="{o:.3f}" text-anchor="start" direction="rtl" font-family="Readex Pro" '
                          f'font-weight="600" font-size="64">{ID_STEP_TXT[k]}</text>')
        bp = ramp(t, ID_STEPS[3], ID_STEPS[3] + 0.5)          # the launch: diamonds fly out of the star
        if 0 < bp < 1:
            for j, q in enumerate(W['burst']):
                a = 2 * math.pi * j / len(W['burst']) + 0.3
                r = 70 + 120 * ease_out(bp)
                c = np.array([ID_STEP_X + r * math.cos(a), ID_STEP_Y[3] + r * math.sin(a)])
                fill(q * (1 - bp) + c)
    # 3. the rows
    if ID_TO_BAND[0] < t < ID_FLOOD[0] + 0.2:
        gone = ease_io(ramp(t, 10.95, 11.25))
        for k, R_ in enumerate(W['rows']):
            t0 = ID_ROWS[k]
            for q in reveal_lines(R_['lines'], min(ease_out(ramp(t, t0 - 0.1, t0 + 0.25)), 1 - gone)):
                line(q, 8.0)
            for q in R_['fills']:
                g = ease_back(ramp(t, t0 + 0.1, t0 + 0.35), 2.0) * (1 - gone)
                if g > 0.02:
                    fill(pop(q, g))
            o = ease_out(ramp(t, t0, t0 + 0.35)) * (1 - gone)
            if o > 0.01:
                def row_text(color, inside, k=k, o=o):
                    return (f'<text x="{700 + 30 * (1 - o):.1f}" y="{ID_ROW_Y[k] + 23}" fill="{color}" opacity="{o:.3f}" '
                            f'text-anchor="start" direction="rtl" font-family="Readex Pro" font-weight="700" '
                            f'font-size="66">{ID_ROW_TXT[k]}</text>')
                items.append(('s', row_text, 'both'))
    # 4. the call to action: the plane flies in on a dotted trail and lands; the note
    note = ''
    pw, po = ease_out(ramp(t, 0.7, 1.1)), 1.0 - ease_io(ramp(t, ID_FILL[0], ID_FILL[0] + 0.3))
    if pw * po > 0:                                    # "your idea", written by hand next to the sketch
        note = (f'<div class="abs note" style="left:40px;width:240px;top:926px;text-align:center;color:{BLACK};'
                f'clip-path:inset(0 0 0 {100 * (1 - pw):.1f}%);opacity:{po:.3f}">فكرتك</div>')
    if ID_PLANE[0] < t < ID_SHRINK[0]:
        gone = ease_io(ramp(t, 14.2, 14.45))
        s = ease_io(ramp(t, *ID_PLANE))
        (px, py), ang = idea_bez(s)
        trail = np.array([idea_bez(u)[0] for u in np.linspace(0, s, max(2, int(90 * s)))])
        trail = trail[np.hypot(trail[:, 0] - px, trail[:, 1] - py) > 190 * (0.55 + 0.45 * s)]
        if len(trail) > 1:
            for q in reveal_lines([trail], 1 - gone):
                line(q, 7.0, 'both', 'dots')
        land = ramp(t, ID_PLANE[1], ID_PLANE[1] + 0.35)
        if s >= 1:
            ang = math.atan2(-100, 210) + 0.06 * math.sin(2 * math.pi * (t - ID_PLANE[1]) / 1.6)
            py += 8 * math.sin(2 * math.pi * (t - ID_PLANE[1]) / 1.6)
        sc = 1.25 * (0.55 + 0.45 * s) * (1 + 0.12 * math.sin(math.pi * land)) * (1 - gone)
        if sc > 0.02:
            c_, s_ = math.cos(ang), math.sin(ang)
            Rm = np.array([[c_, -s_], [s_, c_]]) * sc
            line(W['plane'] @ Rm.T + np.array([px, py]), 10.0)
            line(W['fold'] @ Rm.T + np.array([px, py]), 8.0)
        pn = ease_out(ramp(t, 13.1, 13.7)) * (1 - gone)
        if pn > 0:
            note = (f'<div class="abs note" style="left:0;right:0;top:1240px;text-align:center;'
                    f'clip-path:inset(0 0 0 {100 * (1 - pn):.1f}%)">احچيلنا عن مشروعك</div>')
        for q in reveal_lines([W['under']], min(ease_io(ramp(t, 13.55, 13.95)), 1 - gone)):
            line(q, 5.0)

    def render(color, inside):
        s = ''
        for it in items:
            where = it[-1] if it[0] in ('f', 's') else it[4]
            if (where == 'out' and inside) or (where == 'in' and not inside):
                continue
            if it[0] == 'f':
                s += f'<path d="{path_d(it[1], True)}" fill="{color}"/>'
            elif it[0] == 's':
                s += it[1](color, inside)
            else:
                _, q, w, dash, _, op = it
                da = ''
                if dash == 'dots':                                 # the plane's trail
                    da = ' stroke-dasharray="0.1 26"'
                elif dash == 'all' or (dash == 'out' and not inside):
                    da = f' stroke-dasharray="{ID_DASH}"'
                s += (f'<path d="{path_d(q)}" fill="none" stroke="{color}" stroke-width="{w:.1f}" stroke-linecap="round" '
                      f'stroke-linejoin="round"{da}' + (f' opacity="{op:.3f}"' if op < 1 else '') + '/>')
        return s
    inner = f'<rect width="{PW}" height="{PH}" fill="{WHITE}"/>'
    if blob is not None:
        outline = path_d(blob.outline(720), True)
        inner += (f'<defs><clipPath id="in"><path d="{outline}"/></clipPath>'
                  f'<clipPath id="out"><path d="M-10 -10H{PW + 10}V{PH + 10}H-10Z {outline}" clip-rule="evenodd"/>'
                  f'</clipPath></defs><path d="{outline}" fill="{RED}"/>'
                  f'<g clip-path="url(#out)">{render(BLACK, False)}</g><g clip-path="url(#in)">{render(WHITE, True)}</g>')
        sf = ramp(t, 2.5, 3.0) * (1.0 - ramp(t, ID_FLOOD[0], ID_FLOOD[0] + 0.3))
        sf *= 1.0 - 0.85 * ramp(t, ID_TO_STEPS[0], ID_TO_STEPS[1]) * (1 - ramp(t, *ID_TO_BAND))   # light on the marker
        if sf > 0:
            mr = np.random.default_rng(81)
            dots = spray(mr, blob, math.radians(205), 160, 0.28, 22) + spray(mr, blob, math.radians(25), 110, 0.22, 18)
            keep = np.random.default_rng(82).random(len(dots)) < sf
            inner += dots_svg([p for p, k in zip(dots, keep) if k], BLACK)
    else:
        inner += render(BLACK, False)
    inner += texts
    # the pencil at the tip of the sketch (smoothed over the last few frames so it glides between strokes)
    if t < ID_SKETCH[1] + 0.35:
        tips = []
        for k in range(6):
            tk = max(0.0, t - 0.025 * k)
            dr = idea_reveal(W['sketch'], max(0.004, ramp(tk, *ID_SKETCH)))
            tips.append(dr[-1][0][-1])
        tip = np.mean(tips, 0)
        lv = ease_io(ramp(t, ID_SKETCH[1], ID_SKETCH[1] + 0.35))
        a = math.radians(-55)
        d, n = np.array([math.cos(a), math.sin(a)]), np.array([-math.sin(a), math.cos(a)])
        tip = tip + d * 500 * lv

        def at(u, w):
            return tip + u * d + w * n
        body = np.array([at(0, 0), at(36, -15), at(230, -15), at(230, 15), at(36, 15)])
        inner += (f'<g opacity="{1 - lv:.3f}"><path d="{path_d(body, True)}" fill="{WHITE}" stroke="{BLACK}" '
                  f'stroke-width="6" stroke-linejoin="round"/>'
                  f'<path d="{path_d(np.array([at(36, -15), at(36, 15)]))}" stroke="{BLACK}" stroke-width="6"/>'
                  f'<path d="{path_d(np.array([at(196, -15), at(196, 15)]))}" stroke="{BLACK}" stroke-width="6"/>'
                  f'<path d="{path_d(np.array([at(0, 0), at(12, -5), at(12, 5)]), True)}" fill="{BLACK}"/></g>')
    # the words
    rows, top = '', 300
    for lines_, out_t, top_ in ID_TEXT:
        if t > out_t + 0.4 or t < lines_[0][3]:
            continue
        top = top_
        o = 1.0 - ease_io(ramp(t, out_t, out_t + 0.3))
        ry = -20 * ease_io(ramp(t, out_t, out_t + 0.3))
        for txt, cls, col, a in lines_:
            p = ease_out(ramp(t, a, a + 0.45))
            rows += (f'<div class="{cls}" style="color:{col};opacity:{p * o:.3f};'
                     f'transform:translateY({30 * (1 - p) + ry:.1f}px)">{txt}</div>')
    css = ('.blk{left:0;right:0;text-align:center;white-space:nowrap}'
           ".h{font:700 104px/1.1 'Readex Pro';letter-spacing:-1px}"
           ".b{font:400 54px/1.45 'Readex Pro'} .h+.b{margin-top:22px}"
           f".note{{white-space:nowrap;padding:8px 0;font:700 52px/1.3 'Playpen Sans Arabic';color:{WHITE}}}")
    return page(PW, PH, svg_layer(PW, PH, inner) + f'<div class="abs blk" style="top:{top}px">{rows}</div>' + note,
                css=css, bg=WHITE)


def idea_audio(path, voice=False):
    """100 bpm in D major: felt-piano arpeggios and a soft pad from the first frame, a light beat
    that drops in when the red fills the sketch and steps out for the call to action; pencil,
    pops and bells on the events; the sting's sound at the end. voice: lay the voice-over on top,
    the music ducked under it."""
    kit = audio_kit(53)
    au, SR, rng = kit.au, kit.SR, kit.rng
    hz, pad, key, sub, bloop, swish = kit.hz, kit.pad, kit.key, kit.sub, kit.bloop, kit.swish
    R = idea_real                                      # script -> real time for every event below
    total = ID_LEN + 3.0
    N = int((total + 3.0) * SR)
    mus, mwet, drums, fx, fwet = au.Bus(N), au.Bus(N), au.Bus(N), au.Bus(N), au.Bus(N)
    beat, g0 = 0.6, -0.2
    bars = [(g0, 43, [55, 59, 62, 66], [67, 74, 71, 69]),             # Gmaj9 (the sketch, 5 beats)
            (g0 + 5 * beat, 38, [54, 57, 61, 64], [74, 81, 78, 76]),  # Dmaj9 (the red fills it)
            (g0 + 9 * beat, 47, [54, 57, 61, 62], [71, 78, 74, 73]),  # Bm9
            (g0 + 13 * beat, 43, [54, 57, 59, 62], [67, 74, 71, 69]),  # Gmaj9 (the steps)
            (g0 + 17 * beat, 45, [57, 61, 64], [69, 76, 73, 71]),     # A (the rows)
            (g0 + 21 * beat, 38, [54, 57, 61, 64], [74, 81, 78, 76]),  # Dmaj9 (the call to action)
            (g0 + 25 * beat, 38, [54, 57, 61, 64], [74, 81, 78, 76])]  # under the sting
    for j, (c0, bm, pm, arp) in enumerate(bars):
        c1 = bars[j + 1][0] if j + 1 < len(bars) else total
        p_ = pad(pm, c1 - c0, 0.5 if j else 0.15)
        mus.add(p_, c0, 0.13)
        mwet.add(p_, c0, 0.09)
        if c0 >= 2.5:
            mus.add(sub(bm, c1 - c0), c0, 0.10)
        k, bt = 0, max(c0, 0.0)
        while bt < min(c1, R(ID_SHRINK[0])) - 0.01:                     # eighth-note arpeggio
            ky = key(arp[k % 4] + (12 if k % 8 == 7 else 0))
            g = 0.09 if k % 2 == 0 else 0.06
            mus.add(ky, bt, g, -0.3 + 0.6 * (k % 2))
            mwet.add(ky, bt, g * 0.7)
            k += 1
            bt += beat / 2
    # the beat: from the fill to the flood, kick 1 & 3, clap 2 & 4, soft hats on the eighths
    n_ = 5
    while g0 + n_ * beat < R(ID_FLOOD[0]) - 0.01:
        t0 = g0 + n_ * beat
        if n_ % 2 == 0:
            drums.add(au.kick(0.45, 120, 44), t0, 0.30)
        else:
            drums.add(au.clap(0.3), t0, 0.07, 0.1)
            drums.add(au.tek(0.08, 1.1), t0, 0.04, -0.2)
        for h in (0.0, 0.5):
            drums.add(au.hat(0.05), t0 + h * beat, 0.035 if h else 0.025, 0.35)
        n_ += 1
    # the pencil: one stroke of noise per line of the sketch, with the lifts between them
    W0 = idea_world(0)
    sk = W0['sketch']
    lens = np.array([polylen(q) for q, _ in sk])
    edges = [R(e) for e in ID_SKETCH[0] + (ID_SKETCH[1] - ID_SKETCH[0]) * np.concatenate([[0], np.cumsum(lens)]) / lens.sum()]
    for a, b in zip(edges[:-1], edges[1:]):
        if b - a > 0.04:
            fx.add(kit.pencil_noise(b - a - 0.02), a, 0.05, float(rng.uniform(-0.3, 0.3)))
    fx.add(au.whoosh(0.8, 300, 5000, rise=True), R(ID_FILL[0]) - 0.75, 0.12)
    fx.add(au.kick(0.9, 90, 36), R(ID_FILL[0]) + 0.15, 0.20)
    fx.add(bloop(420, 160, 0.3), R(ID_FILL[0]), 0.12)
    for q, t0 in W0['built']:
        fx.add(bloop(900, 520, 0.1), R(t0) + 0.05, 0.03, float(rng.uniform(-0.5, 0.5)))
    fx.add(kit.pencil_noise(0.45), R(0.7), 0.035, -0.5)              # the "your idea" note

    def bell(m, t0, gain, pan=0.0, dur=2.0):
        b_ = au.bell(hz(m), dur)
        fx.add(b_, t0, gain, pan)
        fwet.add(b_, t0, gain * 1.1, pan)
    fx.add(swish(0.45, 1200, 3000), R(2.95), 0.04, 0.4)             # the cursor
    fx.add(au.tek(0.05, 1.5), R(ID_TAP), 0.08, 0.1)                  # the tap
    fx.add(bloop(650, 300, 0.16), R(ID_TAP) + 0.02, 0.09)
    bell(86, R(ID_TOAST) + 0.05, 0.07, 0.15)                         # the order comes in
    bell(93, R(ID_TOAST) + 0.15, 0.06, 0.2)
    fx.add(swish(0.4, 2400, 300), R(4.95), 0.06)                     # the site steps back
    for k, (t0, m) in enumerate(zip(ID_STEPS, (74, 76, 78, 81))):    # the marker lands on each step
        fx.add(bloop(520 + 60 * k, 200, 0.25), R(t0) - 0.02, 0.11)
        bell(m, R(t0), 0.07, 0.25)
    for j, m in enumerate((86, 90, 93, 98)):                         # the launch sparkles
        bell(m, R(ID_STEPS[3]) + 0.06 + 0.07 * j, 0.035, -0.4 + 0.25 * j, 1.4)
    fx.add(swish(0.6, 300, 2400), R(ID_TO_BAND[0]), 0.06)
    for k, (t0, m) in enumerate(zip(ID_ROWS, (78, 81, 85))):
        fx.add(bloop(700, 330, 0.18), R(t0), 0.08, 0.2)
        fx.add(kit.pencil_noise(0.3), R(t0) - 0.1, 0.02, 0.3)
        bell(m, R(t0) + 0.04, 0.06, 0.3)
    t0, t1 = R(ID_FLOOD[0]), R(ID_FLOOD[1])
    fx.add(au.whoosh(t1 - t0, 250, 2600, rise=True), t0, 0.11)
    fx.add(au.kick(0.9, 90, 36), t1 - 0.04, 0.22)
    t0, t1 = R(ID_PLANE[0]), R(ID_PLANE[1])
    fx.add(swish(t1 - t0 + 0.15, 700, 3500), t0, 0.10, -0.3)         # the plane
    fx.add(bloop(500, 220, 0.25), t1, 0.09)
    bell(86, t1 + 0.03, 0.09)
    bell(93, t1 + 0.18, 0.06, 0.2)
    fx.add(kit.pencil_noise(0.6), R(13.1), 0.03)                      # the note
    fx.add(kit.pencil_noise(0.4), R(13.55), 0.02)
    t0, t1 = R(ID_SHRINK[0]), R(ID_SHRINK[1])
    fx.add(swish(t1 - t0 + 0.1, 2400, 300), t0, 0.08)
    # mix: reverb on the music and the bells, master, then the sting
    from scipy import signal
    irL, irR = au.reverb_ir(2.4, 0.75)
    n = int(total * SR)
    L = mus.L[:n] + drums.L[:n] + 0.9 * signal.fftconvolve(mwet.L, irL)[:n] + fx.L[:n] + \
        0.9 * signal.fftconvolve(fwet.L, irL)[:n]
    R = mus.R[:n] + drums.R[:n] + 0.9 * signal.fftconvolve(mwet.R, irR)[:n] + fx.R[:n] + \
        0.9 * signal.fftconvolve(fwet.R, irR)[:n]
    t = np.arange(n) / SR
    env = np.clip(1 - 0.45 * np.clip((t - ID_LEN + 0.2) / 0.4, 0, 1), 0, 1) * \
        np.clip(1 - np.clip((t - total + 1.6) / 1.6, 0, 1), 0, 1)
    x = np.stack([L * env, R * env], 1)
    x = au.highpass(x.T, 30, 2).T
    x = x / (np.abs(x).max() + 1e-9) * 0.74
    if voice:
        v, duck = idea_vo(n, SR)
        x = x * (1 - 0.55 * duck)[:, None] + 0.85 * v[:, None]
    sw = work('idea', 'sting.wav')
    sting_audio(sw)
    import wave
    with wave.open(sw) as w:
        st_ = np.frombuffer(w.readframes(w.getnframes()), np.int16).reshape(-1, 2) / 32767.0
    i0 = int(ID_LEN * SR)
    m = min(len(st_), n - i0)
    x[i0:i0 + m] += 0.78 * st_[:m]
    x = np.tanh(x * 1.2) / np.tanh(1.2) * 0.9
    with wave.open(path, 'wb') as w:
        w.setnchannels(2)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes((x * 32767).astype(np.int16).tobytes())


def build_idea(frames=None):
    """motion/kadash-idea-to-website-ad.mp4: the "من فكرة لموقع شغّال" ad, then the logo sting, with sound."""
    states = []
    for v in range(3):
        harm = make_harm(np.random.default_rng(170), 0.04, 0.0022)
        br = np.random.default_rng(180 + v)
        harm = [(k, a * br.uniform(0.85, 1.15), p + br.normal(0, 0.1)) for k, a, p in harm]
        states.append(dict(harm=harm, world=idea_world(v)))
    jobs = []
    for f in (frames if frames is not None else range(int(round(ID_LEN * FPS)))):
        src = work('idea', f'd_{f:04d}.html')
        write(src, idea_frame(f, states))
        jobs.append(dict(src=src, out=work('idea', f'd_{f:04d}.png'), w=PW, h=PH, bg=True))
    raster(jobs)
    if frames is None:
        idea_mux()


def idea_mux():
    """The ad with music only, and (when the voice-over stems are there) -vo.mp4 with the voice."""
    sting = out('motion', 'kadash-logo-sting-9x16.mp4')
    if not os.path.exists(sting):
        build_motion()
    for voice, name in ((False, 'kadash-idea-to-website-ad.mp4'), (True, 'kadash-idea-to-website-ad-vo.mp4')):
        if voice and idea_vo_paths() is None:
            continue
        wav = work('idea', 'idea-vo.wav' if voice else 'idea.wav')
        idea_audio(wav, voice)
        subprocess.run(['ffmpeg', '-v', 'error', '-y', '-framerate', str(FPS), '-i', work('idea', 'd_%04d.png'),
                        '-i', sting, '-i', wav, '-filter_complex',
                        '[0:v]format=yuv420p,setsar=1[a];[1:v]fps=24,format=yuv420p,setsar=1[b];[a][b]concat=n=2:v=1:a=0[v]',
                        '-map', '[v]', '-map', '2:a', '-c:v', 'libx264', '-preset', 'slow', '-crf', '18',
                        '-profile:v', 'high', '-tag:v', 'avc1', '-c:a', 'aac', '-b:a', '192k', '-ar', '48000',
                        '-t', f'{ID_LEN + 3.0:.3f}', '-movflags', '+faststart', out('motion', name)], check=True)

# ---------------------------------------------------------------------------
# brand guide: the brand book as an A4 PDF (kadash-brand-guide.pdf)
AR_DIGITS = str.maketrans('0123456789.', '٠١٢٣٤٥٦٧٨٩٫')


def ar(x):
    return str(x).translate(AR_DIGITS)


GUIDE_CSS = """
@page { size: 210mm 297mm; margin: 0 }
* { box-sizing: border-box }
html, body { margin: 0; background: #fff }
body { font-family: 'Readex Pro', sans-serif; color: #0B0707; -webkit-print-color-adjust: exact; print-color-adjust: exact }
.pg { width: 210mm; height: 296.8mm; position: relative; overflow: hidden; padding: 60px 60px 96px; break-after: page }
.pg:last-child { break-after: auto }
.cover { background: #D91D26; padding: 0 }
.abs { position: absolute }
svg.abs { left: 0; top: 0 }
.kicker { font: 600 15px/1 'Readex Pro'; color: #A8121B; margin-bottom: 12px }
h1 { font: 700 44px/1.15 'Readex Pro'; color: #D91D26; margin: 0 0 16px }
h2 { font: 700 19px/1.3 'Readex Pro'; margin: 22px 0 10px }
p, li { font: 400 15px/1.8 'Readex Pro'; margin: 0 0 6px }
ul, ol { margin: 0; padding: 0 22px 0 0 }
ol { list-style-type: arabic-indic }
b { font-weight: 600 }
.note { font: 700 18px/1.6 'Playpen Sans Arabic'; color: #D91D26 }
.small { font: 400 13px/1.6 'Readex Pro'; color: #A8121B }
.ltr { direction: ltr; unicode-bidi: isolate; white-space: nowrap }
.foot { position: absolute; left: 60px; right: 60px; bottom: 34px; display: flex; justify-content: space-between;
        align-items: center; font: 400 12px/1 'Readex Pro'; color: #A8121B }
.foot img { height: 26px }
.tile { display: flex; align-items: center; justify-content: center; overflow: hidden; position: relative }
.paper { background: #fff; box-shadow: inset 0 0 0 1px #EBD9D6 }
.pinkbg { background: #F5D3CF }
.redbg { background: #D91D26 }
.cap { font: 400 13px/1.6 'Readex Pro'; margin-top: 6px }
.g2 { display: grid; grid-template-columns: 1fr 1fr; gap: 16px 18px }
.g3 { display: grid; grid-template-columns: 1fr 1fr 1fr; gap: 14px 16px }
.g4 { display: grid; grid-template-columns: repeat(4, 1fr); gap: 12px 14px }
.rule { background: #D91D26; color: #fff; font: 600 18px/1.6 'Readex Pro'; padding: 16px 20px; margin-top: 18px }
.no { position: absolute; top: 6px; right: 6px; width: 24px; height: 24px; border-radius: 50%; background: #0B0707;
      color: #fff; font: 700 16px/24px 'Readex Pro'; text-align: center }
table { border-collapse: collapse; width: 100% }
td, th { font: 400 14px/1.5 'Readex Pro'; padding: 6px 8px; border-bottom: 1px solid #EBD9D6; text-align: right;
         vertical-align: top }
th { font-weight: 600; color: #A8121B }
.edge { box-shadow: 0 0 0 1px #EBD9D6 }
"""


def guide_markers(pts, r=27, fs=30, lw=3, color=RED):
    """Numbered markers: pts = [((x, y) on the art, (x, y) of the marker)]."""
    s = []
    for k, ((x, y), (mx, my)) in enumerate(pts, 1):
        s.append(f'<line x1="{x:.1f}" y1="{y:.1f}" x2="{mx:.1f}" y2="{my:.1f}" stroke="{color}" stroke-width="{lw}"/>'
                 f'<circle cx="{x:.1f}" cy="{y:.1f}" r="{lw * 2.2:.1f}" fill="{color}"/>'
                 f'<circle cx="{mx:.1f}" cy="{my:.1f}" r="{r}" fill="{color}"/>'
                 f'<text x="{mx:.1f}" y="{my + fs * 0.36:.1f}" text-anchor="middle" font-family="Readex Pro" '
                 f'font-weight="700" font-size="{fs}" fill="#fff">{ar(k)}</text>')
    return ''.join(s)


def guide_anatomy(width):
    """The black wordmark with numbered markers on its features."""
    art = NameArt(seed=3)
    body, w, h = wordmark(BLACK)

    def at(x, y):        # name units -> wordmark box
        return x - art.x0 + 24.0, y - art.y0 + 24.0
    feats = [(at(750, -300), (75, 10)), (at(600, 0), (0, 100)), (at(*art.ball), (-60, -95)), (at(258, -206), (-90, -30))]
    pts = [((x, y), (x + dx, y + dy)) for (x, y), (dx, dy) in feats]
    pad = 110
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" viewBox="{-pad} {-pad} {w + 2 * pad:.1f} '
            f'{h + 2 * pad:.1f}" style="display:block;margin:0 auto">{body}{guide_markers(pts)}</svg>')


def guide_clearspace(width):
    """Clear space around the wordmark: the height of the dal's head on every side."""
    body, w, h = wordmark(BLACK)
    m, c = 24.0, 114.0
    x0, y0, x1, y1 = m, m, w - m, h - m
    pad = c + 24
    ym = (y0 + y1) / 2
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" viewBox="{x0 - pad:.1f} {y0 - pad:.1f} '
            f'{x1 - x0 + 2 * pad:.1f} {y1 - y0 + 2 * pad:.1f}" style="display:block;flex:none">'
            f'<rect x="{x0 - c:.1f}" y="{y0 - c:.1f}" width="{x1 - x0 + 2 * c:.1f}" height="{y1 - y0 + 2 * c:.1f}" '
            f'fill="{PINK}"/><rect x="{x0:.1f}" y="{y0:.1f}" width="{x1 - x0:.1f}" height="{y1 - y0:.1f}" fill="#fff"/>'
            f'{body}<path d="M{x1:.1f} {ym:.1f} H{x1 + c:.1f} M{x1:.1f} {ym - 18:.1f} V{ym + 18:.1f} '
            f'M{x1 + c:.1f} {ym - 18:.1f} V{ym + 18:.1f}" stroke="{RED}" stroke-width="6" fill="none"/>'
            f'<text x="{x1 + c / 2:.1f}" y="{ym - 30:.1f}" text-anchor="middle" font-family="Readex Pro" '
            f'font-weight="700" font-size="60" fill="{RED}">د</text></svg>')


def guide_drawing_figure(Wf, Hf):
    """The drawing language on one blob: the line (white inside, black outside), the blob, spray, pencil arc."""
    from kadash import ICONS
    rng = np.random.default_rng(83)
    blob = Blob(Wf * 0.5, Hf * 0.5, Wf * 0.24, Hf * 0.36, 2.3, -0.03, make_harm(rng, 0.045, 0.0022))
    outline = path_d(blob.outline(), True)
    s, k = 5.4, 0.9

    def tr(p):           # icon units -> figure, the S-scroll turned on its side
        p = np.asarray(p, float)
        return np.stack([Wf * 0.5 + (p[:, 1] - 50) * s, Hf * 0.5 + (p[:, 0] - 50) * s * k], 1)
    lines = [wobble(tr(l), rng, 1.0, 120.0, step=2.0) for l in ICONS['scroll']['lines']]
    balls = [tr([[f[1], f[2]]])[0] for f in ICONS['scroll']['fills']]

    def bar(color):
        return (f'<g fill="none" stroke="{color}" stroke-width="10" stroke-linecap="round" stroke-linejoin="round">' +
                ''.join(f'<path d="{path_d(l)}"/>' for l in lines) + '</g>' +
                ''.join(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="13" fill="{color}"/>' for x, y in balls))
    deco = marks(rng, blob, [(200, 240, 0.28, 22)], [(-40, 1.0, 1.08)], 1.0, 2.4)

    def pt(deg, d=0.0, mult=1.0):
        x, y = blob.point(math.radians(deg), d, mult)
        return float(x), float(y)
    e = pt(250)
    sp = pt(200, 26)
    a = pt(-40 + math.degrees(0.5), 0, 1.08)
    pts = [((Wf * 0.5, Hf * 0.5), (Wf * 0.5 + 40, Hf * 0.5 - 58)), (e, (e[0] - 30, e[1] - 34)),
           (sp, (sp[0] - 58, sp[1] - 8)), (a, (a[0] + 48, a[1] - 10))]
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{Wf}" height="{Hf}" viewBox="0 0 {Wf} {Hf}" '
            f'style="display:block"><defs><clipPath id="gd"><path d="{outline}"/></clipPath></defs>'
            f'<path d="{outline}" fill="{RED}"/>{bar(BLACK)}<g clip-path="url(#gd)">{bar(WHITE)}</g>{deco}'
            f'{guide_markers(pts, r=16, fs=18, lw=2, color=BLACK)}</svg>')


def build_guide():
    def f(*p):
        return file_url(out(*p))
    W, H = 794, 1123
    pages = []
    num = [1]

    def section(title, inner):
        num[0] += 1
        n = num[0]
        pages.append(f'<section class="pg"><div class="kicker">{ar(str(n - 1).zfill(2))}</div><h1>{title}</h1>{inner}'
                     f'<div class="foot"><span>دليل هوية كدش · {ar(n)}</span>'
                     f'<img src="{f("logo", "kadash-wordmark-red.png")}" alt=""></div></section>')

    # 1. cover: full red, the white wordmark, the star bleeding off the corner
    rng = np.random.default_rng(91)
    cx, cy, R = 150, 1010, 250
    ring = Blob(cx, cy, R * 1.22, R * 1.22, 2.0, 0, make_harm(rng, 0.03, 0.002))
    st = wobble(star_polygon(cx, cy, R), rng, 1.6, 70.0, closed=True, step=1.0)
    deco = (f'<path d="{path_d(st, True)}" fill="{BLACK}"/><circle cx="{cx + R * 0.31:.0f}" cy="{cy - R * 0.3:.0f}" '
            f'r="{R * 0.11:.0f}" fill="{WHITE}"/>' + marks(rng, ring, [(330, 260, 0.35, 22)], [(-62, 1.2, 1.0)], 1.0, 2.6))
    pages.append(f'<section class="pg cover">{svg_layer(W, H, deco)}'
                 f'<img class="abs" src="{f("logo", "kadash-wordmark-white.png")}" style="left:137px;top:240px;width:520px">'
                 '<div class="abs" style="left:60px;right:60px;top:590px;text-align:center;color:#fff">'
                 '<div style="font:700 44px/1.3 \'Readex Pro\'">دليل الهوية البصرية</div>'
                 '<div style="font:700 21px/1.6 \'Playpen Sans Arabic\';margin-top:12px">'
                 'رسومات حديد الشبابيك والأبواب · حبر على ورق</div></div>'
                 '<div class="abs" style="right:60px;bottom:48px;color:#fff;font:400 15px/1 \'Readex Pro\'">٢٠٢٦</div>'
                 '</section>')

    # 2. the idea
    chips = ''.join(f'<div style="flex:1;height:64px;background:{c};color:{t};{b}display:flex;align-items:flex-end;'
                    f'padding:10px 12px;font:600 15px/1 \'Readex Pro\'">{n}</div>'
                    for n, c, t, b in (('أحمر', RED, '#fff', ''), ('حبر', BLACK, '#fff', ''),
                                       ('ورق', WHITE, BLACK, 'box-shadow:inset 0 0 0 1px #EBD9D6;')))
    section('الفكرة',
            '<p>كدش توقيع رسومات حديد الشبابيك والأبواب والمحجّرات، مرسومة باليد بالحبر على الورق. الهوية من نفس عالم '
            'الريل: فقاعة حمرا، خط حبر يرجف شوية مثل خط اليد، رذاذ أسود، وقوس رصاص يدور على الحافة. والنجمة الثمانية '
            'اللي بالسندانة صارت العين.</p>'
            f'<img src="{f("logo", "kadash-stamp.png")}" style="display:block;width:580px;margin:30px auto 8px">'
            '<div class="rule">القاعدة الأساسية: داخل الفقاعة الحمرا الخط أبيض، وبرّاها يصير أسود. تمشي على الشعار، '
            'على الرسومات، وعلى كل تصميم جديد.</div>'
            '<h2>ثلاث ألوان</h2><p>الأحمر هو البطل، والأسود للحبر، والأبيض للورق. الوردي والبرتقالي لمسات بس.</p>'
            f'<div style="display:flex;gap:10px;margin-top:8px">{chips}</div>')

    # 3. anatomy
    section('تشريح الشعار',
            '<p>الاسم مرسوم كقضيب حديد واحد ملوي، بسماكة وحدة ورؤوس مدورة، مثل الحديد اللي ترسمه.</p>' +
            guide_anatomy(674) +
            '<ol style="margin-top:12px"><li>الكاف بخط مائل طويل.</li><li>كشيدة طويلة تمشي تحت الدال.</li>'
            '<li>الشين تخلص بلفّة مثل زخرفة الحديد المطاوع، وراسها كرة.</li>'
            '<li>النقاط الثلاث معينات، مثل معينات الشبابيك.</li></ol>'
            '<h2>العين</h2><div style="display:flex;gap:24px;align-items:center">'
            f'<img src="{f("logo", "kadash-symbol.png")}" style="width:140px;flex:none">'
            '<p style="margin:0">النجمة الثمانية من السندانة اللي برسمتك، سودا داخل فقاعة حمرا ومعها لمعة بيضا، فتصير عين. '
            'تنفع للمساحات الصغيرة، الستيكر، والعلامة المائية.</p></div>')

    # 4. versions
    def ver(src, bg, cap, name, h=136, extra='', span=False):
        return (f'<div{" style=\"grid-column:1 / -1\"" if span else ""}><div class="tile {bg}" style="height:{h}px">'
                f'<img src="{src}" style="max-width:72%;max-height:74%{extra}"></div>'
                f'<div class="cap"><b class="ltr">{name}</b> · {cap}</div></div>')
    vers = (ver(f('logo', 'kadash-stamp.png'), 'paper', 'الشعار الأساسي، على الأبيض بس.', 'kadash-stamp') +
            ver(f('logo', 'kadash-wordmark-red.png'), 'paper', 'التوقيع على الأبيض.', 'kadash-wordmark-red') +
            ver(f('logo', 'kadash-wordmark-white.png'), 'redbg', 'على الأحمر أو فوق صورة غامقة.',
                'kadash-wordmark-white') +
            ver(f('logo', 'kadash-wordmark-black.png'), 'pinkbg', 'على الأبيض أو الوردي.', 'kadash-wordmark-black') +
            ver(f('logo', 'kadash-symbol.png'), 'paper', 'العين، للمساحات الصغيرة.', 'kadash-symbol') +
            ver(f('logo', 'kadash-avatar.png'), 'paper', 'صورة البروفايل، تنقص دائرة.', 'kadash-avatar',
                extra=';border-radius:50%') +
            ver(f('logo', 'kadash-lockup.png'), 'paper', 'أفقي: هيدر موقع، فاتورة، ورق رسمي.', 'kadash-lockup',
                h=120, span=True))
    section('نسخ الشعار', f'<div class="g2">{vers}</div>'
            '<p class="small" style="margin-top:12px">كل نسخة موجودة SVG للطباعة والتكبير، وPNG بعرض 2400px للنشر.</p>')

    # 5. rules
    art = NameArt(seed=3)
    tw = 160
    ts = tw / 1080
    sw = 170
    sh = sw * art.size[1] / art.size[0]
    thumb = (f'<div style="position:relative;width:{tw}px;height:{1350 * ts:.0f}px;flex:none" class="edge">'
             f'<img src="{f("templates", "post-drawing.png")}" style="width:100%;height:100%;display:block">'
             f'<div style="position:absolute;left:{48 * ts - 3:.1f}px;top:{(1350 - 48 - sh) * ts - 3:.1f}px;'
             f'width:{sw * ts + 6:.1f}px;height:{sh * ts + 6:.1f}px;outline:2px dashed {RED}"></div></div>')

    def dont(inner, cap, bg='paper'):
        return (f'<div><div class="tile {bg}" style="height:96px">{inner}<span class="no">×</span></div>'
                f'<div class="cap">{cap}</div></div>')
    wm = f('logo', 'kadash-wordmark-red.png')
    donts = (dont(f'<img src="{f("logo", "kadash-stamp.png")}" style="max-width:82%;max-height:82%">',
                  'الختم على أحمر', 'redbg') +
             dont(f'<img src="{wm}" style="max-width:58%;max-height:70%;transform:scaleX(1.6)">', 'تمطيط') +
             dont(f'<img src="{wm}" style="max-width:76%;max-height:70%;filter:drop-shadow(4px 4px 0 #0B0707)">',
                  'ظل أو إطار') +
             dont('<span style="font:700 40px/1 \'Readex Pro\';color:#D91D26">كدش</span>', 'الاسم مكتوب بخط'))
    section('قواعد الشعار',
            '<h2 style="margin-top:0">مساحة فاضية</h2><div style="display:flex;gap:24px;align-items:center">' +
            guide_clearspace(300) +
            '<p style="margin:0">خلي حول الشعار مساحة فاضية بقد ارتفاع الدال على الأقل (المنطقة الوردية). '
            'لا نص، ولا صورة، ولا حافة الصفحة داخلها.</p></div>'
            '<h2>أصغر حجم</h2><table><tr><th>النسخة</th><th>على الشاشة</th><th>بالطباعة</th></tr>'
            '<tr><td>التوقيع</td><td>90px عرض</td><td>25 ملم</td></tr>'
            '<tr><td>الختم</td><td>200px عرض</td><td>40 ملم</td></tr>'
            '<tr><td>العين</td><td>48px</td><td>12 ملم</td></tr></table>'
            '<h2>التوقيع على البوست</h2><div style="display:flex;gap:24px;align-items:center">' + thumb +
            '<p style="margin:0">على بوست 1080px: التوقيع من 150 إلى 170px عرض، أسفل يسار، وبعيد 48px عن الحافتين. '
            'أسود على الأبيض، وأبيض على الأحمر.</p></div>'
            f'<h2>لا تسوي</h2><div class="g4">{donts}</div>')

    # 6. colours
    big = (f'<div style="background:{RED};color:#fff;height:190px;padding:18px 22px;display:flex;flex-direction:column;'
           'justify-content:flex-end"><div style="font:700 30px/1.2 \'Readex Pro\'">أحمر كدش</div>'
           '<div class="ltr" style="font:400 15px/1.6 \'Readex Pro\';text-align:right">#D91D26 · RGB 217 29 38</div></div>')
    sw5 = [('حبر', '#0B0707', '11 7 7', '#fff'), ('ورق', '#FFFFFF', '255 255 255', BLACK),
           ('وردي', '#F5D3CF', '245 211 207', BLACK), ('أحمر غامق', '#A8121B', '168 18 27', '#fff'),
           ('برتقالي', '#E8361E', '232 54 30', BLACK)]
    small_sw = ''.join(
        f'<div style="flex:1;height:150px;background:{c};color:{t};padding:12px;display:flex;flex-direction:column;'
        f'justify-content:flex-end;{"box-shadow:inset 0 0 0 1px #EBD9D6;" if c == "#FFFFFF" else ""}">'
        f'<div style="font:600 16px/1.3 \'Readex Pro\'">{n}</div>'
        f'<div class="ltr" style="font:400 12px/1.5 \'Readex Pro\';text-align:right">{c}<br>RGB {rgb}</div></div>'
        for n, c, rgb, t in sw5)
    bar_ = ''.join(f'<div style="flex:{k};background:{c}"></div>' for k, c in
                   ((55, RED), (28, WHITE), (12, BLACK), (3, PINK), (2, '#E8361E')))
    pairs = [('#D91D26', '#fff', 'أبيض على أحمر', '5.06:1', 'كل الأحجام'),
             ('#FFFFFF', BLACK, 'أسود على أبيض', '20:1', 'كل الأحجام'),
             ('#F5D3CF', BLACK, 'أسود على وردي', '14.4:1', 'كل الأحجام'),
             ('#FFFFFF', RED, 'أحمر على أبيض', '5.06:1', 'عناوين وروابط'),
             ('#FFFFFF', '#A8121B', 'أحمر غامق على أبيض', '7.59:1', 'نص ثانوي'),
             ('#D91D26', BLACK, 'أسود على أحمر', '3.96:1', 'بس 24px وفوق')]
    chips6 = ''.join(
        f'<div><div class="tile" style="height:76px;background:{bg};color:{fg};font:700 28px/1 \'Readex Pro\';'
        f'{"box-shadow:inset 0 0 0 1px #EBD9D6" if bg == "#FFFFFF" else ""}">شبّاك</div>'
        f'<div class="cap">{n} · <span class="ltr">{r}</span> · {u}</div></div>' for bg, fg, n, r, u in pairs)
    section('الألوان',
            big + f'<div style="display:flex;gap:12px;margin-top:12px">{small_sw}</div>'
            f'<h2>التوزيع</h2><div class="edge" style="display:flex;height:34px">{bar_}</div>'
            '<p class="small" style="margin-top:6px">أحمر 55٪ · أبيض 28٪ · أسود 12٪ · الوردي والبرتقالي لمسات بس.</p>'
            f'<h2>النص المسموح</h2><div class="g3">{chips6}</div>'
            '<p class="small" style="margin-top:8px">البرتقالي مو للنص على الأبيض (<span class="ltr">4.22:1</span>). '
            'إذا لازم نص على البرتقالي فهو أسود.</p>')

    # 7. type
    rows = [('display', '64 / 68', 'Readex 700', 'عنوان واحد كبير (150px على بوست 1080)'),
            ('headline', '40 / 48', 'Readex 700', 'عنوان صفحة، غلاف ريل'),
            ('title', '24 / 32', 'Readex 600', 'اسم الرسمة، عنوان قسم'),
            ('body', '17 / 28', 'Readex 400', 'الكابشن والنص'),
            ('caption', '14 / 22', 'Readex 400', 'المادة والتاريخ'),
            ('note', '22 / 32', 'Playpen 700', 'ملاحظة بخط اليد (46px على بوست 1080)')]
    trs = ''.join(f'<tr><td class="ltr" style="text-align:right">{a}</td><td class="ltr" style="text-align:right">{b}</td>'
                  f'<td class="ltr" style="text-align:right">{c}</td><td>{d}</td></tr>' for a, b, c, d in rows)
    weights = ''.join(f'<div style="font:{w} 28px/1.5 \'Readex Pro\'">شبابيك وأبواب من حديد '
                      f'<span class="small ltr">{w}</span></div>' for w in (400, 600, 700))
    section('الخط',
            '<div class="ltr" style="font:700 52px/1.1 \'Readex Pro\';text-align:right">Readex Pro</div>'
            '<p class="small" style="margin:8px 0 10px">لكل النصوص المطبوعة: 700 للعناوين، 600 للعناوين الفرعية، 400 للنص.</p>'
            '<div style="font:400 21px/1.7 \'Readex Pro\'">ا ب ت ث ج ح خ د ذ ر ز س ش ص ض ط ظ ع غ ف ق ك ل م ن ه و ي</div>'
            '<div style="font:400 23px/1.7 \'Readex Pro\'">٠١٢٣٤٥٦٧٨٩</div>'
            f'<div style="margin-top:8px">{weights}</div>'
            '<div class="ltr" style="font:700 34px/1.3 \'Playpen Sans Arabic\';color:#D91D26;margin-top:24px;'
            'text-align:right">Playpen Sans Arabic</div>'
            '<p class="small" style="margin:6px 0 6px">بس لملاحظة قصيرة بخط اليد، سطر واحد.</p>'
            '<div style="font:700 30px/1.5 \'Playpen Sans Arabic\'">رسم باليد · حبر على ورق</div>'
            '<h2>الأحجام</h2><table><tr><th>النمط</th><th>الحجم / السطر</th><th>الخط</th><th>وين</th></tr>'
            f'{trs}</table>'
            '<p class="small" style="margin-top:8px">الخطين مجانيين من Google Fonts. بالنص العربي الأرقام هندية (١٢٣).</p>')

    # 8. drawing language
    riso = file_url(os.path.join(A.cache, 'poster_06_0.png'))
    section('لغة الرسم',
            guide_drawing_figure(674, 340) +
            '<ol style="margin-top:10px"><li><b>الخط:</b> سماكة وحدة، رؤوس مدورة، ورجفة يد خفيفة. أبيض داخل الفقاعة، '
            'وأسود برّاها.</li><li><b>الفقاعة:</b> شكل عضوي ناعم، أبداً دائرة كاملة أو بيضوي هندسي.</li>'
            '<li><b>الرذاذ:</b> نقاط سودا لازقة بالحافة، من جهة وحدة أو جهتين بس.</li>'
            '<li><b>قوس الرصاص:</b> خط رفيع يدور حول الفقاعة، مرة أو مرتين.</li></ol>'
            '<h2>الصور</h2><div style="display:flex;gap:20px;align-items:center">'
            f'<div style="width:300px;height:150px;flex:none;background:url(\'{riso}\') 45% 45% / 520px auto"></div>'
            '<p style="margin:0">الصور تنطبع بتأثير الريزو بأربع ألوان بس: الأبيض، الوردي، الأحمر، والأسود، '
            'وتنحط داخل الفقاعة.</p></div>'
            '<h2>بالحركة</h2><p>الخطوط "تغلي": تنرسم من جديد كل فريمين (12 رسمة بالثانية)، مثل الريل.</p>')

    # 9. icons
    names = {'star': 'نجمة', 'window': 'شبّاك', 'door': 'باب', 'railing': 'محجّر', 'scroll': 'لفّة', 'pencil': 'قلم',
             'eye': 'عين'}
    grid = ''.join(f'<div style="text-align:center"><div class="tile paper" style="height:116px">'
                   f'<img src="{f("icons", f"icon-{n}-black.png")}" style="width:82px;height:82px"></div>'
                   f'<div class="cap">{names[n]}</div></div>' for n in ICON_NAMES)
    reds = ''.join(f'<div class="tile redbg" style="height:96px"><img src="{f("icons", f"icon-{n}-white.svg")}" '
                   f'style="width:62px;height:62px"></div>' for n in ('star', 'window', 'door', 'scroll'))
    hl = ''.join(f'<div style="text-align:center"><img src="{f("templates", f"highlight-{n}.png")}" '
                 f'style="width:100px;height:100px;border-radius:50%;display:block;margin:0 auto">'
                 f'<div class="cap">{label}</div></div>' for n, label in HIGHLIGHTS)
    section('الأيقونات',
            '<p>سبع أيقونات مرسومة بنفس قضيب الاسم: سماكة 7 بصندوق 100، ورؤوس مدورة.</p>'
            f'<div class="g4">{grid}</div><h2>على الأحمر</h2><div class="g4">{reds}</div>'
            f'<h2>أغلفة الهايلايت</h2><div style="display:flex;justify-content:space-between">{hl}</div>'
            '<ul style="margin-top:14px"><li>أسود على الأبيض، أبيض على الأحمر، وأحمر على الأبيض للتأكيد.</li>'
            '<li>لا تخلطها مع أيقونات جاهزة من مكان ثاني.</li></ul>')

    # 10. instagram
    def shot(name, w, h, cap):
        return (f'<div style="width:{w}px;flex:none"><img class="edge" src="{f("templates", name)}" '
                f'style="width:{w}px;height:{h}px;display:block"><div class="cap">{cap}</div></div>')
    section('إنستغرام',
            '<div style="display:flex;gap:25px">' +
            shot('post-photo.png', 208, 260, '<b>كاروسيل ١</b> · صورة الريزو بالفقاعة') +
            shot('post-drawing.png', 208, 260, '<b>كاروسيل ٢</b> · الرسمة البيضا بالفقاعة') +
            shot('post-text.png', 208, 260, '<b>بوست نص</b> · عنوان أبيض على أحمر') + '</div>'
            '<div style="display:flex;gap:25px;margin-top:22px">' +
            shot('story.png', 208, 370, '<b>ستوري وغلاف ريل</b>') +
            '<div><h2 style="margin-top:0">ملاحظات</h2><ul>'
            '<li>بوست 1080×1350، ستوري 1080×1920.</li>'
            '<li>بالكاروسيل الصورة أول والرسمة ثاني.</li>'
            '<li>التوقيع دائماً أسفل يسار.</li>'
            '<li>بالشبكة بدّل بين بوست أبيض بفقاعة وبوست أحمر كامل.</li>'
            '<li>بالستوري خلي التوقيع فوق المنطقة اللي يغطيها التطبيق.</li>'
            '<li>النصوص بالقوالب أمثلة؛ "شبّاك جديد" نص تجريبي.</li></ul></div></div>')

    # 11. profile
    section('شكل البروفايل',
            '<div style="display:flex;gap:28px;align-items:flex-start"><div style="flex:1"><ul>'
            '<li>صورة البروفايل: <span class="ltr">kadash-avatar</span>، العين على أحمر.</li>'
            '<li>الاسم بالبروفايل ينكتب عادي: كدش.</li>'
            '<li>البايو: رسومات حديد الشبابيك والأبواب، حبر على ورق.</li>'
            '<li>الهايلايت: عن كدش، شبابيك، أبواب، محجّرات، زخارف.</li>'
            '<li>الشبكة: بوستات بيضا بفقاعة حمرا، وبينهم بوستات حمرا كاملة.</li></ul></div>'
            f'<img class="edge" src="{f("mockups", "profile-preview.png")}" style="width:400px;height:711px;flex:none">'
            '</div>')

    # 12. print
    section('الطباعة',
            '<div class="g2">'
            f'<div><img class="edge" src="{f("print", "business-card-front.png")}" style="width:100%;display:block">'
            '<div class="cap"><b>الوجه</b> · الختم على الأبيض</div></div>'
            f'<div><img src="{f("print", "business-card-back.png")}" style="width:100%;display:block">'
            '<div class="cap"><b>الظهر</b> · العين على الأحمر</div></div></div>'
            '<p class="small" style="margin-top:10px">الكارت 3.5×2 إنش (89×51 ملم) بدقة 300dpi. '
            '<span class="ltr">@kadash</span> مثال، بدّله بحسابك.</p>'
            '<div class="g2" style="margin-top:18px">'
            f'<div><img src="{f("print", "business-cards-mockup.png")}" style="width:100%;display:block">'
            '<div class="cap"><b>الكارت</b> · الوجهين</div></div>'
            f'<div><img src="{f("print", "stickers-mockup.png")}" style="width:100%;display:block">'
            '<div class="cap"><b>ستيكرات</b> · مقصوصة بحافة بيضا</div></div></div>'
            '<h2>ملاحظات للطباعة</h2><ul><li>اطبع من ملفات SVG حتى تبقى الخطوط حادة بأي حجم.</li>'
            '<li>الأحمر لازم يطلع أحمر صافي، مو برتقالي ولا وردي: اطلب بروفة لون قبل الكمية.</li>'
            '<li>الستيكرات: قص على الحافة البيضا، مو على الشكل نفسه.</li></ul>')

    # 13. motion
    frames = []
    for k, t in enumerate((0.08, 0.25, 0.55, 0.9, 1.3, 2.9)):
        p = work('guide', f'sting_{k}.png')
        subprocess.run(['ffmpeg', '-v', 'error', '-y', '-ss', str(t), '-i', out('motion', 'kadash-logo-sting-1x1.mp4'),
                        '-vframes', '1', p], check=True)
        frames.append((p, t))
    fr = ''.join(f'<div><img class="edge" src="{file_url(p)}" style="width:100%;display:block">'
                 f'<div class="cap">{ar(f"{t:.1f}")} ث</div></div>' for p, t in frames)
    section('الشعار المتحرك',
            f'<div class="g3">{fr}</div>'
            '<ol style="margin-top:14px"><li>تنفخ الفقاعة الحمرا (لحد ٠٫٣ ث).</li>'
            '<li>ينكتب الاسم بترتيب الكتابة: كـ ثم د ثم ش (٠٫٣ إلى ١٫٢ ث)، مع صوت قلم رصاص.</li>'
            '<li>تنزل النقاط الثلاث مع ضربة حديد وجرسين (١٫٢ ث).</li>'
            '<li>يطلع الرذاذ وقوس الرصاص، والشعار يوقف ويغلي لحد ٣ ثواني.</li></ol>'
            '<p>نسخة 9:16 لنهاية الريل والستوري، ونسخة 1:1 للبوست. الصوت من نفس عالم موسيقى الريل (مقام حجاز).</p>')

    # 14. voice + files
    files = [('logo/', 'الشعار بكل نسخه، SVG وPNG'), ('icons/', 'الأيقونات بثلاث ألوان'),
             ('drawings/', 'رسوماتك، أبيض وأسود على شفاف'), ('templates/', 'بوستات، ستوري، هايلايت'),
             ('print/', 'الكارت والستيكرات'), ('mockups/', 'لوحة الهوية وشكل البروفايل'),
             ('motion/', 'الشعار المتحرك مع الصوت'), ('kadash-brand-guide.pdf', 'هذا الدليل')]
    ftr = ''.join(f'<tr><td class="ltr" style="text-align:right;width:220px">{a}</td><td>{b}</td></tr>' for a, b in files)
    section('الكلام والملفات',
            '<ul><li>قصير وواضح، بالعراقي، وبدون مبالغة.</li><li>قول شنو الرسمة وبأي مادة.</li>'
            '<li>الكابشن سطر أو سطرين. هاشتاكات قليلة، وبدون إيموجي.</li>'
            '<li>بالنص اكتب الاسم عادي: كدش. التوقيع على التصميم دائماً من ملفات الشعار.</li></ul>'
            '<h2>مثال</h2><div style="background:#F5D3CF;padding:16px 20px">'
            '<div class="note">شبّاك جديد · حبر على ورق</div>'
            '<p style="margin:6px 0 0">محجّر بقلوب، رسمته من بيت قديم. خط بخط، مثل ما ينطرق الحديد.</p></div>'
            f'<h2>الملفات</h2><table>{ftr}</table>'
            '<p class="small" style="margin-top:10px">الخطوط مجانية من Google Fonts: '
            '<span class="ltr">Readex Pro</span> و<span class="ltr">Playpen Sans Arabic</span>.</p>')

    html = ('<!doctype html><html dir="rtl" lang="ar"><head><meta charset="utf-8"><style>' + font_css() + GUIDE_CSS +
            '</style></head><body>' + ''.join(pages) + '</body></html>')
    write(work('guide', 'guide.html'), html)
    raster([dict(src=work('guide', 'guide.html'), out=out('kadash-brand-guide.pdf'), w=W, h=H, bg=True, pdf=True)])


# ---------------------------------------------------------------------------
# animated logo: the stamp drawn on twos (12 drawings/s), with sound
def sting_plan():
    plan = []
    pop = [0.10, 0.45, 1.08, 0.97]
    for k in range(36):
        bs = pop[k] if k < 4 else 1.0
        rv = min(1.0, max(0.0, (k - 3) / 10.0))
        nd = 0 if k < 14 else min(3, k - 13)
        sf = 0.0 if k < 16 else min(1.0, (k - 15) / 3.0)
        af = 0.0 if k < 17 else min(1.0, (k - 16) / 3.0)
        plan.append((bs, rv, nd, sf, af))
    return plan


def build_motion():
    """kadash-logo-sting-9x16.mp4 (end card for reels and stories) and -1x1.mp4 (feed posts)."""
    wav = work('sting', 'sting.wav')
    sting_audio(wav)
    for tag, W, H in (('9x16', 1080, 1920), ('1x1', 1080, 1080)):
        jobs = []
        for k, (bs, rv, nd, sf, af) in enumerate(sting_plan()):
            body, _ = stamp_parts(blob_scale=bs, reveal=rv, ndots=nd, spray_frac=sf, arc_frac=af, boil=100 + k,
                                  name_seed=300 + k, amp=1.5, uid=k)
            inner = (f'<rect width="{W}" height="{H}" fill="{WHITE}"/>'
                     f'<g transform="translate({(W - 1000) / 2:.0f} {(H - 1000) / 2:.0f})">{body}</g>')
            write(work('sting', tag, f'd_{k:03d}.svg'), svg_doc(W, H, inner))
            jobs.append(dict(src=work('sting', tag, f'd_{k:03d}.svg'), out=work('sting', tag, f'd_{k:03d}.png'),
                             w=W, h=H, bg=True))
        raster(jobs)
        subprocess.run(['ffmpeg', '-v', 'error', '-y', '-framerate', '12', '-i', work('sting', tag, 'd_%03d.png'),
                        '-i', wav, '-filter_complex', '[0:v]fps=24,format=yuv420p[v]', '-map', '[v]', '-map', '1:a',
                        '-c:v', 'libx264', '-preset', 'slow', '-crf', '18', '-profile:v', 'high', '-tag:v', 'avc1',
                        '-c:a', 'aac', '-b:a', '192k', '-ar', '48000', '-movflags', '+faststart', '-t', '3',
                        out('motion', f'kadash-logo-sting-{tag}.mp4')], check=True)


def sting_audio(path):
    """Blob pop, pencil writing the name, an iron hit on the dots."""
    sys.path.insert(0, os.path.join(HERE, '..', 'reel'))
    import make_audio as au
    SR = au.SR
    dur = 3.0
    dry, wet = au.Bus(int(dur * SR) + SR * 3), au.Bus(int(dur * SR) + SR * 3)
    d = 1 / 12.0
    dry.add(au.whoosh(0.22, 600, 6000, rise=True), 0.0, 0.18)
    dry.add(au.kick(0.5, 140, 45), 2 * d, 0.32)
    rng = np.random.default_rng(5)
    # pencil: four strokes (ك + rail, د, ش teeth, bowl + scroll) over drawings 4..13
    for t0, t1 in ((4 * d, 7.6 * d), (7.8 * d, 8.8 * d), (9.0 * d, 10.9 * d), (11.0 * d, 13.6 * d)):
        n = int((t1 - t0) * SR)
        x = au.bandpass(rng.standard_normal(n), 1800, 7000, 2)
        tt = np.linspace(0, 1, n)
        env = np.sin(np.pi * tt) ** 0.6 * (0.7 + 0.3 * np.abs(au.lowpass(rng.standard_normal(n), 25, 1)) * 4)
        dry.add(x * env / (np.abs(x).max() + 1e-9), t0, 0.30, -0.1)
    c = au.clang(415.0, 2.6)
    dry.add(c, 14 * d, 0.42, 0.1)
    wet.add(c, 14 * d, 0.30)
    dry.add(au.bass(au.NOTE['D2'], 1.2), 14 * d, 0.35)
    for j, f in enumerate((au.NOTE['A5'], au.NOTE['D5'])):
        b_ = au.bell(f, 1.6)
        dry.add(b_, (15 + j) * d, 0.10, -0.2 + 0.4 * j)
        wet.add(b_, (15 + j) * d, 0.12)
    for j in range(3):
        dry.add(au.tek(0.06, 1.3), (16 + j) * d, 0.08, 0.3)
    irL, irR = au.reverb_ir(1.4, 0.4)
    from scipy import signal
    n = int(dur * SR)
    L = dry.L[:n] + 0.9 * signal.fftconvolve(wet.L, irL)[:n]
    R = dry.R[:n] + 0.9 * signal.fftconvolve(wet.R, irR)[:n]
    x = np.stack([L, R], 1)
    fade = int(0.35 * SR)
    x[-fade:] *= np.linspace(1, 0, fade)[:, None]
    x = x / (np.abs(x).max() + 1e-9) * 1.3
    x = np.tanh(x) / np.tanh(1.3) * 0.89
    import wave
    with wave.open(path, 'wb') as w:
        w.setnchannels(2)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes((x * 32767).astype(np.int16).tobytes())


# ---------------------------------------------------------------------------
def main():
    global A
    ap = argparse.ArgumentParser()
    ap.add_argument('--fonts', required=True)
    ap.add_argument('--cache', required=True)
    ap.add_argument('--frames', required=True)
    ap.add_argument('--work', default=None)
    ap.add_argument('--only', default='logos,drawings,icons,templates,print,profile,board,launch,why,motion,promo,'
                                      'story,dm,idea,guide')
    A = ap.parse_args()
    tmp = None
    if not A.work:
        tmp = A.work = tempfile.mkdtemp(prefix='kadash-')
    steps = A.only.split(',')
    for name in ('logos', 'drawings', 'icons', 'templates', 'print', 'profile', 'board', 'launch', 'why', 'motion',
                 'promo', 'story', 'dm', 'idea', 'guide'):
        if name in steps:
            if name == 'templates' and not os.path.exists(work('photos', 'riso-06.png')):
                build_drawings()
            print('building', name, flush=True)
            globals()['build_' + name]()
    if tmp:
        shutil.rmtree(tmp, ignore_errors=True)


if __name__ == '__main__':
    main()
