"""Lines, triangles and the background, drawn with the pen."""

HAIRLINE = 1.001      # a 1px pen without Scratch's half-pixel shift


def draw_line(x0, y0, x1, y1, color):
    pen_color(color)
    pen_size(HAIRLINE)
    goto(x0, y0)
    pen_down()
    goto(x1, y1)
    pen_up()


def fill_triangle(ax, ay, bx, by, cx, cy, color):
    """Fill a triangle with a few thick pen strokes (see TECHNICAL.md)."""
    la = sqrt((bx - cx) ** 2 + (by - cy) ** 2)
    lb = sqrt((cx - ax) ** 2 + (cy - ay) ** 2)
    lc = sqrt((ax - bx) ** 2 + (ay - by) ** 2)
    per = la + lb + lc
    area2 = abs((bx - ax) * (cy - ay) - (by - ay) * (cx - ax))
    pen_color(color)
    if area2 * 2 > per:          # inradius above 0.5 px
        r = area2 / per
        ix = (la * ax + lb * bx + lc * cx) / per
        iy = (la * ay + lb * by + lc * cy) / per
        # the sharpest corner is the one farthest from the incenter
        dmax = sqrt(max((ax - ix) ** 2 + (ay - iy) ** 2,
                        (bx - ix) ** 2 + (by - iy) ** 2,
                        (cx - ix) ** 2 + (cy - iy) ** 2))
        q = (1 - r / dmax) / 2
        pen_size(2 * r)
        goto(ix, iy)
        pen_down()
        pen_up()
        rho = r * q
        last = r
        while rho > 0.5:
            s = 1 - rho / r
            pen_size(2 * rho)
            goto(ix + (ax - ix) * s, iy + (ay - iy) * s)
            pen_down()
            goto(ix + (bx - ix) * s, iy + (by - iy) * s)
            goto(ix + (cx - ix) * s, iy + (cy - iy) * s)
            goto(ix + (ax - ix) * s, iy + (ay - iy) * s)
            pen_up()
            last = rho
            rho = rho * q
        # close corner tips too wide for the final 1px outline
        if last * q > 0.25:
            s = 1 - 0.5 / r
            pen_size(HAIRLINE)
            goto(ix + (ax - ix) * s, iy + (ay - iy) * s)
            pen_down()
            goto(ix + (bx - ix) * s, iy + (by - iy) * s)
            goto(ix + (cx - ix) * s, iy + (cy - iy) * s)
            goto(ix + (ax - ix) * s, iy + (ay - iy) * s)
            pen_up()
    pen_size(HAIRLINE)
    goto(ax, ay)
    pen_down()
    goto(bx, by)
    goto(cx, cy)
    goto(ax, ay)
    pen_up()


def fill_triangle_scanline(ax, ay, bx, by, cx, cy, color):
    """Reference filler: one pen line per pixel row."""
    # sort the vertices by y so that ay <= by <= cy
    if ay > by:
        ax, ay, bx, by = bx, by, ax, ay
    if by > cy:
        bx, by, cx, cy = cx, cy, bx, by
    if ay > by:
        ax, ay, bx, by = bx, by, ax, ay

    pen_color(color)
    pen_size(HAIRLINE)
    if cy > ay:
        for y in range(max(ceil(ay), -180), min(floor(cy), 180) + 1):
            xl = ax + (cx - ax) * (y - ay) / (cy - ay)      # long edge a to c
            if y < by:
                xs = ax + (bx - ax) * (y - ay) / (by - ay)  # short edge a to b
            elif cy > by:
                xs = bx + (cx - bx) * (y - by) / (cy - by)  # short edge b to c
            else:
                xs = bx
            if xl > xs:
                xl, xs = xs, xl
            goto(round(xl), y)
            pen_down()
            goto(round(xs), y)
            pen_up()


def stroke_triangle(ax, ay, bx, by, cx, cy, color):
    draw_line(ax, ay, bx, by, color)
    draw_line(bx, by, cx, cy, color)
    draw_line(cx, cy, ax, ay, color)


def fill_background(color):
    """Fill the stage with one wide pen stroke."""
    pen_color(color)
    pen_size(1200)
    goto(-_hw, 0)
    pen_down()
    goto(_hw, 0)
    pen_up()
