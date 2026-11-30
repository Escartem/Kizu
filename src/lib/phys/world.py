"""Bodies, the world settings and the simulation step."""

SPHERE = 0
BOX = 1
PHYS_STEP = 1 / 60          # longest substep, in seconds
PHYS_MAX_DT = 1 / 20        # longer frames run in slow motion instead of exploding
PHYS_ITERATIONS = 8         # contact solver passes per substep
PHYS_SLOP = 0.005           # allowed overlap, so resting contacts do not jitter
PHYS_MARGIN = 0.02          # contacts start this far before touching
PHYS_SLEEP_SPEED = 0.12
PHYS_SLEEP_SPIN = 0.3       # radians per second
PHYS_SLEEP_TIME = 0.5
PHYS_MAX_SPIN = 40          # radians per second
PHYS_SPIN_DAMPING = 0.1     # share of the spin lost per second
PHYS_MAX_EVENTS = 16
PHYS_MAX_CONTACTS = 256
PHYS_MAX_PAIRS = 128
CW = 28                     # words per contact


class Body:
    kind: int               # SPHERE or BOX
    x: float
    y: float
    z: float
    vx: float
    vy: float
    vz: float
    hx: float               # half size; the radius of a sphere
    hy: float
    hz: float
    inv_mass: float         # 0 for static bodies
    bounce: float
    friction: float
    still: float            # seconds spent nearly still
    asleep: int
    on_ground: int          # 1 if something held it up during the last step
    in_water: float         # submerged fraction, from 0 to 1
    tag: int                # free for the program
    id: int                 # position in the body list
    skip_ground: int        # 1: the ground plane and the terrain let it through
    wx: float               # spin, radians per second around each world axis
    wy: float
    wz: float
    qw: float               # orientation as a unit quaternion
    qx: float
    qy: float
    qz: float
    r0: float               # the same as a matrix, rows first: its columns are the
    r1: float               # body's own axes in the world
    r2: float
    r3: float
    r4: float
    r5: float
    r6: float
    r7: float
    r8: float
    iix: float              # inverse inertia around the body's own axes
    iiy: float
    iiz: float
    i0: float               # inverse inertia in the world: xx xy xz yy yz zz
    i1: float
    i2: float
    i3: float
    i4: float
    i5: float
    ex: float               # half sizes of the bounding box in the world
    ey: float
    ez: float


_ph_bodies = 0              # Body pointers
_ph_active = 0              # the awake dynamic bodies of the current substep
_ph_nactive = 0
_ph_n = 0
_ph_max = 0
_ph_g = -9.8
_ph_ground_on = 0
_ph_ground_y = 0
_ph_hm = 0                  # terrain heightmap: x0, z0, step, n, then n * n heights
_ph_water_on = 0
_ph_wx0 = 0
_ph_wz0 = 0
_ph_wx1 = 0
_ph_wz1 = 0
_ph_wlevel = 0
_ph_wfloat = 2              # buoyancy: 2 floats half submerged, 1 is neutral
_ph_wdrag = 2.5
_ph_events = 0              # x, y, z, speed, the two bodies per event
_ph_nevents = 0
_ph_event_min = 2.5         # impacts faster than this are recorded
_ph_static: Body = None     # stands for the ground and the terrain in contacts
_ph_c = 0                   # contacts, CW words each, see _ph_contact
_ph_nc = 0
_ph_pairs = 0               # per touching pair: a, b, normal, depth of its deepest contact
_ph_np = 0
_ph_pdepth = 0              # deepest contact of the pair being tested
_ph_pnx = 0
_ph_pny = 0
_ph_pnz = 0
_ph_ppx = 0
_ph_ppy = 0
_ph_ppz = 0
_ph_rvx = 0                 # relative velocity at a contact, from _ph_relvel
_ph_rvy = 0
_ph_rvz = 0
_ph_th = 0                  # terrain height and normal, from _ph_terrain
_ph_tnx = 0
_ph_tny = 1
_ph_tnz = 0


