"""Per-frame transform, culling, lighting, depth sorting and drawing."""

from gfx import *

OT_SIZE = 1024       # depth buckets
_faces: list[Face] = None
_nfaces = 0
_maxfaces = 0
_ot = 0             # head face of each depth bucket
_zmin = 0
_zmax = 0
_drawn = 0          # faces drawn last frame
_nground = 0        # the first _nground faces belong to draw_ground
_in_ground = 0      # 1 while the draw_ground faces are drawn


class Face:             # a lit, view space triangle or particle waiting to be drawn
    ax: float
    ay: float
    az: float
    bx: float
    by: float
    bz: float
    cx: float
    cy: float
    cz: float
    color: int          # shaded color, or the brightness effect for textured faces
    depth: float
    next: Face
    tex: int            # texture descriptor, 0 for flat triangles, -1 for particles
    dx: float           # fourth corner, for textured quads
    dy: float
    dz: float
    flat: int           # shaded average color, for textured faces drawn flat


def begin_frame():
    """Start a frame. Call before drawing meshes."""
    global _nfaces, _nground
    _nfaces = 0
    _nground = 0


def draw_ground(m: Mesh, model):
    """Like draw_mesh, but drawn before every other face so large floor triangles
    never cover objects standing on them. Call it first in the frame."""
    global _nground
    draw_mesh(m, model)
    _nground = _nfaces


