"""Bodies, the world settings and the simulation step."""

SPHERE = 0
BOX = 1
PHYS_STEP = 1 / 60          # longest substep, in seconds
PHYS_MAX_DT = 1 / 20        # longer frames run in slow motion instead of exploding
PHYS_ITERATIONS = 4         # contact solver passes per substep
PHYS_SLOP = 0.004           # allowed overlap, so resting contacts do not jitter
PHYS_SLEEP_SPEED = 0.12
PHYS_SLEEP_TIME = 0.5
PHYS_EVENT_SPEED = 2.5      # impacts faster than this are recorded as events
PHYS_MAX_EVENTS = 16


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
    roll_x: float           # rolling angles of spheres, for drawing
    roll_z: float
    tag: int                # free for the program
    id: int                 # position in the body list


_ph_bodies = 0              # Body pointers
_ph_active = 0              # the awake dynamic bodies of the current substep
_ph_nactive = 0
_ph_n = 0
_ph_max = 0
_ph_g = -9.8
_ph_ground_on = 0
_ph_ground_y = 0
_ph_water_on = 0
_ph_wx0 = 0
_ph_wz0 = 0
_ph_wx1 = 0
_ph_wz1 = 0
_ph_wlevel = 0
_ph_wfloat = 2              # buoyancy: 2 floats half submerged, 1 is neutral
_ph_wdrag = 2.5
_ph_events = 0              # x, y, z, speed per event
_ph_nevents = 0


def phys_init(max_bodies):
    """Set up the world for up to max_bodies bodies, with a ground plane at y = 0."""
    global _ph_bodies, _ph_max, _ph_events, _ph_ground_on, _ph_active
    _ph_bodies = alloc(max_bodies)
    _ph_active = alloc(max_bodies)
    _ph_max = max_bodies
    _ph_events = alloc(PHYS_MAX_EVENTS * 4)
    _ph_ground_on = 1


def phys_gravity(g):
    """Vertical acceleration in units per second squared (default -9.8)."""
    global _ph_g
    _ph_g = g


def phys_ground(on, y):
    """Turn the infinite ground plane on or off, at height y."""
    global _ph_ground_on, _ph_ground_y
    _ph_ground_on = on
    _ph_ground_y = y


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


def _ph_add(b: Body) -> Body:
    global _ph_n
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
    b = Body(SPHERE, x, y, z, 0, 0, 0, r, r, r)
    if mass > 0:
        b.inv_mass = 1 / mass
    return _ph_add(b)


def phys_box(x, y, z, hx, hy, hz, mass) -> Body:
    """Add a box centered on (x, y, z) with half sizes hx, hy, hz. A mass of 0 makes it static."""
    b = Body(BOX, x, y, z, 0, 0, 0, hx, hy, hz)
    if mass > 0:
        b.inv_mass = 1 / mass
    return _ph_add(b)


def phys_material(b: Body, bounce, friction):
    """bounce from 0 (dead) to 1 (elastic), friction from 0 (ice) to about 1. A contact
    uses the lower of the two bodies' values."""
    b.bounce = bounce
    b.friction = friction


def phys_wake(b: Body):
    b.asleep = 0
    b.still = 0


def phys_push(b: Body, ix, iy, iz):
    """Apply an impulse: the velocity changes by impulse / mass."""
    b.vx += ix * b.inv_mass
    b.vy += iy * b.inv_mass
    b.vz += iz * b.inv_mass
    phys_wake(b)


def phys_set_velocity(b: Body, vx, vy, vz):
    b.vx = vx
    b.vy = vy
    b.vz = vz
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


def phys_step(dt):
    """Advance the simulation by dt seconds, in substeps of at most PHYS_STEP."""
    global _ph_nevents
    _ph_nevents = 0
    dt = min(dt, PHYS_MAX_DT)
    n = ceil(dt / PHYS_STEP - 0.001)
    h = dt / n
    for s in range(n):
        _ph_forces(h)
        for it in range(PHYS_ITERATIONS):
            _ph_contacts(it == 0)
        _ph_integrate(h)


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
                    sub = (_ph_wlevel - b.y + b.hy) / (2 * b.hy)
                    sub = min(max(sub, 0), 1)
                    if sub > 0:
                        b.in_water = sub
                        b.vy -= g * sub * _ph_wfloat
                        k = 1 - min(_ph_wdrag * sub * h, 1)
                        b.vx *= k
                        b.vy *= k
                        b.vz *= k


def _ph_integrate(h):
    # resting bodies keep a little of the speed gravity adds each substep, so the
    # sleep threshold grows with it
    still = max(PHYS_SLEEP_SPEED, abs(_ph_g) * h * 1.5)
    for i in range(_ph_n):
        b: Body = _ph_bodies[i]
        if b.inv_mass > 0 and not b.asleep:
            b.x += b.vx * h
            b.y += b.vy * h
            b.z += b.vz * h
            if b.kind == SPHERE and b.on_ground:
                # roll without slipping, for drawing only
                b.roll_x += b.vz * h / b.hx * 57.2958
                b.roll_z -= b.vx * h / b.hx * 57.2958
            speed2 = b.vx * b.vx + b.vy * b.vy + b.vz * b.vz
            if speed2 < still * still and b.on_ground:
                b.still += h
                if b.still > PHYS_SLEEP_TIME:
                    b.asleep = 1
                    b.vx = 0
                    b.vy = 0
                    b.vz = 0
            else:
                b.still = 0


