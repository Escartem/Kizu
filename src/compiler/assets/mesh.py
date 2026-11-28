"""Wavefront OBJ meshes to static data."""
import math


def parse_obj(path, color, fit=0):
    """OBJ file as [nv, nt, x y z for each vertex, a b c color for each triangle]."""
    vs, tris = [], []
    with open(path, encoding='utf-8', errors='replace') as fh:
        for line in fh:
            p = line.split()
            if not p:
                continue
            if p[0] == 'v':
                vs.append([float(c) for c in p[1:4]])
            elif p[0] == 'f':
                idx = []
                for tok in p[1:]:
                    i = int(tok.split('/')[0])
                    idx.append(i - 1 if i > 0 else len(vs) + i)
                for k in range(1, len(idx) - 1):      # split polygons into triangles
                    tris.append((idx[0], idx[k], idx[k + 1]))
    if fit and vs:
        lo = [min(v[k] for v in vs) for k in range(3)]
        hi = [max(v[k] for v in vs) for k in range(3)]
        c = [(a + b) / 2 for a, b in zip(lo, hi)]
        rad = max(math.dist(v, c) for v in vs) or 1
        vs = [[(v[k] - c[k]) * fit / rad for k in range(3)] for v in vs]
    out = [len(vs), len(tris)]
    for v in vs:
        out.extend(round(x, 5) for x in v)
    for a, b, c in tris:
        out.extend((a, b, c, color))
    return out


def parse_uv_obj(path, fit=0, zup=False, scale=1):
    """OBJ file with texture coordinates, for the raster library:
    [nv, nt, center x y z, radius, x y z per vertex, a b c u0 t0 u1 t1 u2 t2 wrap per triangle].
    t is 1 - v, so it counts from the top of the image. wrap is 1 when a coordinate
    leaves 0..1 and the texture has to repeat."""
    vs, uvs, tris = [], [], []
    with open(path, encoding='utf-8', errors='replace') as fh:
        for line in fh:
            p = line.split()
            if not p:
                continue
            if p[0] == 'v':
                x, y, z = (float(c) for c in p[1:4])
                vs.append([x, z, -y] if zup else [x, y, z])
            elif p[0] == 'vt':
                uvs.append((float(p[1]), 1 - float(p[2]) if len(p) > 2 else 0))
            elif p[0] == 'f':
                idx = []
                for tok in p[1:]:
                    parts = tok.split('/')
                    i = int(parts[0])
                    t = int(parts[1]) if len(parts) > 1 and parts[1] else 0
                    idx.append((i - 1 if i > 0 else len(vs) + i,
                                t - 1 if t > 0 else len(uvs) + t if t < 0 else -1))
                for k in range(1, len(idx) - 1):
                    tris.append((idx[0], idx[k], idx[k + 1]))
    vs = [[c * scale for c in v] for v in vs]
    if fit and vs:
        lo = [min(v[k] for v in vs) for k in range(3)]
        hi = [max(v[k] for v in vs) for k in range(3)]
        c = [(a + b) / 2 for a, b in zip(lo, hi)]
        rad = max(math.dist(v, c) for v in vs) or 1
        vs = [[(v[k] - c[k]) * fit / rad for k in range(3)] for v in vs]
    lo = [min(v[k] for v in vs) for k in range(3)] if vs else [0, 0, 0]
    hi = [max(v[k] for v in vs) for k in range(3)] if vs else [0, 0, 0]
    center = [(a + b) / 2 for a, b in zip(lo, hi)]
    radius = max((math.dist(v, center) for v in vs), default=0)
    out = [len(vs), len(tris)] + [round(c, 5) for c in center] + [round(radius, 5)]
    for v in vs:
        out.extend(round(x, 5) for x in v)
    for tri in tris:
        corners = [uvs[t] if t >= 0 else (0, 0) for _, t in tri]
        wrap = int(any(not (-1e-6 <= c <= 1 + 1e-6) for uv in corners for c in uv))
        out.extend(i for i, _ in tri)
        for u, t in corners:
            out.extend((round(u, 6), round(t, 6)))
        out.append(wrap)
    return out
