"""Putting the color buffer on the stage: one pen line per run of same-colored pixels,
and the sky behind everything: a gradient, a sun and clouds that drift, or a backdrop image."""

from gfx import *
from raster.setup import *
from raster.fill import *

_ra_runs = 0                # pen lines of the last frame
_ra_sky = 0                 # 1 when uncovered pixels show a sky gradient
_ra_zen = 0
_ra_hor = 0
_ra_gnd = 0
_ra_fine = 0                # 1 when the sky is worked out per pixel: sun or clouds
_ra_sun_on = 0
_ra_sx = 0                  # towards the sun
_ra_sy = 1
_ra_sz = 0
_ra_sun_c2 = 1              # squared cosines of the disc and glow radii
_ra_glow_c2 = 1
_ra_sun_col = 0xFFFFFF
_ra_cl = 0                  # cloud map: CLOUD_N * CLOUD_N levels from 0 (clear) to 3
_ra_cl_h = 300              # cloud height above the camera
_ra_cl_k = 0.004            # map cells per meter
_ra_cl_wx = 0               # wind, meters per second
_ra_cl_wz = 0
_ra_cl_col = 0xFFFFFF
_ra_t0 = 0
CLOUD_N = 64


def raster_sky(zenith, horizon, ground):
    """Fill the pixels nothing covers with a sky, from the horizon color up to the zenith
    and down to the ground color, following the camera. raster_background turns it off."""
    global _ra_sky, _ra_zen, _ra_hor, _ra_gnd, _ra_bd_on
    _ra_sky = 1
    _ra_bd_on = 0
    _ra_zen = zenith
    _ra_hor = horizon
    _ra_gnd = ground


def raster_backdrop(tex):
    """Show a texture loaded with pixels=1 behind everything, stretched over the whole
    screen and fixed to it, whatever the camera does. raster_background or raster_sky
    turn it off."""
    global _ra_sky, _ra_bd_on
    _ra_sky = 0
    _ra_bd_on = 1
    tw = tex[0]
    th = tex[1]
    first = tex[4]
    while len(_ra_bd) < _ra_w * _ra_h:
        append(_ra_bd, 0)               # a measured stage bigger than tw_config said
    i = 0
    for r in range(_ra_h):
        row = first + tw * min(floor((1 - (r + 0.5) / _ra_h) * th), th - 1)
        for c in range(_ra_w):
            _ra_bd[i] = _texels[row + min(floor((c + 0.5) / _ra_w * tw), tw - 1)]
            _ra_cb[i] = _ra_bd[i]
            i += 1


def raster_sun(x, y, z, size, color):
    """A sun disc in the sky towards (x, y, z), size degrees wide, with a soft glow
    around it. Needs raster_sky."""
    global _ra_sun_on, _ra_sx, _ra_sy, _ra_sz, _ra_sun_c2, _ra_glow_c2, _ra_sun_col, _ra_fine
    k = sqrt(x * x + y * y + z * z)
    _ra_sx = x / k
    _ra_sy = y / k
    _ra_sz = z / k
    c = cos(size / 2)
    _ra_sun_c2 = c * c
    c = cos(size * 1.6)
    _ra_glow_c2 = c * c
    _ra_sun_col = color
    _ra_sun_on = 1
    _ra_fine = 1


def raster_clouds(cover, height, scale, wind_x, wind_z, color):
    """Clouds on a flat layer height meters above the camera, covering cover (0 to 1) of
    the sky, scale meters across the cloud map, drifting with the wind in meters per
    second. Needs raster_sky."""
    global _ra_cl, _ra_cl_h, _ra_cl_k, _ra_cl_wx, _ra_cl_wz, _ra_cl_col, _ra_fine, _ra_t0
    n = CLOUD_N
    if not _ra_cl:
        _ra_cl = alloc(n * n)
    # value noise in three octaves that wrap around, so the map tiles
    g = alloc(16 * 16)
    for i in range(256):
        g[i] = rnd()
    for j in range(n):
        for i in range(n):
            v = 0
            a = 0.55
            cell = 16
            for o in range(3):
                fx = i / cell
                fz = j / cell
                ix = floor(fx)
                iz = floor(fz)
                tx = fx - ix
                tz = fz - iz
                tx = tx * tx * (3 - 2 * tx)
                tz = tz * tz * (3 - 2 * tz)
                m = n / cell
                x0 = ix % m
                x1 = (ix + 1) % m
                z0 = (iz % m) * 16
                z1 = ((iz + 1) % m) * 16
                top = g[z0 + x0] + (g[z0 + x1] - g[z0 + x0]) * tx
                bottom = g[z1 + x0] + (g[z1 + x1] - g[z1 + x0]) * tx
                v += (top + (bottom - top) * tz) * a
                a = a * 0.5
                cell = cell / 2
            # v is about 0 to 0.96: the clearest part of the sky stays clear
            t = (v / 0.96 - (1 - cover)) / 0.12
            _ra_cl[j * n + i] = min(max(floor(t), 0), 3)
    free(g)
    _ra_cl_h = height
    _ra_cl_k = n / scale
    _ra_cl_wx = wind_x
    _ra_cl_wz = wind_z
    _ra_cl_col = color
    _ra_fine = 1
    _ra_t0 = clock()


def _ra_mix(a, b, t):
    """Color between a and b, t from 0 to 1."""
    ar = floor(a / 65536)
    ag = floor(a / 256) % 256
    ab = a % 256
    r = ar + (floor(b / 65536) - ar) * t
    g = ag + (floor(b / 256) % 256 - ag) * t
    bl = ab + (b % 256 - ab) * t
    return floor(r) * 65536 + floor(g) * 256 + floor(bl)


