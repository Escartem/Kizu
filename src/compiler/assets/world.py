"""Worlds exported from Blender (.world, JSON) to static data for the raster library.

The file holds materials (a texture each), a baked lightmap, chunks of triangles with two
sets of texture coordinates (the repeating texture and the lightmap), box colliders,
zones (boxes that say what the ground is made of and whether it is indoors), a terrain
heightmap, a spawn point, the sun direction and the light in the shade.

Layout of the loaded data, from the pointer load() returns:

    0  material count        12 prop count
    1  chunk count           13 props pointer
    2  lightmap pointer      14 receiver count
    3  collider count        15 receivers pointer
    4  colliders pointer     16 receiver grid pointer
    5  heightmap pointer     17 direction towards the sun, x y z (3 words)
    6  spawn x, y, z, yaw    20 shade of the shadows outdoors, then indoors
    10 zone count            22 darkest shade
    11 zones pointer         23 marker count, then the markers pointer
                             25 one texture pointer per material, then one per chunk,
                             then the chunks, the props' chunks, the colliders, the
                             props, the zones, the heightmap, the receivers, the grid
                             and the markers

A chunk is [nv, nt, center x y z, radius, x y z per vertex, then per triangle
a b c u0 t0 u1 t1 u2 t2 wrap material p0 q0 p1 q1 p2 q2], where u, t repeat across the
material's texture and p, q are lightmap coordinates, all from 0 to 1 with t and q from the
top. Colliders are [x y z hx hy hz] boxes. Zones are [x y z hx hy hz surface indoor],
with surface an index in SURFACES. Props are the objects physics moves:
[chunk pointer, mass, x y z, hx hy hz], their chunk built around their center. The
heightmap is [x0, z0, step, n, n * n heights] with rows along z. Markers are places to
put effects at: [kind x y z size], kind an index in MARKERS.

Receivers are the triangles facing up, where props cast their shadows into the lightmap.
Each is REC words, in lightmap texels (texel i covers i to i + 1):

    0  first and last texel column and row it covers (4 words)
    4  world point at the center of texel (0, 0), then the steps for one texel along
       a row and down a column (9 words)
    13 three edges a b c: a * i + b * j + c >= 0 for texels (i, j) inside, in texels

Edges shared with another receiver in the same lightmap island go exactly through the
corners, and only one of the two triangles takes texels on the line. Other edges are
pushed out by EDGE_PAD texels, since pixels near an edge read texels whose centers fall
just outside. The grid is [x0, z0, cell, nx, nz, then per cell a pointer into the list
and a count, then the list of receiver pointers].
"""
import json
import math

TRI = 17                        # words per triangle
HEAD = 25                       # words before the texture pointers
REC = 22                        # words per receiver
EDGE_PAD = 0.75
GRID = 4                        # receiver grid cell, in meters
UP = 0.5                        # receivers face up at least this much
SURFACES = ['dirt', 'stone', 'wood', 'water', 'snow', 'grass']
MARKERS = ['fire', 'torch', 'water']
LIGHT_SCALE = 1.5               # lightmap.png stores light / LIGHT_SCALE


def read_world(path):
    with open(path, encoding='utf-8') as fh:
        return json.load(fh)


def world_levels(shades, dark, peak):
    """Brightness of each shade copy, from peak down to dark in equal ratios, so the steps
    look even in the shadows too."""
    r = (dark / peak) ** (1 / (shades - 1))
    return [peak * r ** k for k in range(shades)]


def nearest_level(levels, light):
    """Index of the shade closest to a light level, compared in ratios."""
    light = max(light, 1e-4)
    return min(range(len(levels)), key=lambda k: abs(math.log(levels[k] / light)))


def chunk_data(ch):
    vs = ch['verts']
    n = len(vs) // 3
    pts = [vs[i * 3:i * 3 + 3] for i in range(n)]
    lo = [min(p[k] for p in pts) for k in range(3)]
    hi = [max(p[k] for p in pts) for k in range(3)]
    c = [(a + b) / 2 for a, b in zip(lo, hi)]
    radius = max(math.dist(p, c) for p in pts)
    out = [n, len(ch['tris'])] + [round(x, 4) for x in c] + [round(radius, 4)] + list(vs)
    for t in ch['tris']:
        a, b, cc = t[0:3]
        uv = t[3:9]
        mat = t[9]
        lm = t[10:16]
        tile = []
        for k in range(3):
            tile += [uv[k * 2], round(1 - uv[k * 2 + 1], 5)]
        wrap = int(any(not (-1e-6 <= x <= 1 + 1e-6) for x in tile))
        light = []
        for k in range(3):
            light += [lm[k * 2], round(1 - lm[k * 2 + 1], 6)]
        out += [a, b, cc] + tile + [wrap, mat] + light
    return out


