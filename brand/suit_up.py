#!/usr/bin/env python3
"""Puts the person of a talking-head reel in a suit. Face, hat, hands, street and voice stay as filmed: only the
clothes (and the neck below the beard, for the shirt collar) are repainted, on the clip, before the reel is composited.

  seg    clothes / face / hands on every used frame (SCHP, ATR labels)
  text   the prompts, embedded once (umT5-XXL is 11 GB; the later steps only need prompts.pt)
  still  a few tries on one frame: pick one with --pick, it becomes ref.png, the suit every shot copies
  gen    each shot at 15 fps in a 480 x 656 window round the person (Wan2.1-VACE 1.3B, 4 steps with the rCM LoRA)
  clean  if need be: scratches off the painted cloth (--clean x:y:radius)
  apply  the windows in between (RIFE), laid over the clip with soft seams -> OUT/src (a leftover of a painted hand
         in a single frame goes with --touch frame:x:y:radius)
  matte  new mattes for the new frames (Robust Video Matting) -> OUT/alpha

Then the reel as usual, on the new work folder:  make_menu_reel.py --work OUT --tie ...

  python3 suit_up.py --reel make_menu_reel --work WORK --out OUT --models DIR --step seg,text
  python3 suit_up.py ... --step still --frame 188 [--pick 1]
  python3 suit_up.py ... --step gen --shots 0,1,2,3        # about 25 min a long shot on 4 cores with AMX
  python3 suit_up.py ... --step apply,matte

DIR holds: parsing_atr.onnx (Self-Correction-Human-Parsing, MIT), vace/ (Wan-AI/Wan2.1-VACE-1.3B-diffusers, Apache-2.0),
rcm.safetensors (the rCM LoRA for Wan2.1 1.3B, Apache-2.0), rife.pkl (RIFE 4.26, MIT), rvm_resnet50.torchscript (GPL-3.0).
All of them may be used for commercial work; the common SegFormer clothes models may not.
The clip, the frames and the reel show a person: they stay out of the repository.
"""
import argparse
import importlib
import math
import os
import shutil
import sys
import time

import cv2
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
w, h = 480, 656                                # the window the model paints
NECK = 4.15                                    # window width in head widths, on shots where the person walks

SUIT = ('a tailored dark charcoal grey wool business suit jacket with clearly visible notch lapels, '
        'a crisp white dress shirt with a neat collar and a solid bright red necktie')
LOOK = ('The single-breasted suit jacket is buttoned with one button, soft light shows the folds and the edges of the '
        'lapels, matte wool fabric. Realistic handheld phone video, sharp focus, detailed clothing.')
PROMPTS = dict(
    stand=f'A man in a black knit beanie wearing {SUIT}, stands in front of a dark metal gate at night, talking to the '
          f'camera and gesturing with his hands. {LOOK}',
    walk=f'A man in a black knit beanie wearing {SUIT} and matching suit trousers, walks slowly along a brick wall and a '
         f'dark metal gate at night, talking to the camera and gesturing with his hands. {LOOK}')
# noise levels of the four steps (rCM: tan of the TrigFlow angles 80, 1.5, 1.4, 1.0)
SIGMAS = [80 / 81, *(math.tan(a) / (1 + math.tan(a)) for a in (1.5, 1.4, 1.0)), 0.0]


# ---------------------------------------------------------------------------
# the clip: frames are numbered from 1, as in WORK/src
def rd(sub, i, flag=1, root=None):
    return cv2.imread(os.path.join(root or A.work, sub, f'{i:04d}.' + ('jpg' if sub == 'src' else 'png')), flag)


def shots():
    """Every second frame of each shot while the person is on screen; 4 n + 1 of them, as the model wants."""
    out = []
    for k, (a, n) in enumerate(T.CUTS):
        i0 = int(round((a - T.T0) * T.FPS)) + 1
        seen = [f for f in range(T.STARTS[k], T.STARTS[k + 1]) if T.head(f)[1] < T.H]
        m = (len(seen) + 1) // 2 + (len(seen) % 2 == 0)
        m = 4 * math.ceil((m - 1) / 4) + 1
        out.append(range(i0, i0 + 2 * m - 1, 2))
    return out


def ell(r):
    return cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (2 * r + 1, 2 * r + 1))


