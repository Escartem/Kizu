"""TrueType fonts, drawn by stamping one glyph costume per character."""

from gfx import *


def _draw_vector(f, s: str, x, y, size, color):
    """Stamp one glyph costume per character. The layout of f is in asset_vector_font."""
    k = size / f[3]
    ncol = f[1]
    ci = 0
    for i in range(ncol):
        if f[8 + 95 + i] == color:
            ci = i
    base = f[0] + ci * 94 - 33
    # all glyphs share one canvas size, so the size is set once on a glyph costume
    costume(base + 65)
    point(90)
    set_size(100 * k)
    half = max(f[6], f[7]) * k
    for i in range(len(s)):
        c = ord(s[i])
        if c > 32:
            # skip glyphs that fencing would move
            if x + half > 15 - _hw and x - half < _hw - 15 and y + half > 15 - _hh and y - half < _hh - 15:
                costume(base + c)
                goto(x, y)
                stamp()
        x += f[8 + c - 32] * k
    unfence()
    return x
