"""Progressive, time-sliced path tracing of the scene from the r3d camera."""

from gfx import *

# path tracer state
_pt_r = array(0)        # running averages, linear light
_pt_g = array(0)
_pt_b = array(0)
_pt_w = 0               # traced resolution
_pt_h = 0
_pt_px = 2              # screen pixels per traced pixel
_pt_pass = 0
_pt_k = 0
_pt_lens = 0            # aperture radius (0 = pinhole)
_pt_focus = 5
_pt_exposure = 0.6
_pt_bounces = 4
_tr_r = 0               # trace() result
_tr_g = 0
_tr_b = 0
# 4x4 Bayer order: coarse blocks first, then finer ones
PT_ORDER = static([0, 0, 2, 2, 2, 0, 0, 2, 1, 1, 3, 3, 3, 1, 1, 3,
                   1, 0, 3, 2, 3, 0, 1, 2, 0, 1, 2, 3, 2, 1, 0, 3])


def pt_init(px):
    """Set up the image buffers. One traced pixel covers px by px stage pixels; px is a
    whole number, raised if the image would not fit Scratch's 200,000 item lists."""
    global _pt_w, _pt_h, _pt_px
    px = max(round(px), 1)
    while floor(stage_width() / px / 4) * floor(stage_height() / px / 4) * 16 > 200000:
        px += 1
    _pt_px = px
    _pt_w = floor(stage_width() / px / 4) * 4
    _pt_h = floor(stage_height() / px / 4) * 4
    _pt_r.clear()
    _pt_g.clear()
    _pt_b.clear()
    for i in range(_pt_w * _pt_h):
        _pt_r.append(0)
        _pt_g.append(0)
        _pt_b.append(0)
    pt_reset()


def pt_reset():
    """Restart the image. Call when the camera or the scene changes."""
    global _pt_pass, _pt_k
    _pt_pass = 0
    _pt_k = 0


def pt_lens(aperture, focus_distance):
    """Depth of field: lens radius (0 for none) and the distance in focus."""
    global _pt_lens, _pt_focus
    _pt_lens = aperture
    _pt_focus = focus_distance


def pt_settings(exposure, bounces):
    """Image exposure and the number of light bounces per ray."""
    global _pt_exposure, _pt_bounces
    _pt_exposure = exposure
    _pt_bounces = bounces


def pt_passes():
    """Completed samples per pixel."""
    return _pt_pass + _pt_k / (_pt_w * _pt_h)


def _channel(c, k):
    """Channel k (0 red, 1 green, 2 blue) of a color as linear light from 0 to 1."""
    v = floor(c / 65536) if k == 0 else (floor(c / 256) % 256 if k == 1 else c % 256)
    v = v / 255
    return v * v


def trace(ox, oy, oz, dx, dy, dz):
    """Light arriving along a ray, stored in _tr_r, _tr_g, _tr_b."""
    global _tr_r, _tr_g, _tr_b
    tr = 1
    tg = 1
    tb = 1
    ar = 0
    ag = 0
    ab = 0
    spec = 1                # only mirror bounces so far, so the sun disk is visible
    inside = 0              # in glass
    depth = 0
    while depth < _pt_bounces:
        ray_cast(ox, oy, oz, dx, dy, dz)
        if hit_t == inf:
            sky = sky_color(dy)
            sr = _channel(sky, 0)
            sg = _channel(sky, 1)
            sb = _channel(sky, 2)
            if spec and dx * _lx + dy * _ly + dz * _lz > 0.9985:
                sr += 60
                sg += 55
                sb += 48
            ar += tr * sr
            ag += tg * sg
            ab += tb * sb
            depth = _pt_bounces
        else:
            kind = DIFFUSE
            rough = 0
            em = 0
            if not hit_floor:
                mt = hit_obj.mat
                kind = mt.kind
                rough = mt.rough
                em = mt.em
            nx = hit_nx
            ny = hit_ny
            nz = hit_nz
            cr = hit_r
            cg = hit_g
            cb = hit_b
            if kind == LIGHT:
                ar += tr * cr * em
                ag += tg * cg * em
                ab += tb * cb * em
                depth = _pt_bounces
            elif kind == GLASS:
                # reflect or refract, chosen by the Fresnel term
                cosi = -(dx * nx + dy * ny + dz * nz)
                eta = 1 / 1.5
                if inside:
                    eta = 1.5
                f = 1 - cosi
                k = 1 - eta * eta * (1 - cosi * cosi)
                ox = ox + dx * hit_t
                oy = oy + dy * hit_t
                oz = oz + dz * hit_t
                if k < 0 or rnd() < 0.04 + 0.96 * f * f * f * f * f:
                    dx = dx + 2 * cosi * nx
                    dy = dy + 2 * cosi * ny
                    dz = dz + 2 * cosi * nz
                else:
                    m = eta * cosi - sqrt(k)
                    dx = eta * dx + m * nx
                    dy = eta * dy + m * ny
                    dz = eta * dz + m * nz
                    inside = 1 - inside
                    tr = tr * (0.85 + 0.15 * cr)
                    tg = tg * (0.85 + 0.15 * cg)
                    tb = tb * (0.85 + 0.15 * cb)
                ox = ox + dx * 0.002
                oy = oy + dy * 0.002
                oz = oz + dz * 0.002
                depth += 1
            else:
                ox = ox + dx * hit_t
                oy = oy + dy * hit_t
                oz = oz + dz * hit_t
                cosi = -(dx * nx + dy * ny + dz * nz)
                coat = kind == METAL
                if kind == GLOSSY:
                    f = 1 - cosi
                    coat = rnd() < 0.04 + 0.96 * f * f * f * f * f     # Schlick Fresnel
                if coat:
                    dx = dx + 2 * cosi * nx
                    dy = dy + 2 * cosi * ny
                    dz = dz + 2 * cosi * nz
                    if kind == METAL:
                        tr = tr * cr
                        tg = tg * cg
                        tb = tb * cb
                        if rough > 0:
                            z = rnd() * 2 - 1
                            a = rnd() * 360
                            q = sqrt(1 - z * z) * rough
                            dx = dx + q * cos(a)
                            dy = dy + q * sin(a)
                            dz = dz + z * rough
                            k = sqrt(dx * dx + dy * dy + dz * dz)
                            dx = dx / k
                            dy = dy / k
                            dz = dz / k
                            spec = 0
                    if dx * nx + dy * ny + dz * nz <= 0:
                        depth = _pt_bounces
                else:
                    tr = tr * cr
                    tg = tg * cg
                    tb = tb * cb
                    lx = _lx + (rnd() - 0.5) * _sun_soft
                    ly = _ly + (rnd() - 0.5) * _sun_soft
                    lz = _lz + (rnd() - 0.5) * _sun_soft
                    k = sqrt(lx * lx + ly * ly + lz * lz)
                    lx = lx / k
                    ly = ly / k
                    lz = lz / k
                    ndl = nx * lx + ny * ly + nz * lz
                    if ndl > 0:
                        if ray_cast(ox, oy, oz, lx, ly, lz) == inf:
                            ar += tr * _sun_power * ndl
                            ag += tg * _sun_power * 0.92 * ndl
                            ab += tb * _sun_power * 0.8 * ndl
                    z = rnd() * 2 - 1
                    a = rnd() * 360
                    q = sqrt(1 - z * z)
                    dx = nx + q * cos(a)
                    dy = ny + q * sin(a)
                    dz = nz + z
                    k = sqrt(dx * dx + dy * dy + dz * dz) + 0.000001
                    dx = dx / k
                    dy = dy / k
                    dz = dz / k
                    spec = 0
                depth += 1
    _tr_r = ar
    _tr_g = ag
    _tr_b = ab