def phys_init(max_bodies):
    """Set up the world for up to max_bodies bodies, with a ground plane at y = 0."""
    global _ph_bodies, _ph_max, _ph_events, _ph_ground_on, _ph_active, _ph_c, _ph_pairs, _ph_static
    _ph_bodies = alloc(max_bodies)
    _ph_active = alloc(max_bodies)
    _ph_max = max_bodies
    _ph_events = alloc(PHYS_MAX_EVENTS * 6)
    _ph_c = alloc(PHYS_MAX_CONTACTS * CW)
    _ph_pairs = alloc(PHYS_MAX_PAIRS * 6)
    _ph_static = Body(BOX)
    _ph_static.qw = 1
    _ph_static.bounce = 1
    _ph_static.friction = 1
    _ph_orient(_ph_static)
    _ph_ground_on = 1


def phys_event_speed(speed):
    """Impacts faster than speed, in units per second, are recorded as events (default 2.5)."""
    global _ph_event_min
    _ph_event_min = speed


def phys_gravity(g):
    """Vertical acceleration in units per second squared (default -9.8)."""
    global _ph_g
    _ph_g = g


def phys_ground(on, y):
    """Turn the infinite ground plane on or off, at height y."""
    global _ph_ground_on, _ph_ground_y
    _ph_ground_on = on
    _ph_ground_y = y


def phys_terrain(hm):
    """Collide with a terrain heightmap: [x0, z0, step, n, then n * n heights, rows along z],
    the layout world_heightmap returns. 0 turns it off."""
    global _ph_hm
    _ph_hm = hm


def phys_water(x0, z0, x1, z1, level, buoyancy, drag):
    """Water between (x0, z0) and (x1, z1) up to height level. buoyancy 1 is neutral,
    2 floats half submerged. drag slows bodies in the water."""
    global _ph_water_on, _ph_wx0, _ph_wz0, _ph_wx1, _ph_wz1, _ph_wlevel, _ph_wfloat, _ph_wdrag
    _ph_water_on = 1
    _ph_wx0 = x0
    _ph_wz0 = z0
    _ph_wx1 = x1
    _ph_wz1 = z1
    _ph_wlevel = level
    _ph_wfloat = buoyancy
    _ph_wdrag = drag


def _ph_add(b: Body, mass) -> Body:
    global _ph_n
    if mass > 0:
        b.inv_mass = 1 / mass
        if b.kind == SPHERE:
            k = 2.5 / (mass * b.hx * b.hx)
            b.iix = k
            b.iiy = k
            b.iiz = k
        else:
            b.iix = 3 / (mass * (b.hy * b.hy + b.hz * b.hz))
            b.iiy = 3 / (mass * (b.hx * b.hx + b.hz * b.hz))
            b.iiz = 3 / (mass * (b.hx * b.hx + b.hy * b.hy))
    b.qw = 1
    _ph_orient(b)
    if _ph_n < _ph_max:
        _ph_bodies[_ph_n] = b
        b.id = _ph_n
        _ph_n += 1
    # a contact uses the lower bounce and friction of its two bodies, so static bodies
    # default to 1 and let the moving body decide
    b.bounce = 0.3 + 0.7 * (b.inv_mass == 0)
    b.friction = 0.5 + 0.5 * (b.inv_mass == 0)
    return b


def phys_sphere(x, y, z, r, mass) -> Body:
    """Add a sphere. A mass of 0 makes it static."""
    return _ph_add(Body(SPHERE, x, y, z, 0, 0, 0, r, r, r), mass)


def phys_box(x, y, z, hx, hy, hz, mass) -> Body:
    """Add a box centered on (x, y, z) with half sizes hx, hy, hz. A mass of 0 makes it static."""
    return _ph_add(Body(BOX, x, y, z, 0, 0, 0, hx, hy, hz), mass)


def phys_material(b: Body, bounce, friction):
    """bounce from 0 (dead) to 1 (elastic), friction from 0 (ice) to about 1. A contact
    uses the lower of the two bodies' values."""
    b.bounce = bounce
    b.friction = friction


