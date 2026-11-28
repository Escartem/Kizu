"""Putting the color buffer on the stage: one pen line per run of same-colored pixels."""

from gfx import *
from raster.setup import *
from raster.draw import *

_ra_runs = 0                # pen lines of the last frame


def raster_present():
    """Draw the frame and start the next one. Call after the raster_draw calls."""
    global _ra_base, _ra_tris, _ra_runs
    pen_up()
    pen_size(_ra_pen)
    res = _ra_res
    bg = _ra_bg
    i = 0
    runs = _ra_h
    y = res / 2 - _hh
    x0 = res / 2 - _hw
    for r in range(_ra_h):
        last = _ra_cb[i]
        _ra_cb[i] = bg
        i += 1
        x = x0
        goto(x, y)
        pen_color(last)
        pen_down()
        for k in range(_ra_w - 1):
            c = _ra_cb[i]
            if c != last:
                goto(x, y)
                pen_up()
                last = c
                runs += 1
                pen_color(c)
                goto(x + res, y)
                pen_down()
            _ra_cb[i] = bg
            x += res
            i += 1
        goto(x, y)
        pen_up()
        y += res
    _ra_base += DEPTH_STEP
    _ra_tris = 0
    _ra_runs = runs


def raster_runs():
    """Pen lines the last raster_present drew: one per run of same-colored pixels."""
    return _ra_runs
