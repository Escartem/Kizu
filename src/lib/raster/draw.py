"""Meshes: transform, culling and lighting, then the shared filler in fill.py."""

from r3d.camera import *
from raster.setup import *
from raster.mesh import *
from raster.fill import *

_ra_vx = array(0)           # view space vertices of the mesh being drawn
_ra_vy = array(0)
_ra_vz = array(0)


def raster_draw(m, tex, model):
    """Draw mesh m with a texture loaded with pixels=1, placed by the model matrix.
    Returns 0 when the whole mesh is out of view."""
    global _ra_wrap, _ra_tarea
    mat_mul(_mv, _view, model)
    if not _ra_visible(m, _mv):
        return 0
    _ra_transform(m + 6, m[0], _mv)
    _ra_set_tex(tex)
    shades = tex[2]
    tw = tex[0]
    th = tex[1]
    lit = _ra_lit
    if lit:
        _ra_lights_to_view()
    sa = 0
    sb = 0
    sc = 0
    t = m + 6 + m[0] * 3
    for i in range(m[1]):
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
        nx = uy * vz - uz * vy
        ny = uz * vx - ux * vz
        nz = ux * vy - uy * vx
        if nx * ax + ny * ay + nz * az < 0:
            _ra_wrap = t[9]
            su = tw
            sv = th
            if not _ra_wrap:
                su = tw - 0.01
                sv = th - 0.01
            if _ra_levels > 1:
                _ra_tarea = abs((t[5] - t[3]) * (t[8] - t[4]) - (t[7] - t[3]) * (t[6] - t[4])) * tw * th
            if lit:
                k = 1 / sqrt(nx * nx + ny * ny + nz * nz)
                nx *= k
                ny *= k
                nz *= k
                sa = _ra_shade(shades, ax, ay, az, nx, ny, nz)
                sb = _ra_shade(shades, bx, by, bz, nx, ny, nz)
                sc = _ra_shade(shades, cx, cy, cz, nx, ny, nz)
            _ra_corner(0, ax, ay, -az, t[3] * su, t[4] * sv, sa, 0, 0)
            _ra_corner(1, bx, by, -bz, t[5] * su, t[6] * sv, sb, 0, 0)
            _ra_corner(2, cx, cy, -cz, t[7] * su, t[8] * sv, sc, 0, 0)
            _ra_face()
        t += RA_TRI
    return 1


def _ra_transform(p, nv, mv):
    """Vertices from p (x y z each) to view space, in _ra_vx, _ra_vy and _ra_vz."""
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
    while len(_ra_vx) < nv:
        append(_ra_vx, 0)
        append(_ra_vy, 0)
        append(_ra_vz, 0)
    for i in range(nv):
        x = p[0]
        y = p[1]
        z = p[2]
        _ra_vx[i] = m0 * x + m1 * y + m2 * z + m3
        _ra_vy[i] = m4 * x + m5 * y + m6 * z + m7
        _ra_vz[i] = m8 * x + m9 * y + m10 * z + m11
        p += 3


def _ra_visible(m, mv):
    """Whether the bounding sphere of m reaches into the view."""
    return _ra_sphere_depth(m[2], m[3], m[4], m[5], mv) > -1


def _ra_sphere_depth(cx, cy, cz, r, mv):
    """Depth of a sphere's center when it reaches into the view, else -1."""
    x = mv[0] * cx + mv[1] * cy + mv[2] * cz + mv[3]
    y = mv[4] * cx + mv[5] * cy + mv[6] * cz + mv[7]
    d = -(mv[8] * cx + mv[9] * cy + mv[10] * cz + mv[11])
    f = _focal
    kx = sqrt(f * f + _hw * _hw)
    ky = sqrt(f * f + _hh * _hh)
    out = (d + r < _ra_near) or (abs(x) * f - _hw * d > r * kx) or (abs(y) * f - _hh * d > r * ky)
    if out:
        return -1
    return max(d, 0)
