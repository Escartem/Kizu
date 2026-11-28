"""Sharp mode: a deterministic ray tracer for the rt scene, at full stage resolution.

It traces one ray per pixel with mirror and glass bounces, soft shadows, ambient
occlusion and a reflective floor, so the image has no noise, but light does not bounce
between diffuse surfaces as in the path tracer. See TECHNICAL.md.
"""

_rr_img = array(0)          # stage colors, two pixels per item (left * 2^24 + right)
_rr_rowc = array(0)         # colors of the row being drawn
_rr_w = 0                   # stage size in pixels
_rr_h = 0
_rr_stage = 0               # 1 to 3: 8, 4 and 2 px blocks, 4: even rows, 5: odd rows,
_rr_row = 0                 # 6: anti-aliasing, 7: done
_rr_bounces = 6
_rr_aa = 1
_rr_traced = 0              # rays traced since the last ray_reset
_rr_meshes = 0              # mesh objects in the scene, which cast hard shadows
_rr_r = 0                   # _rr_trace result, linear light
_rr_g = 0
_rr_b = 0
RR_EDGE = 40                # color difference that counts as an edge for anti-aliasing
PACK = 16777216


def ray_init():
    """Set up the image buffer for the stage. Call after r3d_init and rt_init."""
    global _rr_w, _rr_h
    _rr_w = round(stage_width())
    _rr_h = round(stage_height())
    _rr_img.clear()
    for i in range(ceil(_rr_w * _rr_h / 2)):
        _rr_img.append(0)
    ray_reset()


def ray_reset():
    """Start the image again. Call when the camera or the scene changes."""
    global _rr_stage, _rr_row, _rr_traced, _rr_meshes
    _rr_stage = 1
    _rr_row = 0
    _rr_traced = 0
    _rr_meshes = 0
    for i in range(_nobj):
        o: Obj = _objs[i]
        _rr_meshes += o.kind == 1


def ray_settings(bounces, antialias):
    """Mirror and glass bounces per ray (default 6), and 1 to smooth edges with 4 rays
    per edge pixel at the end, or 0 to skip it."""
    global _rr_bounces, _rr_aa
    _rr_bounces = bounces
    _rr_aa = antialias


def ray_done():
    """1 once the image is finished."""
    return _rr_stage >= 7


def ray_progress():
    """How far the image is, from 0 to 1."""
    if _rr_stage >= 7:
        return 1
    if _rr_stage < 4:
        s = 8 - (_rr_stage > 1) * 4 - (_rr_stage > 2) * 2
        return (_rr_stage - 1 + _rr_row * s / _rr_h) / 6
    return (_rr_stage - 1 + _rr_row / _rr_h) / 6


def ray_traced():
    """Rays traced since the last ray_reset, anti-aliasing rays included."""
    return _rr_traced


def ray_render(seconds):
    """Work on the image for about the given number of seconds, then return. The first
    passes draw blocks of 8, 4 and 2 pixels; then every pixel is filled in, tracing
    only where its neighbors differ, and edges are smoothed."""
    global _rr_stage, _rr_row
    deadline = clock() + seconds
    while _rr_stage < 7 and clock() < deadline:
        if _rr_stage < 4:
            s = 8 - (_rr_stage > 1) * 4 - (_rr_stage > 2) * 2
            _rr_blocks(_rr_row * s, s)
            _rr_row += 1
            if _rr_row * s >= _rr_h:
                _rr_stage += 1
                _rr_row = 0
        elif _rr_stage == 4:
            _rr_even(_rr_row * 2)
            _rr_row += 1
            if _rr_row * 2 >= _rr_h:
                _rr_stage = 5
                _rr_row = 0
        elif _rr_stage == 5:
            _rr_odd(_rr_row * 2 + 1)
            _rr_row += 1
            if _rr_row * 2 + 1 >= _rr_h:
                _rr_stage = 6 + (not _rr_aa)
                _rr_row = 0
        else:
            _rr_smooth(_rr_row)
            _rr_row += 1
            if _rr_row >= _rr_h:
                _rr_stage = 7
    pen_up()


# Image buffer


def _rr_get(i):
    v = _rr_img[floor(i / 2)]
    if i % 2 == 0:
        return floor(v / PACK)
    return v % PACK


def _rr_put(i, c):
    k = floor(i / 2)
    v = _rr_img[k]
    if i % 2 == 0:
        _rr_img[k] = c * PACK + v % PACK
    else:
        _rr_img[k] = v - v % PACK + c


# Passes


