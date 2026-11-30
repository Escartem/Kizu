"""Worlds loaded from a .world file: chunks with a material per triangle and a baked
lightmap, props with shadows written into that lightmap. See src/compiler/assets/world.py
for the data layout and TECHNICAL.md for the shadows."""

from r3d.camera import *
from raster.setup import *
from raster.fill import *
from raster.draw import *

RW_TRI = 17                 # words per world triangle
WORLD_HEAD = 25             # header words before the texture pointers
RW_REC = 22                 # words per shadow receiver
RW_PS = 22                  # words of shadow state per prop
SHADOW_LOG = 1500           # most lightmap texels one prop's shadow may darken: past it the shadow is cut short
SHADOW_AO = 2               # shades a prop darkens the ground right under it
SHADOW_AO_REACH = 1.2       # height above the ground where that fades out
SHADOW_BLUR = 0.12          # soft edge of the contact shadow, growing with the height
SHADOW_SPREAD = 0.5
SHADOW_SUN_BLUR = 0.04
_rw_order = array(0)        # chunks in view, nearest first
_rw_depth = array(0)
_rw_chunks = 0              # chunks drawn in the last raster_world
_rw_st = 0                  # shadow state per prop, RW_PS words each
_rw_seen = 0                # last stamp that visited each receiver
_rw_tick = 0
_rw_cx = 0                  # the shadow being stamped: center, unit axes and half sizes
_rw_cz = 0                  # of its footprint, bottom and top heights, the shade of the
_rw_ax = 1                  # shadows there, and the ground offset per meter of height
_rw_az = 0                  # in the sun's direction
_rw_bx = 0
_rw_bz = 1
_rw_ea = 0
_rw_eb = 0
_rw_bot = 0
_rw_top = 0
_rw_amb = 0
_rw_sox = 0
_rw_soz = 0
_rw_sun = 0
_rw_dark = 0
_rw_in = 0                  # 1 when the footprint is indoors
_rw_ti = 0                  # texel coordinates from _rw_texel_at
_rw_tj = 0
_rw_lidx = -1               # texel found by _rw_find
_rw_probe = array(5)        # ground shades under a prop, for their median


def raster_world(w):
    """Draw a world, nearest chunks first so the depth test skips most hidden pixels."""
    global _ra_lm, _ra_lb, _ra_lw, _rw_chunks
    n = 0
    v = _view
    chunks = w + WORLD_HEAD + w[0]
    for i in range(w[1]):
        ch = chunks[i]
        d = _ra_sphere_depth(ch[2], ch[3], ch[4], ch[5], v)
        if d > -1:
            if n >= len(_rw_order):
                append(_rw_order, 0)
                append(_rw_depth, 0)
            # insertion sort: shift farther chunks up
            j = n
            moving = 1
            while moving:
                moving = 0
                if j > 0:
                    if _rw_depth[j - 1] > d:
                        _rw_order[j] = _rw_order[j - 1]
                        _rw_depth[j] = _rw_depth[j - 1]
                        j -= 1
                        moving = 1
            _rw_order[j] = ch
            _rw_depth[j] = d
            n += 1
    lm = w[2]
    _ra_lm = 1
    _ra_lb = lm[2]
    _ra_lw = lm[0]
    for i in range(n):
        _rw_chunk(_rw_order[i], w + WORLD_HEAD, lm[0] - 0.01, lm[1] - 0.01, v)
    _ra_lm = 0
    _rw_chunks = n


def raster_world_prop(w, i, m):
    """Draw prop i of a world placed by model matrix m, for instance from phys_model.
    After world_prop_move, its light follows the ground under it."""
    global _ra_lm, _ra_lb, _ra_lw, _ra_lo, _ra_lmax
    mat_mul(_mv, _view, m)
    ch = world_prop(w, i)[0]
    if _ra_sphere_depth(ch[2], ch[3], ch[4], ch[5], _mv) > -1:
        lm = w[2]
        _ra_lm = 1
        _ra_lb = lm[2]
        _ra_lw = lm[0]
        if _rw_st:
            _ra_lo = (_rw_st + i * RW_PS)[2]
            _ra_lmax = (_rw_st + i * RW_PS)[17]
        _rw_chunk(ch, w + WORLD_HEAD, lm[0] - 0.01, lm[1] - 0.01, _mv)
        _ra_lm = 0
        _ra_lo = 0


def world_props(w):
    """Number of props: objects physics moves."""
    return w[12]


def world_prop(w, i):
    """Prop i: [chunk pointer, mass, x, y, z, hx, hy, hz] at its starting place."""
    return w[13] + i * 8


