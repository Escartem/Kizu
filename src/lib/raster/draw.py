"""Per-mesh transform and culling, lighting, near plane clipping, and the triangle filler."""

from r3d.camera import *
from raster.setup import *
from raster.mesh import *

_ra_vx = array(0)           # view space vertices of the mesh being drawn
_ra_vy = array(0)
_ra_vz = array(0)
_ra_ci = array(18)          # triangle to clip: x y depth u t shade per corner
_ra_co = array(24)          # clipped polygon, up to 4 corners
_ra_tris = 0                # triangles filled this frame
_ra_tb = 0                  # texture of the current triangle: first texel, width, height
_ra_tw = 0
_ra_th = 0
_ra_tsz = 0                 # texels in one shade
_ra_tex = 0                 # texture descriptor, for its mipmap levels
_ra_levels = 1
_ra_tarea = 0               # twice the triangle area in level 0 texels
_ra_bias = 0.5              # added to the mipmap level before rounding down
_ra_wrap = 0                # 1 when the texture repeats on this triangle
_ra_lit = 0                 # 1 when the texture has shades: lighting picks one per pixel
_ra_dzx = 0                 # gradients along x and y of 1/depth and of u, t, shade over depth
_ra_dzy = 0
_ra_dux = 0
_ra_duy = 0
_ra_dvx = 0
_ra_dvy = 0
_ra_dsx = 0
_ra_dsy = 0
_ra_ax = 0                  # first corner, where the gradients start
_ra_ay = 0
_ra_az = 0
_ra_au = 0
_ra_av = 0
_ra_as = 0
_ra_kl = 0                  # slope of the long edge, in x per row
_ra_left = 0                # 1 when the long edge is on the left


def raster_draw(m, tex, model):
    """Draw mesh m with a texture loaded with pixels=1, placed by the model matrix.
    Returns 0 when the whole mesh is out of view."""
    global _ra_tb, _ra_tw, _ra_th, _ra_tsz, _ra_wrap, _ra_lit, _ra_tex, _ra_levels, _ra_tarea
    mat_mul(_mv, _view, model)
    mv = _mv
    if not _ra_visible(m, mv):
        return 0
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
    nv = m[0]
    while len(_ra_vx) < nv:
        append(_ra_vx, 0)
        append(_ra_vy, 0)
        append(_ra_vz, 0)
    p = m + 6
    for i in range(nv):
        x = p[0]
        y = p[1]
        z = p[2]
        _ra_vx[i] = m0 * x + m1 * y + m2 * z + m3
        _ra_vy[i] = m4 * x + m5 * y + m6 * z + m7
        _ra_vz[i] = m8 * x + m9 * y + m10 * z + m11
        p += 3

    tw = tex[0]
    th = tex[1]
    shades = tex[2]
    _ra_tex = tex
    _ra_levels = tex[3]
    _ra_tw = tw
    _ra_th = th
    _ra_tsz = tw * th
    _ra_tb = tex[4]
    _ra_lit = shades > 1
    if _ra_lit:
        _ra_lights_to_view()
    near = _ra_near
    sf = _focal / _ra_res
    ox = _ra_w / 2 - 0.5
    oy = _ra_h / 2 - 0.5
    sa = 0
    sb = 0
    sc = 0
    t = p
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
            if _ra_lit:
                k = 1 / sqrt(nx * nx + ny * ny + nz * nz)
                nx *= k
                ny *= k
                nz *= k
                sa = _ra_shade(shades, ax, ay, az, nx, ny, nz)
                sb = _ra_shade(shades, bx, by, bz, nx, ny, nz)
                sc = _ra_shade(shades, cx, cy, cz, nx, ny, nz)
            da = -az
            db = -bz
            dc = -cz
            if da >= near and db >= near and dc >= near:
                ka = 1 / da
                kb = 1 / db
                kc = 1 / dc
                _ra_tri(ax * ka * sf + ox, ay * ka * sf + oy, ka, t[3] * su * ka, t[4] * sv * ka, sa * ka,
                        bx * kb * sf + ox, by * kb * sf + oy, kb, t[5] * su * kb, t[6] * sv * kb, sb * kb,
                        cx * kc * sf + ox, cy * kc * sf + oy, kc, t[7] * su * kc, t[8] * sv * kc, sc * kc)
            elif da >= near or db >= near or dc >= near:
                _ra_ci[0] = ax
                _ra_ci[1] = ay
                _ra_ci[2] = da
                _ra_ci[3] = t[3] * su
                _ra_ci[4] = t[4] * sv
                _ra_ci[5] = sa
                _ra_ci[6] = bx
                _ra_ci[7] = by
                _ra_ci[8] = db
                _ra_ci[9] = t[5] * su
                _ra_ci[10] = t[6] * sv
                _ra_ci[11] = sb
                _ra_ci[12] = cx
                _ra_ci[13] = cy
                _ra_ci[14] = dc
                _ra_ci[15] = t[7] * su
                _ra_ci[16] = t[8] * sv
                _ra_ci[17] = sc
                _ra_clip(sf, ox, oy)
        t += RA_TRI
    return 1