def _rr_blocks(y, s):
    """Trace the pixels of row y on an s pixel grid that earlier passes missed, and draw
    each as an s by s block. The first pass draws whole rows as runs of one color."""
    w = _rr_w
    if s == 8:
        _rr_rowc.clear()
        for x in range(0, w, 8):
            c = _rr_pixel(x, y)
            _rr_put(y * w + x, c)
            _rr_rowc.append(c)
        for k in range(min(8, _rr_h - y)):
            _rr_runs(y + k, 8)
    else:
        # on rows of the coarser grid, only the pixels in between are new
        step = s
        x0 = 0
        if y % (s * 2) == 0:
            step = s * 2
            x0 = s
        for x in range(x0, w, step):
            c = _rr_pixel(x, y)
            _rr_put(y * w + x, c)
            _rr_block(x, y, s, c)


def _rr_even(y):
    """Fill the odd pixels of an even row: copy when both neighbors agree, else trace."""
    w = _rr_w
    i = y * w + 1
    for x in range(1, w, 2):
        c = _rr_get(i - 1)
        if x + 1 < w and c == _rr_get(i + 1):
            _rr_put(i, c)
        else:
            c = _rr_pixel(x, y)
            _rr_put(i, c)
            _rr_block(x, y, 1, c)
        i += 2


def _rr_odd(y):
    """Fill an odd row from the rows above and below, tracing where they differ, then
    draw it as runs."""
    w = _rr_w
    i = y * w
    _rr_rowc.clear()
    for x in range(w):
        c = _rr_get(i - w)
        if y + 1 >= _rr_h or c != _rr_get(i + w):
            c = _rr_pixel(x, y)
        _rr_put(i, c)
        _rr_rowc.append(c)
        i += 1
    _rr_runs(y, 1)


def _rr_smooth(y):
    """Trace 4 rays for each pixel of row y that differs from a neighbor."""
    global _rr_traced
    w = _rr_w
    i = y * w
    for x in range(w):
        c = _rr_get(i)
        edge = 0
        if x > 0:
            edge = _rr_differ(c, _rr_get(i - 1))
        if not edge and x + 1 < w:
            edge = _rr_differ(c, _rr_get(i + 1))
        if not edge and y > 0:
            edge = _rr_differ(c, _rr_get(i - w))
        if not edge and y + 1 < _rr_h:
            edge = _rr_differ(c, _rr_get(i + w))
        if edge:
            # a rotated grid of 4 rays inside the pixel
            sr = 0
            sg = 0
            sb = 0
            for k in range(4):
                ox = 0.125 + 0.25 * k
                oy = 0.375 - 0.25 * ((k + 1) % 4)
                _rr_primary(x + ox, y + oy)
                sr += _rr_r
                sg += _rr_g
                sb += _rr_b
            c = tone(sr / 4) * 65536 + tone(sg / 4) * 256 + tone(sb / 4)
            _rr_block(x, y, 1, c)
        i += 1


def _rr_differ(a, b):
    return (abs(floor(a / 65536) - floor(b / 65536)) + abs(floor(a / 256) % 256 - floor(b / 256) % 256)
            + abs(a % 256 - b % 256)) > RR_EDGE


# Drawing: rows of 1 px pen lines, which Scratch aligns to whole pixels


def _rr_runs(y, s):
    """Draw pixel row y from _rr_rowc, one color per s pixels, merging equal neighbors."""
    n = len(_rr_rowc)
    pen_size(1)
    pen_up()
    sy = _hh - 1 - y
    x = -_hw
    k = 0
    while k < n:
        c = _rr_rowc[k]
        j = k + 1
        while j < n and _rr_rowc[j] == c:
            j += 1
        x1 = min(-_hw + j * s, _hw) - 1
        pen_color(c)
        goto(x, sy)
        pen_down()
        goto(x1, sy)
        pen_up()
        x = x1 + 1
        k = j


def _rr_block(x, y, s, c):
    """An s by s block with its top left corner on pixel (x, y)."""
    pen_size(1)
    pen_color(c)
    sx = -_hw + x
    x1 = min(sx + s, _hw) - 1
    for k in range(min(s, _rr_h - y)):
        goto(sx, _hh - 1 - y - k)
        pen_down()
        goto(x1, _hh - 1 - y - k)
        pen_up()


# Tracing


def _rr_pixel(x, y):
    """Display color of the ray through the middle of pixel (x, y)."""
    _rr_primary(x + 0.5, y + 0.5)
    return tone(_rr_r) * 65536 + tone(_rr_g) * 256 + tone(_rr_b)


