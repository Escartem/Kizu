"""Textured quads: texel-row strips stamped from the texture costumes."""

from gfx import *

_tmp: Face = None   # temporary face for the flat fallback
_tmp_t: Face = None  # the face turned for drawing in columns
_rows = 0           # projected row boundaries, lx, ly, rx, ry each
_edge = -1          # outline color for textured faces, -1 for none
MAX_TEX_ROWS = 256
TEX_OVERLAP = 0.35  # pixels each row is grown by, to hide seams
TEX_MAX_SLICES = 8
_tex_spike = 1      # pixels a sheared row may overshoot its face
_tex_far = 1000000  # textured faces further than this are drawn flat
_tex_fade = 0       # distance over which textures fade out before _tex_far
_tex_row_px = 2     # smallest on-screen row height before a smaller mipmap is used
_tex_flat = 0       # average color of the face being drawn
TEX_MIN_PX = 5      # Scratch's size limits for a strip costume
TEX_MAX_PX = 530
TEX_SKIP = 1000000  # marks a row boundary that reaches behind the camera
TEX_FAR_PX = 4000   # rows reaching further off screen than this are skipped


def set_edges(color):
    """Outline textured faces with a 1 px line, or -1 for no outline."""
    global _edge
    _edge = color


def set_tex_quality(px):
    """Pixels a texture row may overshoot its face (default 1). Lower gives cleaner
    edges on slanted faces but costs more stamps."""
    global _tex_spike
    _tex_spike = px


def set_tex_distance(far, fade):
    """Draw textured faces further than far units flat, with their average color.
    Over the last fade units, the texture fades out over that flat color."""
    global _tex_far, _tex_fade
    _tex_far = far
    _tex_fade = fade


def _tex_blend(dist):
    """0 where textures show fully, 1 where they have faded out."""
    if _tex_fade > 0:
        return min(max((dist - _tex_far + _tex_fade) / _tex_fade, 0), 1)
    return dist >= _tex_far


def set_tex_detail(px):
    """Smallest on-screen height of a texel row, in pixels (default 2). A face whose rows
    would be thinner uses a smaller mipmap. Lower is sharper but costs more stamps."""
    global _tex_row_px
    _tex_row_px = px


def _draw_flat_quad(f: Face):
    g = _tmp
    g.tex = 0
    g.color = f.flat
    g.ax = f.ax
    g.ay = f.ay
    g.az = f.az
    g.bx = f.bx
    g.by = f.by
    g.bz = f.bz
    g.cx = f.cx
    g.cy = f.cy
    g.cz = f.cz
    _draw_flat(g)
    g.bx = f.cx
    g.by = f.cy
    g.bz = f.cz
    g.cx = f.dx
    g.cy = f.dy
    g.cz = f.dz
    _draw_flat(g)


