"""Text with the built-in stroke font: sizes, colors, f-strings and a drop shadow."""

from gfx import *
from text import *

pen_clear()
fill_background(0x14161C)
draw_text("Hershey Simplex, on the Scratch pen", -228, 140, 16, 0xFFFFFF)
draw_text_centered("Hello, Scratch!", 0, 70, 40, 0xFFB020)
draw_text("ABCDEFGHIJKLMNOPQRSTUVWXYZ", -228, 0, 15, 0x9FD3FF)
draw_text("abcdefghijklmnopqrstuvwxyz gjpqy", -228, -30, 15, 0x9FD3FF)
draw_text("0123456789 !?#$%&*()[]{}<>+-=/", -228, -60, 15, 0x9FD3FF)
score = 0
for i in range(7):
    score = score * 3 + i
draw_text(f"score: {score}", -228, -110, 22, 0x7CFC9A)
draw_text("tiny text still reads at 8px", -228, -150, 8, 0xC0C0C0)
draw_text_shadow("shadowed", 60, -110, 22, 0xFFFFFF, 0xC02040)