def _rr_primary(px, py):
    """Trace the camera ray through the stage point px, py pixels from the top left."""
    global _rr_traced
    v = _view
    a = (px - _hw) / _focal
    b = (_hh - py) / _focal
    dx = v[0] * a + v[4] * b - v[8]
    dy = v[1] * a + v[5] * b - v[9]
    dz = v[2] * a + v[6] * b - v[10]
    k = sqrt(dx * dx + dy * dy + dz * dz)
    _rr_trace(_cam_x, _cam_y, _cam_z, dx / k, dy / k, dz / k)
    _rr_traced += 1


def _rr_sky(dx, dy, dz, sun):
    """Sky light in a direction, with the sun glow when sun is 1."""
    global _rr_r, _rr_g, _rr_b
    s = sky_color(dy)
    _rr_r = _channel(s, 0)
    _rr_g = _channel(s, 1)
    _rr_b = _channel(s, 2)
    sd = dx * _lx + dy * _ly + dz * _lz
    if sun and sd > 0:
        glow = 0.25 * sd ** 8 + 1.2 * sd ** 300 + 40 * (sd > 0.99985)
        _rr_r += glow
        _rr_g += glow * 0.88
        _rr_b += glow * 0.7


def _rr_trace(ox, oy, oz, dx, dy, dz):
    """Light along a ray, in _rr_r, _rr_g, _rr_b: up to _rr_bounces mirror or glass
    bounces, each hit lit by the sun, the sky and ambient occlusion."""
    global _rr_r, _rr_g, _rr_b
    ar = 0
    ag = 0
    ab = 0
    tr = 1
    tg = 1
    tb = 1
    inside = 0                  # in glass
    depth = 0
    while depth < _rr_bounces:
        ray_cast(ox, oy, oz, dx, dy, dz)
        if hit_t == inf:
            _rr_sky(dx, dy, dz, 1)
            ar += tr * _rr_r
            ag += tg * _rr_g
            ab += tb * _rr_b
            depth = _rr_bounces
        else:
            t = hit_t
            px = ox + dx * t
            py = oy + dy * t
            pz = oz + dz * t
            nx = hit_nx
            ny = hit_ny
            nz = hit_nz
            kind = DIFFUSE
            em = 0
            f0 = 0.03
            fmax = 0.5
            shine = 0
            cr = 0
            cg = 0
            cb = 0
            if hit_floor:
                # the checker fades to its average far away, where it would shimmer
                fade = exp(-t * 0.06)
                c1 = _floor_c1
                c2 = _floor_c2
                if (floor(px) + floor(pz)) % 2:
                    c1 = _floor_c2
                    c2 = _floor_c1
                c = _mix(c2, c1, 0.5 + 0.5 * fade)
                cr = floor(c / 65536) / 255
                cg = floor(c / 256) % 256 / 255
                cb = c % 256 / 255
            else:
                mt = hit_obj.mat
                kind = mt.kind
                em = mt.em
                cr = hit_r
                cg = hit_g
                cb = hit_b
                f0 = 0.04 * (kind == GLOSSY)
                fmax = kind == GLOSSY
                shine = 0.6 * (kind == GLOSSY)
            cosi = -(dx * nx + dy * ny + dz * nz)
            q = 1 - cosi
            q5 = q * q * q * q * q
            if kind == LIGHT:
                ar += tr * cr * em
                ag += tg * cg * em
                ab += tb * cb * em
                depth = _rr_bounces
            elif kind == GLASS:
                # bend into or out of the glass; Fresnel sends part of it to the sky
                eta = 1 / 1.5
                if inside:
                    eta = 1.5
                fr = 0.04 + 0.96 * q5
                k = 1 - eta * eta * (1 - cosi * cosi)
                if k < 0:
                    fr = 1              # total internal reflection
                if not inside:
                    rdx = dx + 2 * cosi * nx
                    rdy = dy + 2 * cosi * ny
                    rdz = dz + 2 * cosi * nz
                    _rr_sky(rdx, rdy, rdz, 0)
                    ar += tr * fr * _rr_r
                    ag += tg * fr * _rr_g
                    ab += tb * fr * _rr_b
                if k < 0:
                    dx = dx + 2 * cosi * nx
                    dy = dy + 2 * cosi * ny
                    dz = dz + 2 * cosi * nz
                else:
                    m = eta * cosi - sqrt(k)
                    dx = eta * dx + m * nx
                    dy = eta * dy + m * ny
                    dz = eta * dz + m * nz
                    inside = 1 - inside
                    # what Fresnel reflects is lost; the glass color tints a little
                    tr = tr * (1 - fr) * (0.85 + 0.15 * cr)
                    tg = tg * (1 - fr) * (0.85 + 0.15 * cg)
                    tb = tb * (1 - fr) * (0.85 + 0.15 * cb)
                ox = px + dx * 0.002
                oy = py + dy * 0.002
                oz = pz + dz * 0.002
                depth += 1
            else:
                fg = 1
                if depth == 0 and _fog > 0:
                    # fog towards the horizon color, on what the camera sees directly
                    fg = exp(-_fog * t)
                    hor = _sky_hor
                    ar += (1 - fg) * _channel(hor, 0)
                    ag += (1 - fg) * _channel(hor, 1)
                    ab += (1 - fg) * _channel(hor, 2)
                if kind == METAL:
                    tr = tr * fg * (cr + (1 - cr) * q5)
                    tg = tg * fg * (cg + (1 - cg) * q5)
                    tb = tb * fg * (cb + (1 - cb) * q5)
                else:
                    _rr_light(px, py, pz, nx, ny, nz, dx, dy, dz, shine)
                    fr = f0 + (fmax - f0) * q5
                    kd = (1 - fr) * fg
                    ar += tr * kd * (cr * _rr_r + _rr_spec * 2.6)
                    ag += tg * kd * (cg * _rr_g + _rr_spec * 2.35)
                    ab += tb * kd * (cb * _rr_b + _rr_spec * 2)
                    tr = tr * fr * fg
                    tg = tg * fr * fg
                    tb = tb * fr * fg
                if tr + tg + tb < 0.03:
                    depth = _rr_bounces
                else:
                    dx = dx + 2 * cosi * nx
                    dy = dy + 2 * cosi * ny
                    dz = dz + 2 * cosi * nz
                    ox = px + nx * 0.002
                    oy = py + ny * 0.002
                    oz = pz + nz * 0.002
                    depth += 1
    _rr_r = ar
    _rr_g = ag
    _rr_b = ab


