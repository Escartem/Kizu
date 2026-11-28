"""raster_init and the rasterizer settings."""

from gfx import *
from r3d.camera import *
from raster.light import *

DEPTH_STEP = 4096           # added to the depth of each frame, so old depths always lose

_ra_w = 0                   # buffer size in pixels
_ra_h = 0
_ra_res = 1                 # stage pixels per buffer pixel
_ra_base = DEPTH_STEP       # depth offset of the current frame
_ra_near = 0.05
_ra_bg = 0
_ra_pen = 1.001
_ra_cb = array(0)           # color of each pixel, row 0 at the bottom
_ra_zb = array(0)           # depth of each pixel: frame offset plus 1 / distance


def raster_init(fov, res):
    """Set up the buffers with a vertical fov in degrees. Each buffer pixel covers res
    stage pixels: 1 is full resolution, 2 is half."""
    global _view, _mv, _focal, _ra_w, _ra_h, _ra_res, _ra_pen
    stage_init()
    _view = mat_new()
    _mv = mat_new()
    _focal = _hh / tan(fov / 2)
    _ra_res = res
    _ra_w = ceil(_hw * 2 / res)
    _ra_h = ceil(_hh * 2 / res)
    _ra_pen = res * 1.001                # width 1 and 3 lines are shifted by Scratch
    _ra_cb.clear()
    _ra_zb.clear()
    for i in range(_ra_w * _ra_h):
        append(_ra_cb, _ra_bg)
        append(_ra_zb, 0)
    raster_light(-0.3, 0.8, 0.5, 0.65, 0.35)


def raster_background(color):
    """Color of pixels no triangle covers."""
    global _ra_bg
    _ra_bg = color
    for i in range(len(_ra_cb)):
        _ra_cb[i] = color


def raster_near(near):
    """Near plane distance, at least 0.001."""
    global _ra_near
    _ra_near = max(near, 0.001)


def raster_size():
    """Buffer pixels per frame."""
    return _ra_w * _ra_h