def world_prop_move(w, i, m):
    """Tell the world where prop i is, as a model matrix like the one raster_world_prop
    takes. When it moved, its shadow in the lightmap moves with it and its own light
    follows the ground under it. Call before raster_world."""
    if not _rw_st:
        _rw_shadow_init(w)
    st = _rw_st + i * RW_PS
    p = world_prop(w, i)
    if not st[16]:
        # the light under it where it was baked, before any shadow
        _rw_footprint(w, p, 1, 0, 0, 0, 1, 0, 0, 0, 1, p[2], p[3], p[4])
        st[3] = _rw_light_under(w)
        st[16] = 1
    diff = 0
    for k in range(12):
        diff += abs(m[k] - st[4 + k])
    if diff > 0.001:
        for k in range(12):
            st[4 + k] = m[k]
        _rw_unstamp(st)
        _rw_footprint(w, p, m[0], m[1], m[2], m[4], m[5], m[6], m[8], m[9], m[10], m[3], m[7], m[11])
        light = _rw_light_under(w)
        st[2] = 0
        if light >= 0 and st[3] >= 0:
            st[2] = round(light - st[3])
        # outside, the sky lights every side: no face gets darker than the shade there
        st[17] = w[22]
        if not _rw_in:
            st[17] = min(_rw_amb + 1, w[22])
        _rw_stamp(w, st)


def _rw_shadow_init(w):
    global _rw_st, _rw_seen
    _rw_st = alloc(world_props(w) * RW_PS)
    for i in range(world_props(w)):
        st = _rw_st + i * RW_PS
        st[0] = alloc(SHADOW_LOG)
        st[1] = 0
    _rw_seen = alloc(w[14] + 1)


def _rw_footprint(w, p, r0, r1, r2, r3, r4, r5, r6, r7, r8, x, y, z):
    """Set up the shadow of prop p turned by the rotation r and centered on (x, y, z): its
    footprint is a rectangle around the two axes that are the least upright."""
    global _rw_cx, _rw_cz, _rw_ax, _rw_az, _rw_bx, _rw_bz, _rw_ea, _rw_eb, _rw_bot, _rw_top
    global _rw_amb, _rw_sox, _rw_soz, _rw_sun, _rw_dark, _rw_in
    hx = p[5]
    hy = p[6]
    hz = p[7]
    ey = abs(r3) * hx + abs(r4) * hy + abs(r5) * hz
    # half axes in the world, the most upright one called u
    ux = r1 * hy
    uz = r7 * hy
    ax = r0 * hx
    az = r6 * hx
    bx = r2 * hz
    bz = r8 * hz
    if abs(r3) > abs(r4) and abs(r3) > abs(r5):
        ux = r0 * hx
        uz = r6 * hx
        ax = r1 * hy
        az = r7 * hy
    elif abs(r5) > abs(r4):
        ux = r2 * hz
        uz = r8 * hz
        bx = r1 * hy
        bz = r7 * hy
    la = sqrt(ax * ax + az * az)
    if la < 0.000001:
        ax = 1
        az = 0
        la = 1
    _rw_ax = ax / la
    _rw_az = az / la
    _rw_bx = -_rw_az
    _rw_bz = _rw_ax
    _rw_ea = abs(ax * _rw_ax + az * _rw_az) + abs(bx * _rw_ax + bz * _rw_az) + abs(ux * _rw_ax + uz * _rw_az)
    _rw_eb = abs(ax * _rw_bx + az * _rw_bz) + abs(bx * _rw_bx + bz * _rw_bz) + abs(ux * _rw_bx + uz * _rw_bz)
    _rw_cx = x
    _rw_cz = z
    _rw_bot = y - ey
    _rw_top = y + ey
    _rw_dark = w[22]
    _rw_amb = w[20]
    _rw_in = world_indoor(w, x, y, z)
    if _rw_in:
        _rw_amb = w[21]
    _rw_sun = w[18] > 0.1
    _rw_sox = 0
    _rw_soz = 0
    if _rw_sun:
        _rw_sox = -w[17] / w[18]
        _rw_soz = -w[19] / w[18]


def _rw_cover(dx, dz, r):
    """How much of the point (dx, dz) from the footprint's center the footprint covers,
    with a soft edge r wide."""
    d = max(abs(dx * _rw_ax + dz * _rw_az) - _rw_ea, abs(dx * _rw_bx + dz * _rw_bz) - _rw_eb)
    return min(max((r - d) / (2 * r), 0), 1)


