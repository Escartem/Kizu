"""Raycasts, contact events and drawing helpers."""

from r3d import *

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
                t = _ph_ray_box(ox - b.x, oy - b.y, oz - b.z, dx, dy, dz, b.hx, b.hy, b.hz)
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
            # the face whose plane the hit point is closest to
            ex = abs(abs(hx) - best.hx)
            ey = abs(abs(hy) - best.hy)
            ez = abs(abs(hz) - best.hz)
            phys_hit_nx = 0
            phys_hit_ny = 0
            phys_hit_nz = 0
            if ex < ey and ex < ez:
                phys_hit_nx = 1 if hx > 0 else -1
            elif ey < ez:
                phys_hit_ny = 1 if hy > 0 else -1
            else:
                phys_hit_nz = 1 if hz > 0 else -1
    return best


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
    """Impact i of the last phys_step, as a pointer to [x, y, z, speed]."""
    return _ph_events + i * 4


def phys_awake():
    """Number of moving bodies."""
    n = 0
    for i in range(_ph_n):
        b: Body = _ph_bodies[i]
        n += b.inv_mass > 0 and not b.asleep
    return n


def phys_model(b: Body, m):
    """Set model matrix m to place a mesh on body b. Draw spheres with a mesh of radius 1:
    they are scaled to the body and roll. Draw boxes with mesh_box(hx, hy, hz, ...)."""
    if b.kind == SPHERE:
        transform(m, b.x, b.y, b.z, b.roll_x, 0, b.roll_z, b.hx)
    else:
        transform(m, b.x, b.y, b.z, 0, 0, 0, 1)
