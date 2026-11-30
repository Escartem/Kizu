"""Raycasts, contact events and drawing helpers."""

phys_hit_t = 0              # phys_raycast results
phys_hit_nx = 0
phys_hit_ny = 0
phys_hit_nz = 0


def phys_raycast(ox, oy, oz, dx, dy, dz, max_dist, skip: Body) -> Body:
    """First body along a ray with a unit direction, closer than max_dist, ignoring skip
    (or None). Returns None if nothing is hit. Sets phys_hit_t and the phys_hit_n* normal."""
    global phys_hit_t, phys_hit_nx, phys_hit_ny, phys_hit_nz
    best: Body = None
    phys_hit_t = max_dist
    for i in range(_ph_n):
        b: Body = _ph_bodies[i]
        if b != skip:
            t = inf
            if b.kind == SPHERE:
                t = _ph_ray_sphere(ox - b.x, oy - b.y, oz - b.z, dx, dy, dz, b.hx)
            else:
                t = _ph_ray_obb(b, ox, oy, oz, dx, dy, dz)
            if t < phys_hit_t:
                phys_hit_t = t
                best = b
    if best:
        hx = ox + dx * phys_hit_t - best.x
        hy = oy + dy * phys_hit_t - best.y
        hz = oz + dz * phys_hit_t - best.z
        if best.kind == SPHERE:
            phys_hit_nx = hx / best.hx
            phys_hit_ny = hy / best.hx
            phys_hit_nz = hz / best.hx
        else:
            # the face whose plane the hit point is closest to, in the box's own axes
            lx = best.r0 * hx + best.r3 * hy + best.r6 * hz
            ly = best.r1 * hx + best.r4 * hy + best.r7 * hz
            lz = best.r2 * hx + best.r5 * hy + best.r8 * hz
            ex = abs(abs(lx) - best.hx)
            ey = abs(abs(ly) - best.hy)
            ez = abs(abs(lz) - best.hz)
            nx = 0
            ny = 0
            nz = 0
            if ex < ey and ex < ez:
                nx = 1 if lx > 0 else -1
            elif ey < ez:
                ny = 1 if ly > 0 else -1
            else:
                nz = 1 if lz > 0 else -1
            phys_hit_nx = best.r0 * nx + best.r1 * ny + best.r2 * nz
            phys_hit_ny = best.r3 * nx + best.r4 * ny + best.r5 * nz
            phys_hit_nz = best.r6 * nx + best.r7 * ny + best.r8 * nz
    return best


def _ph_ray_obb(b: Body, ox, oy, oz, dx, dy, dz):
    """Distance to a box along a ray, worked out in the box's own axes."""
    ox -= b.x
    oy -= b.y
    oz -= b.z
    return _ph_ray_box(b.r0 * ox + b.r3 * oy + b.r6 * oz, b.r1 * ox + b.r4 * oy + b.r7 * oz,
                       b.r2 * ox + b.r5 * oy + b.r8 * oz, b.r0 * dx + b.r3 * dy + b.r6 * dz,
                       b.r1 * dx + b.r4 * dy + b.r7 * dz, b.r2 * dx + b.r5 * dy + b.r8 * dz,
                       b.hx, b.hy, b.hz)


def _ph_ray_sphere(ox, oy, oz, dx, dy, dz, r):
    """Distance to a sphere at the origin, or inf."""
    b = ox * dx + oy * dy + oz * dz
    c = ox * ox + oy * oy + oz * oz - r * r
    disc = b * b - c
    if disc < 0:
        return inf
    t = -b - sqrt(disc)
    if t < 0:
        return inf
    return t


def _ph_ray_box(ox, oy, oz, dx, dy, dz, hx, hy, hz):
    """Distance to a box centered on the origin (slab method), or inf."""
    t0 = 0
    t1 = inf
    if abs(dx) < 0.000001:
        if abs(ox) > hx:
            return inf
    else:
        a = (-hx - ox) / dx
        b = (hx - ox) / dx
        t0 = max(t0, min(a, b))
        t1 = min(t1, max(a, b))
    if abs(dy) < 0.000001:
        if abs(oy) > hy:
            return inf
    else:
        a = (-hy - oy) / dy
        b = (hy - oy) / dy
        t0 = max(t0, min(a, b))
        t1 = min(t1, max(a, b))
    if abs(dz) < 0.000001:
        if abs(oz) > hz:
            return inf
    else:
        a = (-hz - oz) / dz
        b = (hz - oz) / dz
        t0 = max(t0, min(a, b))
        t1 = min(t1, max(a, b))
    if t0 > t1:
        return inf
    return t0


def phys_event_count():
    """Number of impacts recorded by the last phys_step."""
    return _ph_nevents


def phys_event(i):
    """Impact i of the last phys_step, as a pointer to [x, y, z, speed, body a, body b].
    A body is 0 for the ground and the terrain."""
    return _ph_events + i * 6


def phys_awake():
    """Number of moving bodies."""
    n = 0
    for i in range(_ph_n):
        b: Body = _ph_bodies[i]
        n += b.inv_mass > 0 and not b.asleep
    return n


def phys_model(b: Body, m):
    """Set model matrix m to place a mesh on body b, turned with it. Draw spheres with a
    mesh of radius 1, which is scaled to the body. Draw boxes with mesh_box(hx, hy, hz, ...)."""
    k = 1
    if b.kind == SPHERE:
        k = b.hx
    m[0] = b.r0 * k
    m[1] = b.r1 * k
    m[2] = b.r2 * k
    m[3] = b.x
    m[4] = b.r3 * k
    m[5] = b.r4 * k
    m[6] = b.r5 * k
    m[7] = b.y
    m[8] = b.r6 * k
    m[9] = b.r7 * k
    m[10] = b.r8 * k
    m[11] = b.z