def phys_lock_rotation(b: Body):
    """Keep a body upright, for players and characters."""
    b.iix = 0
    b.iiy = 0
    b.iiz = 0
    b.wx = 0
    b.wy = 0
    b.wz = 0
    _ph_orient(b)


def phys_set_rotation(b: Body, ax, ay, az, angle):
    """Turn a body to angle degrees around the unit axis (ax, ay, az), from upright."""
    s = sin(angle / 2)
    b.qw = cos(angle / 2)
    b.qx = ax * s
    b.qy = ay * s
    b.qz = az * s
    _ph_orient(b)
    phys_wake(b)


def phys_wake(b: Body):
    b.asleep = 0
    b.still = 0


def phys_push(b: Body, ix, iy, iz):
    """Apply an impulse: the velocity changes by impulse / mass."""
    b.vx += ix * b.inv_mass
    b.vy += iy * b.inv_mass
    b.vz += iz * b.inv_mass
    phys_wake(b)


def phys_push_at(b: Body, ix, iy, iz, px, py, pz):
    """Apply an impulse at a point of the world: off center, it also spins the body."""
    phys_push(b, ix, iy, iz)
    rx = px - b.x
    ry = py - b.y
    rz = pz - b.z
    tx = ry * iz - rz * iy
    ty = rz * ix - rx * iz
    tz = rx * iy - ry * ix
    b.wx += b.i0 * tx + b.i1 * ty + b.i2 * tz
    b.wy += b.i1 * tx + b.i3 * ty + b.i4 * tz
    b.wz += b.i2 * tx + b.i4 * ty + b.i5 * tz


def phys_set_velocity(b: Body, vx, vy, vz):
    b.vx = vx
    b.vy = vy
    b.vz = vz
    phys_wake(b)


def phys_set_spin(b: Body, wx, wy, wz):
    """Set the spin, in degrees per second around each world axis."""
    b.wx = wx * 0.0174533
    b.wy = wy * 0.0174533
    b.wz = wz * 0.0174533
    phys_wake(b)


def phys_move(b: Body, x, y, z):
    """Teleport a body."""
    b.x = x
    b.y = y
    b.z = z
    phys_wake(b)


def phys_count():
    return _ph_n


def phys_body(i) -> Body:
    """Body number i, in the order they were added."""
    return _ph_bodies[i]


def _ph_orient(b: Body):
    """Rebuild the matrix, the world inertia and the bounding box from the quaternion."""
    l = sqrt(b.qw * b.qw + b.qx * b.qx + b.qy * b.qy + b.qz * b.qz)
    w = b.qw / l
    x = b.qx / l
    y = b.qy / l
    z = b.qz / l
    b.qw = w
    b.qx = x
    b.qy = y
    b.qz = z
    r0 = 1 - 2 * (y * y + z * z)
    r1 = 2 * (x * y - w * z)
    r2 = 2 * (x * z + w * y)
    r3 = 2 * (x * y + w * z)
    r4 = 1 - 2 * (x * x + z * z)
    r5 = 2 * (y * z - w * x)
    r6 = 2 * (x * z - w * y)
    r7 = 2 * (y * z + w * x)
    r8 = 1 - 2 * (x * x + y * y)
    b.r0 = r0
    b.r1 = r1
    b.r2 = r2
    b.r3 = r3
    b.r4 = r4
    b.r5 = r5
    b.r6 = r6
    b.r7 = r7
    b.r8 = r8
    a = b.iix
    c = b.iiy
    d = b.iiz
    b.i0 = r0 * r0 * a + r1 * r1 * c + r2 * r2 * d
    b.i1 = r0 * r3 * a + r1 * r4 * c + r2 * r5 * d
    b.i2 = r0 * r6 * a + r1 * r7 * c + r2 * r8 * d
    b.i3 = r3 * r3 * a + r4 * r4 * c + r5 * r5 * d
    b.i4 = r3 * r6 * a + r4 * r7 * c + r5 * r8 * d
    b.i5 = r6 * r6 * a + r7 * r7 * c + r8 * r8 * d
    if b.kind == SPHERE:
        b.ex = b.hx
        b.ey = b.hx
        b.ez = b.hx
    else:
        b.ex = abs(r0) * b.hx + abs(r1) * b.hy + abs(r2) * b.hz
        b.ey = abs(r3) * b.hx + abs(r4) * b.hy + abs(r5) * b.hz
        b.ez = abs(r6) * b.hx + abs(r7) * b.hy + abs(r8) * b.hz


