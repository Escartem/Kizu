"""Gradient sky with a sun or moon and stars, an endless ground plane, hemisphere
ambient light and distance fog."""

from gfx import *

_sky_on = 0         # set by set_sky
_sky_zen = 0
_sky_hor = 0
_sky_gnd = 0
_fog = 0            # density per world unit
_sun_size = 0       # disc size in px, 0 for none
_sun_color = 0
_stars = 0          # x, y, z, intensity per star
_nstars = 0
_star_glow = 0
_ground_on = 0
_ground_y = 0
_ground_color = 0
SKY_BAND_PX = 4     # height of one background band on screen


def set_sky(zenith, horizon, ground):
    """Gradient sky background. Ambient light is tinted by it: faces pointing up get the
    zenith color, sideways the horizon, down the ground. The path tracer uses it too."""
    global _sky_on, _sky_zen, _sky_hor, _sky_gnd
    _sky_on = 1
    _sky_zen = zenith
    _sky_hor = horizon
    _sky_gnd = ground


def set_fog(density):
    """Fade faces towards the horizon color with distance."""
    global _fog
    _fog = density


def set_sun(size, color):
    """Draw a disc in the sky in the direction of set_light, for a sun or a moon.
    size is in pixels, 0 hides it."""
    global _sun_size, _sun_color
    _sun_size = size
    _sun_color = color


def set_stars(count, brightness):
    """Scatter count stars over the sky, shown with a brightness from 0 (hidden) to 1.
    Calling again with the same count only changes the brightness."""
    global _stars, _nstars, _star_glow
    if count != _nstars:
        _stars = alloc(count * 4)
        _nstars = count
        for i in range(count):
            s = _stars + i * 4
            y = 0.03 + rnd() * 0.97
            a = random(0, 360.0)
            r = sqrt(1 - y * y)
            s[0] = r * cos(a)
            s[1] = y
            s[2] = r * sin(a)
            s[3] = 0.35 + rnd() * 0.65
    _star_glow = brightness


def set_ground(y, color):
    """Draw an endless flat ground at height y as part of the background, lit and fogged
    like faces, with no visible grid. Textured faces drawn with draw_ground fade into it
    instead of turning flat. A color of -1 removes it."""
    global _ground_on, _ground_y, _ground_color
    _ground_on = color >= 0
    _ground_y = y
    _ground_color = color


def sky_color(dy):
    """Sky color for a world space direction whose vertical component is dy."""
    if dy < 0:
        return _mix(_sky_hor, _sky_gnd, sqrt(-dy))     # fade below the horizon
    return _mix(_sky_hor, _sky_zen, sqrt(dy))


def _mix(a, b, t):
    return (round(floor(a / 65536) + (floor(b / 65536) - floor(a / 65536)) * t) * 65536
            + round(floor(a / 256) % 256 + (floor(b / 256) % 256 - floor(a / 256) % 256) * t) * 256
            + round(a % 256 + (b % 256 - a % 256) * t))


def _sky_shade(col, kd, up, dist):
    """Face color lit by the sun (kd), the sky ambient (up is the normal's y) and fog."""
    amb = _ambient
    h = (up + 1) / 2
    if h < 0.5:
        a = _mix(_sky_gnd, _sky_hor, h * 2)
    else:
        a = _mix(_sky_hor, _sky_zen, h * 2 - 1)
    k = kd * (1 - amb)
    r = floor(col / 65536) * (k + amb * floor(a / 65536) / 255 * 1.6)
    g = floor(col / 256) % 256 * (k + amb * (floor(a / 256) % 256) / 255 * 1.6)
    b = col % 256 * (k + amb * (a % 256) / 255 * 1.6)
    if _fog > 0:
        f = exp(-_fog * dist)
        r = r * f + floor(_sky_hor / 65536) * (1 - f)
        g = g * f + floor(_sky_hor / 256) % 256 * (1 - f)
        b = b * f + _sky_hor % 256 * (1 - f)
    return (round(min(r, 255)) * 65536 + round(min(g, 255)) * 256 + round(min(b, 255)))


def _draw_sky():
    """Background bands, each colored by the view direction through its middle. The
    ground plane is drawn after the stars and the sun, so it hides them."""
    v = _view
    n = ceil(_hh * 2 / SKY_BAND_PX)
    band = _hh * 2 / n
    pen_size(band + 1.5)
    for i in range(n):
        sy = _hh - (i + 0.5) * band
        # world direction through the stage point (0, sy), one unit of view depth long
        dx = v[4] * sy / _focal - v[8]
        dy = v[5] * sy / _focal - v[9]
        dz = v[6] * sy / _focal - v[10]
        pen_color(sky_color(dy / sqrt(dx * dx + dy * dy + dz * dz)))
        goto(-_hw - 5, sy)
        pen_down()
        goto(_hw + 5, sy)
        pen_up()
    if _nstars > 0 and _star_glow > 0:
        _draw_stars()
    if _sun_size > 0 and _ly > -0.1:
        _draw_disc(_lx, _ly, _lz, _sun_size, _sun_color)
    if _ground_on and _cam_y > _ground_y:
        kd = _ly * (_ly > 0)
        pen_size(band + 1.5)
        for i in range(n):
            sy = _hh - (i + 0.5) * band
            dy = v[5] * sy / _focal - v[9]
            if dy < 0:
                # the ray reaches the ground at this view depth
                d = (_ground_y - _cam_y) / dy
                c = _sky_shade(_ground_color, kd, 1, d)
                if TEXTURES and _tex_far < 100000:
                    # under textured ground faces, match how their stamps look
                    c = _mix(_tex_look(_ground_color, c), c, _tex_blend(d))
                pen_color(c)
                goto(-_hw - 5, sy)
                pen_down()
                goto(_hw + 5, sy)
                pen_up()


def _draw_stars():
    v = _view
    pen_size(2)
    for i in range(_nstars):
        s = _stars + i * 4
        x = s[0]
        y = s[1]
        z = s[2]
        w = -(v[8] * x + v[9] * y + v[10] * z)
        if w > 0.05:
            sx = _focal * (v[0] * x + v[1] * y + v[2] * z) / w
            sy = _focal * (v[4] * x + v[5] * y + v[6] * z) / w
            if abs(sx) < _hw and abs(sy) < _hh:
                pen_color(_mix(_sky_zen, 0xFFFFFF, _star_glow * s[3] * min(1, y * 4)))
                goto(sx, sy)
                pen_down()
                pen_up()


def _draw_disc(x, y, z, size, color):
    """A disc with a soft halo in world direction (x, y, z)."""
    v = _view
    w = -(v[8] * x + v[9] * y + v[10] * z)
    if w > 0.05:
        sx = _focal * (v[0] * x + v[1] * y + v[2] * z) / w
        sy = _focal * (v[4] * x + v[5] * y + v[6] * z) / w
        if abs(sx) < _hw + size * 2 and abs(sy) < _hh + size * 2:
            goto(sx, sy)
            pen_color(_mix(sky_color(y), color, 0.25))
            pen_size(size * 2.6)
            pen_down()
            pen_up()
            pen_color(_mix(sky_color(y), color, 0.55))
            pen_size(size * 1.5)
            pen_down()
            pen_up()
            pen_color(color)
            pen_size(size)
            pen_down()
            pen_up()
