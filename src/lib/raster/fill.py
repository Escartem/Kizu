"""Near plane clipping, projection and the pixel filler, shared by meshes and worlds.

A triangle is set up corner by corner with _ra_corner, in view space: x, y, depth, then
the texture coordinates u and t in texels, the shade s, and the lightmap coordinates p and
q in lightmap texels. _ra_face clips, projects and fills it.
"""

from raster.setup import *

_ra_ci = array(24)          # the triangle: x y depth u t s p q per corner
_ra_co = array(32)          # after clipping and projection, up to 4 corners: x y 1/depth, and
                            # u t s p q divided by depth
_ra_sf = 1                  # projection: pixels per unit at depth 1, and the center
_ra_ox = 0
_ra_oy = 0
_ra_tris = 0                # triangles filled this frame
_ra_tb = 0                  # texture of the current triangle: first texel, width, height
_ra_tw = 0
_ra_th = 0
_ra_tsz = 0                 # texels in one shade of the current level
_ra_tex = 0                 # texture descriptor, for its mipmap levels
_ra_levels = 1
_ra_tarea = 0               # twice the triangle area in level 0 texels
_ra_bias = 0.5              # added to the mipmap level before rounding down
_ra_wrap = 0                # 1 when the texture repeats on this triangle
_ra_lit = 0                 # 1 when the shade comes from the corners (meshes with shades)
_ra_lm = 0                  # 1 when the shade comes from a lightmap (worlds)
_ra_lb = 0                  # lightmap: first texel and width
_ra_lw = 0
_ra_lo = 0                  # shades added to the lightmap's, for props that moved
_ra_lmax = 0                # darkest shade they may get
_ra_dzx = 0                 # gradients along x and y
_ra_dzy = 0
_ra_dux = 0
_ra_duy = 0
_ra_dvx = 0
_ra_dvy = 0
_ra_dsx = 0
_ra_dsy = 0
_ra_dpx = 0
_ra_dpy = 0
_ra_dqx = 0
_ra_dqy = 0
_ra_ax = 0                  # first corner, where the gradients start
_ra_ay = 0
_ra_az = 0
_ra_au = 0
_ra_av = 0
_ra_as = 0
_ra_ap = 0
_ra_aq = 0
_ra_kl = 0                  # slope of the long edge, in x per row
_ra_left = 0                # 1 when the long edge is on the left


def _ra_set_tex(tex):
    """Use a texture loaded with pixels=1 (or by a world) for the next triangles."""
    global _ra_tex, _ra_tw, _ra_th, _ra_tsz, _ra_tb, _ra_levels, _ra_lit
    _ra_tex = tex
    _ra_tw = tex[0]
    _ra_th = tex[1]
    _ra_tsz = tex[0] * tex[1]
    _ra_tb = tex[4]
    _ra_levels = tex[3]
    _ra_lit = tex[2] > 1 and not _ra_lm


def _ra_corner(k, x, y, d, u, t, s, p, q):
    o = k * 8
    _ra_ci[o] = x
    _ra_ci[o + 1] = y
    _ra_ci[o + 2] = d
    _ra_ci[o + 3] = u
    _ra_ci[o + 4] = t
    _ra_ci[o + 5] = s
    _ra_ci[o + 6] = p
    _ra_ci[o + 7] = q


