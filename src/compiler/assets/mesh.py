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