def receivers(chunks, lw, lh):
    """Triangles facing up as receivers, with their texel mapping. lw, lh are the texel
    scales the renderer uses (the lightmap size minus 0.01). Returns (record, world x z
    bounds) pairs."""
    tris = []
    for ch in chunks:
        vs = ch['verts']
        for t in ch['tris']:
            w = [vs[t[k] * 3:t[k] * 3 + 3] for k in range(3)]
            u = [w[1][k] - w[0][k] for k in range(3)]
            v = [w[2][k] - w[0][k] for k in range(3)]
            n = [u[1] * v[2] - u[2] * v[1], u[2] * v[0] - u[0] * v[2], u[0] * v[1] - u[1] * v[0]]
            ln = math.sqrt(sum(x * x for x in n))
            if ln < 1e-9 or n[1] / ln < UP:
                continue
            lm = t[10:16]
            tex = [(lm[k * 2] * lw, (1 - lm[k * 2 + 1]) * lh) for k in range(3)]
            area = ((tex[1][0] - tex[0][0]) * (tex[2][1] - tex[0][1])
                    - (tex[2][0] - tex[0][0]) * (tex[1][1] - tex[0][1]))
            if abs(area) < 1e-4:
                continue
            tris.append((w, tex, area))
    # edges two receivers share in the lightmap: the first one takes the texels on them
    owner = {}
    for k, (_, tex, _) in enumerate(tris):
        for e in range(3):
            owner.setdefault(edge_key(tex, e), []).append(k)
    out = []
    for k, (w, tex, area) in enumerate(tris):
        (p0, q0), (p1, q1), (p2, q2) = tex
        # world = w0 + (p - p0) * dp + (q - q0) * dq
        dp = [((w[1][c] - w[0][c]) * (q2 - q0) - (w[2][c] - w[0][c]) * (q1 - q0)) / area for c in range(3)]
        dq = [((w[2][c] - w[0][c]) * (p1 - p0) - (w[1][c] - w[0][c]) * (p2 - p0)) / area for c in range(3)]
        origin = [w[0][c] + (0.5 - p0) * dp[c] + (0.5 - q0) * dq[c] for c in range(3)]
        sgn = 1 if area > 0 else -1
        edges = []
        for e in range(3):
            (ax, ay), (bx, by) = tex[e], tex[(e + 1) % 3]
            ex, ey = bx - ax, by - ay
            ln = math.hypot(ex, ey)
            # positive on the side of the third corner, measured at texel centers
            ea, eb = -ey * sgn / ln, ex * sgn / ln
            ec = (ey * ax - ex * ay) * sgn / ln + (ea + eb) * 0.5
            shared = owner[edge_key(tex, e)]
            if len(shared) < 2:
                ec += EDGE_PAD
            elif shared[0] == k:
                ec += 1e-6
            else:
                ec -= 1e-6
            edges += [ea, eb, ec]
        ps = [x for x, _ in tex]
        qs = [y for _, y in tex]
        box = [max(math.floor(min(ps) - EDGE_PAD), 0), max(math.floor(min(qs) - EDGE_PAD), 0),
               min(math.floor(max(ps) + EDGE_PAD), math.floor(lw)),
               min(math.floor(max(qs) + EDGE_PAD), math.floor(lh))]
        xs = [p[0] for p in w]
        zs = [p[2] for p in w]
        rec = box + [round(x, 7) for x in origin + dp + dq + edges]
        out.append((rec, (min(xs), min(zs), max(xs), max(zs))))
    return out


def edge_key(tex, e):
    a = tuple(round(x, 3) for x in tex[e])
    b = tuple(round(x, 3) for x in tex[(e + 1) % 3])
    return min(a, b), max(a, b)