def tone(v):
    """Linear light to a display value from 0 to 255 (exposure, ACES curve, gamma 2.2)."""
    v = v * _pt_exposure
    v = (v * (2.51 * v + 0.03)) / (v * (2.43 * v + 0.59) + 0.14)
    v = v * (v > 0)
    return round(min(v ** 0.4545, 1) * 255)


def path_trace(seconds):
    """Refine the image for about the given number of seconds, then return."""
    global _pt_k, _pt_pass
    w = _pt_w
    h = _pt_h
    cells = w * h / 16
    bw = w / 4
    px = _pt_px
    v = _view
    fl = _focal
    # camera axes: right, up, forward
    fx = -v[8]
    fy = -v[9]
    fz = -v[10]
    deadline = clock() + seconds
    going = 1
    while going:
        for n in range(32):
            phase = floor(_pt_k / cells)
            q = _pt_k - phase * cells
            by = floor(q / bw)
            x = (q - by * bw) * 4 + PT_ORDER[phase * 2]
            y = by * 4 + PT_ORDER[phase * 2 + 1]
            a = (-_hw + (x + rnd()) * px) / fl
            b = (_hh - (y + rnd()) * px) / fl
            dx = v[0] * a + v[4] * b + fx
            dy = v[1] * a + v[5] * b + fy
            dz = v[2] * a + v[6] * b + fz
            ox = _cam_x
            oy = _cam_y
            oz = _cam_z
            if _pt_lens > 0:
                # thin lens: random point on the aperture, aimed at the focal plane
                k = _pt_focus / (dx * fx + dy * fy + dz * fz)
                ang = rnd() * 360
                ld = _pt_lens * sqrt(rnd())
                la = cos(ang) * ld
                lb = sin(ang) * ld
                lx = v[0] * la + v[4] * lb
                ly = v[1] * la + v[5] * lb
                lz = v[2] * la + v[6] * lb
                ox += lx
                oy += ly
                oz += lz
                dx = dx * k - lx
                dy = dy * k - ly
                dz = dz * k - lz
            k = sqrt(dx * dx + dy * dy + dz * dz)
            trace(ox, oy, oz, dx / k, dy / k, dz / k)
            i = y * w + x
            m = _pt_pass
            _pt_r[i] = (_pt_r[i] * m + _tr_r) / (m + 1)
            _pt_g[i] = (_pt_g[i] * m + _tr_g) / (m + 1)
            _pt_b[i] = (_pt_b[i] * m + _tr_b) / (m + 1)
            if m < 16 or m % 8 == 7:
                size = 1
                if m == 0:
                    size = 4 if phase == 0 else (2 if phase < 4 else 1)
                # an exact square of 1 px pen rows, which Scratch aligns to whole pixels
                pen_color(tone(_pt_r[i]) * 65536 + tone(_pt_g[i]) * 256 + tone(_pt_b[i]))
                pen_size(1)
                s = size * px
                sx = -_hw + x * px
                sy = _hh - 1 - y * px
                for r in range(s):
                    goto(sx, sy - r)
                    pen_down()
                    goto(sx + s - 1, sy - r)
                    pen_up()
            _pt_k += 1
            if _pt_k >= w * h:
                _pt_k = 0
                _pt_pass += 1
        going = clock() < deadline
