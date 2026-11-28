"""Mouse handling: hover, clicks on buttons and toggles, and dragging sliders."""

from gfx import *
from gui.widgets import *
from gui.draw import *


def ui_update(ui):
    """Handle the mouse for one frame. Returns 1 when the mouse is over a shown element
    other than a label, so the game can ignore that click."""
    ui_layout(ui)
    mx = mouse_x()
    my = mouse_y()
    down = mouse_down() * 1
    hit = down and not ui[1]
    release = ui[1] and not down
    ui[1] = down
    over = 0
    for i in range(ui[0]):
        e = ui_element(ui, i)
        e.clicked = 0
        e.changed = 0
        k = e.kind
        reach = max(e.h, 18) / 2 if k == UI_SLIDER else e.h / 2
        inside = e.shown and abs(mx - e.ax) <= e.w / 2 and abs(my - e.ay) <= reach
        e.hover = inside and (k == UI_BUTTON or k == UI_SLIDER or k == UI_TOGGLE)
        if inside and k != UI_LABEL:
            over = 1
        if k == UI_BUTTON or k == UI_TOGGLE:
            if hit and inside:
                e.pressed = 1
            if release:
                if e.pressed and inside:
                    e.clicked = 1
                    if k == UI_TOGGLE:
                        e.value = 1 - e.value
                        e.changed = 1
                e.pressed = 0
        elif k == UI_SLIDER:
            if hit and inside:
                e.pressed = 1
            if not down or not e.shown:
                e.pressed = 0
            if e.pressed:
                f = min(max((mx - (e.ax - e.w / 2)) / e.w, 0), 1)
                v = e.vmin + f * (e.vmax - e.vmin)
                if v != e.value:
                    e.value = v
                    e.changed = 1
    return over
