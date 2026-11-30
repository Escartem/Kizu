"""Particle pool, emitters and bursts."""

FIRE = 0
SMOKE = 1
SPARK = 2
DROP = 3
DUST = 4


class Particle:
    x: float
    y: float
    z: float
    vx: float
    vy: float
    vz: float
    age: float
    life: float             # 0 for a free slot
    kind: int
    size: float             # scale of the particle and its speed


class Emitter:
    kind: int
    x: float
    y: float
    z: float
    rate: float             # particles per second
    radius: float           # spawn area
    acc: float              # particles owed since the last update
    on: int
    size: float             # scale of its particles, 1 by default


_fx_parts: list[Particle] = None
_fx_max = 0
_fx_next = 0                # slot for the next particle, oldest first when full
_fx_alive = 0
_fx_emitters = 0            # Emitter pointers
_fx_nem = 0
_fx_maxem = 0
_fx_floor = 0               # particles stop at this height
_fx_wind_x = 0.3
_fx_wind_z = 0
_fx_size = 1                # scale of the particles being spawned
fx_px = 0                   # the particle fx_particle looked at: where, how big, its color
fx_py = 0                   # and opacity
fx_pz = 0
fx_psize = 0
fx_pcolor = 0
fx_palpha = 0


def fx_init(max_particles, max_emitters):
    """Set up the pools. Particles are drawn as faces, so count them in r3d_init."""
    global _fx_parts, _fx_max, _fx_emitters, _fx_maxem
    _fx_parts = Particle.array(max_particles)
    _fx_max = max_particles
    _fx_emitters = alloc(max_emitters)
    _fx_maxem = max_emitters


def fx_wind(x, z):
    """Wind that pushes smoke and fire, in units per second."""
    global _fx_wind_x, _fx_wind_z
    _fx_wind_x = x
    _fx_wind_z = z


def fx_floor(y):
    """Height where falling particles stop."""
    global _fx_floor
    _fx_floor = y


def fx_emitter(kind, x, y, z, rate, radius) -> Emitter:
    """Add an emitter of FIRE, SMOKE, SPARK, DROP (a fountain) or DUST particles."""
    global _fx_nem
    e = Emitter(kind, x, y, z, rate, radius, 0, 1, 1)
    if _fx_nem < _fx_maxem:
        _fx_emitters[_fx_nem] = e
        _fx_nem += 1
    return e


def fx_emitter_size(e: Emitter, size):
    """Scale an emitter's particles and their speed: 0.3 makes a torch of a campfire."""
    e.size = size


def fx_spawn(kind, x, y, z, vx, vy, vz):
    """Add one particle, replacing the oldest one when the pool is full."""
    global _fx_next
    p = _fx_parts[_fx_next]
    _fx_next = (_fx_next + 1) % _fx_max
    p.x = x
    p.y = y
    p.z = z
    p.vx = vx
    p.vy = vy
    p.vz = vz
    p.age = 0
    p.kind = kind
    p.size = _fx_size
    if kind == FIRE:
        p.life = 0.5 + rnd() * 0.5
    elif kind == SMOKE:
        p.life = 2.5 + rnd() * 1.5
    elif kind == SPARK:
        p.life = 0.3 + rnd() * 0.5
    elif kind == DROP:
        p.life = 3
    else:
        p.life = 0.6 + rnd() * 0.6


def fx_burst(kind, x, y, z, count, speed):
    """count particles flying out of (x, y, z), mostly upwards."""
    for i in range(count):
        a = random(0, 360.0)
        s = speed * (0.4 + rnd() * 0.6)
        up = 0.4 + rnd() * 0.8
        fx_spawn(kind, x, y, z, cos(a) * s, s * up, sin(a) * s)


def _fx_emit(e: Emitter):
    global _fx_size
    k = e.kind
    a = random(0, 360.0)
    r = e.radius * sqrt(rnd())
    x = e.x + cos(a) * r
    z = e.z + sin(a) * r
    s = e.size
    _fx_size = s
    if k == FIRE:
        fx_spawn(k, x, e.y, z, (rnd() - 0.5) * 0.3 * s, (0.6 + rnd() * 0.6) * s, (rnd() - 0.5) * 0.3 * s)
    elif k == SMOKE:
        fx_spawn(k, x, e.y, z, (rnd() - 0.5) * 0.2 * s, (0.5 + rnd() * 0.3) * s, (rnd() - 0.5) * 0.2 * s)
    elif k == DROP:
        fx_spawn(k, x, e.y, z, (rnd() - 0.5) * 1.2 * s, (4 + rnd() * 1.2) * s, (rnd() - 0.5) * 1.2 * s)
    else:
        fx_spawn(k, x, e.y, z, (rnd() - 0.5) * 2 * s, (1 + rnd() * 2) * s, (rnd() - 0.5) * 2 * s)
    _fx_size = 1