def _ra_sky_row(r):
    """Sky color for buffer row r, from where the camera looks."""
    y = (r - _ra_oy) * _ra_res
    f = _focal
    e = (y * _view[5] - f * _view[9]) / sqrt(y * y + f * f)
    if e > 0:
        return _ra_mix(_ra_hor, _ra_zen, min(e * 1.8, 1))
    return _ra_mix(_ra_hor, _ra_gnd, min(-e * 6, 1))


def raster_present():
    """Draw the frame and start the next one. Call after the raster_draw calls."""
    global _ra_base, _ra_tris, _ra_runs
    pen_up()
    pen_size(_ra_pen)
    res = _ra_res
    bg = _ra_bg
    bd = _ra_bd_on
    fine = _ra_sky and _ra_fine
    if fine:
        bg = -1                         # pixels left at -1 show the sky
        v = _view
        f = _focal
        # ray of the bottom left pixel and the steps along a row and up a column
        rx = (0.5 * res - _hw) * v[0] + (0.5 * res - _hh) * v[4] - f * v[8]
        ry = (0.5 * res - _hw) * v[1] + (0.5 * res - _hh) * v[5] - f * v[9]
        rz = (0.5 * res - _hw) * v[2] + (0.5 * res - _hh) * v[6] - f * v[10]
        ax = v[0] * res
        ay = v[1] * res
        az = v[2] * res
        bx = v[4] * res
        by = v[5] * res
        bz = v[6] * res
        t = clock() - _ra_t0
        ox = _cam_x + _ra_cl_wx * t
        oz = _cam_z + _ra_cl_wz * t
        k = _ra_cl_k
        h = _ra_cl_h
        n = CLOUD_N
        cl = _ra_cl
        sun = _ra_sun_on
        sx = _ra_sx
        sy = _ra_sy
        sz = _ra_sz
        c2 = _ra_sun_c2
        g2 = _ra_glow_c2
    i = 0
    runs = _ra_h
    y = res / 2 - _hh
    x0 = res / 2 - _hw
    for r in range(_ra_h):
        if _ra_sky:
            row = _ra_sky_row(r)
            if fine:
                # the row's colors: clear, three cloud levels, the glow and the sun
                c1 = _ra_mix(row, _ra_cl_col, 0.35)
                c2c = _ra_mix(row, _ra_cl_col, 0.65)
                c3 = _ra_mix(row, _ra_cl_col, 0.9)
                cg = _ra_mix(row, _ra_sun_col, 0.45)
                px = rx
                py = ry
                pz = rz
            else:
                bg = row                # used by the next frame, one frame late
        x = x0
        goto(x, y)
        last = _ra_cb[i]
        alt = 1
        if fine and last < 0:
            alt = 0
            last = row
            if py > 0:
                lv = 0
                if cl:
                    d = h / py
                    if d < h * 12:
                        u = floor((ox + px * d) * k) % n
                        w = floor((oz + pz * d) * k) % n
                        lv = cl[w * n + u]
                # the sun shines through thin clouds, its glow only in the clear
                if sun and lv < 3:
                    e = px * sx + py * sy + pz * sz
                    if e > 0:
                        e = e * e
                        q = px * px + py * py + pz * pz
                        if e > c2 * q:
                            lv = 4
                        elif e > g2 * q and lv == 0:
                            lv = 5
                if lv == 1:
                    last = c1
                elif lv == 2:
                    last = c2c
                elif lv == 3:
                    last = c3
                elif lv == 4:
                    last = _ra_sun_col
                elif lv == 5:
                    last = cg
        sky = last
        if bd:
            _ra_cb[i] = _ra_bd[i]
        else:
            _ra_cb[i] = bg
        i += 1
        pen_color(last)
        pen_down()
        for kk in range(_ra_w - 1):
            c = _ra_cb[i]
            if fine:
                px += ax
                py += ay
                pz += az
                if c < 0:
                    # every other pixel works the sky out, the next one repeats it
                    alt = 1 - alt
                    if alt:
                        c = sky
                    else:
                        c = row
                        if py > 0:
                            lv = 0
                            if cl:
                                d = h / py
                                if d < h * 12:
                                    u = floor((ox + px * d) * k) % n
                                    w = floor((oz + pz * d) * k) % n
                                    lv = cl[w * n + u]
                            # the sun shines through thin clouds, its glow only in the clear
                            if sun and lv < 3:
                                e = px * sx + py * sy + pz * sz
                                if e > 0:
                                    e = e * e
                                    q = px * px + py * py + pz * pz
                                    if e > c2 * q:
                                        lv = 4
                                    elif e > g2 * q and lv == 0:
                                        lv = 5
                            if lv == 1:
                                c = c1
                            elif lv == 2:
                                c = c2c
                            elif lv == 3:
                                c = c3
                            elif lv == 4:
                                c = _ra_sun_col
                            elif lv == 5:
                                c = cg
                        sky = c
                else:
                    alt = 1
            if c != last:
                goto(x, y)
                pen_up()
                last = c
                runs += 1
                pen_color(c)
                goto(x + res, y)
                pen_down()
            if bd:
                _ra_cb[i] = _ra_bd[i]
            else:
                _ra_cb[i] = bg
            x += res
            i += 1
        goto(x, y)
        pen_up()
        y += res
        if fine:
            rx += bx
            ry += by
            rz += bz
    _ra_base += DEPTH_STEP
    _ra_tris = 0
    _ra_runs = runs


def raster_runs():
    """Pen lines the last raster_present drew: one per run of same-colored pixels."""
    return _ra_runs
