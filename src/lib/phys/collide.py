"""Contact tests between bodies. Each sets _ph_nx, _ph_ny, _ph_nz (unit normal from the
first body to the second) and _ph_depth, and returns 1 on contact."""

_ph_nx = 0
_ph_ny = 0
_ph_nz = 0
_ph_depth = 0


def _ph_collide(a: Body, b: Body):
    if a.kind == SPHERE and b.kind == SPHERE:
        return _ph_sphere_sphere(a, b)
    if a.kind == BOX and b.kind == BOX:
        return _ph_box_box(a, b)
    if a.kind == BOX:
        return _ph_box_sphere(a, b)
    hit = _ph_box_sphere(b, a)
    _ph_flip()
    return hit


def _ph_flip():
    global _ph_nx, _ph_ny, _ph_nz
    _ph_nx = -_ph_nx
    _ph_ny = -_ph_ny
    _ph_nz = -_ph_nz


def _ph_sphere_sphere(a: Body, b: Body):
    global _ph_nx, _ph_ny, _ph_nz, _ph_depth
    dx = b.x - a.x
    dy = b.y - a.y
    dz = b.z - a.z
    d2 = dx * dx + dy * dy + dz * dz
    r = a.hx + b.hx
    if d2 >= r * r:
        return 0
    d = sqrt(d2)
    if d < 0.000001:
        _ph_nx = 0
        _ph_ny = 1
        _ph_nz = 0
    else:
        _ph_nx = dx / d
        _ph_ny = dy / d
        _ph_nz = dz / d
    _ph_depth = r - d
    return 1


def _ph_box_box(a: Body, b: Body):
    """Separate along the axis of least overlap."""
    global _ph_nx, _ph_ny, _ph_nz, _ph_depth
    dx = b.x - a.x
    dy = b.y - a.y
    dz = b.z - a.z
    ox = a.hx + b.hx - abs(dx)
    oy = a.hy + b.hy - abs(dy)
    oz = a.hz + b.hz - abs(dz)
    if ox <= 0 or oy <= 0 or oz <= 0:
        return 0
    _ph_nx = 0
    _ph_ny = 0
    _ph_nz = 0
    if ox < oy and ox < oz:
        _ph_nx = 1 if dx > 0 else -1
        _ph_depth = ox
    elif oy < oz:
        _ph_ny = 1 if dy > 0 else -1
        _ph_depth = oy
    else:
        _ph_nz = 1 if dz > 0 else -1
        _ph_depth = oz
    return 1


def _ph_box_sphere(a: Body, b: Body):
    """Box a against sphere b, through the point of the box closest to the sphere center."""
    global _ph_nx, _ph_ny, _ph_nz, _ph_depth
    cx = min(max(b.x, a.x - a.hx), a.x + a.hx)
    cy = min(max(b.y, a.y - a.hy), a.y + a.hy)
    cz = min(max(b.z, a.z - a.hz), a.z + a.hz)
    dx = b.x - cx
    dy = b.y - cy
    dz = b.z - cz
    d2 = dx * dx + dy * dy + dz * dz
    r = b.hx
    if d2 >= r * r:
        return 0
    if d2 > 0.00000001:
        d = sqrt(d2)
        _ph_nx = dx / d
        _ph_ny = dy / d
        _ph_nz = dz / d
        _ph_depth = r - d
        return 1
    # the center is inside the box: push out through the nearest face
    return _ph_box_box(a, b)
