"""Round see-through dots over the frame, for particles: queued during the frame, drawn
with the pen after raster_present, far to near. A dot is hidden when the pixel at its
center was drawn nearer to the camera."""

from gfx import *
from r3d.camera import *
from raster.setup import *

RASTER_DOTS = 256           # most dots per frame

_rd_n = 0
_rd_x = array(RASTER_DOTS)  # screen position, size in pixels, color with alpha, depth
_rd_y = array(RASTER_DOTS)
_rd_s = array(RASTER_DOTS)
_rd_c = array(RASTER_DOTS)
_rd_d = array(RASTER_DOTS)
_rd_order = array(RASTER_DOTS)


def raster_dot(x, y, z, size, color, alpha):
    """Queue a dot at world point (x, y, z), size wide in world units, alpha from 0 to 1.
    Draw the queue with raster_dots after raster_present."""
    global _rd_n
    v = _view
    w = -(v[8] * x + v[9] * y + v[10] * z + v[11])
    if w > _ra_near and _rd_n < RASTER_DOTS and alpha > 0.004:
        sx = (v[0] * x + v[1] * y + v[2] * z + v[3]) * _focal / w
        sy = (v[4] * x + v[5] * y + v[6] * z + v[7]) * _focal / w
        s = size * _focal / w
        if abs(sx) < _hw + s and abs(sy) < _hh + s:
            # hidden when the pixel at its center is nearer than its front
            col = floor((sx + _hw) / _ra_res)
            row = floor((sy + _hh) / _ra_res)
            seen = 1
            if col >= 0 and col < _ra_w and row >= 0 and row < _ra_h:
                seen = _ra_zb[row * _ra_w + col] < _ra_base + 1 / max(w - size / 2, _ra_near)
            if seen:
                _rd_x[_rd_n] = sx
                _rd_y[_rd_n] = sy
                _rd_s[_rd_n] = max(s, 1.001)
                _rd_c[_rd_n] = round(min(alpha, 1) * 255) * 16777216 + color
                _rd_d[_rd_n] = w
                _rd_n += 1


def raster_dots():
    """Draw the queued dots far to near over the last frame, and empty the queue."""
    global _rd_n
    n = _rd_n
    # insertion sort, farthest first
    for i in range(n):
        d = _rd_d[i]
        j = i
        moving = 1
        while moving:
            moving = 0
            if j > 0:
                if _rd_d[_rd_order[j - 1]] < d:
                    _rd_order[j] = _rd_order[j - 1]
                    j -= 1
                    moving = 1
        _rd_order[j] = i
    pen_up()
    for i in range(n):
        k = _rd_order[i]
        pen_color(_rd_c[k])
        pen_size(_rd_s[k])
        goto(_rd_x[k], _rd_y[k])
        pen_down()
        pen_up()
    _rd_n = 0


def raster_dot_count():
    """Dots queued so far this frame."""
    return _rd_n