def _stamp_strip(l0x, l0y, r0x, r0y, l1x, l1y, r1x, r1y, row, tx):
    """Stamp texture row `row` over the screen quad between boundaries l0 r0 and l1 r1."""
    nv = tx[3]
    lx = (l0x + l1x) / 2
    ly = (l0y + l1y) / 2
    ddx = (r0x + r1x) / 2 - lx
    ddy = (r0y + r1y) / 2 - ly
    size = sqrt(ddx * ddx + ddy * ddy)
    if size < TEX_MIN_PX:
        # too short to stamp at this size: a line of the average color instead
        pen_color(_tex_flat)
        pen_size(max(HAIRLINE, sqrt((l1x - l0x) ** 2 + (l1y - l0y) ** 2)))
        goto(lx, ly)
        pen_down()
        goto(lx + ddx, ly + ddy)
        pen_up()
    elif size > 0.5:
        ux = ddx / size
        uy = ddy / size
        cx = lx + ddx / 2
        cy = ly + ddy / 2
        # signed offsets of the two boundaries across the strip
        s0 = ((l0x + r0x) / 2 - cx) * -uy + ((l0y + r0y) / 2 - cy) * ux
        s1 = ((l1x + r1x) / 2 - cx) * -uy + ((l1y + r1y) / 2 - cy) * ux
        if s0 > s1:
            s0, s1 = s1, s0
        # overlap neighbors slightly so no gaps show
        s0 -= TEX_OVERLAP
        s1 += TEX_OVERLAP
        thick = s1 - s0
        # thickest variant that fits, stamped from edge to edge (usually twice)
        v = nv - 1
        if thick >= size:
            v = 0
        elif thick > 0.001:
            v = min(ceil(ln(size / thick) / ln(2) - 0.000001), nv - 1)
        st = size * exp(-v * ln(2))
        n = 1
        if st < thick:
            n = ceil(thick / st - 0.000001)
        costume(row + v)
        set_size(100 * (size + TEX_OVERLAP * 2) / tx[4 + v])
        point(90 - atan2(ddy, ddx))
        half = size * 0.5 * (abs(ux) + abs(uy))     # on-screen bounding box of the costume
        for k in range(n):
            if n == 1:
                off = (s0 + s1) / 2
            else:
                off = s0 + st / 2 + k * (thick - st) / (n - 1)
            px = cx - uy * off
            py = cy + ux * off
            # fencing would move stamps that are almost fully off stage: skip them
            if (px + half > 15 - _hw and px - half < _hw - 15
                    and py + half > 15 - _hh and py - half < _hh - 15):
                goto(px, py)
                stamp()


def _stamp_row(l0x, l0y, r0x, r0y, l1x, l1y, r1x, r1y, row, tx):
    """Stamp one row, sliced into thinner strips where it is sheared enough to overshoot
    the face edges by more than _tex_spike px."""
    ddx = r0x + r1x - l0x - l1x
    ddy = r0y + r1y - l0y - l1y
    dl = sqrt(ddx * ddx + ddy * ddy)
    k = 1
    if dl > 0.001:
        spike = max(abs((l1x - l0x) * ddx + (l1y - l0y) * ddy),
                    abs((r1x - r0x) * ddx + (r1y - r0y) * ddy)) / dl / 2
        k = min(ceil(spike / _tex_spike), TEX_MAX_SLICES)
    if k <= 1:
        _stamp_strip(l0x, l0y, r0x, r0y, l1x, l1y, r1x, r1y, row, tx)
    else:
        for i in range(k):
            a0 = i / k
            a1 = (i + 1) / k
            _stamp_strip(l0x + (l1x - l0x) * a0, l0y + (l1y - l0y) * a0,
                         r0x + (r1x - r0x) * a0, r0y + (r1y - r0y) * a0,
                         l0x + (l1x - l0x) * a1, l0y + (l1y - l0y) * a1,
                         r0x + (r1x - r0x) * a1, r0y + (r1y - r0y) * a1, row, tx)


def _stamp_pieces(f: Face, t0, t1, r, ph, p):
    """Stamp row r, between edge fractions t0 and t1, in p pieces whose corners are placed
    in view space before projecting, so the texture keeps its perspective along the row.
    Pieces reaching behind the camera are skipped."""
    fl = _focal
    lim = TEX_MAX_PX * TEX_MAX_PX
    pnv = ph[3]
    # view space ends of the two row boundaries
    ax = f.dx + (f.ax - f.dx) * t0
    ay = f.dy + (f.ay - f.dy) * t0
    az = f.dz + (f.az - f.dz) * t0
    bx = f.cx + (f.bx - f.cx) * t0 - ax
    by = f.cy + (f.by - f.cy) * t0 - ay
    bz = f.cz + (f.bz - f.cz) * t0 - az
    cx = f.dx + (f.ax - f.dx) * t1
    cy = f.dy + (f.ay - f.dy) * t1
    cz = f.dz + (f.az - f.dz) * t1
    dx = f.cx + (f.bx - f.cx) * t1 - cx
    dy = f.cy + (f.by - f.cy) * t1 - cy
    dz = f.cz + (f.bz - f.cz) * t1 - cz
    for q in range(p):
        u0 = q / p
        u1 = (q + 1) / p
        w0 = -(az + bz * u0)
        w1 = -(az + bz * u1)
        w2 = -(cz + dz * u0)
        w3 = -(cz + dz * u1)
        if w0 > _near and w1 > _near and w2 > _near and w3 > _near:
            l0x = fl * (ax + bx * u0) / w0
            l0y = fl * (ay + by * u0) / w0
            r0x = fl * (ax + bx * u1) / w1
            r0y = fl * (ay + by * u1) / w1
            l1x = fl * (cx + dx * u0) / w2
            l1y = fl * (cy + dy * u0) / w2
            r1x = fl * (cx + dx * u1) / w3
            r1y = fl * (cy + dy * u1) / w3
            if ((r0x - l0x) ** 2 + (r0y - l0y) ** 2 < lim and (r1x - l1x) ** 2 + (r1y - l1y) ** 2 < lim
                    and abs(l0x) < TEX_FAR_PX and abs(l1x) < TEX_FAR_PX):
                _stamp_row(l0x, l0y, r0x, r0y, l1x, l1y, r1x, r1y, ph[2] + (r * p + q) * pnv, ph)


