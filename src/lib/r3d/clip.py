"""Sutherland-Hodgman clipping against the near plane and the guard band."""

from gfx import *

_clip_a = 0         # polygon buffers, x, y, z per vertex
_clip_b = 0
_planes = 0         # 5 planes a, b, c, d, inside when a*x + b*y + c*z + d >= 0


def _clip_face(f: Face):
    """Clip a face against the near plane and the guard band, then fill it."""
    src = _clip_a
    dst = _clip_b
    src[0] = f.ax
    src[1] = f.ay
    src[2] = f.az
    src[3] = f.bx
    src[4] = f.by
    src[5] = f.bz
    src[6] = f.cx
    src[7] = f.cy
    src[8] = f.cz
    n = 3
    for pl in range(5):
        if n > 0:
            k = pl * 4
            pa = _planes[k]
            pb = _planes[k + 1]
            pc = _planes[k + 2]
            pd = _planes[k + 3]
            m = 0
            j = (n - 1) * 3
            px = src[j]
            py = src[j + 1]
            pz = src[j + 2]
            dp = pa * px + pb * py + pc * pz + pd
            for i in range(n):
                j = i * 3
                cx = src[j]
                cy = src[j + 1]
                cz = src[j + 2]
                dc = pa * cx + pb * cy + pc * cz + pd
                if dp * dc < 0:                     # edge crosses the plane
                    t = dp / (dp - dc)
                    o = m * 3
                    dst[o] = px + (cx - px) * t
                    dst[o + 1] = py + (cy - py) * t
                    dst[o + 2] = pz + (cz - pz) * t
                    m += 1
                if dc >= 0:
                    o = m * 3
                    dst[o] = cx
                    dst[o + 1] = cy
                    dst[o + 2] = cz
                    m += 1
                px = cx
                py = cy
                pz = cz
                dp = dc
            src, dst = dst, src
            n = m
    if n >= 3:
        fl = _focal
        for i in range(n):
            j = i * 3
            w = -src[j + 2]
            src[j] = fl * src[j] / w
            src[j + 1] = fl * src[j + 1] / w
        for i in range(1, n - 1):
            j = i * 3
            fill_triangle(src[0], src[1], src[j], src[j + 1], src[j + 3], src[j + 4], f.color)