def _ra_visible(m, mv):
    """Whether the bounding sphere of m reaches into the view."""
    cx = m[2]
    cy = m[3]
    cz = m[4]
    r = m[5]
    x = mv[0] * cx + mv[1] * cy + mv[2] * cz + mv[3]
    y = mv[4] * cx + mv[5] * cy + mv[6] * cz + mv[7]
    d = -(mv[8] * cx + mv[9] * cy + mv[10] * cz + mv[11])
    f = _focal
    kx = sqrt(f * f + _hw * _hw)
    ky = sqrt(f * f + _hh * _hh)
    out = (d + r < _ra_near) or (abs(x) * f - _hw * d > r * kx) or (abs(y) * f - _hh * d > r * ky)
    return not out


def _ra_clip(sf, ox, oy):
    """Clip the triangle in _ra_ci to the near plane, then fill what is left."""
    near = _ra_near
    n = 0
    for k in range(3):
        pk = k * 6
        pj = ((k + 1) % 3) * 6
        dk = _ra_ci[pk + 2]
        dj = _ra_ci[pj + 2]
        if dk >= near:
            for c in range(6):
                _ra_co[n * 6 + c] = _ra_ci[pk + c]
            n += 1
        if (dk >= near) != (dj >= near):
            s = (near - dk) / (dj - dk)
            for c in range(6):
                _ra_co[n * 6 + c] = _ra_ci[pk + c] + (_ra_ci[pj + c] - _ra_ci[pk + c]) * s
            n += 1
    for k in range(n):
        p = k * 6
        w = 1 / _ra_co[p + 2]
        _ra_co[p] = _ra_co[p] * w * sf + ox
        _ra_co[p + 1] = _ra_co[p + 1] * w * sf + oy
        _ra_co[p + 2] = w
        _ra_co[p + 3] = _ra_co[p + 3] * w
        _ra_co[p + 4] = _ra_co[p + 4] * w
        _ra_co[p + 5] = _ra_co[p + 5] * w
    if n >= 3:
        _ra_tri(_ra_co[0], _ra_co[1], _ra_co[2], _ra_co[3], _ra_co[4], _ra_co[5],
                _ra_co[6], _ra_co[7], _ra_co[8], _ra_co[9], _ra_co[10], _ra_co[11],
                _ra_co[12], _ra_co[13], _ra_co[14], _ra_co[15], _ra_co[16], _ra_co[17])
    if n == 4:
        _ra_tri(_ra_co[0], _ra_co[1], _ra_co[2], _ra_co[3], _ra_co[4], _ra_co[5],
                _ra_co[12], _ra_co[13], _ra_co[14], _ra_co[15], _ra_co[16], _ra_co[17],
                _ra_co[18], _ra_co[19], _ra_co[20], _ra_co[21], _ra_co[22], _ra_co[23])


def _ra_tri(ax, ay, az, au, av, sa, bx, by, bz, bu, bv, sb, cx, cy, cz, cu, cv, sc):
    """Fill a projected triangle. x and y are buffer pixels, z is 1 / depth, and u, v
    (texel coordinates) and s (shade) are divided by depth. Pixel centers sit on whole
    coordinates."""
    global _ra_dzx, _ra_dzy, _ra_dux, _ra_duy, _ra_dvx, _ra_dvy, _ra_dsx, _ra_dsy
    global _ra_ax, _ra_ay, _ra_az, _ra_au, _ra_av, _ra_as, _ra_kl, _ra_left, _ra_tris
    global _ra_tb, _ra_tw, _ra_th, _ra_tsz
    if ay > by:
        ax, ay, az, au, av, sa, bx, by, bz, bu, bv, sb = bx, by, bz, bu, bv, sb, ax, ay, az, au, av, sa
    if by > cy:
        bx, by, bz, bu, bv, sb, cx, cy, cz, cu, cv, sc = cx, cy, cz, cu, cv, sc, bx, by, bz, bu, bv, sb
    if ay > by:
        ax, ay, az, au, av, sa, bx, by, bz, bu, bv, sb = bx, by, bz, bu, bv, sb, ax, ay, az, au, av, sa
    y0 = max(ceil(ay), 0)
    y2 = min(ceil(cy), _ra_h)
    e1x = bx - ax
    e1y = by - ay
    e2x = cx - ax
    e2y = cy - ay
    area = e1x * e2y - e2x * e1y
    if y2 > y0 and area != 0:
        _ra_tris += 1
        k = 1 / area
        _ra_dzx = ((bz - az) * e2y - (cz - az) * e1y) * k
        _ra_dzy = ((cz - az) * e1x - (bz - az) * e2x) * k
        _ra_dux = ((bu - au) * e2y - (cu - au) * e1y) * k
        _ra_duy = ((cu - au) * e1x - (bu - au) * e2x) * k
        _ra_dvx = ((bv - av) * e2y - (cv - av) * e1y) * k
        _ra_dvy = ((cv - av) * e1x - (bv - av) * e2x) * k
        _ra_dsx = ((sb - sa) * e2y - (sc - sa) * e1y) * k
        _ra_dsy = ((sc - sa) * e1x - (sb - sa) * e2x) * k
        if _ra_levels > 1:
            # one buffer pixel should cover about one texel: each level halves that ratio twice
            lv = floor(ln(max(_ra_tarea / abs(area), 0.000001)) * 0.7213 + _ra_bias)
            lv = min(max(lv, 0), _ra_levels - 1)
            d = _ra_tex + 4 + lv * 3
            _ra_tb = d[0]
            ku = d[1] / _ra_tex[0]
            kv = d[2] / _ra_tex[1]
            _ra_tw = d[1]
            _ra_th = d[2]
            _ra_tsz = d[1] * d[2]
            au *= ku
            _ra_dux *= ku
            _ra_duy *= ku
            av *= kv
            _ra_dvx *= kv
            _ra_dvy *= kv
        _ra_ax = ax
        _ra_ay = ay
        _ra_az = az
        _ra_au = au
        _ra_av = av
        _ra_as = sa
        _ra_kl = e2x / e2y
        _ra_left = area > 0
        ym = min(max(ceil(by), y0), y2)
        if ym > y0:
            _ra_rows(y0, ym, ax, ay, e1x / e1y)
        if y2 > ym:
            _ra_rows(ym, y2, bx, by, (cx - bx) / (cy - by))