def _depth_ratio(w0, w1):
    w0 = max(w0, _near)
    w1 = max(w1, _near)
    return max(w0, w1) / min(w0, w1)


def _draw_textured(f: Face):
    """Draw a textured quad in rows or in columns, whichever stays at a steadier depth.
    A strip is mapped evenly along its length, which is only right at a constant depth."""
    wa = -f.az
    wb = -f.bz
    wc = -f.cz
    wd = -f.dz
    across = max(_depth_ratio(wd, wc), _depth_ratio(wa, wb))     # along the rows
    down = max(_depth_ratio(wd, wa), _depth_ratio(wc, wb))       # along the columns
    t0 = f.tex
    nv0 = t0[3]
    levels = t0[6 + nv0]
    link = t0[8 + nv0 + levels + t0[7 + nv0 + levels]]
    # a quad with its top corners joined is a triangle: its columns would all start
    # from one point, so it is always drawn in rows
    joined = (f.cx - f.dx) ** 2 + (f.cy - f.dy) ** 2 + (f.cz - f.dz) ** 2 < 0.000001
    if link and down < across and not joined:
        # the column version: its rows run from the top edge to the bottom edge
        g = _tmp_t
        g.dx = f.dx
        g.dy = f.dy
        g.dz = f.dz
        g.ax = f.cx
        g.ay = f.cy
        g.az = f.cz
        g.cx = f.ax
        g.cy = f.ay
        g.cz = f.az
        g.bx = f.bx
        g.by = f.by
        g.bz = f.bz
        g.tex = t0 + link
        g.color = f.color
        g.flat = f.flat
        g.depth = f.depth
        _draw_tex_quad(g, down)
    else:
        _draw_tex_quad(f, across)