def phys_step(dt):
    """Advance the simulation by dt seconds, in substeps of at most PHYS_STEP."""
    global _ph_nevents
    _ph_nevents = 0
    dt = min(dt, PHYS_MAX_DT)
    n = ceil(dt / PHYS_STEP - 0.001)
    h = dt / n
    for s in range(n):
        _ph_forces(h)
        _ph_collect()
        _ph_prepare(h)
        for it in range(PHYS_ITERATIONS):
            _ph_solve()
        _ph_integrate(h)
        _ph_correct()


def _ph_forces(h):
    """Gravity, buoyancy and water drag on awake bodies, which are listed in _ph_active."""
    global _ph_nactive
    g = _ph_g * h
    _ph_nactive = 0
    for i in range(_ph_n):
        b: Body = _ph_bodies[i]
        if b.inv_mass > 0 and not b.asleep:
            _ph_active[_ph_nactive] = b
            _ph_nactive += 1
            b.vy += g
            b.on_ground = 0
            b.in_water = 0
            if _ph_water_on:
                if b.x > _ph_wx0 and b.x < _ph_wx1 and b.z > _ph_wz0 and b.z < _ph_wz1:
                    sub = (_ph_wlevel - b.y + b.ey) / (2 * b.ey)
                    sub = min(max(sub, 0), 1)
                    if sub > 0:
                        b.in_water = sub
                        b.vy -= g * sub * _ph_wfloat
                        k = 1 - min(_ph_wdrag * sub * h, 1)
                        b.vx *= k
                        b.vy *= k
                        b.vz *= k
                        b.wx *= k
                        b.wy *= k
                        b.wz *= k


def _ph_collect():
    """Contacts of every awake body with the ground, the terrain and the other bodies.
    Pairs of two awake bodies are tested once, from the lower id."""
    global _ph_nc, _ph_np
    _ph_nc = 0
    _ph_np = 0
    for i in range(_ph_nactive):
        a: Body = _ph_active[i]
        if not a.skip_ground:
            if _ph_ground_on and a.y - a.ey < _ph_ground_y + PHYS_MARGIN:
                _ph_pair_begin()
                _ph_vs_plane(a, _ph_ground_y)
                _ph_pair_end(_ph_static, a)
            if _ph_hm:
                _ph_pair_begin()
                _ph_vs_terrain(a)
                _ph_pair_end(_ph_static, a)
        for j in range(_ph_n):
            b: Body = _ph_bodies[j]
            if b != a and (b.inv_mass == 0 or b.asleep or b.id > a.id):
                if (abs(a.x - b.x) < a.ex + b.ex + PHYS_MARGIN and abs(a.y - b.y) < a.ey + b.ey + PHYS_MARGIN
                        and abs(a.z - b.z) < a.ez + b.ez + PHYS_MARGIN):
                    _ph_pair_begin()
                    if a.kind == BOX and b.kind == BOX:
                        _ph_box_box(a, b)
                    elif a.kind == BOX:
                        _ph_box_sphere(a, b)
                    elif b.kind == BOX:
                        _ph_box_sphere(b, a)
                    else:
                        _ph_sphere_sphere(a, b)
                    _ph_pair_end(a, b)


def _ph_pair_begin():
    global _ph_pdepth
    _ph_pdepth = -inf