# ---------------------------------------------------------------------------
# what to repaint
def face(sg):
    """The face and neck: the largest patch with that label (a hand gets it too, sometimes)."""
    n, lab, st, _ = cv2.connectedComponentsWithStats((sg == 11).astype(np.uint8))
    return lab == 1 + int(np.argmax([st[k, 4] - 300 * max(0, st[k, 1] - 640) for k in range(1, n)]))


def chin(i):
    """(lowest row of the beard, bottom of the open collar, height of the face): going up from the collar the neck is
    bright, then the beard is dark."""
    im, f = rd('src', i), face(rd('seg', i, 0, A.out))
    ys = np.nonzero(f.sum(1) > 3)[0]
    yb, fh = ys.max(), ys.max() - ys.min()
    x = int(np.median(np.nonzero(f[yb - 6:yb + 1])[1]))
    g = cv2.GaussianBlur(cv2.cvtColor(im, cv2.COLOR_BGR2GRAY), (0, 0), 1.5).astype(float)
    tail = np.median(g[ys.min():yb + 1, max(0, x - 8):x + 9], 1)[-int(0.40 * fh):]
    k = int(np.argmin(tail[:int(0.85 * len(tail))]))
    neck = np.percentile(tail[k:], 85)
    return yb - len(tail) + 1 + k + int(np.argmax(tail[k:] > tail[k] + 0.45 * (neck - tail[k]))), yb, fh


CHIN, PARTS, HANDS = {}, {}, {}


def chins(idx):
    """The beard line of a run of frames, smoothed in time."""
    from scipy.ndimage import gaussian_filter1d, median_filter
    q = np.array([chin(i) for i in idx], float)
    r = gaussian_filter1d(median_filter((q[:, 1] - q[:, 0]) / q[:, 2], 9, mode='nearest'), 2.0, mode='nearest')
    for i, k, v in zip(idx, r, q):
        CHIN[i] = v[1] - k * v[2], v[1], v[2]


def repaint(i, grow=16):
    """1 where the clip is repainted: the clothes, grown over the street, never over head and hands."""
    if i in PARTS:
        return PARTS[i]
    im, sg, al = cv2.GaussianBlur(rd('src', i), (0, 0), 1.2).astype(np.float32), rd('seg', i, 0, A.out), rd('alpha', i, 0)
    f = face(sg)
    neck = f & (np.arange(sg.shape[0])[:, None] > CHIN[i][0] + 3)
    top = np.isin(sg, (1, 2, 3)) | f                         # hat, hair and face, in one piece
    n, lab = cv2.connectedComponents(cv2.dilate(top.astype(np.uint8), ell(3)))
    head = top & (lab == np.bincount(lab[f]).argmax()) & ~neck & (al > 40)
    # hands: the labels say where, their warm colour how far (skin 0.22 and up, dark clothes below 0.10)
    hand = np.isin(sg, (14, 15)) | (sg == 11) & ~f
    b, _, r = cv2.split(im)
    warm = (r - b > 0.16 * r) & (r > 45) & (al > 40) & ~neck & (cv2.dilate(head.astype(np.uint8), ell(2)) == 0)
    full = cv2.GaussianBlur(cv2.dilate(r * warm, ell(8)), (0, 0), 4)
    warm &= r > 0.45 * full
    n, lab = cv2.connectedComponents(cv2.morphologyEx(warm.astype(np.uint8), cv2.MORPH_OPEN, ell(1)))
    hits = np.bincount(lab[hand], minlength=n)
    hits[0] = 0
    hand = cv2.morphologyEx((hits > 40)[lab].astype(np.uint8), cv2.MORPH_CLOSE, ell(2))
    HANDS[i] = hand, (head | neck).astype(np.uint8)
    # clothes: labelled, or on the person and nothing else (a sleeve the labels have missed)
    lost = np.isin(sg, (0, 1, 2, 3, 11, 14, 15)) & (al > 120) & (cv2.dilate(head.astype(np.uint8), ell(50)) == 0)
    cloth = np.isin(sg, (4, 5, 6, 7, 8, 16, 17)) & (al > 60) | neck | lost & (cv2.dilate(hand, ell(3)) == 0)
    m = cv2.dilate(cv2.morphologyEx(cloth.astype(np.uint8), cv2.MORPH_OPEN, ell(2)), ell(grow))
    keep = cv2.morphologyEx(head.astype(np.uint8), cv2.MORPH_OPEN, ell(1)) | hand
    PARTS[i] = m & ~cv2.dilate(keep, ell(1)) & 1
    return PARTS[i]


