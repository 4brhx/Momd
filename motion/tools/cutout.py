"""Cut product logos out of the store's light-gray product tiles.

The store images are opaque, with the logo on a flat ~#F8F8F8 tile.  We remove
only the background that is *connected to the image border* (so white areas
inside a logo survive), soften the edge, decontaminate edge colours and trim.

usage: python3 -I cutout.py <src_dir> <dst_dir> [name ...]
"""
import sys, os, glob
import numpy as np
from PIL import Image, ImageFilter


def flood_from_border(cand):
    """Boolean mask of `cand` pixels connected to the border (4-neighbour)."""
    h, w = cand.shape
    seen = np.zeros_like(cand)
    stack = []
    for x in range(w):
        for y in (0, h - 1):
            if cand[y, x] and not seen[y, x]:
                seen[y, x] = True; stack.append((y, x))
    for y in range(h):
        for x in (0, w - 1):
            if cand[y, x] and not seen[y, x]:
                seen[y, x] = True; stack.append((y, x))
    # scanline-ish iterative fill
    while stack:
        y, x = stack.pop()
        for ny, nx in ((y - 1, x), (y + 1, x), (y, x - 1), (y, x + 1)):
            if 0 <= ny < h and 0 <= nx < w and cand[ny, nx] and not seen[ny, nx]:
                seen[ny, nx] = True
                stack.append((ny, nx))
    return seen


def cut(path, out_path, tol_hard=10.0, tol_soft=34.0, max_side=900, choke=1):
    im = Image.open(path).convert("RGB")
    if max(im.size) > max_side:
        im.thumbnail((max_side, max_side), Image.LANCZOS)
    a = np.asarray(im).astype(np.float32)
    h, w, _ = a.shape
    corners = np.concatenate([a[:6, :6].reshape(-1, 3), a[:6, -6:].reshape(-1, 3),
                              a[-6:, :6].reshape(-1, 3), a[-6:, -6:].reshape(-1, 3)])
    bg = np.median(corners, axis=0)
    dist = np.sqrt(((a - bg) ** 2).sum(-1))
    # background region = near-bg pixels connected to the border
    region = flood_from_border(dist < tol_soft)
    core = region & (dist < tol_hard)
    # alpha: 0 in confident bg, ramps with colour distance inside the soft band
    alpha = np.ones((h, w), np.float32)
    band = region & ~core
    alpha[core] = 0.0
    alpha[band] = np.clip((dist[band] - tol_hard) / (tol_soft - tol_hard), 0, 1)
    # tiny blur to kill stair-steps, but never make the solid logo transparent
    alpha[~region] = 1.0
    # choke the edge ~1px: JPEG ringing leaves light fringe pixels that read as
    # a white halo on dark backgrounds.  Erode, then soften slightly.
    al = Image.fromarray((alpha * 255).astype(np.uint8))
    for _ in range(choke):
        al = al.filter(ImageFilter.MinFilter(3))
    al = al.filter(ImageFilter.GaussianBlur(0.7))
    alpha = np.asarray(al).astype(np.float32) / 255.0
    # colour decontamination: C = (I - (1-a) * BG) / a
    a3 = alpha[..., None]
    fg = np.where(a3 > 0.02, (a - (1 - a3) * bg) / np.maximum(a3, 0.02), a)
    fg = np.clip(fg, 0, 255)
    rgba = np.dstack([fg, alpha * 255]).astype(np.uint8)
    out = Image.fromarray(rgba, "RGBA")
    bbox = out.getchannel("A").point(lambda v: 255 if v > 8 else 0).getbbox()
    if bbox:
        pad = 6
        bbox = (max(0, bbox[0] - pad), max(0, bbox[1] - pad), min(w, bbox[2] + pad), min(h, bbox[3] + pad))
        out = out.crop(bbox)
    out.save(out_path, optimize=True)
    return out.size, tuple(int(v) for v in bg)


if __name__ == "__main__":
    src, dst = sys.argv[1], sys.argv[2]
    names = sys.argv[3:]
    os.makedirs(dst, exist_ok=True)
    files = [os.path.join(src, n + ".png") for n in names] if names else sorted(glob.glob(os.path.join(src, "*.png")))
    for f in files:
        name = os.path.splitext(os.path.basename(f))[0]
        size, bg = cut(f, os.path.join(dst, name + ".png"))
        print(f"{name:28s} -> {size} bg={bg}")