def _ph_pair_end(a: Body, b: Body):
    """After the contacts of a pair: remember its deepest one for the position fix, wake
    a sleeping body hit hard enough, and record the impact."""
    global _ph_np
    if _ph_pdepth > -inf:
        if _ph_np < PHYS_MAX_PAIRS:
            p = _ph_pairs + _ph_np * 6
            p[0] = a
            p[1] = b
            p[2] = _ph_pnx
            p[3] = _ph_pny
            p[4] = _ph_pnz
            p[5] = _ph_pdepth
            _ph_np += 1
        rx = b.vx - a.vx
        ry = b.vy - a.vy
        rz = b.vz - a.vz
        if a.asleep or b.asleep:
            if rx * rx + ry * ry + rz * rz > PHYS_SLEEP_SPEED * PHYS_SLEEP_SPEED * 16:
                if a.inv_mass > 0:
                    phys_wake(a)
                if b.inv_mass > 0:
                    phys_wake(b)
        if _ph_pdepth > -0.005:
            first = 0
            if a != _ph_static:
                first = a
            _ph_event(_ph_ppx, _ph_ppy, _ph_ppz, -(rx * _ph_pnx + ry * _ph_pny + rz * _ph_pnz), first, b)


def _ph_contact(a: Body, b: Body, px, py, pz, nx, ny, nz, depth):
    """Add a contact at (px, py, pz), its normal pointing from a to b. A negative depth
    is a gap the bodies may still close."""
    global _ph_nc, _ph_pdepth, _ph_pnx, _ph_pny, _ph_pnz, _ph_ppx, _ph_ppy, _ph_ppz
    if _ph_nc < PHYS_MAX_CONTACTS:
        c = _ph_c + _ph_nc * CW
        c[0] = a
        c[1] = b
        c[2] = nx
        c[3] = ny
        c[4] = nz
        c[5] = px - a.x
        c[6] = py - a.y
        c[7] = pz - a.z
        c[8] = px - b.x
        c[9] = py - b.y
        c[10] = pz - b.z
        c[11] = depth
        _ph_nc += 1
    if depth > _ph_pdepth:
        _ph_pdepth = depth
        _ph_pnx = nx
        _ph_pny = ny
        _ph_pnz = nz
        _ph_ppx = px
        _ph_ppy = py
        _ph_ppz = pz


def _ph_prepare(h):
    """Per contact: the effective masses along the normal and two tangents, and the
    normal speed to reach: bounce, closing a gap, or just stopping."""
    for k in range(_ph_nc):
        c = _ph_c + k * CW
        a: Body = c[0]
        b: Body = c[1]
        wa = (a.inv_mass > 0) * (1 - a.asleep)
        wb = (b.inv_mass > 0) * (1 - b.asleep)
        c[12] = wa
        c[13] = wb
        nx = c[2]
        ny = c[3]
        nz = c[4]
        if abs(nx) > 0.57:
            l = sqrt(nx * nx + ny * ny)
            t1x = ny / l
            t1y = -nx / l
            t1z = 0
        else:
            l = sqrt(ny * ny + nz * nz)
            t1x = 0
            t1y = nz / l
            t1z = -ny / l
        c[14] = t1x
        c[15] = t1y
        c[16] = t1z
        c[17] = ny * t1z - nz * t1y
        c[18] = nz * t1x - nx * t1z
        c[19] = nx * t1y - ny * t1x
        c[20] = _ph_inv_k(c, a, b, wa, wb, nx, ny, nz)
        c[21] = _ph_inv_k(c, a, b, wa, wb, t1x, t1y, t1z)
        c[22] = _ph_inv_k(c, a, b, wa, wb, c[17], c[18], c[19])
        _ph_relvel(c, a, b)
        vn = _ph_rvx * nx + _ph_rvy * ny + _ph_rvz * nz
        depth = c[11]
        target = 0
        if vn < -1 and (depth >= 0 or vn * h < depth):
            target = -vn * min(a.bounce, b.bounce)
        elif depth < 0:
            target = depth / h
        c[23] = target
        c[24] = min(a.friction, b.friction)
        c[25] = 0
        c[26] = 0
        c[27] = 0
        if depth > -0.01:
            if ny > 0.6:
                b.on_ground = 1
            if ny < -0.6:
                a.on_ground = 1