# ---------------------------------------------------------------------------
# the window
WIN = {}


def windows(idx):
    """(x0, y0, width) per frame: room for the arms, and down to the last row of the clip the reel's camera shows.
    It follows the person while they walk up, and stands still when they stand close."""
    from scipy.ndimage import gaussian_filter1d, maximum_filter1d, median_filter
    run = np.arange(idx[0], idx[-1] + 1)
    hw = []
    for i in run:
        r = (rd('seg', i, 0, A.out) == 1)[:760].sum(1)
        hw.append(np.percentile(r[r > 10], 90))
    hw = gaussian_filter1d(median_filter(np.array(hw, float), 9, mode='nearest'), 12, mode='nearest')
    cx, top = (gaussian_filter1d(q[run[0] - 1:run[-1]], 8, mode='nearest') for q in (T.CX, T.TOP))
    seen = {}
    for f in range(T.NF):
        i, (s, _, ty) = T.src_index(f) + 1, T.camera(f)
        if run[0] <= i <= run[-1]:
            seen[i] = max(seen.get(i, 0), (T.H - ty) / s)
    low = np.interp(run, sorted(seen), [seen[i] for i in sorted(seen)]) + 12
    low = np.minimum(gaussian_filter1d(maximum_filter1d(low, 17, mode='nearest'), 5, mode='nearest'), 1280)
    cw = np.maximum(NECK * hw, (low - top) / (h / w - 0.045))
    cw = np.clip(gaussian_filter1d(maximum_filter1d(cw, 17, mode='nearest'), 8, mode='nearest'), 520, 720)
    if hw.mean() > 160:
        cw[:], low[:], top[:] = 720, low.max(), top.mean()
    x0 = np.clip(cx - cw / 2, 0, 720 - cw)
    y0 = np.clip(np.maximum(top - 0.045 * cw, low - h * cw / w), 0, 1280 - h * cw / w)
    WIN.update({int(i): (float(x), float(y), float(c)) for i, x, y, c in zip(run, x0, y0, cw)})


def wmat(i, k=1.0):
    """2 x 3: pixel of a window drawn k times larger -> clip pixel, both at their centres."""
    x0, y0, cw = WIN[i]
    s = cw / w / k
    return np.array([[s, 0, x0 + s / 2 - 0.5], [0, s, y0 + s / 2 - 0.5]])


def crop(im, i):
    s = WIN[i][2] / w
    if s > 1.05:
        im = cv2.GaussianBlur(im, (0, 0), 0.42 * (s - 0.6))
    return cv2.warpAffine(im, wmat(i), (w, h), flags=cv2.INTER_CUBIC | cv2.WARP_INVERSE_MAP, borderMode=cv2.BORDER_REPLICATE)


def far(m):
    """Distance of every pixel to the nearest one of m."""
    return cv2.distanceTransform(1 - m.astype(np.uint8), cv2.DIST_L2, 5) if m.any() else np.full(m.shape, 1e4, np.float32)


def blur(x, k):
    """Gaussian blur; the wide ones at a quarter of the size."""
    if k < 8:
        return cv2.GaussianBlur(x, (0, 0), k)
    q = cv2.GaussianBlur(cv2.resize(x, None, fx=0.25, fy=0.25, interpolation=cv2.INTER_AREA), (0, 0), k / 4)
    return cv2.resize(q, x.shape[1::-1], interpolation=cv2.INTER_CUBIC)


def spread(im, src, sizes=(40, 14, 5, 2)):
    """The colours of the pixels in src, carried smoothly over the rest: the nearest ones count most."""
    out = None
    for k in sizes:
        q = np.maximum(blur(src.astype(np.float32), k), 0)[..., None]
        v = blur(im * src[..., None].astype(np.float32), k) / np.maximum(q, 1e-4)
        t = np.clip(q * 8, 0, 1)
        out = v if out is None else out * (1 - t) + v * t
    return out


