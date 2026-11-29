"""Tileable film-grain texture (monochrome speckles with low alpha)."""
import sys
import numpy as np
from PIL import Image
rng = np.random.default_rng(7)
n = 256
v = rng.normal(0, 1, (n, n))
light = (v > 0)
a = np.clip(np.abs(v) * 22, 0, 60).astype(np.uint8)
rgb = np.where(light[..., None], 255, 0).astype(np.uint8).repeat(3, axis=2)
Image.fromarray(np.dstack([rgb, a]), "RGBA").save(sys.argv[1])