def _ph_inv_k(c, a: Body, b: Body, wa, wb, nx, ny, nz):
    """1 / the mass a unit impulse along n sees at the contact."""
    rx = c[5]
    ry = c[6]
    rz = c[7]
    k = (a.inv_mass * wa) + (b.inv_mass * wb)
    if wa:
        tx = ry * nz - rz * ny
        ty = rz * nx - rx * nz
        tz = rx * ny - ry * nx
        k += tx * (a.i0 * tx + a.i1 * ty + a.i2 * tz) + ty * (a.i1 * tx + a.i3 * ty + a.i4 * tz)
        k += tz * (a.i2 * tx + a.i4 * ty + a.i5 * tz)
    if wb:
        rx = c[8]
        ry = c[9]
        rz = c[10]
        tx = ry * nz - rz * ny
        ty = rz * nx - rx * nz
        tz = rx * ny - ry * nx
        k += tx * (b.i0 * tx + b.i1 * ty + b.i2 * tz) + ty * (b.i1 * tx + b.i3 * ty + b.i4 * tz)
        k += tz * (b.i2 * tx + b.i4 * ty + b.i5 * tz)
    if k > 0:
        return 1 / k
    return 0


def _ph_relvel(c, a: Body, b: Body):
    """Velocity of b's contact point relative to a's."""
    global _ph_rvx, _ph_rvy, _ph_rvz
    rx = c[5]
    ry = c[6]
    rz = c[7]
    sx = c[8]
    sy = c[9]
    sz = c[10]
    _ph_rvx = b.vx + b.wy * sz - b.wz * sy - (a.vx + a.wy * rz - a.wz * ry)
    _ph_rvy = b.vy + b.wz * sx - b.wx * sz - (a.vy + a.wz * rx - a.wx * rz)
    _ph_rvz = b.vz + b.wx * sy - b.wy * sx - (a.vz + a.wx * ry - a.wy * rx)


def _ph_solve():
    """One pass over the contacts. Impulses add up over the passes: the normal one never
    pulls, and friction stays within friction times the normal one."""
    for k in range(_ph_nc):
        c = _ph_c + k * CW
        a: Body = c[0]
        b: Body = c[1]
        nx = c[2]
        ny = c[3]
        nz = c[4]
        _ph_relvel(c, a, b)
        vn = _ph_rvx * nx + _ph_rvy * ny + _ph_rvz * nz
        old = c[25]
        j = max(old + (c[23] - vn) * c[20], 0)
        c[25] = j
        j -= old
        _ph_impulse(c, a, b, nx * j, ny * j, nz * j)
        lim = c[24] * c[25]
        if lim > 0:
            _ph_relvel(c, a, b)
            old = c[26]
            j = min(max(old - (_ph_rvx * c[14] + _ph_rvy * c[15] + _ph_rvz * c[16]) * c[21], -lim), lim)
            c[26] = j
            j -= old
            jx = c[14] * j
            jy = c[15] * j
            jz = c[16] * j
            old = c[27]
            j = min(max(old - (_ph_rvx * c[17] + _ph_rvy * c[18] + _ph_rvz * c[19]) * c[22], -lim), lim)
            c[27] = j
            j -= old
            _ph_impulse(c, a, b, jx + c[17] * j, jy + c[18] * j, jz + c[19] * j)