def lay(i, win, reach=5, soft=2.2):
    """The repainted window over the clip frame; the street sets the colours. At the face the seam runs a little inside
    the skin, so nothing of the old collar is left. The hands are the filmed ones up to their edge. Of the painted hands
    only the wrist stays, between hand and cuff: the rest lags behind a fast hand, or is a finger too many, and is
    covered with what is around it."""
    im, m = rd('src', i).astype(np.float32), repaint(i)
    hand, skin = HANDS[i]
    B = wmat(i, win.shape[1] / w)
    g = cv2.warpAffine(win.astype(np.float32), B, (720, 1280), flags=cv2.INTER_CUBIC, borderMode=cv2.BORDER_REPLICATE)
    inside = cv2.warpAffine(np.ones(win.shape[:2], np.float32), B, (720, 1280), flags=cv2.INTER_LINEAR)
    q = ((cv2.dilate(m, ell(6)) == 0) & (inside > 0.99)).astype(np.float32)
    d = blur((im - g) * q[..., None], 40) / np.maximum(blur(q, 40), 0.02)[..., None]
    g = np.clip(g + np.clip(d, -12, 12), 0, 255)

    rim = 1.0
    if hand.any():
        b, n, r = cv2.split(cv2.GaussianBlur(g, (0, 0), 1.0))
        dh, al = far(hand), rd('alpha', i, 0).astype(np.float32)
        body = cv2.erode((al > 120).astype(np.uint8), ell(2)) > 0
        _, lab, st, _ = cv2.connectedComponentsWithStats(cv2.morphologyEx(((r - n > 0.6 * r) & (r > 60) & body).astype(np.uint8), cv2.MORPH_OPEN, ell(3)))
        tie = ((lab > 0) & (st[lab, 4] > 0.08 * st[1:, 4].max(initial=0))).astype(np.uint8)
        whole = np.zeros_like(tie)                                                               # with what a hand hides of it
        if tie.any():
            cv2.fillConvexPoly(whole, cv2.convexHull(cv2.findNonZero(tie)), 1)
        white = ((np.minimum(b, r) > 105) & (r - b < 0.06 * r) & (m > 0) & body).astype(np.uint8)
        _, lab, st, _ = cv2.connectedComponentsWithStats(cv2.morphologyEx(white, cv2.MORPH_OPEN, ell(1)))
        shirt = np.isin(lab, np.setdiff1d(np.unique(lab[far(tie) < 14]), [0]))
        cuff = (lab > 0) & ~shirt & (dh < 60) & (st[lab, 4] > 80)
        # skin the model has painted: what joins hand and cuff is the wrist, the rest goes. (r - g) / r: skin 0.18 to 0.48,
        # yellow brick 0.02 to 0.13, tie 0.6 and up
        own = (r - n > 0.17 * r) & (r - n < 0.5 * r) & (r - b > 0.16 * r) & (n - b < 0.15 * r) & (r > 45) & (hand == 0)
        pink = (far(tie) <= 4) & (far(shirt) <= 6)                                              # red runs into white there
        own &= ~pink & (far(skin) > 12) & (dh < 90) & (cv2.GaussianBlur(np.abs(g - im).max(2), (0, 0), 2) > 18)
        own = cv2.morphologyEx(own.astype(np.uint8), cv2.MORPH_OPEN, ell(1))
        _, lab, st, _ = cv2.connectedComponentsWithStats(own)
        own *= np.isin(lab, np.unique(lab[dh < 14])) | (st[lab, 4] > 700)                        # not a button
        dc = far(cuff)
        wrist = cv2.morphologyEx(own * (dc + dh < (dc + dh).min() + 48).astype(np.uint8), cv2.MORPH_OPEN, ell(2))
        _, lab = cv2.connectedComponents(wrist)
        wrist *= np.isin(lab, np.intersect1d(np.unique(lab[dh < 6]), np.unique(lab[dc < 6]))).astype(np.uint8)
        rest = own * (1 - wrist)
        do = far(rest)
        off = (do < 6) | (far(cv2.morphologyEx(rest, cv2.MORPH_OPEN, ell(4))) < 13) | (dh < 5)     # a moving hand has a wide edge
        off &= ~((tie > 0) & (np.minimum(do, dh) > 5))
        spot = np.zeros_like(hand)
        for x, y, q in (t[1:] for t in A.touch if t[0] == i):
            cv2.circle(spot, (x, y), q, 1, -1)
        off = (off & (far(wrist) > 1.5) & ~shirt & ~pink & ~(cuff & (dh > 3)) | (spot > 0)) & (hand == 0)
        cloth = (far(own | hand) > 13) & ~cuff & ~shirt & (far(tie) > 5) & (far(spot) > 3) & (inside > 0.99)
        fill = spread(g, cloth)
        if tie.any():
            e = cv2.GaussianBlur(whole.astype(np.float32), (0, 0), 1.2)[..., None]
            fill = fill * (1 - e) + spread(g, (far(1 - tie) > 3) & (np.minimum(do, dh) > 8)) * e
        street = np.clip(1 - al / 60, 0, 1)[..., None]
        e = cv2.GaussianBlur(off.astype(np.float32), (0, 0), 2)[..., None]
        g = g * (1 - e) + (fill * (1 - street) + im * street) * e
        # the filmed hand keeps its own soft edge: what shines through it becomes the new cloth instead of the old
        dn, sizes = far(1 - hand), (14, 5, 2)
        old, flesh = spread(im, (dh > 7) & (dh < 22), sizes), spread(im, dn > 4, sizes)
        t = np.clip(((im - old) * (flesh - old)).sum(2) / np.maximum(((flesh - old) ** 2).sum(2), 400), 0, 1)
        t = 1 - (1 - t) * np.clip(2 - dn / 4, 0, 1)
        film = im + (1 - t)[..., None] * (g - old)
        # where skin runs into skin there is no edge
        e = cv2.GaussianBlur(((far(wrist) < 9) & (dh < 7) & (dn < 7)).astype(np.float32), (0, 0), 2)[..., None]
        flesh = spread(np.where(hand[..., None] > 0, im, g), ((dn > 7) | (wrist > 0) & (dh > 5)) & (far(wrist) < 30))
        film, g = film * (1 - e) + flesh * e, g * (1 - e) + flesh * e
        im = np.where((dh < 9)[..., None], film, im)
        rim = cv2.GaussianBlur(np.clip(dh / 6, 0, 1), (0, 0), 1)

    a = cv2.GaussianBlur(cv2.dilate(m, ell(reach)).astype(np.float32), (0, 0), soft)
    a = np.clip(np.minimum(a, rim) * cv2.GaussianBlur(inside, (0, 0), 3) ** 2, 0, 1)[..., None]
    return (im * (1 - a) + g * a).round().clip(0, 255).astype(np.uint8)