def _rw_stamp(w, st):
    """Darken the receivers' texels under the footprint, and log each change in st."""
    global _rw_tick
    r = SHADOW_BLUR + SHADOW_SPREAD * SHADOW_AO_REACH
    ex = abs(_rw_ax) * _rw_ea + abs(_rw_bx) * _rw_eb + r
    ez = abs(_rw_az) * _rw_ea + abs(_rw_bz) * _rw_eb + r
    x0 = _rw_cx - ex
    x1 = _rw_cx + ex
    z0 = _rw_cz - ez
    z1 = _rw_cz + ez
    if _rw_sun:
        k = _rw_top - _rw_bot + 0.3
        x0 = min(x0, x0 + _rw_sox * k)
        x1 = max(x1, x1 + _rw_sox * k)
        z0 = min(z0, z0 + _rw_soz * k)
        z1 = max(z1, z1 + _rw_soz * k)
    g = w[16]
    cell = g[2]
    i0 = max(floor((x0 - g[0]) / cell), 0)
    i1 = min(floor((x1 - g[0]) / cell), g[3] - 1)
    j0 = max(floor((z0 - g[1]) / cell), 0)
    j1 = min(floor((z1 - g[1]) / cell), g[4] - 1)
    st[18] = x0
    st[19] = z0
    st[20] = x1
    st[21] = z1
    _rw_tick += 1
    for cj in range(j0, j1 + 1):
        for ci in range(i0, i1 + 1):
            c = g + 5 + (cj * g[3] + ci) * 2
            lst = c[0]
            for k in range(c[1]):
                rec = lst[k]
                rid = (rec - w[15]) / RW_REC
                if _rw_seen[rid] != _rw_tick:
                    _rw_seen[rid] = _rw_tick
                    _rw_stamp_rec(w, rec, st, x0, z0, x1, z1)


def _rw_texel_at(rec, x, z):
    """Texel coordinates of the world point (x, z) on a receiver, texel centers being
    whole numbers, into _rw_ti and _rw_tj."""
    global _rw_ti, _rw_tj
    dx = x - rec[4]
    dz = z - rec[6]
    det = rec[7] * rec[12] - rec[10] * rec[9]
    _rw_ti = (rec[12] * dx - rec[10] * dz) / det
    _rw_tj = (rec[7] * dz - rec[9] * dx) / det


def _rw_stamp_rec(w, rec, st, x0, z0, x1, z1):
    """The texels of one receiver inside the rectangle (x0, z0) to (x1, z1)."""
    # texel range of the rectangle, from its four corners
    _rw_texel_at(rec, x0, z0)
    i0 = _rw_ti
    i1 = _rw_ti
    j0 = _rw_tj
    j1 = _rw_tj
    _rw_texel_at(rec, x1, z0)
    i0 = min(i0, _rw_ti)
    i1 = max(i1, _rw_ti)
    j0 = min(j0, _rw_tj)
    j1 = max(j1, _rw_tj)
    _rw_texel_at(rec, x0, z1)
    i0 = min(i0, _rw_ti)
    i1 = max(i1, _rw_ti)
    j0 = min(j0, _rw_tj)
    j1 = max(j1, _rw_tj)
    _rw_texel_at(rec, x1, z1)
    i0 = max(floor(min(i0, _rw_ti) + 0.5), rec[0])
    i1 = min(floor(max(i1, _rw_ti) + 0.5), rec[2])
    j0 = max(floor(min(j0, _rw_tj) + 0.5), rec[1])
    j1 = min(floor(max(j1, _rw_tj) + 0.5), rec[3])
    if i1 >= i0 and j1 >= j0:
        lm = w[2]
        lb = lm[2]
        lw = lm[0]
        log = st[0]
        n = st[1]
        dark = _rw_dark
        amb = _rw_amb
        cx = _rw_cx
        cz = _rw_cz
        bot = _rw_bot
        mid = (_rw_bot + _rw_top) / 2
        top = _rw_top
        sox = _rw_sox
        soz = _rw_soz
        for j in range(j0, j1 + 1):
            e0 = rec[13] * i0 + rec[14] * j + rec[15]
            e1 = rec[16] * i0 + rec[17] * j + rec[18]
            e2 = rec[19] * i0 + rec[20] * j + rec[21]
            x = rec[4] + i0 * rec[7] + j * rec[10]
            y = rec[5] + i0 * rec[8] + j * rec[11]
            z = rec[6] + i0 * rec[9] + j * rec[12]
            idx = lb + i0 + lw * j
            for i in range(i1 - i0 + 1):
                if e0 >= 0 and e1 >= 0 and e2 >= 0 and n < SHADOW_LOG:
                    gap = bot - y
                    if gap > -0.3:
                        cur = _texels[idx]
                        dx = x - cx
                        dz = z - cz
                        h = max(gap, 0)
                        r = SHADOW_BLUR + SHADOW_SPREAD * h
                        amt = _rw_cover(dx, dz, r) * max(1 - h / SHADOW_AO_REACH, 0) * SHADOW_AO
                        if _rw_sun and amb > cur:
                            k = bot - y
                            f = 0
                            if k > 0:
                                f = _rw_cover(dx - sox * k, dz - soz * k, SHADOW_SUN_BLUR + 0.03 * k)
                            k = mid - y
                            if k > 0:
                                f = max(f, _rw_cover(dx - sox * k, dz - soz * k, SHADOW_SUN_BLUR + 0.03 * k))
                            k = top - y
                            if k > 0:
                                f = max(f, _rw_cover(dx - sox * k, dz - soz * k, SHADOW_SUN_BLUR + 0.03 * k))
                            amt = max(amt, f * (amb - cur))
                        amt = min(round(amt), dark - cur)
                        if amt > 0:
                            _texels[idx] = cur + amt
                            log[n] = idx * 64 + amt
                            n += 1
                e0 += rec[13]
                e1 += rec[16]
                e2 += rec[19]
                x += rec[7]
                y += rec[8]
                z += rec[9]
                idx += 1
        st[1] = n


