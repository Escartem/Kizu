"""Two filled triangles and an outline, drawn once with the pen."""

from gfx import *

pen_clear()
fill_triangle(-200, -150, 200, -120, 0, 160, 0xFF6A00)
fill_triangle(-120, -90, 110, -60, -20, 100, 0x1E90FF)
stroke_triangle(-200, -150, 200, -120, 0, 160, 0x202020)
