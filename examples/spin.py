"""A filled triangle spinning at the same speed at any frame rate."""

from gfx import *

angle = 0
while True:
    dt = frame_sync(30)
    pen_clear()
    fill_triangle(150 * cos(angle), 150 * sin(angle),
                  150 * cos(angle + 120), 150 * sin(angle + 120),
                  150 * cos(angle + 240), 150 * sin(angle + 240), 0x44DD88)
    angle += 90 * dt
