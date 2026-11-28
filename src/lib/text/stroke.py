"""Hershey stroke fonts, drawn with the pen."""

from gfx import *

PEN_UP = -1000
_weight = 0.09                  # stroke width relative to the cap height


def text_weight(w):
    """Stroke width of stroke fonts, as a fraction of the cap height (default 0.09)."""
    global _weight
    _weight = w


def _draw_stroke(f, s: str, x, y, size, color):
    k = size / f[2]
    pen_color(color)
    pen_size(max(HAIRLINE, size * _weight))
    for i in range(len(s)):
        g = f[4 + ord(s[i]) - 32]
        down = 0
        for j in range(g[1]):
            px = g[2 + j * 2]
            if px == PEN_UP:
                pen_up()
                down = 0
            else:
                goto(x + px * k, y + g[3 + j * 2] * k)
                if not down:
                    pen_down()
                    down = 1
        pen_up()
        x += g[0] * k
    return x
