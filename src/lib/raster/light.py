"""Lighting for textures loaded with shades: a sun, ambient light and point lights.

Light is computed at the corners of each triangle and interpolated across it. Each
pixel then uses the shade copy of its texture closest to its light level.
"""

from r3d.camera import *

RA_LIGHTS = 4

_ra_amb = 0.35
_ra_sun = 0.65
_ra_lpx = array(RA_LIGHTS)  # point lights, world space
_ra_lpy = array(RA_LIGHTS)
_ra_lpz = array(RA_LIGHTS)
_ra_lpr = array(RA_LIGHTS)  # radius where the light reaches 0
_ra_lps = array(RA_LIGHTS)  # strength, 0 when off
_ra_lvx = array(RA_LIGHTS)  # same positions, view space
_ra_lvy = array(RA_LIGHTS)
_ra_lvz = array(RA_LIGHTS)
_ra_nl = 0                  # lights in use: the highest set index plus 1


def raster_light(x, y, z, strength, ambient):
    """Sun towards (x, y, z) with the given strength, plus ambient light everywhere."""
    global _lx, _ly, _lz, _ra_sun, _ra_amb
    k = sqrt(x * x + y * y + z * z)
    _lx = x / k
    _ly = y / k
    _lz = z / k
    _ra_sun = strength
    _ra_amb = ambient


def raster_point(i, x, y, z, radius, strength):
    """Point light i (0 to 3) at (x, y, z). Its light fades to 0 at radius. Strength 0 turns it off."""
    global _ra_nl
    _ra_lpx[i] = x
    _ra_lpy[i] = y
    _ra_lpz[i] = z
    _ra_lpr[i] = radius
    _ra_lps[i] = strength
    _ra_nl = max(_ra_nl, i + 1)


def _ra_lights_to_view():
    v = _view
    for k in range(_ra_nl):
        x = _ra_lpx[k]
        y = _ra_lpy[k]
        z = _ra_lpz[k]
        _ra_lvx[k] = v[0] * x + v[1] * y + v[2] * z + v[3]
        _ra_lvy[k] = v[4] * x + v[5] * y + v[6] * z + v[7]
        _ra_lvz[k] = v[8] * x + v[9] * y + v[10] * z + v[11]


def _ra_shade(shades, x, y, z, nx, ny, nz):
    """Shade index (0 is full brightness) at a view space point with unit normal n."""
    lit = _ra_amb + _ra_sun * max(nx * _vlx + ny * _vly + nz * _vlz, 0)
    for k in range(_ra_nl):
        s = _ra_lps[k]
        dx = _ra_lvx[k] - x
        dy = _ra_lvy[k] - y
        dz = _ra_lvz[k] - z
        d = sqrt(dx * dx + dy * dy + dz * dz) + 0.0001
        f = max(1 - d / _ra_lpr[k], 0)
        lit += s * f * f * max((nx * dx + ny * dy + nz * dz) / d, 0)
    return min(max(shades - lit * shades, 0), shades - 0.001)