def _draw_tex_quad(f: Face, ratio):
    """Draw a textured quad one texel row at a time; ratio is how much the depth changes
    along a row. Rows that recede or are too long are stamped in pieces placed in 3D."""
    global _tex_flat
    fl = _focal
    near = _near
    tx = f.tex
    t0 = tx
    nv0 = t0[3]
    dist = f.depth / 3
    blend = _ground_on * _in_ground          # ground faces fade into the ground plane
    if dist >= _tex_far:
        if not blend:
            _draw_flat_quad(f)
    else:
        whole = -f.az >= near and -f.bz >= near and -f.cz >= near and -f.dz >= near
        if whole:
            # pick the mipmap level from the on-screen height of the face
            mx = (f.dx + f.cx) / 2
            my = (f.dy + f.cy) / 2
            mz = -(f.dz + f.cz) / 2
            nx = (f.ax + f.bx) / 2
            ny = (f.ay + f.by) / 2
            nz = -(f.az + f.bz) / 2
            span = sqrt((mx / mz - nx / nz) ** 2 + (my / mz - ny / nz) ** 2) * fl
            levels = t0[6 + nv0]
            k = 0
            while k < levels and tx[1] * _tex_row_px > span:
                tx = t0 + t0[7 + nv0 + k]
                k += 1
        elif not blend:
            _draw_flat_quad(f)               # under the rows that will be skipped
        h = tx[1]
        rows = _rows
        # project the left (d to a) and right (c to b) edges at each row boundary
        for i in range(h + 1):
            t = i / h
            j = i * 4
            wl = -(f.dz + (f.az - f.dz) * t)
            wr = -(f.cz + (f.bz - f.cz) * t)
            if wl > near and wr > near:
                rows[j] = fl * (f.dx + (f.ax - f.dx) * t) / wl
                rows[j + 1] = fl * (f.dy + (f.ay - f.dy) * t) / wl
                rows[j + 2] = fl * (f.cx + (f.bx - f.cx) * t) / wr
                rows[j + 3] = fl * (f.cy + (f.by - f.cy) * t) / wr
            else:
                rows[j] = TEX_SKIP
        _tex_flat = f.flat
        base = tx[2]
        nv = tx[3]
        fade = 0
        if dist > _tex_far - _tex_fade:
            if whole and not blend:
                _draw_flat_quad(f)
            fade = (dist - _tex_far + _tex_fade) / _tex_fade * 100
            set_ghost(fade)
        set_brightness(f.color)
        npieces = 0
        if tx == t0:
            npieces = t0[7 + nv0 + t0[6 + nv0]]
        if whole and not blend and fade == 0:
            # rows too long or too far off screen to stamp would leave holes: fill the
            # face flat under them
            j = h * 4
            most = TEX_MAX_PX * (1 + (npieces > 0) + 2 * (npieces > 1))
            if (max((rows[2] - rows[0]) ** 2 + (rows[3] - rows[1]) ** 2,
                    (rows[j + 2] - rows[j]) ** 2 + (rows[j + 3] - rows[j + 1]) ** 2) >= most * most
                    or abs(rows[0]) >= TEX_FAR_PX or abs(rows[j]) >= TEX_FAR_PX):
                _draw_flat_quad(f)
        # receding rows go in pieces: 2 when the depth changes by up to 80%, else 4
        pdepth = 1
        if ratio > 1.25:
            pdepth = 2 + 2 * (ratio > 1.8)
        for r in range(h):
            j = r * 4
            l0x = rows[j]
            l1x = rows[j + 4]
            if l0x == TEX_SKIP or l1x == TEX_SKIP:
                # the row reaches behind the camera: stamp the pieces in front of it
                if npieces > 1:
                    _stamp_pieces(f, r / h, (r + 1) / h, r, t0 + t0[9 + nv0 + t0[6 + nv0]], 4)
            elif abs(l0x) < TEX_FAR_PX and abs(l1x) < TEX_FAR_PX:
                l0y = rows[j + 1]
                r0x = rows[j + 2]
                r0y = rows[j + 3]
                l1y = rows[j + 5]
                r1x = rows[j + 6]
                r1y = rows[j + 7]
                size = sqrt(max((r0x - l0x) ** 2 + (r0y - l0y) ** 2, (r1x - l1x) ** 2 + (r1y - l1y) ** 2))
                p = pdepth
                while p < 4 and size >= TEX_MAX_PX * p:
                    p = p * 2
                if p > 1 and npieces >= p / 2:
                    _stamp_pieces(f, r / h, (r + 1) / h, r, t0 + t0[8 + nv0 + t0[6 + nv0] + (p > 2)], p)
                elif size < TEX_MAX_PX:
                    _stamp_row(l0x, l0y, r0x, r0y, l1x, l1y, r1x, r1y, base + r * nv, tx)
        unfence()                # back to the pen costume, unfenced
        point(90)
        set_brightness(0)
        if fade > 0:
            set_ghost(0)
        if _edge >= 0 and whole:
            pen_color(_edge)
            pen_size(HAIRLINE)
            goto(rows[0], rows[1])
            pen_down()
            goto(rows[2], rows[3])
            goto(rows[h * 4 + 2], rows[h * 4 + 3])
            goto(rows[h * 4], rows[h * 4 + 1])
            goto(rows[0], rows[1])
            pen_up()
