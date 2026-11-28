"""Procedural tileable textures for the raster hall: bricks, stone, planks, paving, crate.

    python src/tools/gen_textures.py 64 examples/assets/tex64

Needs numpy and Pillow.
"""
import os
import sys

import numpy as np
from PIL import Image

N = int(sys.argv[1])
OUT = sys.argv[2]
os.makedirs(OUT, exist_ok=True)
rng = np.random.default_rng(7)


def noise(n, octaves=5, seed=0):
    """Tileable value noise in 0..1."""
    r = np.random.default_rng(seed)
    out = np.zeros((n, n))
    amp, total = 1.0, 0.0
    for o in range(octaves):
        cells = 2 ** (o + 2)
        if cells > n:
            break
        g = r.random((cells, cells))
        y = np.arange(n) * cells / n
        y0 = np.floor(y).astype(int)
        f = y - y0
        f = f * f * (3 - 2 * f)
        y1 = (y0 + 1) % cells
        a = g[y0][:, y0] * (1 - f)[None, :] + g[y0][:, y1] * f[None, :]
        b = g[y1][:, y0] * (1 - f)[None, :] + g[y1][:, y1] * f[None, :]
        out += amp * (a * (1 - f)[:, None] + b * f[:, None])
        total += amp
        amp *= 0.5
    return out / total


def save(name, rgb):
    img = np.clip(rgb, 0, 255).astype(np.uint8)
    Image.fromarray(img, 'RGB').save(os.path.join(OUT, name + '.png'))


def colorize(base, grain, k):
    return np.array(base)[None, None, :] * (1 + (grain[:, :, None] - 0.5) * k)


n = N
yy, xx = np.mgrid[0:n, 0:n] / n

# bricks: 4 rows, 2 bricks per row, offset rows, mortar lines, per-brick tint
rows, cols = 4, 2
ry = yy * rows
rx = xx * cols + (np.floor(ry) % 2) * 0.5
brick_id = (np.floor(ry) * 7 + np.floor(rx) % cols * 3).astype(int)
tint = np.random.default_rng(1).random(64)[brick_id % 64]
mortar_w = 0.07
mortar = ((ry % 1) < mortar_w * rows / 2 * 2) | ((rx % 1) < mortar_w * cols / 2 * 1.2)
gn = noise(n, 6, 2)
brick = colorize([150, 62, 44], gn, 0.5) * (0.82 + 0.3 * tint)[:, :, None]
mort = colorize([170, 162, 150], noise(n, 6, 3), 0.4)
save('bricks', np.where(mortar[:, :, None], mort, brick))

# stone: big irregular blocks with dark cracks
cells = 3
pts = np.random.default_rng(4).random((cells * cells, 2))
cx = (np.arange(cells * cells) % cells + pts[:, 0]) / cells
cy = (np.arange(cells * cells) // cells + pts[:, 1]) / cells
d = []
for dx in (-1, 0, 1):
    for dy in (-1, 0, 1):
        d.append(np.sqrt((xx[..., None] - cx - dx) ** 2 + (yy[..., None] - cy - dy) ** 2))
d = np.sort(np.concatenate(d, axis=2), axis=2)
edge = d[..., 1] - d[..., 0]
crack = np.clip(edge * n / 3, 0, 1)
stone = colorize([118, 120, 124], noise(n, 6, 5), 0.7) * (0.55 + 0.45 * crack)[:, :, None]
save('stone', stone)

# planks: vertical boards with wood grain and dark gaps
boards = 4
bx = xx * boards
bid = np.floor(bx).astype(int)
shift = np.random.default_rng(6).random(boards)[bid]
grain = np.sin((yy + shift) * 40 + noise(n, 5, 8) * 9) * 0.5 + 0.5
wood = colorize([138, 92, 52], grain * 0.6 + noise(n, 6, 9) * 0.4, 0.55)
wood *= (0.85 + 0.25 * shift)[:, :, None]
gap = (bx % 1) < 0.05
save('planks', np.where(gap[:, :, None], wood * 0.35, wood))

# paving: 2 by 2 square tiles with grout
tiles = 2
tx = xx * tiles
ty = yy * tiles
tid = (np.floor(tx) + np.floor(ty) * 3).astype(int)
ttint = np.random.default_rng(10).random(16)[tid % 16]
grout = ((tx % 1) < 0.04) | ((ty % 1) < 0.04)
pave = colorize([128, 124, 116], noise(n, 6, 11), 0.6) * (0.85 + 0.2 * ttint)[:, :, None]
save('paving', np.where(grout[:, :, None], pave * 0.45, pave))

# crate: frame, cross brace and planks
plank = colorize([160, 112, 62], noise(n, 6, 12), 0.5)
lines = (np.abs(((yy * 4) % 1) - 0.5) > 0.47)
frame = (xx < 0.1) | (xx > 0.9) | (yy < 0.1) | (yy > 0.9)
brace = (np.abs(xx - yy) < 0.06) | (np.abs(xx + yy - 1) < 0.06)
c = np.where(lines[:, :, None], plank * 0.6, plank)
c = np.where((frame | brace)[:, :, None], plank * 0.78 + 12, c)
edge_dark = (np.abs(xx - 0.1) < 0.012) | (np.abs(xx - 0.9) < 0.012) | (np.abs(yy - 0.1) < 0.012) | (np.abs(yy - 0.9) < 0.012)
c = np.where(edge_dark[:, :, None], plank * 0.4, c)
save('crate', c)
print('wrote', N, OUT)