def fx_update(dt):
    """Spawn from the emitters and move every particle."""
    global _fx_alive
    for i in range(_fx_nem):
        e: Emitter = _fx_emitters[i]
        if e.on:
            e.acc += e.rate * dt
            while e.acc >= 1:
                _fx_emit(e)
                e.acc -= 1
    g = -9.8 * dt
    n = 0
    for i in range(_fx_max):
        p = _fx_parts[i]
        if p.life > 0:
            p.age += dt
            if p.age >= p.life:
                p.life = 0
            else:
                n += 1
                k = p.kind
                if k == FIRE:
                    p.vy += 2.5 * dt * p.size           # hot air rises faster
                    p.vx += (_fx_wind_x - p.vx) * dt
                    p.vz += (_fx_wind_z - p.vz) * dt
                elif k == SMOKE:
                    p.vy += (0.6 * p.size - p.vy) * dt
                    p.vx += (_fx_wind_x - p.vx) * 0.5 * dt
                    p.vz += (_fx_wind_z - p.vz) * 0.5 * dt
                elif k == DUST:
                    p.vy += g * 0.15
                    p.vx *= 1 - 2 * dt
                    p.vz *= 1 - 2 * dt
                else:
                    p.vy += g
                p.x += p.vx * dt
                p.y += p.vy * dt
                p.z += p.vz * dt
                if p.y < _fx_floor and p.vy < 0:
                    if k == SPARK:
                        p.y = _fx_floor
                        p.vy *= -0.4
                    elif k == DROP:
                        p.life = 0
                    else:
                        p.y = _fx_floor
                        p.vy = 0
                if k == DROP and p.life > 0:
                    _fx_drop_on_water(p)
    _fx_alive = n


def fx_count():
    """Live particles after the last fx_update."""
    return _fx_alive


def fx_draw():
    """Queue every particle, between begin_frame and end_frame."""
    for i in range(_fx_max):
        if fx_particle(i):
            draw_particle(fx_px, fx_py, fx_pz, fx_psize, fx_pcolor, fx_palpha)


def fx_capacity():
    """Size of the particle pool, for going over it with fx_particle."""
    return _fx_max


def fx_particle(i):
    """Whether particle i is alive. If so, sets fx_px, fx_py, fx_pz (where it is),
    fx_psize (its diameter), fx_pcolor and fx_palpha (from 0 to 1), for drawing it with
    another renderer."""
    global fx_px, fx_py, fx_pz, fx_psize, fx_pcolor, fx_palpha
    p = _fx_parts[i]
    if p.life <= 0:
        return 0
    t = p.age / p.life
    k = p.kind
    s = p.size
    fx_px = p.x
    fx_py = p.y
    fx_pz = p.z
    if k == FIRE:
        c = 0xFFF0B0
        if t > 0.15:
            c = _mix(0xFFF0B0, 0xFF9A2A, min((t - 0.15) / 0.3, 1))
        if t > 0.45:
            c = _mix(0xFF9A2A, 0xC0301A, min((t - 0.45) / 0.4, 1))
        fx_psize = 0.42 * (1 - t * 0.75) * s
        fx_pcolor = c
        fx_palpha = 0.9 * (1 - t)
    elif k == SMOKE:
        fx_psize = (0.3 + t * 1.3) * s
        fx_pcolor = _mix(0x5A5A5A, 0xA8A8A8, t)
        fx_palpha = 0.42 * (1 - t) * min(t * 6, 1)
    elif k == SPARK:
        fx_psize = 0.06 * s
        fx_pcolor = _mix(0xFFF4A0, 0xFF7020, t)
        fx_palpha = 1 - t * t
    elif k == DROP:
        fx_psize = 0.09 * s
        fx_pcolor = 0xD8EEFF
        fx_palpha = 0.8
    else:
        fx_psize = (0.15 + t * 0.5) * s
        fx_pcolor = 0xB8AC94
        fx_palpha = 0.55 * (1 - t)
    return 1