# ---------------------------------------------------------------------------
# models
def seg():
    import onnxruntime as ort
    net = ort.InferenceSession(os.path.join(A.models, 'parsing_atr.onnx'), providers=['CPUExecutionProvider'])
    mean, std, n = np.float32([0.406, 0.456, 0.485]), np.float32([0.225, 0.224, 0.229]), 512
    os.makedirs(os.path.join(A.out, 'seg'), exist_ok=True)
    for i in sorted({i for s in SHOTS for i in range(s[0], s[-1] + 1)}):
        im = rd('src', i)
        x, y, bw, bh = cv2.boundingRect((rd('alpha', i, 0) > 100).astype(np.uint8))
        k = n / (1.08 * max(bw, bh))
        M = np.array([[k, 0, n / 2 - k * (x + bw / 2)], [0, k, n / 2 - k * (y + bh / 2)]])
        q = cv2.warpAffine(cv2.GaussianBlur(im, (0, 0), 0.45 / k), M, (n, n), flags=cv2.INTER_LINEAR)
        z = net.run(None, {net.get_inputs()[0].name: ((q / np.float32(255) - mean) / std).transpose(2, 0, 1)[None]})[1][0]
        z = cv2.resize(z.transpose(1, 2, 0), (n, n), interpolation=cv2.INTER_LINEAR)
        z = cv2.warpAffine(z, M, im.shape[1::-1], flags=cv2.INTER_LINEAR | cv2.WARP_INVERSE_MAP, borderMode=cv2.BORDER_REPLICATE)
        cv2.imwrite(os.path.join(A.out, 'seg', f'{i:04d}.png'), z.argmax(2).astype(np.uint8))


def text():
    import torch
    from transformers import AutoTokenizer, UMT5EncoderModel
    d = os.path.join(A.models, 'vace')
    tok = AutoTokenizer.from_pretrained(d + '/tokenizer')
    m = UMT5EncoderModel.from_pretrained(d + '/text_encoder', dtype=torch.bfloat16, low_cpu_mem_usage=True).eval()
    m.encoder.embed_tokens.weight = m.shared.weight
    out = {}
    for k, p in PROMPTS.items():
        q = tok(p, return_tensors='pt', max_length=512, truncation=True)
        with torch.no_grad():
            e = m(q.input_ids, attention_mask=q.attention_mask).last_hidden_state[0].float()
        out[k] = torch.zeros(512, e.shape[1])
        out[k][:len(e)] = e
    torch.save(out, os.path.join(A.out, 'prompts.pt'))