def _ra_face():
    """Clip the triangle in _ra_ci to the near plane, project it, and fill it."""
    near = _ra_near
    n = 0
    if _ra_ci[2] >= near and _ra_ci[10] >= near and _ra_ci[18] >= near:
        for c in range(24):
            _ra_co[c] = _ra_ci[c]
        n = 3
    else:
        for k in range(3):
            pk = k * 8
            pj = ((k + 1) % 3) * 8
            dk = _ra_ci[pk + 2]
            dj = _ra_ci[pj + 2]
            if dk >= near:
                for c in range(8):
                    _ra_co[n * 8 + c] = _ra_ci[pk + c]
                n += 1
            if (dk >= near) != (dj >= near):
                # always from the corner in front, so the two triangles sharing this edge
                # get the exact same point and leave no crack between them
                pa = pk
                pb = pj
                if dj >= near:
                    pa = pj
                    pb = pk
                da = _ra_ci[pa + 2]
                s = (near - da) / (_ra_ci[pb + 2] - da)
                for c in range(8):
                    _ra_co[n * 8 + c] = _ra_ci[pa + c] + (_ra_ci[pb + c] - _ra_ci[pa + c]) * s
                n += 1
    sf = _ra_sf
    for k in range(n):
        p = k * 8
        w = 1 / _ra_co[p + 2]
        _ra_co[p] = _ra_co[p] * w * sf + _ra_ox
        _ra_co[p + 1] = _ra_co[p + 1] * w * sf + _ra_oy
        _ra_co[p + 2] = w
        for c in range(3, 8):
            _ra_co[p + c] = _ra_co[p + c] * w
    if n >= 3:
        _ra_tri(0, 8, 16)
    if n == 4:
        _ra_tri(0, 16, 24)


def _ra_tri(i, j, k):
    """Fill the projected triangle whose corners start at i, j and k in _ra_co. x and y are
    buffer pixels with pixel centers on whole numbers."""
    global _ra_dzx, _ra_dzy, _ra_dux, _ra_duy, _ra_dvx, _ra_dvy, _ra_dsx, _ra_dsy
    global _ra_dpx, _ra_dpy, _ra_dqx, _ra_dqy, _ra_ax, _ra_ay, _ra_az, _ra_au, _ra_av
    global _ra_as, _ra_ap, _ra_aq, _ra_kl, _ra_left, _ra_tris, _ra_tb, _ra_tw, _ra_th, _ra_tsz
    if _ra_co[i + 1] > _ra_co[j + 1]:
        i, j = j, i
    if _ra_co[j + 1] > _ra_co[k + 1]:
        j, k = k, j
    if _ra_co[i + 1] > _ra_co[j + 1]:
        i, j = j, i
    ax = _ra_co[i]
    ay = _ra_co[i + 1]
    bx = _ra_co[j]
    by = _ra_co[j + 1]
    cx = _ra_co[k]
    cy = _ra_co[k + 1]
    y0 = max(ceil(ay), 0)
    y2 = min(ceil(cy), _ra_h)
    e1x = bx - ax
    e1y = by - ay
    e2x = cx - ax
    e2y = cy - ay
    area = e1x * e2y - e2x * e1y
    if y2 > y0 and area != 0:
        _ra_tris += 1
        f = 1 / area
        az = _ra_co[i + 2]
        au = _ra_co[i + 3]
        av = _ra_co[i + 4]
        _ra_dzx = ((_ra_co[j + 2] - az) * e2y - (_ra_co[k + 2] - az) * e1y) * f
        _ra_dzy = ((_ra_co[k + 2] - az) * e1x - (_ra_co[j + 2] - az) * e2x) * f
        _ra_dux = ((_ra_co[j + 3] - au) * e2y - (_ra_co[k + 3] - au) * e1y) * f
        _ra_duy = ((_ra_co[k + 3] - au) * e1x - (_ra_co[j + 3] - au) * e2x) * f
        _ra_dvx = ((_ra_co[j + 4] - av) * e2y - (_ra_co[k + 4] - av) * e1y) * f
        _ra_dvy = ((_ra_co[k + 4] - av) * e1x - (_ra_co[j + 4] - av) * e2x) * f
        if _ra_lit:
            s0 = _ra_co[i + 5]
            _ra_as = s0
            _ra_dsx = ((_ra_co[j + 5] - s0) * e2y - (_ra_co[k + 5] - s0) * e1y) * f
            _ra_dsy = ((_ra_co[k + 5] - s0) * e1x - (_ra_co[j + 5] - s0) * e2x) * f
        if _ra_lm:
            p0 = _ra_co[i + 6]
            q0 = _ra_co[i + 7]
            _ra_ap = p0
            _ra_aq = q0
            _ra_dpx = ((_ra_co[j + 6] - p0) * e2y - (_ra_co[k + 6] - p0) * e1y) * f
            _ra_dpy = ((_ra_co[k + 6] - p0) * e1x - (_ra_co[j + 6] - p0) * e2x) * f
            _ra_dqx = ((_ra_co[j + 7] - q0) * e2y - (_ra_co[k + 7] - q0) * e1y) * f
            _ra_dqy = ((_ra_co[k + 7] - q0) * e1x - (_ra_co[j + 7] - q0) * e2x) * f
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
            if _ra_lm:
                p = _ra_ap + dx * _ra_dpx + dy * _ra_dpy
                q = _ra_aq + dx * _ra_dqx + dy * _ra_dqy
                if _ra_lo:
                    _ra_span_lmo(y * w + x0, x1 - x0, z, u, v, p, q)
                else:
                    _ra_span_lm(y * w + x0, x1 - x0, z, u, v, p, q)
            elif _ra_lit:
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
        d = z + base
        if d > _ra_zb[i]:
            _ra_zb[i] = d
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
        d = z + base
        if d > _ra_zb[i]:
            _ra_zb[i] = d
            w = 1 / z
            _ra_cb[i] = _texels[tb + floor(u * w) % tw + tw * (floor(v * w) % th)]
        z += dz
        u += du
        v += dv
        i += 1