def _ph_impulse(c, a: Body, b: Body, px, py, pz):
    """Impulse p on b at its contact point, and -p on a."""
    if c[12]:
        m = a.inv_mass
        a.vx -= px * m
        a.vy -= py * m
        a.vz -= pz * m
        rx = c[5]
        ry = c[6]
        rz = c[7]
        tx = ry * pz - rz * py
        ty = rz * px - rx * pz
        tz = rx * py - ry * px
        a.wx -= a.i0 * tx + a.i1 * ty + a.i2 * tz
        a.wy -= a.i1 * tx + a.i3 * ty + a.i4 * tz
        a.wz -= a.i2 * tx + a.i4 * ty + a.i5 * tz
    if c[13]:
        m = b.inv_mass
        b.vx += px * m
        b.vy += py * m
        b.vz += pz * m
        rx = c[8]
        ry = c[9]
        rz = c[10]
        tx = ry * pz - rz * py
        ty = rz * px - rx * pz
        tz = rx * py - ry * px
        b.wx += b.i0 * tx + b.i1 * ty + b.i2 * tz
        b.wy += b.i1 * tx + b.i3 * ty + b.i4 * tz
        b.wz += b.i2 * tx + b.i4 * ty + b.i5 * tz


def _ph_integrate(h):
    # resting bodies keep a little of the speed gravity adds each substep, so the
    # sleep threshold grows with it
    still = max(PHYS_SLEEP_SPEED, abs(_ph_g) * h * 1.5)
    spin_damp = 1 - PHYS_SPIN_DAMPING * h
    for i in range(_ph_nactive):
        b: Body = _ph_active[i]
        k = spin_damp
        if b.kind == SPHERE and b.on_ground:
            k -= 0.4 * h                    # rolling resistance
        wx = b.wx * k
        wy = b.wy * k
        wz = b.wz * k
        w2 = wx * wx + wy * wy + wz * wz
        if w2 > PHYS_MAX_SPIN * PHYS_MAX_SPIN:
            k = PHYS_MAX_SPIN / sqrt(w2)
            wx *= k
            wy *= k
            wz *= k
        b.wx = wx
        b.wy = wy
        b.wz = wz
        b.x += b.vx * h
        b.y += b.vy * h
        b.z += b.vz * h
        if w2 > 0:
            k = h / 2
            qw = b.qw
            qx = b.qx
            qy = b.qy
            qz = b.qz
            b.qw = qw - (wx * qx + wy * qy + wz * qz) * k
            b.qx = qx + (wx * qw + wy * qz - wz * qy) * k
            b.qy = qy + (wy * qw + wz * qx - wx * qz) * k
            b.qz = qz + (wz * qw + wx * qy - wy * qx) * k
            _ph_orient(b)
        speed2 = b.vx * b.vx + b.vy * b.vy + b.vz * b.vz
        if speed2 < still * still and w2 < PHYS_SLEEP_SPIN * PHYS_SLEEP_SPIN and b.on_ground:
            b.still += h
            if b.still > PHYS_SLEEP_TIME:
                b.asleep = 1
                b.vx = 0
                b.vy = 0
                b.vz = 0
                b.wx = 0
                b.wy = 0
                b.wz = 0
        else:
            b.still = 0


def _ph_correct():
    """Move the bodies of each pair apart by 80% of their deepest overlap beyond the slop."""
    for k in range(_ph_np):
        p = _ph_pairs + k * 6
        d = p[5]
        if d > PHYS_SLOP:
            a: Body = p[0]
            b: Body = p[1]
            ma = a.inv_mass * (1 - a.asleep)
            mb = b.inv_mass * (1 - b.asleep)
            if ma + mb > 0:
                c = (d - PHYS_SLOP) * 0.8 / (ma + mb)
                a.x -= p[2] * c * ma
                a.y -= p[3] * c * ma
                a.z -= p[4] * c * ma
                b.x += p[2] * c * mb
                b.y += p[3] * c * mb
                b.z += p[4] * c * mb


def _ph_event(x, y, z, speed, a: Body, b: Body):
    global _ph_nevents
    if speed > _ph_event_min and _ph_nevents < PHYS_MAX_EVENTS:
        e = _ph_events + _ph_nevents * 6
        e[0] = x
        e[1] = y
        e[2] = z
        e[3] = speed
        e[4] = a
        e[5] = b
        _ph_nevents += 1