def receiver_grid(recs, base):
    """Cells of GRID meters listing the receivers that overlap them, base being the
    address of the first receiver."""
    if not recs:
        return [0, 0, GRID, 0, 0], []
    x0 = math.floor(min(r[1][0] for r in recs))
    z0 = math.floor(min(r[1][1] for r in recs))
    nx = math.floor((max(r[1][2] for r in recs) - x0) / GRID) + 1
    nz = math.floor((max(r[1][3] for r in recs) - z0) / GRID) + 1
    cells = [[] for _ in range(nx * nz)]
    for k, (_, (ax, az, bx, bz)) in enumerate(recs):
        for j in range(math.floor((az - z0) / GRID), math.floor((bz - z0) / GRID) + 1):
            for i in range(math.floor((ax - x0) / GRID), math.floor((bx - x0) / GRID) + 1):
                cells[j * nx + i].append(base + k * REC)
    return [x0, z0, GRID, nx, nz], cells


def build_world(doc, base, mats, lightmap, lm_size=(1, 1), levels=(1,)):
    chunks = [chunk_data(c) for c in doc['chunks']]
    cols = doc.get('colliders', [])
    zones = doc.get('zones', [])
    props = doc.get('props', [])
    prop_chunks = [chunk_data(p['chunk']) for p in props]
    hm = doc.get('height')
    spawn = (doc.get('spawn', [0, 0, 0, 0]) + [0, 0, 0, 0])[:4]
    sun = doc.get('sun', {})
    sdir = sun.get('dir', [0, 1, 0])
    ls = math.sqrt(sum(x * x for x in sdir)) or 1
    darkest = len(levels) - 1
    shade = [nearest_level(levels, sun[k]) if k in sun else darkest for k in ('shade', 'shade_indoor')]
    recs = receivers(doc['chunks'], lm_size[0] - 0.01, lm_size[1] - 0.01)
    head = HEAD + len(mats) + len(chunks)
    ptrs = []
    pos = base + head
    for c in chunks:
        ptrs.append(pos)
        pos += len(c)
    prop_ptrs = []
    for c in prop_chunks:
        prop_ptrs.append(pos)
        pos += len(c)
    col_ptr = pos
    pos += 6 * len(cols)
    props_ptr = pos
    pos += 8 * len(props)
    zone_ptr = pos
    pos += 8 * len(zones)
    height_ptr = pos if hm else 0
    if hm:
        pos += 4 + len(hm['h'])
    rec_ptr = pos
    pos += REC * len(recs)
    grid_ptr = pos
    grid, cells = receiver_grid(recs, rec_ptr)
    at = grid_ptr + len(grid) + 2 * len(cells)
    for c in cells:
        grid += [at, len(c)]
        at += len(c)
    for c in cells:
        grid += c
    markers = []
    for m in doc.get('markers', []):
        if m['kind'] not in MARKERS:
            raise ValueError(f'marker kind {m["kind"]!r} is not one of {", ".join(MARKERS)}')
        markers += [MARKERS.index(m['kind'])] + list(m['at']) + [m.get('size', 1)]
    marker_ptr = grid_ptr + len(grid)
    out = [len(mats), len(chunks), lightmap, len(cols), col_ptr, height_ptr] + spawn
    out += [len(zones), zone_ptr, len(props), props_ptr, len(recs), rec_ptr, grid_ptr]
    out += [round(x / ls, 6) for x in sdir] + shade + [darkest, len(markers) // 5, marker_ptr] + mats + ptrs
    for c in chunks + prop_chunks:
        out += c
    for c in cols:
        out += c
    for p, ptr in zip(props, prop_ptrs):
        out += [ptr, p['mass']] + list(p['center']) + list(p['half'])
    for z in zones:
        if z.get('surface', 'dirt') not in SURFACES:
            raise ValueError(f'zone surface {z.get("surface")!r} is not one of {", ".join(SURFACES)}')
        out += list(z['box']) + [SURFACES.index(z.get('surface', 'dirt')), int(z.get('indoor', 0))]
    if hm:
        out += [hm['x0'], hm['z0'], hm['step'], hm['n']] + hm['h']
    for r, _ in recs:
        out += r
    out += grid
    out += markers
    return out