def _ph_contacts(first):
    """One solver pass over the ground and every pair with an awake body. Bodies that
    were awake at the start of the substep count as awake for the whole pass."""
    for i in range(_ph_nactive):
        a: Body = _ph_active[i]
        if _ph_ground_on:
            depth = _ph_ground_y - (a.y - a.hy)
            if depth > 0:
                _ph_ground_contact(a, depth, first)
        for j in range(_ph_n):
            b: Body = _ph_bodies[j]
            # pairs of two awake bodies are handled once, from the lower id
            if b != a and (b.inv_mass == 0 or b.asleep or b.id > a.id):
                # quick reject on the bounding boxes
                if (abs(a.x - b.x) < a.hx + b.hx and abs(a.y - b.y) < a.hy + b.hy
                        and abs(a.z - b.z) < a.hz + b.hz):
                    if a.id < b.id:
                        if _ph_collide(a, b):
                            _ph_resolve(a, b, first)
                    elif _ph_collide(b, a):
                        _ph_resolve(b, a, first)


def _ph_ground_contact(a: Body, depth, first):
    vn = a.vy
    a.on_ground = 1
    if vn < 0:
        if first:
            _ph_event(a.x, a.y - a.hy, a.z, -vn)
        e = a.bounce * (vn < -1)            # no bounce for slow contacts: they settle
        a.vy = -vn * e
        # friction against the ground, limited by the normal impulse
        jt = -vn * (1 + e) * a.friction
        sp = sqrt(a.vx * a.vx + a.vz * a.vz)
        if sp > 0.000001:
            k = max(sp - jt, 0) / sp
            a.vx *= k
            a.vz *= k
    if depth > PHYS_SLOP:
        a.y += (depth - PHYS_SLOP) * 0.8


def _ph_resolve(a: Body, b: Body, first):
    """Push a and b apart along _ph_nx, _ph_ny, _ph_nz (pointing from a to b)."""
    nx = _ph_nx
    ny = _ph_ny
    nz = _ph_nz
    ima = a.inv_mass
    imb = b.inv_mass
    im = ima + imb
    if im > 0:
        if ny > 0.6:
            b.on_ground = 1
        if ny < -0.6:
            a.on_ground = 1
        rx = b.vx - a.vx
        ry = b.vy - a.vy
        rz = b.vz - a.vz
        vn = rx * nx + ry * ny + rz * nz
        # a sleeping body wakes when something moving touches it, so a box resting on
        # a crate that gets pushed away falls instead of floating
        if a.asleep or b.asleep:
            moving = rx * rx + ry * ry + rz * rz > PHYS_SLEEP_SPEED * PHYS_SLEEP_SPEED * 16
            if a.asleep and ima > 0 and moving:
                phys_wake(a)
            if b.asleep and imb > 0 and moving:
                phys_wake(b)
            if a.asleep:
                ima = 0
            if b.asleep:
                imb = 0
            im = ima + imb
        if vn < 0 and im > 0:
            if first:
                _ph_event(a.x + nx * a.hx, a.y + ny * a.hy, a.z + nz * a.hz, -vn)
            e = min(a.bounce, b.bounce) * (vn < -1)
            jn = -(1 + e) * vn / im
            # friction: remove sliding speed, limited by the normal impulse
            tx = rx - vn * nx
            ty = ry - vn * ny
            tz = rz - vn * nz
            tl = sqrt(tx * tx + ty * ty + tz * tz)
            jt = 0
            if tl > 0.000001:
                jt = min(tl / im, jn * min(a.friction, b.friction)) / tl
            ix = jn * nx + jt * tx
            iy = jn * ny + jt * ty
            iz = jn * nz + jt * tz
            a.vx -= ix * ima
            a.vy -= iy * ima
            a.vz -= iz * ima
            b.vx += ix * imb
            b.vy += iy * imb
            b.vz += iz * imb
        if _ph_depth > PHYS_SLOP and im > 0:
            c = (_ph_depth - PHYS_SLOP) * 0.8 / im
            a.x -= nx * c * ima
            a.y -= ny * c * ima
            a.z -= nz * c * ima
            b.x += nx * c * imb
            b.y += ny * c * imb
            b.z += nz * c * imb


def _ph_event(x, y, z, speed):
    global _ph_nevents
    if speed > PHYS_EVENT_SPEED and _ph_nevents < PHYS_MAX_EVENTS:
        e = _ph_events + _ph_nevents * 4
        e[0] = x
        e[1] = y
        e[2] = z
        e[3] = speed
        _ph_nevents += 1