NAMES = [('time_embedding.0', 'condition_embedder.time_embedder.linear_1'), ('time_embedding.2', 'condition_embedder.time_embedder.linear_2'),
         ('text_embedding.0', 'condition_embedder.text_embedder.linear_1'), ('text_embedding.2', 'condition_embedder.text_embedder.linear_2'),
         ('time_projection.1', 'condition_embedder.time_proj'), ('head.head', 'proj_out'), ('ffn.0', 'ffn.net.0.proj'), ('ffn.2', 'ffn.net.2'),
         ('.norm3', '.norm2'), ('self_attn.', 'attn1.'), ('cross_attn.', 'attn2.')]


class Painter:
    """Wan2.1-VACE 1.3B in bfloat16 with the few-step LoRA merged in, and its VAE."""

    def __init__(self):
        import torch
        from diffusers import AutoencoderKLWan, WanVACETransformer3DModel
        from safetensors.torch import load_file
        self.t, d = torch, os.path.join(A.models, 'vace')
        self.vae = AutoencoderKLWan.from_pretrained(d + '/vae', torch_dtype=torch.bfloat16).eval()
        self.mu = torch.tensor(self.vae.config.latents_mean).view(1, -1, 1, 1, 1)
        self.sd = torch.tensor(self.vae.config.latents_std).view(1, -1, 1, 1, 1)
        self.net = WanVACETransformer3DModel.from_pretrained(d + '/transformer', torch_dtype=torch.bfloat16, low_cpu_mem_usage=True).eval()
        self.text = torch.load(os.path.join(A.out, 'prompts.pt'))
        lora, par = load_file(os.path.join(A.models, 'rcm.safetensors')), dict(self.net.named_parameters())
        for base in {k.split('.lora_')[0].split('.diff')[0].split('.alpha')[0] for k in lora}:
            n = base.replace('diffusion_model.', '')
            for a, b in NAMES:
                n = n.replace(a, b)
            p = n.split('.')
            if len(p) > 1 and p[-2] in ('attn1', 'attn2'):
                p[-1] = dict(q='to_q', k='to_k', v='to_v', o='to_out.0').get(p[-1], p[-1])
            n, up = '.'.join(p), lora.get(base + '.lora_up.weight')
            add = {}
            if up is not None:
                dn = lora[base + '.lora_down.weight']
                add['weight'] = up.float().flatten(1) @ dn.float().flatten(1) * float(lora.get(base + '.alpha', dn.shape[0])) / dn.shape[0]
            if base + '.diff' in lora:
                add['weight'] = lora[base + '.diff'].float()
            if base + '.diff_b' in lora:
                add['bias'] = lora[base + '.diff_b'].float()
            for k, v in add.items():
                q = par[f'{n}.{k}']
                q.data = (q.data.float() + v.view_as(q)).to(q.dtype)

    def pics(self, x):
        return self.t.from_numpy(np.stack(x)[..., ::-1].copy()).permute(3, 0, 1, 2)[None].float() / 127.5 - 1

    def encode(self, x):
        with self.t.no_grad():
            return (self.vae.encode(x.to(self.t.bfloat16)).latent_dist.mode().float() - self.mu) / self.sd

    def paint(self, frames, masks, prompt, seed, ref=None):
        """Windows (BGR) and what to repaint on them -> the repainted windows."""
        t, n, f = self.t, len(frames), (len(frames) + 3) // 4
        x, k = self.pics(frames), t.from_numpy(np.stack(masks))[None, None].float()
        none = self.encode(t.zeros(1, 3, min(n, 9), h, w))     # the repainted part is shown as an empty clip
        none = t.cat([none[:, :, :f]] + [none[:, :, -1:]] * max(0, f - none.shape[2]), 2)
        c = t.cat([self.encode(x * (1 - k)), none], 1)
        m = k[0, 0].view(n, h // 8, 8, w // 8, 8).permute(2, 4, 0, 1, 3).flatten(0, 1)[None]
        m = t.nn.functional.interpolate(m, size=(f, h // 8, w // 8), mode='nearest-exact')
        if ref is not None:                                     # the reference picture goes in front
            r = self.encode(self.pics([ref]))
            c, m = t.cat([t.cat([r, t.zeros_like(r)], 1), c], 2), t.cat([t.zeros_like(m[:, :, :1]), m], 2)
        c = t.cat([c, m], 1).to(t.bfloat16)
        g = t.Generator().manual_seed(seed)
        z = t.randn(1, 16, *c.shape[2:], generator=g) * SIGMAS[0]
        for a, b in zip(SIGMAS[:-1], SIGMAS[1:]):
            with t.no_grad():
                v = self.net(hidden_states=z.to(t.bfloat16), timestep=t.tensor([a * 1000.0]), control_hidden_states=c,
                             encoder_hidden_states=self.text[prompt][None].to(t.bfloat16), return_dict=False)[0].float()
            z = (1 - b) * (z - a * v) + b * t.randn(z.shape, generator=g)
            say(f'step {a:.3f}')
        with t.no_grad():
            y = self.vae.decode((z[:, :, ref is not None:] * self.sd + self.mu).to(t.bfloat16)).sample.float()
        return ((y[0].permute(1, 2, 3, 0).numpy()[..., ::-1] + 1) * 127.5).round().clip(0, 255).astype(np.uint8)


def look(idx):
    """Windows and repaint maps of these frames."""
    return [crop(rd('src', i), i) for i in idx], [crop(repaint(i).astype(np.float32), i) > 0.5 for i in idx]


def ready(s):
    run = list(range(s[0], s[-1] + 1))
    chins(run)
    windows(run)


def specks(im):
    """Takes light scratches off the dark cloth, inside the --clean circles only (buttons are light too)."""
    for x, y, r in A.clean:
        g = cv2.cvtColor(im, cv2.COLOR_BGR2GRAY)
        cloth = cv2.morphologyEx(g, cv2.MORPH_OPEN, ell(7))
        m = (g.astype(int) - cloth > 9) & (cv2.erode(cloth, ell(1)) < 48)
        m = cv2.dilate(m * cv2.circle(np.zeros_like(g), (x, y), r, 1, -1), ell(2))
        im = cv2.inpaint(im, m, 5, cv2.INPAINT_TELEA)
    return im


def still():
    """--tries on one frame side by side in still.png, seeds from --seed on; --pick N turns the Nth into ref.png."""
    i = A.frame
    ready(next(s for s in SHOTS if s[0] <= i <= s[-1]))
    p = os.path.join(A.out, 'still.png')
    if A.pick is None:
        fr, mk = look([i])
        pt = Painter()
        cv2.imwrite(p, np.hstack([pt.paint(fr, mk, 'stand', A.seed + s)[0] for s in range(A.tries)]))
        return
    f = lay(i, cv2.imread(p)[:, w * A.pick:w * (A.pick + 1)])
    al = rvm([f] * 6)[-1]
    a = np.clip(crop(al, i), 0, 1) * cv2.GaussianBlur((crop(repaint(i).astype(np.float32), i) > 0.5).astype(np.float32), (0, 0), 1)
    r = (crop(f, i) * a[..., None] + 255 * (1 - a[..., None])).clip(0, 255).astype(np.uint8)
    cv2.imwrite(os.path.join(A.out, 'ref.png'), specks(r))


def gen():
    pt = Painter()
    ref = cv2.imread(os.path.join(A.out, 'ref.png'))
    for k in A.shots:
        s = SHOTS[k]
        ready(s)
        d = os.path.join(A.out, 'gen', str(k))
        os.makedirs(d, exist_ok=True)
        walk = WIN[s[0]][2] < 720
        for i, q in zip(s, pt.paint(*look(s), 'walk' if walk else 'stand', A.seed, ref)):
            cv2.imwrite(os.path.join(d, f'{i:04d}.png'), q)
        np.save(os.path.join(d, 'win.npy'), [(i, *WIN[i]) for i in range(s[0], s[-1] + 1)])
        say(f'shot {k} painted')


def clean():
    """The same scratches on painted shots."""
    for k in A.shots:
        d = os.path.join(A.out, 'gen', str(k))
        for f in sorted(os.listdir(d)):
            if f.endswith('.png'):
                cv2.imwrite(os.path.join(d, f), specks(cv2.imread(os.path.join(d, f))))


def apply():
    import torch
    from rife import load
    net = load(os.path.join(A.models, 'rife.pkl'))

    def ten(im):
        x = torch.from_numpy(im[:, :, ::-1].copy()).permute(2, 0, 1)[None].float() / 255
        return torch.nn.functional.pad(x, (0, -w % 64, 0, -h % 64), mode='replicate')
    for d in ('src', 'alpha'):                      # the rest of the reel's work folder comes along as it is
        os.makedirs(os.path.join(A.out, d), exist_ok=True)
        for f in set(os.listdir(os.path.join(A.work, d))) - set(os.listdir(os.path.join(A.out, d))):
            shutil.copy(os.path.join(A.work, d, f), os.path.join(A.out, d))
    for f in ('track.npz', 'voice.wav'):
        shutil.copy(os.path.join(A.work, f), A.out)
    for k in A.shots:
        s = SHOTS[k]
        ready(s)
        WIN.update({int(i): tuple(q) for i, *q in np.load(os.path.join(A.out, 'gen', str(k), 'win.npy'))})
        win = {i: cv2.imread(os.path.join(A.out, 'gen', str(k), f'{i:04d}.png')) for i in s}
        for i in s[:-1]:
            with torch.no_grad(), torch.autocast('cpu', dtype=torch.bfloat16):
                q = net(ten(win[i]), ten(win[i + 2]))[2]
            win[i + 1] = (q[0, :, :h, :w].float().clamp(0, 1).permute(1, 2, 0).numpy()[:, :, ::-1] * 255).round().astype(np.uint8)
        for i in A.only or win:
            if i in win:
                cv2.imwrite(os.path.join(A.out, 'src', f'{i:04d}.jpg'), lay(i, win[i]), [cv2.IMWRITE_JPEG_QUALITY, 98])
        say(f'shot {k} laid over')


def rvm(frames):
    """Mattes of a run of frames; the start is run backwards first, to settle the memory."""
    import torch
    m = torch.jit.load(os.path.join(A.models, 'rvm_resnet50.torchscript'), map_location='cpu').eval()
    rec, out = [None] * 4, []
    with torch.no_grad():
        for im in frames[6:0:-1] + frames:
            _, a, *rec = m(torch.from_numpy(im[:, :, ::-1].copy()).permute(2, 0, 1)[None].float() / 255, *rec, 0.4)
            out.append(a[0, 0].numpy())
    return out[-len(frames):]


def matte():
    for k in A.shots:
        idx = range(SHOTS[k][0], SHOTS[k][-1] + 1)
        for i, a in zip(idx, rvm([rd('src', i, root=A.out) for i in idx])):
            cv2.imwrite(os.path.join(A.out, 'alpha', f'{i:04d}.png'), (a * 255).round().astype(np.uint8))


T0 = time.time()


def say(x):
    print(f'[{time.time() - T0:7.1f}s] {x}', flush=True)


def main():
    global A, T, SHOTS
    ap = argparse.ArgumentParser()
    ap.add_argument('--reel', default='make_menu_reel', help='the reel script the clip belongs to')
    ap.add_argument('--work', required=True, help="the reel's work folder (src/, alpha/, track.npz)")
    ap.add_argument('--out', required=True, help='a new work folder for the reel')
    ap.add_argument('--models', required=True)
    ap.add_argument('--step', required=True)
    ap.add_argument('--shots', type=lambda s: [int(x) for x in s.split(',')])
    ap.add_argument('--frame', type=int, default=188)
    ap.add_argument('--tries', type=int, default=3)
    ap.add_argument('--pick', type=int)
    ap.add_argument('--clean', type=lambda s: [[int(v) for v in q.split(':')] for q in s.split(',')], default=[],
                    help='with --pick or --step clean: scratches to take off, x:y:radius,... in window pixels')
    ap.add_argument('--touch', type=lambda s: [[int(v) for v in q.split(':')] for q in s.split(',')], default=[],
                    help='apply: leftovers of a painted hand to rub out, clip frame:x:y:radius,...')
    ap.add_argument('--only', type=lambda s: [int(x) for x in s.split(',')], help='apply: only these clip frames')
    ap.add_argument('--seed', type=int, default=1)
    A = ap.parse_args()
    T = importlib.import_module(A.reel)
    T = getattr(T, 'T', T)
    T.A = A
    T.setup()
    SHOTS = shots()
    A.shots = list(range(len(SHOTS))) if A.shots is None else A.shots
    os.makedirs(A.out, exist_ok=True)
    for s in A.step.split(','):
        globals()[s]()


if __name__ == '__main__':
    main()