def _rw_unstamp(st):
    """Take a prop's shadow back out of the lightmap."""
    log = st[0]
    for k in range(st[1]):
        e = log[k]
        idx = floor(e / 64)
        _texels[idx] -= e - idx * 64
    st[1] = 0


def _rw_light_under(w):
    """Shade of the ground under the footprint set up by _rw_footprint, without the
    props' shadows, or -1: the median of five points, so one point under a wall or off
    an edge does not count."""
    n = 0
    for k in range(5):
        a = 0
        b = 0
        if k == 1:
            a = 0.5
        elif k == 2:
            a = -0.5
        elif k == 3:
            b = 0.5
        elif k == 4:
            b = -0.5
        x = _rw_cx + _rw_ax * _rw_ea * a + _rw_bx * _rw_eb * b
        z = _rw_cz + _rw_az * _rw_ea * a + _rw_bz * _rw_eb * b
        _rw_find(w, x, _rw_bot + 0.05, z)
        if _rw_lidx >= 0:
            s = _texels[_rw_lidx] - _rw_shadow_at(w, _rw_lidx, x, z)
            # insertion sort
            j = n
            moving = 1
            while moving:
                moving = 0
                if j > 0:
                    if _rw_probe[j - 1] > s:
                        _rw_probe[j] = _rw_probe[j - 1]
                        j -= 1
                        moving = 1
            _rw_probe[j] = s
            n += 1
    if n > 0:
        return _rw_probe[floor((n - 1) / 2)]
    return -1


def _rw_shadow_at(w, idx, x, z):
    """How much the props' shadows darken texel idx, at the world point (x, z)."""
    t = 0
    for i in range(world_props(w)):
        st = _rw_st + i * RW_PS
        if st[1] > 0 and x >= st[18] and x <= st[20] and z >= st[19] and z <= st[21]:
            log = st[0]
            for k in range(st[1]):
                e = log[k]
                if floor(e / 64) == idx:
                    t += e - idx * 64
    return t


def world_light(w, x, y, z):
    """Shade of the lightmap on the highest upward surface at (x, z) that is below y:
    0 is the brightest. -1 if there is none."""
    _rw_find(w, x, y, z)
    if _rw_lidx >= 0:
        return _texels[_rw_lidx]
    return -1


def _rw_find(w, x, y, z):
    """The lightmap texel of the highest upward surface at (x, z) below y, in _rw_lidx,
    or -1."""
    global _rw_lidx
    g = w[16]
    ci = floor((x - g[0]) / g[2])
    cj = floor((z - g[1]) / g[2])
    best = -inf
    _rw_lidx = -1
    if ci >= 0 and ci < g[3] and cj >= 0 and cj < g[4]:
        lm = w[2]
        c = g + 5 + (cj * g[3] + ci) * 2
        lst = c[0]
        for k in range(c[1]):
            rec = lst[k]
            _rw_texel_at(rec, x, z)
            i = floor(_rw_ti + 0.5)
            j = floor(_rw_tj + 0.5)
            if (rec[13] * i + rec[14] * j + rec[15] >= 0 and rec[16] * i + rec[17] * j + rec[18] >= 0
                    and rec[19] * i + rec[20] * j + rec[21] >= 0):
                h = rec[5] + i * rec[8] + j * rec[11]
                if h <= y and h > best:
                    best = h
                    _rw_lidx = lm[2] + i + lm[0] * j


