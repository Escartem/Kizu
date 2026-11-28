"""Text drawing with stroke fonts (.jhf, pen) or TrueType fonts (.ttf, stamped glyphs).

Sizes are the height of a capital letter in pixels.

Import the package, not its parts:
    stroke      Hershey stroke fonts
    vector      TrueType fonts
"""

from gfx import *
from text.stroke import *
from text.vector import *

DEFAULT_FONT = load(LIB / "fonts" / "futural.jhf")
_font = 0                       # 0 means DEFAULT_FONT


def set_font(font):
    """Use a loaded font for all following text, or 0 for the default font."""
    global _font
    _font = font


def current_font():
    """The font draw_text uses."""
    if _font:
        return _font
    return DEFAULT_FONT


def text_width(s: str, size):
    """Width of s in pixels at the given size."""
    f = current_font()
    w = 0
    if VECTOR_FONTS and asset_kind(f) == ASSET_VECTOR_FONT:
        for i in range(len(s)):
            w += f[8 + ord(s[i]) - 32]
        return w * size / f[3]
    for i in range(len(s)):
        g = f[4 + ord(s[i]) - 32]
        w += g[0]
    return w * size / f[2]


def draw_text(s: str, x, y, size, color):
    """Draw s with its baseline starting at (x, y). Returns the x after the last character."""
    f = current_font()
    if VECTOR_FONTS and asset_kind(f) == ASSET_VECTOR_FONT:
        return _draw_vector(f, s, x, y, size, color)
    return _draw_stroke(f, s, x, y, size, color)


def draw_text_centered(s: str, x, y, size, color):
    """Draw s centered on (x, y)."""
    draw_text(s, x - text_width(s, size) / 2, y - size / 2, size, color)


def draw_text_shadow(s: str, x, y, size, color, shadow):
    """Draw s over a small drop shadow."""
    d = max(1, size / 14)
    draw_text(s, x + d, y - d, size, shadow)
    draw_text(s, x, y, size, color)
