"""Placing elements on the stage and drawing them with the pen."""

from gfx import *
from text import *
from gui.widgets import *


def ui_layout(ui):
    """Work out where every element is. ui_draw and ui_update call it."""
    for i in range(ui[0]):
        e = ui_element(ui, i)
        p = e.parent
        pcx = 0
        pcy = 0
        pw = stage_width()
        ph = stage_height()
        pshown = 1
        if p:
            pcx = p.ax
            pcy = p.ay
            pw = p.w
            ph = p.h
            pshown = p.shown
        if e.kind == UI_LABEL:
            e.w = text_width(_ui_text[e.text], e.size)
        elif e.kind == UI_TOGGLE:
            e.w = e.h + 6 + text_width(_ui_text[e.text], e.size)
        hx = e.anchor % 3 - 1
        hy = floor(e.anchor / 3) - 1
        e.ax = pcx + hx * (pw - e.w) / 2 + e.x
        e.ay = pcy + hy * (ph - e.h) / 2 + e.y
        e.shown = pshown and e.visible


def ui_draw(ui):
    """Draw every shown element, parents under their children."""
    ui_layout(ui)
    for i in range(ui[0]):
        e = ui_element(ui, i)
        if e.shown:
            _ui_draw(e)


def _ui_draw(e: UiEl):
    k = e.kind
    x0 = e.ax - e.w / 2
    if k == UI_PANEL:
        if e.border > 0:
            ui_box(e.ax, e.ay, e.w + e.border * 2, e.h + e.border * 2, e.radius + e.border, e.color3)
        ui_box(e.ax, e.ay, e.w, e.h, e.radius, e.color)
    elif k == UI_LABEL:
        draw_text(_ui_text[e.text], x0, e.ay - e.h / 2, e.size, e.color)
    elif k == UI_BUTTON:
        c = e.color
        if e.pressed:
            c = e.color3
        elif e.hover:
            c = e.color2
        ui_box(e.ax, e.ay, e.w, e.h, e.radius, c)
        s = _ui_text[e.text]
        draw_text(s, e.ax - text_width(s, e.size) / 2, e.ay - e.size / 2, e.size, e.tcolor)
    elif k == UI_BAR or k == UI_SLIDER:
        f = min(max((e.value - e.vmin) / (e.vmax - e.vmin), 0), 1)
        ui_box(e.ax, e.ay, e.w, e.h, e.radius, e.color2)
        fw = e.w * f
        if fw > 0.5:
            ui_box(x0 + fw / 2, e.ay, fw, e.h, e.radius, e.color)
        if k == UI_SLIDER:
            knob = e.h * 2.6 + e.hover * 2
            pen_color(e.color3)
            pen_size(knob)
            goto(x0 + fw, e.ay)
            pen_down()
            pen_up()
    elif k == UI_TOGGLE:
        bx = x0 + e.h / 2
        ui_box(bx, e.ay, e.h, e.h, e.radius, e.color2)
        if e.value:
            ui_box(bx, e.ay, e.h - 6, e.h - 6, max(e.radius - 2, 0), e.color)
        draw_text(_ui_text[e.text], x0 + e.h + 6, e.ay - e.size / 2, e.size, e.tcolor)


def ui_box(cx, cy, w, h, r, color):
    """Filled rectangle centered on (cx, cy) with corners rounded by r."""
    if w > 0 and h > 0:
        r = min(min(r, w / 2), h / 2)
        if r < 1:
            x0 = cx - w / 2
            x1 = cx + w / 2
            y0 = cy - h / 2
            y1 = cy + h / 2
            fill_triangle(x0, y0, x1, y0, x1, y1, color)
            fill_triangle(x0, y0, x1, y1, x0, y1, color)
        else:
            # strokes as thick as the corners: the outline, then rows to fill the inside
            ix0 = cx - w / 2 + r
            ix1 = cx + w / 2 - r
            iy0 = cy - h / 2 + r
            iy1 = cy + h / 2 - r
            pen_color(color)
            pen_size(r * 2 + 0.001)
            goto(ix0, iy0)
            pen_down()
            goto(ix1, iy0)
            goto(ix1, iy1)
            goto(ix0, iy1)
            goto(ix0, iy0)
            pen_up()
            rows = floor((iy1 - iy0) / (r * 1.6))
            for j in range(rows):
                y = iy0 + (iy1 - iy0) * (j + 1) / (rows + 1)
                goto(ix0, y)
                pen_down()
                goto(ix1, y)
                pen_up()