_rr_spec = 0


def _rr_light(px, py, pz, nx, ny, nz, dx, dy, dz, shine):
    """Light reaching a surface point: the sun with soft shadows, the sky with ambient
    occlusion, and a highlight. Sets _rr_r, _rr_g, _rr_b and _rr_spec."""
    global _rr_r, _rr_g, _rr_b, _rr_spec
    ndl = nx * _lx + ny * _ly + nz * _lz
    shd = ndl > 0
    occ = 0
    for i in range(_nobj):
        o: Obj = _objs[i]
        if o.kind == 0:
            qx = px - o.x
            qy = py - o.y
            qz = pz - o.z
            l2 = qx * qx + qy * qy + qz * qz
            if l2 > o.r2 * 1.001:
                # ambient occlusion from the sphere's solid angle
                dv = -(nx * qx + ny * qy + nz * qz)
                if dv > 0:
                    occ += dv * o.r2 / (l2 * sqrt(l2))
                if shd > 0:
                    # soft shadow: how close the sun ray passes, against its distance
                    b = qx * _lx + qy * _ly + qz * _lz
                    if b < 0:
                        d2 = l2 - b * b
                        clear = 0.35 * (o.mat.kind == GLASS)
                        if d2 < o.r2:
                            shd = shd * clear
                        else:
                            sm = (sqrt(d2) - o.r) * 9 / -b
                            if sm < 1:
                                shd = shd * (clear + (1 - clear) * sm * sm * (3 - 2 * sm))
    if shd > 0 and _rr_meshes:
        # meshes cast hard shadows
        ray_cast(px + nx * 0.002, py + ny * 0.002, pz + nz * 0.002, _lx, _ly, _lz)
        if hit_obj:
            if hit_obj.kind == 1:
                shd = 0
    ao = max(1 - occ, 0)
    hemi = (0.6 + 0.4 * ny) * ao
    sun = ndl * shd * _sun_power * 0.8
    _rr_r = sun + 0.32 * hemi
    _rr_g = sun * 0.92 + 0.38 * hemi
    _rr_b = sun * 0.8 + 0.5 * hemi
    _rr_spec = 0
    if shine > 0 and shd > 0:
        hx = _lx - dx
        hy = _ly - dy
        hz = _lz - dz
        nh = (nx * hx + ny * hy + nz * hz) / sqrt(hx * hx + hy * hy + hz * hz)
        if nh > 0:
            _rr_spec = shine * shd * nh ** 80