def _ra_rows(y0, y1, sx, sy, ks):
    """Rows y0 to y1 - 1, between the long edge and the short edge through (sx, sy)."""
    w = _ra_w
    for y in range(y0, y1):
        xl = _ra_ax + (y - _ra_ay) * _ra_kl
        xr = sx + (y - sy) * ks
        if not _ra_left:
            xl, xr = xr, xl
        x0 = max(ceil(xl), 0)
        x1 = min(ceil(xr), w)
        if x1 > x0:
            dx = x0 - _ra_ax
            dy = y - _ra_ay
            z = _ra_az + dx * _ra_dzx + dy * _ra_dzy
            u = _ra_au + dx * _ra_dux + dy * _ra_duy
            v = _ra_av + dx * _ra_dvx + dy * _ra_dvy
            if _ra_lit:
                s = _ra_as + dx * _ra_dsx + dy * _ra_dsy
                _ra_span_lit(y * w + x0, x1 - x0, z, u, v, s)
            elif _ra_wrap:
                _ra_span_wrap(y * w + x0, x1 - x0, z, u, v)
            else:
                _ra_span(y * w + x0, x1 - x0, z, u, v)


def _ra_span(i, n, z, u, v):
    """n pixels from buffer index i: depth test, then one texel each."""
    base = _ra_base
    tb = _ra_tb
    tw = _ra_tw
    dz = _ra_dzx
    du = _ra_dux
    dv = _ra_dvx
    for k in range(n):
        q = z + base
        if q > _ra_zb[i]:
            _ra_zb[i] = q
            w = 1 / z
            _ra_cb[i] = _texels[tb + floor(u * w) + tw * floor(v * w)]
        z += dz
        u += du
        v += dv
        i += 1


def _ra_span_wrap(i, n, z, u, v):
    """_ra_span for textures that repeat."""
    base = _ra_base
    tb = _ra_tb
    tw = _ra_tw
    th = _ra_th
    dz = _ra_dzx
    du = _ra_dux
    dv = _ra_dvx
    for k in range(n):
        q = z + base
        if q > _ra_zb[i]:
            _ra_zb[i] = q
            w = 1 / z
            _ra_cb[i] = _texels[tb + floor(u * w) % tw + tw * (floor(v * w) % th)]
        z += dz
        u += du
        v += dv
        i += 1


def _ra_span_lit(i, n, z, u, v, s):
    """_ra_span_wrap with a shade per pixel."""
    base = _ra_base
    tb = _ra_tb
    tw = _ra_tw
    th = _ra_th
    tsz = _ra_tsz
    dz = _ra_dzx
    du = _ra_dux
    dv = _ra_dvx
    ds = _ra_dsx
    for k in range(n):
        q = z + base
        if q > _ra_zb[i]:
            _ra_zb[i] = q
            w = 1 / z
            _ra_cb[i] = _texels[tb + floor(s * w) * tsz + floor(u * w) % tw + tw * (floor(v * w) % th)]
        z += dz
        u += du
        v += dv
        s += ds
        i += 1


def raster_detail(bias):
    """Mipmap bias: 0 is sharpest, 1 uses textures half as detailed. Coarser textures give
    longer runs of one color, so fewer pen lines per frame."""
    global _ra_bias
    _ra_bias = bias + 0.5


def raster_triangles():
    """Triangles filled since the last raster_present."""
    return _ra_tris
