"""Water surface simulation: a heightfield where waves spread and fade, drawn as a mesh
whose triangles reflect the sky at grazing angles and catch the sun."""

WATER_HZ = 30               # simulation steps per second
WATER_SPEED = 1.0           # how fast waves spread, at most 2 to stay stable
WATER_DAMP = 0.975          # how much of a wave is left after each step

_wt_on = 0
_wt_n = 0                   # cells per side
_wt_x0 = 0
_wt_z0 = 0
_wt_cell = 1
_wt_level = 0
_wt_h = 0                   # height of each vertex above the level
_wt_v = 0                   # vertical speed of each vertex, per step
_wt_acc = 0
_wt_mesh: Mesh = None
_wt_color = 0


def water_init(x0, z0, size, n, level, color) -> Mesh:
    """A square of water from (x0, z0), size units wide, with n cells per side, in color
    when seen from above. Returns its mesh: draw it with draw_mesh and an identity matrix
    after water_update, which also shades it for the current camera."""
    global _wt_mesh, _wt_color
    water_sim(x0, z0, size, n, level)
    _wt_color = color
    m = mesh_grid(n, size / 2, color, color)
    for i in range((n + 1) * (n + 1)):
        v = m.pos[i]
        v.x += x0 + size / 2
        v.y = level
        v.z += z0 + size / 2
    _wt_mesh = m
    return m


def water_sim(x0, z0, size, n, level):
    """Only the wave simulation, for drawing the surface with another renderer: read it
    with water_height after each water_update."""
    global _wt_on, _wt_n, _wt_x0, _wt_z0, _wt_cell, _wt_level, _wt_h, _wt_v
    _wt_on = 1
    _wt_n = n
    _wt_x0 = x0
    _wt_z0 = z0
    _wt_cell = size / n
    _wt_level = level
    _wt_h = alloc((n + 1) * (n + 1))
    _wt_v = alloc((n + 1) * (n + 1))


def water_drop(x, z, strength):
    """Push the surface down at (x, z), which sends out rings of waves. A strength of
    0.02 is a raindrop, 0.15 a stone."""
    if _wt_on:
        i = round((z - _wt_z0) / _wt_cell)
        j = round((x - _wt_x0) / _wt_cell)
        if i > 1 and i < _wt_n - 1 and j > 1 and j < _wt_n - 1:
            k = i * (_wt_n + 1) + j
            _wt_v[k] -= strength
            _wt_v[k - 1] -= strength / 2
            _wt_v[k + 1] -= strength / 2
            _wt_v[k - _wt_n - 1] -= strength / 2
            _wt_v[k + _wt_n + 1] -= strength / 2


def water_height(x, z):
    """Surface height at (x, z), or the water level outside the simulated square."""
    i = floor((z - _wt_z0) / _wt_cell)
    j = floor((x - _wt_x0) / _wt_cell)
    if i < 0 or i >= _wt_n or j < 0 or j >= _wt_n:
        return _wt_level
    return _wt_level + _wt_h[i * (_wt_n + 1) + j]


def water_update(dt):
    """Run the wave simulation for dt seconds and move the mesh vertices."""
    global _wt_acc
    if _wt_on:
        _wt_acc = min(_wt_acc + dt, 0.2)
        while _wt_acc >= 1 / WATER_HZ:
            _wt_acc -= 1 / WATER_HZ
            _wt_step()
        if _wt_mesh:
            pos = _wt_mesh.pos
            for i in range((_wt_n + 1) * (_wt_n + 1)):
                pos[i].y = _wt_level + _wt_h[i]
            _wt_shade()


def _wt_shade():
    """Color each triangle like water: the more the camera grazes it, the more it
    reflects the sky (a Fresnel term), with a glint where it mirrors the sun."""
    m = _wt_mesh
    pos = m.pos
    t = m.tri
    for i in range(m.nt):
        a = pos[t[0]]
        b = pos[t[1]]
        c = pos[t[2]]
        ux = b.x - a.x
        uy = b.y - a.y
        uz = b.z - a.z
        vx = c.x - a.x
        vy = c.y - a.y
        vz = c.z - a.z
        nx = uy * vz - uz * vy
        ny = uz * vx - ux * vz
        nz = ux * vy - uy * vx
        k = sqrt(nx * nx + ny * ny + nz * nz)
        nx = nx / k
        ny = ny / k
        nz = nz / k
        # from the camera to the middle of the triangle
        ex = (a.x + b.x + c.x) / 3 - _cam_x
        ey = (a.y + b.y + c.y) / 3 - _cam_y
        ez = (a.z + b.z + c.z) / 3 - _cam_z
        k = sqrt(ex * ex + ey * ey + ez * ez)
        ex = ex / k
        ey = ey / k
        ez = ez / k
        d = ex * nx + ey * ny + ez * nz
        f = 1 - abs(d)
        f = f * f * f
        # the reflected ray
        rx = ex - 2 * d * nx
        ry = ey - 2 * d * ny
        rz = ez - 2 * d * nz
        sky = _bg
        if _sky_on:
            sky = sky_color(ry)
        col = _mix(_wt_color, sky, 0.15 + 0.7 * f)
        glint = rx * _lx + ry * _ly + rz * _lz
        if glint > 0.96 and _ly > 0:
            col = _mix(col, 0xFFFFF0, (glint - 0.96) * 20)
        t[3] = col
        t += 4


def _wt_step():
    n = _wt_n + 1
    h = _wt_h
    v = _wt_v
    # each inner vertex is pulled towards the average of its four neighbors; the
    # border stays flat
    for i in range(1, n - 1):
        for j in range(1, n - 1):
            k = i * n + j
            v[k] = (v[k] + ((h[k - 1] + h[k + 1] + h[k - n] + h[k + n]) / 4 - h[k]) * WATER_SPEED) * WATER_DAMP
    for k in range(n * n):
        h[k] += v[k]


def _fx_drop_on_water(p: Particle):
    """A falling drop that reaches the water dies with a small ripple."""
    if _wt_on and p.vy < 0:
        if (p.x > _wt_x0 and p.x < _wt_x0 + _wt_n * _wt_cell and p.z > _wt_z0
                and p.z < _wt_z0 + _wt_n * _wt_cell and p.y < _wt_level):
            water_drop(p.x, p.z, 0.03)
            p.life = 0
