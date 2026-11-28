"""System values from the sys library, drawn live as text.

A ring of 32 blocks is freed and reallocated every frame with a few sizes, so the
free lists fill and get reused. Compile with --heap-banks 2 to see a second bank.
"""
tw_config(framerate=60, hq=True)

from gfx import *
from text import *
from sys import *

SIZES = static([16, 48, 96, 160, 256])
LABEL = 0x8FA3BF
VALUE = 0xFFFFFF
BAR_BACK = 0x2A3040
BAR_FILL = 0x4FC3F7

slots = array(32)
frame = 0
start = clock()


def rect(x0, y0, x1, y1, color):
    fill_triangle(x0, y0, x1, y0, x1, y1, color)
    fill_triangle(x0, y0, x1, y1, x0, y1, color)


def row(label: str, value: str, y):
    draw_text(label, -220, y, 11, LABEL)
    draw_text(value, -40, y, 11, VALUE)


def bar(b, y):
    w = 300
    used = bank_used(b) / bank_size()
    draw_text(f"bank {b}", -220, y, 11, LABEL)
    rect(-150, y - 1, -150 + w, y + 11, BAR_BACK)
    if used > 0:
        rect(-150, y - 1, -150 + max(w * used, 1), y + 11, BAR_FILL)
    draw_text(f"{floor(used * 1000) / 10}%", 160, y, 11, VALUE)


stage_init()
while True:
    dt = frame_sync(30)
    i = frame % 32
    if slots[i]:
        free(slots[i])
    slots[i] = alloc(SIZES[floor(random(0, 4.99))])
    depth = 3 + floor(10 + 10 * sin(frame * 6))
    for k in range(depth):
        push(k)
    stack = stack_depth()
    for k in range(depth):
        pop()

    pen_clear()
    fill_background(0x14161C)
    draw_text("Kizu system info", -220, 150, 18, 0xFFC94A)
    row("heap banks", f"{heap_banks()} x {bank_size()} words", 110)
    row("heap capacity", f"{heap_capacity()} words", 90)
    row("heap used", f"{heap_used()} words", 70)
    row("static data", f"{rom_size()} words", 50)
    row("allocated", f"{heap_dynamic()} words", 30)
    row("heap left", f"{heap_left()} words", 10)
    row("free lists", f"{free_blocks()} blocks, {free_words()} words", -10)
    row("stack depth", f"{stack}", -30)
    row("sound channels", f"{sound_channels()}", -50)
    row("stage", f"{stage_width()} x {stage_height()}", -70)
    row("frame rate", f"{round(frame_rate())} fps", -90)
    row("uptime", f"{floor(clock() - start)} s", -110)
    for b in range(heap_banks()):
        bar(b, -140 - 20 * b)
    frame += 1
