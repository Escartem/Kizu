"""r3d_init and the renderer settings."""

from gfx import *

_guard = 800        # guard band in px: only faces reaching past it get clipped
_near = 0.05
_ambient = 0.3
_bg = 0xFFFFFF


def r3d_init(max_faces, fov):
    """Set up the renderer for up to max_faces faces per frame, with a vertical fov in degrees."""
    global _faces, _maxfaces, _ot, _view, _mv, _focal, _clip_a, _clip_b, _planes, _tmp, _tmp_t, _rows, _guard
    stage_init()
    # cover the stage, but keep triangles under the pen size limit
    _guard = min(max(800, max(_hw, _hh) * 1.5), 1000)
    _faces = Face.array(max_faces)
    _maxfaces = max_faces
    _ot = alloc(OT_SIZE)
    _view = mat_new()
    _mv = mat_new()
    _focal = _hh / tan(fov / 2)
    _clip_a = alloc(30)
    _clip_b = alloc(30)
    _planes = alloc(20)
    if TEXTURES:
        _tmp = Face()
        _tmp_t = Face()
        _rows = alloc(4 * (MAX_TEX_ROWS + 1))
    set_near(0.05)
    set_light(-0.3, 0.8, 0.5, 0.3)


def set_near(near):
    """Near plane distance; also rebuilds the clip planes."""
    global _near
    _near = near
    p = _planes
    for i in range(20):
        p[i] = 0
    p[2] = -1               # near:   -z - near >= 0
    p[3] = -near
    p[4] = _focal           # left:   F x + G w >= 0      (w = -z)
    p[6] = -_guard
    p[8] = -_focal          # right:  G w - F x >= 0
    p[10] = -_guard
    p[13] = _focal          # bottom: F y + G w >= 0
    p[14] = -_guard
    p[17] = -_focal         # top:    G w - F y >= 0
    p[18] = -_guard


def set_light(x, y, z, ambient):
    """Directional light. (x, y, z) points towards the light; ambient is from 0 to 1."""
    global _lx, _ly, _lz, _ambient
    k = sqrt(x * x + y * y + z * z)
    _lx = x / k
    _ly = y / k
    _lz = z / k
    _ambient = ambient


def set_background(color):
    """Background color, used when no sky is set."""
    global _bg
    _bg = color