def _ra_span_lit(i, n, z, u, v, s):
    """_ra_span_wrap with a shade per pixel from the corners."""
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
        d = z + base
        if d > _ra_zb[i]:
            _ra_zb[i] = d
            w = 1 / z
            _ra_cb[i] = _texels[tb + floor(s * w) * tsz + floor(u * w) % tw + tw * (floor(v * w) % th)]
        z += dz
        u += du
        v += dv
        s += ds
        i += 1


def _ra_span_lm(i, n, z, u, v, p, q):
    """_ra_span_wrap with the shade of each pixel read from the lightmap."""
    base = _ra_base
    tb = _ra_tb
    tw = _ra_tw
    th = _ra_th
    tsz = _ra_tsz
    lb = _ra_lb
    lw = _ra_lw
    dz = _ra_dzx
    du = _ra_dux
    dv = _ra_dvx
    dp = _ra_dpx
    dq = _ra_dqx
    for k in range(n):
        d = z + base
        if d > _ra_zb[i]:
            _ra_zb[i] = d
            w = 1 / z
            s = _texels[lb + floor(p * w) + lw * floor(q * w)]
            _ra_cb[i] = _texels[tb + s * tsz + floor(u * w) % tw + tw * (floor(v * w) % th)]
        z += dz
        u += du
        v += dv
        p += dp
        q += dq
        i += 1


def _ra_span_lmo(i, n, z, u, v, p, q):
    """_ra_span_lm with _ra_lo shades added to the lightmap's, kept from 0 to _ra_lmax."""
    base = _ra_base
    tb = _ra_tb
    tw = _ra_tw
    th = _ra_th
    tsz = _ra_tsz
    lb = _ra_lb
    lw = _ra_lw
    lo = _ra_lo
    top = _ra_lmax
    dz = _ra_dzx
    du = _ra_dux
    dv = _ra_dvx
    dp = _ra_dpx
    dq = _ra_dqx
    for k in range(n):
        d = z + base
        if d > _ra_zb[i]:
            _ra_zb[i] = d
            w = 1 / z
            s = min(max(_texels[lb + floor(p * w) + lw * floor(q * w)] + lo, 0), top)
            _ra_cb[i] = _texels[tb + s * tsz + floor(u * w) % tw + tw * (floor(v * w) % th)]
        z += dz
        u += du
        v += dv
        p += dp
        q += dq
        i += 1


def raster_detail(bias):
    """Mipmap bias: 0 is sharpest, 1 uses textures half as detailed. Coarser textures give
    longer runs of one color, so fewer pen lines per frame."""
    global _ra_bias
    _ra_bias = bias + 0.5


def raster_triangles():
    """Triangles filled since the last raster_present."""
    return _ra_tris
