#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Build every asset of the كدش identity: logos, icons, social templates, print
mock-ups, a brand board and the animated logo (with sound).

usage:
  python3 build.py --fonts FONT_DIR --cache REEL_CACHE --frames REEL_FRAMES [--work DIR] [--only a,b]
    FONT_DIR     ReadexPro-400/600/700.ttf and PlaypenSansArabic-700.ttf (Google Fonts, OFL)
    REEL_CACHE   the reel's cache (card_XX.npz, poster_XX_V.png), see ../reel/make_reel.py --cache
    REEL_FRAMES  the reel's drawings (u_000.png ...) used in the profile preview
    --only       any of: logos, drawings, icons, templates, print, profile, board, motion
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
from kadash import (BLACK, ICON_NAMES, PINK, RED, WHITE, Blob, NameArt, avatar, dots_svg, icon_svg, lockup,  # noqa: E402
                    make_harm, path_d, pencil_arc, spray, stamp, stamp_parts, star_polygon, svg_doc, symbol,
                    wobble, wordmark)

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
    ap.add_argument('--only', default='logos,drawings,icons,templates,print,profile,board,motion')
    A = ap.parse_args()
    tmp = None
    if not A.work:
        tmp = A.work = tempfile.mkdtemp(prefix='kadash-')
    steps = A.only.split(',')
    for name in ('logos', 'drawings', 'icons', 'templates', 'print', 'profile', 'board', 'motion'):
        if name in steps:
            if name == 'templates' and not os.path.exists(work('photos', 'riso-06.png')):
                build_drawings()
            print('building', name, flush=True)
            globals()['build_' + name]()
    if tmp:
        shutil.rmtree(tmp, ignore_errors=True)


if __name__ == '__main__':
    main()