def draw_mesh(m: Mesh, model):
    """Queue a mesh placed by the model matrix for this frame."""
    global _nfaces, _zmin, _zmax
    mat_mul(_mv, _view, model)
    mv = _mv
    m0 = mv[0]
    m1 = mv[1]
    m2 = mv[2]
    m3 = mv[3]
    m4 = mv[4]
    m5 = mv[5]
    m6 = mv[6]
    m7 = mv[7]
    m8 = mv[8]
    m9 = mv[9]
    m10 = mv[10]
    m11 = mv[11]
    pos = m.pos
    view = m.view
    for i in range(m.nv):
        p = pos[i]
        q = view[i]
        x = p.x
        y = p.y
        z = p.z
        q.x = m0 * x + m1 * y + m2 * z + m3
        q.y = m4 * x + m5 * y + m6 * z + m7
        q.z = m8 * x + m9 * y + m10 * z + m11

    fl = _focal
    near = _near
    hw = _hw
    hh = _hh
    amb = _ambient
    lx = _vlx
    ly = _vly
    lz = _vlz
    upx = _view[1]          # world up, in view space
    upy = _view[5]
    upz = _view[9]
    t = m.tri
    for i in range(m.nt):
        va = view[t[0]]
        vb = view[t[1]]
        vc = view[t[2]]
        ax = va.x
        ay = va.y
        az = va.z
        bx = vb.x
        by = vb.y
        bz = vb.z
        cx = vc.x
        cy = vc.y
        cz = vc.z
        ux = bx - ax
        uy = by - ay
        uz = bz - az
        vx = cx - ax
        vy = cy - ay
        vz = cz - az
        nx = uy * vz - uz * vy
        ny = uz * vx - ux * vz
        nz = ux * vy - uy * vx
        # front facing when the normal points back at the camera
        if nx * ax + ny * ay + nz * az < 0:
            wa = -az
            wb = -bz
            wc = -cz
            out = wa < near and wb < near and wc < near
            out = out or (fl * ax > hw * wa and fl * bx > hw * wb and fl * cx > hw * wc)
            out = out or (-fl * ax > hw * wa and -fl * bx > hw * wb and -fl * cx > hw * wc)
            out = out or (fl * ay > hh * wa and fl * by > hh * wb and fl * cy > hh * wc)
            out = out or (-fl * ay > hh * wa and -fl * by > hh * wb and -fl * cy > hh * wc)
            if not out and _nfaces < _maxfaces:
                nl = sqrt(nx * nx + ny * ny + nz * nz)
                k = (nx * lx + ny * ly + nz * lz) / nl
                k = k * (k > 0)                         # branchless max(k, 0), faster than an if
                col = t[3]
                f = _faces[_nfaces]
                f.ax = ax
                f.ay = ay
                f.az = az
                f.bx = bx
                f.by = by
                f.bz = bz
                f.cx = cx
                f.cy = cy
                f.cz = cz
                f.tex = 0
                if _sky_on:
                    f.color = _sky_shade(col, k, (nx * upx + ny * upy + nz * upz) / nl, (wa + wb + wc) / 3)
                else:
                    k = amb + (1 - amb) * k
                    f.color = (round(floor(col / 65536) * k) * 65536 + round(floor(col / 256) % 256 * k) * 256
                               + round(col % 256 * k))
                d = wa + wb + wc
                f.depth = d
                if _nfaces == 0:
                    _zmin = d
                    _zmax = d
                elif d < _zmin:
                    _zmin = d
                elif d > _zmax:
                    _zmax = d
                _nfaces += 1
        t += 4

    if TEXTURES:
        q = m.quad
        for i in range(m.nq):
            va = view[q[0]]
            vb = view[q[1]]
            vc = view[q[2]]
            vd = view[q[3]]
            ax = va.x
            ay = va.y
            az = va.z
            bx = vb.x
            by = vb.y
            bz = vb.z
            cx = vc.x
            cy = vc.y
            cz = vc.z
            dx = vd.x
            dy = vd.y
            dz = vd.z
            ux = bx - ax
            uy = by - ay
            uz = bz - az
            vx = cx - ax
            vy = cy - ay
            vz = cz - az
            nx = uy * vz - uz * vy
            ny = uz * vx - ux * vz
            nz = ux * vy - uy * vx
            if nx * ax + ny * ay + nz * az < 0:
                wa = -az
                wb = -bz
                wc = -cz
                wd = -dz
                out = wa < near and wb < near and wc < near and wd < near
                out = out or (fl * ax > hw * wa and fl * bx > hw * wb and fl * cx > hw * wc
                              and fl * dx > hw * wd)
                out = out or (-fl * ax > hw * wa and -fl * bx > hw * wb and -fl * cx > hw * wc
                              and -fl * dx > hw * wd)
                out = out or (fl * ay > hh * wa and fl * by > hh * wb and fl * cy > hh * wc
                              and fl * dy > hh * wd)
                out = out or (-fl * ay > hh * wa and -fl * by > hh * wb and -fl * cy > hh * wc
                              and -fl * dy > hh * wd)
                if not out and _nfaces < _maxfaces:
                    nl = sqrt(nx * nx + ny * ny + nz * nz)
                    k = (nx * lx + ny * ly + nz * lz) / nl
                    k = k * (k > 0)                     # branchless max(k, 0)
                    f = _faces[_nfaces]
                    f.ax = ax
                    f.ay = ay
                    f.az = az
                    f.bx = bx
                    f.by = by
                    f.bz = bz
                    f.cx = cx
                    f.cy = cy
                    f.cz = cz
                    f.dx = dx
                    f.dy = dy
                    f.dz = dz
                    tx = q[4]
                    f.tex = tx
                    avg = tx[4 + tx[3]]
                    dist = (wa + wb + wc + wd) / 4
                    fc = 0
                    if _sky_on:
                        fc = _sky_shade(avg, k, (nx * upx + ny * upy + nz * upz) / nl, dist)
                    else:
                        fc = _shade(avg, amb + (1 - amb) * k)
                    # brightness is additive: move the average texel to the shaded average
                    f.color = (_luma(fc) - tx[5 + tx[3]] * 255) / 2.55
                    # drawn flat, the face matches its stamps up close and its fog far away
                    f.flat = _mix(_tex_look(avg, fc), fc, _tex_blend(dist))
                    d = (wa + wb + wc + wd) * 0.75      # same scale as the 3-vertex sum of triangles
                    f.depth = d
                    if _nfaces == 0:
                        _zmin = d
                        _zmax = d
                    elif d < _zmin:
                        _zmin = d
                    elif d > _zmax:
                        _zmax = d
                    _nfaces += 1
            q += 5