def _rw_chunk(ch, mats, lw, lh, mv):
    global _ra_wrap, _ra_tarea
    _ra_transform(ch + 6, ch[0], mv)
    cur = -1
    tw = 0
    th = 0
    t = ch + 6 + ch[0] * 3
    for i in range(ch[1]):
        a = t[0]
        b = t[1]
        c = t[2]
        ax = _ra_vx[a]
        ay = _ra_vy[a]
        az = _ra_vz[a]
        bx = _ra_vx[b]
        by = _ra_vy[b]
        bz = _ra_vz[b]
        cx = _ra_vx[c]
        cy = _ra_vy[c]
        cz = _ra_vz[c]
        ux = bx - ax
        uy = by - ay
        uz = bz - az
        vx = cx - ax
        vy = cy - ay
        vz = cz - az
        if (uy * vz - uz * vy) * ax + (uz * vx - ux * vz) * ay + (ux * vy - uy * vx) * az < 0:
            if t[10] != cur:
                cur = t[10]
                _ra_set_tex(mats[cur])
                tw = _ra_tw
                th = _ra_th
            _ra_wrap = 1
            _ra_tarea = abs((t[5] - t[3]) * (t[8] - t[4]) - (t[7] - t[3]) * (t[6] - t[4])) * tw * th
            _ra_corner(0, ax, ay, -az, t[3] * tw, t[4] * th, 0, t[11] * lw, t[12] * lh)
            _ra_corner(1, bx, by, -bz, t[5] * tw, t[6] * th, 0, t[13] * lw, t[14] * lh)
            _ra_corner(2, cx, cy, -cz, t[7] * tw, t[8] * th, 0, t[15] * lw, t[16] * lh)
            _ra_face()
        t += RW_TRI


def raster_world_chunks():
    """Chunks the last raster_world drew."""
    return _rw_chunks


def world_spawn(w):
    """Pointer to the spawn point: x, y, z, yaw."""
    return w + 6


def world_colliders(w):
    """Number of box colliders; world_collider(w, i) points to [x y z hx hy hz]."""
    return w[3]


def world_collider(w, i):
    return w[4] + i * 6


def world_heightmap(w):
    """The terrain heightmap, for phys_terrain: [x0, z0, step, n, n * n heights]."""
    return w[5]


MARKER_FIRE = 0                 # kinds of markers: places for effects
MARKER_TORCH = 1
MARKER_WATER = 2


def world_markers(w):
    """Number of markers: places Blender marks for effects such as fires and water."""
    return w[23]


def world_marker(w, i):
    """Marker i: [kind, x, y, z, size], kind being MARKER_FIRE, MARKER_TORCH or MARKER_WATER."""
    return w[24] + i * 5


SURFACE_DIRT = 0                # what the ground is made of, in zones
SURFACE_STONE = 1
SURFACE_WOOD = 2
SURFACE_WATER = 3
SURFACE_SNOW = 4
SURFACE_GRASS = 5


def world_zone(w, x, y, z):
    """The smallest zone holding the point, or 0 outside every zone. A zone is
    [x y z hx hy hz surface indoor]."""
    best = 0
    size = 0
    for i in range(w[10]):
        zn = w[11] + i * 8
        if abs(x - zn[0]) <= zn[3] and abs(y - zn[1]) <= zn[4] and abs(z - zn[2]) <= zn[5]:
            v = zn[3] * zn[4] * zn[5]
            if best == 0 or v < size:
                best = zn
                size = v
    return best


def world_surface(w, x, y, z):
    """Ground material at a point: the zone's surface, else SURFACE_DIRT."""
    zn = world_zone(w, x, y, z)
    if zn:
        return zn[6]
    return SURFACE_DIRT


def world_indoor(w, x, y, z):
    """1 inside a zone marked indoor."""
    zn = world_zone(w, x, y, z)
    if zn:
        return zn[7]
    return 0


def world_height(w, x, z):
    """Terrain height at (x, z), between the heightmap samples."""
    hm = w[5]
    step = hm[2]
    n = hm[3]
    fx = min(max((x - hm[0]) / step, 0), n - 1.001)
    fz = min(max((z - hm[1]) / step, 0), n - 1.001)
    i = floor(fx)
    j = floor(fz)
    tx = fx - i
    tz = fz - j
    h = hm + 4 + j * n + i
    top = h[0] + (h[1] - h[0]) * tx
    bottom = h[n] + (h[n + 1] - h[n]) * tx
    return top + (bottom - top) * tz