def draw_particle(x, y, z, size, color, alpha):
    """Queue a round particle at world point (x, y, z), sorted with the faces. size is a
    diameter in world units, alpha goes from 0 (invisible) to 1."""
    global _nfaces
    v = _view
    w = -(v[8] * x + v[9] * y + v[10] * z + v[11])
    if w > _near and _nfaces < _maxfaces and alpha > 0.004:
        vx = v[0] * x + v[1] * y + v[2] * z + v[3]
        vy = v[4] * x + v[5] * y + v[6] * z + v[7]
        s = size * _focal / w
        if abs(vx * _focal / w) < _hw + s and abs(vy * _focal / w) < _hh + s:
            f = _faces[_nfaces]
            f.ax = vx
            f.ay = vy
            f.az = -w
            f.bx = s
            f.by = alpha
            f.tex = -1
            if _sky_on and _fog > 0:
                color = _mix(_sky_hor, color, exp(-_fog * w))
            f.color = color
            f.depth = w * 3
            _nfaces += 1


def end_frame():
    """Clear the pen layer and draw the queued faces, far to near."""
    global _drawn, _in_ground
    pen_clear()
    if _sky_on:
        _draw_sky()
    else:
        fill_background(_bg)
    _drawn = _nfaces
    _in_ground = 1
    _sort_draw(0, _nground)         # ground layer first
    _in_ground = 0
    _sort_draw(_nground, _nfaces)


def _sort_draw(first, last):
    """Bucket the faces from index first up to last (excluded) by depth and draw them far to near."""
    if last > first:
        zmin = _faces[first].depth
        zmax = zmin
        for i in range(first, last):
            d = _faces[i].depth
            zmin = min(zmin, d)
            zmax = max(zmax, d)
        scale = 0
        if zmax > zmin:
            scale = (OT_SIZE - 1) / (zmax - zmin)
        ot = _ot
        for i in range(first, last):
            f = _faces[i]
            b = floor((f.depth - zmin) * scale)
            f.next = ot[b]
            ot[b] = f
        b = OT_SIZE - 1
        while b >= 0:
            f = ot[b]
            ot[b] = 0          # empty the bucket for the next frame
            while f:
                _draw_face(f)
                f = f.next
            b -= 1


def faces_drawn():
    """Number of faces drawn by the last end_frame."""
    return _drawn


def _draw_face(f: Face):
    if f.tex < 0:
        _draw_dot(f)
    elif TEXTURES and f.tex:        # TEXTURES is a compile-time constant
        _draw_textured(f)
    else:
        _draw_flat(f)


def _draw_dot(f: Face):
    w = -f.az
    pen_color(round(min(max(f.by, 0.004), 1) * 255) * 16777216 + f.color)
    pen_size(max(f.bx, HAIRLINE))
    goto(_focal * f.ax / w, _focal * f.ay / w)
    pen_down()
    pen_up()


def _draw_flat(f: Face):
    fl = _focal
    near = _near
    wa = -f.az
    wb = -f.bz
    wc = -f.cz
    ok = 0
    if wa >= near and wb >= near and wc >= near:
        sax = fl * f.ax / wa
        say = fl * f.ay / wa
        sbx = fl * f.bx / wb
        sby = fl * f.by / wb
        scx = fl * f.cx / wc
        scy = fl * f.cy / wc
        ok = (abs(sax) < _guard and abs(say) < _guard and abs(sbx) < _guard
              and abs(sby) < _guard and abs(scx) < _guard and abs(scy) < _guard)
    if ok:
        fill_triangle(sax, say, sbx, sby, scx, scy, f.color)
    else:
        _clip_face(f)


def _luma(c):
    return 0.299 * floor(c / 65536) + 0.587 * (floor(c / 256) % 256) + 0.114 * (c % 256)


def _tex_look(avg, lit):
    """The average color of a texture as its stamps show it when lit to the color lit:
    the brightness effect shifts every channel by the same amount, keeping the hue."""
    d = _luma(lit) - _luma(avg)
    return (round(min(max(floor(avg / 65536) + d, 0), 255)) * 65536
            + round(min(max(floor(avg / 256) % 256 + d, 0), 255)) * 256
            + round(min(max(avg % 256 + d, 0), 255)))


def _shade(color, k):
    return (round(floor(color / 65536) * k) * 65536 + round(floor(color / 256) % 256 * k) * 256
            + round(color % 256 * k))
