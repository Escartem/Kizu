"""Contact tests. Each adds contacts with _ph_contact, normals pointing from the first
body to the second; boxes touching face to face get up to 8 contact points so they rest
flat. See TECHNICAL.md."""

_ph_ax = array(18)          # box axes in the world: A0 A1 A2 then B0 B1 B2
_ph_hh = array(6)           # their half sizes
_ph_poly = array(30)        # face being clipped, x y z per point
_ph_tmp = array(30)
_ph_npoly = 0


def _ph_sphere_sphere(a: Body, b: Body):
    dx = b.x - a.x
    dy = b.y - a.y
    dz = b.z - a.z
    d2 = dx * dx + dy * dy + dz * dz
    r = a.hx + b.hx
    if d2 < (r + PHYS_MARGIN) * (r + PHYS_MARGIN):
        d = sqrt(d2)
        nx = 0
        ny = 1
        nz = 0
        if d > 0.000001:
            nx = dx / d
            ny = dy / d
            nz = dz / d
        depth = r - d
        k = a.hx - depth / 2
        _ph_contact(a, b, a.x + nx * k, a.y + ny * k, a.z + nz * k, nx, ny, nz, depth)


def _ph_box_sphere(a: Body, b: Body):
    """Box a against sphere b, through the point of the box closest to the sphere center."""
    dx = b.x - a.x
    dy = b.y - a.y
    dz = b.z - a.z
    lx = a.r0 * dx + a.r3 * dy + a.r6 * dz
    ly = a.r1 * dx + a.r4 * dy + a.r7 * dz
    lz = a.r2 * dx + a.r5 * dy + a.r8 * dz
    cx = min(max(lx, -a.hx), a.hx)
    cy = min(max(ly, -a.hy), a.hy)
    cz = min(max(lz, -a.hz), a.hz)
    ex = lx - cx
    ey = ly - cy
    ez = lz - cz
    d2 = ex * ex + ey * ey + ez * ez
    r = b.hx
    if d2 < (r + PHYS_MARGIN) * (r + PHYS_MARGIN):
        if d2 > 0.00000001:
            d = sqrt(d2)
            ex /= d
            ey /= d
            ez /= d
            depth = r - d
        else:
            # the center is inside the box: out through the nearest face
            px = a.hx - abs(lx)
            py = a.hy - abs(ly)
            pz = a.hz - abs(lz)
            ex = 0
            ey = 0
            ez = 0
            if px < py and px < pz:
                ex = 1 if lx > 0 else -1
                cx = a.hx * ex
                depth = r + px
            elif py < pz:
                ey = 1 if ly > 0 else -1
                cy = a.hy * ey
                depth = r + py
            else:
                ez = 1 if lz > 0 else -1
                cz = a.hz * ez
                depth = r + pz
        _ph_contact(a, b, a.x + a.r0 * cx + a.r1 * cy + a.r2 * cz, a.y + a.r3 * cx + a.r4 * cy + a.r5 * cz,
                    a.z + a.r6 * cx + a.r7 * cy + a.r8 * cz, a.r0 * ex + a.r1 * ey + a.r2 * ez,
                    a.r3 * ex + a.r4 * ey + a.r5 * ez, a.r6 * ex + a.r7 * ey + a.r8 * ez, depth)


def _ph_box_box(a: Body, b: Body):
    """Separating axis test over the 6 face normals and the 9 edge cross products. A face
    axis gives the incident face of the other box clipped to the reference face; an edge
    axis gives one point between the two closest edges."""
    _ph_load_axes(a, 0)
    _ph_load_axes(b, 9)
    dx = b.x - a.x
    dy = b.y - a.y
    dz = b.z - a.z
    best_a = -inf               # face of a
    fa = 0
    best_b = -inf               # face of b
    fb = 0
    for i in range(3):
        sep = _ph_axis_sep(_ph_ax[i * 3], _ph_ax[i * 3 + 1], _ph_ax[i * 3 + 2], dx, dy, dz)
        if sep > best_a:
            best_a = sep
            fa = i
        sep = _ph_axis_sep(_ph_ax[9 + i * 3], _ph_ax[10 + i * 3], _ph_ax[11 + i * 3], dx, dy, dz)
        if sep > best_b:
            best_b = sep
            fb = i
    best_e = -inf               # edge pair
    ea = 0
    eb = 0
    enx = 0
    eny = 0
    enz = 0
    if max(best_a, best_b) < PHYS_MARGIN:
        for i in range(3):
            ux = _ph_ax[i * 3]
            uy = _ph_ax[i * 3 + 1]
            uz = _ph_ax[i * 3 + 2]
            for j in range(3):
                vx = _ph_ax[9 + j * 3]
                vy = _ph_ax[10 + j * 3]
                vz = _ph_ax[11 + j * 3]
                nx = uy * vz - uz * vy
                ny = uz * vx - ux * vz
                nz = ux * vy - uy * vx
                l = sqrt(nx * nx + ny * ny + nz * nz)
                if l > 0.001:
                    sep = _ph_axis_sep(nx / l, ny / l, nz / l, dx, dy, dz)
                    if sep > best_e:
                        best_e = sep
                        ea = i
                        eb = j
                        enx = nx / l
                        eny = ny / l
                        enz = nz / l
    if max(best_a, max(best_b, best_e)) < PHYS_MARGIN:
        face = best_a
        if best_b > best_a * 0.98 + 0.001:
            face = best_b
        if best_e > face * 0.95 + 0.01:
            _ph_edge_contact(a, b, ea, eb, enx, eny, enz, best_e)
        elif face == best_a:
            _ph_face_contacts(a, b, a, b, 0, 9, fa, 1)
        else:
            _ph_face_contacts(a, b, b, a, 9, 0, fb, -1)


def _ph_load_axes(b: Body, k):
    _ph_ax[k] = b.r0
    _ph_ax[k + 1] = b.r3
    _ph_ax[k + 2] = b.r6
    _ph_ax[k + 3] = b.r1
    _ph_ax[k + 4] = b.r4
    _ph_ax[k + 5] = b.r7
    _ph_ax[k + 6] = b.r2
    _ph_ax[k + 7] = b.r5
    _ph_ax[k + 8] = b.r8
    h = k // 3
    _ph_hh[h] = b.hx
    _ph_hh[h + 1] = b.hy
    _ph_hh[h + 2] = b.hz


def _ph_axis_sep(nx, ny, nz, dx, dy, dz):
    """Gap between the two loaded boxes along a unit axis, negative when they overlap there."""
    r = 0
    for k in range(6):
        r += _ph_hh[k] * abs(_ph_ax[k * 3] * nx + _ph_ax[k * 3 + 1] * ny + _ph_ax[k * 3 + 2] * nz)
    return abs(dx * nx + dy * ny + dz * nz) - r


def _ph_face_contacts(a: Body, b: Body, ref: Body, inc: Body, ro, io, f, sign):
    """ref's face f against the face of inc that points most against it. ro and io are
    where their axes sit in _ph_ax; sign is 1 when ref is a."""
    global _ph_npoly
    k = ro + f * 3
    nx = _ph_ax[k]
    ny = _ph_ax[k + 1]
    nz = _ph_ax[k + 2]
    if (inc.x - ref.x) * nx + (inc.y - ref.y) * ny + (inc.z - ref.z) * nz < 0:
        nx = -nx
        ny = -ny
        nz = -nz
    # incident face
    best = -1
    g = 0
    for i in range(3):
        d = abs(_ph_ax[io + i * 3] * nx + _ph_ax[io + i * 3 + 1] * ny + _ph_ax[io + i * 3 + 2] * nz)
        if d > best:
            best = d
            g = i
    k = io + g * 3
    s = _ph_hh[io // 3 + g]
    if _ph_ax[k] * nx + _ph_ax[k + 1] * ny + _ph_ax[k + 2] * nz > 0:
        s = -s
    cx = inc.x + _ph_ax[k] * s
    cy = inc.y + _ph_ax[k + 1] * s
    cz = inc.z + _ph_ax[k + 2] * s
    k = io + ((g + 1) % 3) * 3
    hu = _ph_hh[io // 3 + (g + 1) % 3]
    ux = _ph_ax[k] * hu
    uy = _ph_ax[k + 1] * hu
    uz = _ph_ax[k + 2] * hu
    k = io + ((g + 2) % 3) * 3
    hv = _ph_hh[io // 3 + (g + 2) % 3]
    vx = _ph_ax[k] * hv
    vy = _ph_ax[k + 1] * hv
    vz = _ph_ax[k + 2] * hv
    _ph_poly[0] = cx + ux + vx
    _ph_poly[1] = cy + uy + vy
    _ph_poly[2] = cz + uz + vz
    _ph_poly[3] = cx - ux + vx
    _ph_poly[4] = cy - uy + vy
    _ph_poly[5] = cz - uz + vz
    _ph_poly[6] = cx - ux - vx
    _ph_poly[7] = cy - uy - vy
    _ph_poly[8] = cz - uz - vz
    _ph_poly[9] = cx + ux - vx
    _ph_poly[10] = cy + uy - vy
    _ph_poly[11] = cz + uz - vz
    _ph_npoly = 4
    # clip it to the four sides of the reference face
    for e in range(1, 3):
        k = ro + ((f + e) % 3) * 3
        sx = _ph_ax[k]
        sy = _ph_ax[k + 1]
        sz = _ph_ax[k + 2]
        c = sx * ref.x + sy * ref.y + sz * ref.z
        h = _ph_hh[ro // 3 + (f + e) % 3]
        _ph_clip(sx, sy, sz, c + h)
        _ph_clip(-sx, -sy, -sz, h - c)
    # keep the points below the reference face, halfway between the two surfaces
    top = nx * ref.x + ny * ref.y + nz * ref.z + _ph_hh[ro // 3 + f]
    for i in range(_ph_npoly):
        px = _ph_poly[i * 3]
        py = _ph_poly[i * 3 + 1]
        pz = _ph_poly[i * 3 + 2]
        depth = top - (nx * px + ny * py + nz * pz)
        if depth > -PHYS_MARGIN:
            h = depth / 2
            _ph_contact(a, b, px + nx * h, py + ny * h, pz + nz * h, nx * sign, ny * sign, nz * sign, depth)


def _ph_clip(nx, ny, nz, off):
    """Cut the polygon in _ph_poly to the side where n . p <= off."""
    global _ph_npoly
    m = 0
    n = _ph_npoly
    for i in range(n):
        j = (i + 1) % n
        ax = _ph_poly[i * 3]
        ay = _ph_poly[i * 3 + 1]
        az = _ph_poly[i * 3 + 2]
        bx = _ph_poly[j * 3]
        by = _ph_poly[j * 3 + 1]
        bz = _ph_poly[j * 3 + 2]
        da = nx * ax + ny * ay + nz * az - off
        db = nx * bx + ny * by + nz * bz - off
        if da <= 0 and m < 10:
            _ph_tmp[m * 3] = ax
            _ph_tmp[m * 3 + 1] = ay
            _ph_tmp[m * 3 + 2] = az
            m += 1
        if da * db < 0 and m < 10:
            t = da / (da - db)
            _ph_tmp[m * 3] = ax + (bx - ax) * t
            _ph_tmp[m * 3 + 1] = ay + (by - ay) * t
            _ph_tmp[m * 3 + 2] = az + (bz - az) * t
            m += 1
    for i in range(m * 3):
        _ph_poly[i] = _ph_tmp[i]
    _ph_npoly = m


def _ph_edge_contact(a: Body, b: Body, i, j, nx, ny, nz, sep):
    """One contact between edge i of a and edge j of b, the axis n = Ai x Bj."""
    if (b.x - a.x) * nx + (b.y - a.y) * ny + (b.z - a.z) * nz < 0:
        nx = -nx
        ny = -ny
        nz = -nz
    # the edge of a furthest along n, and the edge of b furthest against it
    px = a.x
    py = a.y
    pz = a.z
    qx = b.x
    qy = b.y
    qz = b.z
    for k in range(3):
        if k != i:
            h = _ph_hh[k]
            if _ph_ax[k * 3] * nx + _ph_ax[k * 3 + 1] * ny + _ph_ax[k * 3 + 2] * nz < 0:
                h = -h
            px += _ph_ax[k * 3] * h
            py += _ph_ax[k * 3 + 1] * h
            pz += _ph_ax[k * 3 + 2] * h
        if k != j:
            h = _ph_hh[3 + k]
            if _ph_ax[9 + k * 3] * nx + _ph_ax[10 + k * 3] * ny + _ph_ax[11 + k * 3] * nz > 0:
                h = -h
            qx += _ph_ax[9 + k * 3] * h
            qy += _ph_ax[10 + k * 3] * h
            qz += _ph_ax[11 + k * 3] * h
    ux = _ph_ax[i * 3]
    uy = _ph_ax[i * 3 + 1]
    uz = _ph_ax[i * 3 + 2]
    vx = _ph_ax[9 + j * 3]
    vy = _ph_ax[10 + j * 3]
    vz = _ph_ax[11 + j * 3]
    rx = px - qx
    ry = py - qy
    rz = pz - qz
    d = ux * vx + uy * vy + uz * vz
    c = ux * rx + uy * ry + uz * rz
    e = vx * rx + vy * ry + vz * rz
    den = max(1 - d * d, 0.000001)
    s = min(max((d * e - c) / den, -_ph_hh[i]), _ph_hh[i])
    t = min(max((e - d * c) / den, -_ph_hh[3 + j]), _ph_hh[3 + j])
    _ph_contact(a, b, (px + ux * s + qx + vx * t) / 2, (py + uy * s + qy + vy * t) / 2,
                (pz + uz * s + qz + vz * t) / 2, nx, ny, nz, -sep)


def _ph_vs_plane(b: Body, gy):
    """b against the ground plane at height gy."""
    if b.kind == SPHERE:
        _ph_contact(_ph_static, b, b.x, gy, b.z, 0, 1, 0, gy - (b.y - b.hx))
    else:
        for k in range(8):
            sx = (k % 2) * 2 - 1
            sy = ((k // 2) % 2) * 2 - 1
            sz = (k // 4) * 2 - 1
            y = b.y + b.r3 * b.hx * sx + b.r4 * b.hy * sy + b.r5 * b.hz * sz
            if y < gy + PHYS_MARGIN:
                _ph_contact(_ph_static, b, b.x + b.r0 * b.hx * sx + b.r1 * b.hy * sy + b.r2 * b.hz * sz, y,
                            b.z + b.r6 * b.hx * sx + b.r7 * b.hy * sy + b.r8 * b.hz * sz, 0, 1, 0, gy - y)


def _ph_vs_terrain(b: Body):
    """b against the heightmap: the sphere's lowest point, or each corner of the box."""
    if b.kind == SPHERE:
        _ph_terrain(b.x, b.z)
        depth = b.hx - (b.y - _ph_th) * _ph_tny
        if depth > -PHYS_MARGIN:
            _ph_contact(_ph_static, b, b.x - _ph_tnx * b.hx, b.y - _ph_tny * b.hx, b.z - _ph_tnz * b.hx,
                        _ph_tnx, _ph_tny, _ph_tnz, depth)
    elif b.y - b.ey < _ph_hm_top(b):
        for k in range(8):
            sx = ((k % 2) * 2 - 1) * b.hx
            sy = (((k // 2) % 2) * 2 - 1) * b.hy
            sz = ((k // 4) * 2 - 1) * b.hz
            x = b.x + b.r0 * sx + b.r1 * sy + b.r2 * sz
            y = b.y + b.r3 * sx + b.r4 * sy + b.r5 * sz
            z = b.z + b.r6 * sx + b.r7 * sy + b.r8 * sz
            _ph_terrain(x, z)
            depth = (_ph_th - y) * _ph_tny
            if depth > -PHYS_MARGIN:
                _ph_contact(_ph_static, b, x, y, z, _ph_tnx, _ph_tny, _ph_tnz, depth)


def _ph_hm_top(b: Body):
    """Highest terrain under the box's bounding box, plus the margin: a quick reject."""
    _ph_terrain(b.x, b.z)
    top = _ph_th
    _ph_terrain(b.x - b.ex, b.z - b.ez)
    top = max(top, _ph_th)
    _ph_terrain(b.x + b.ex, b.z - b.ez)
    top = max(top, _ph_th)
    _ph_terrain(b.x - b.ex, b.z + b.ez)
    top = max(top, _ph_th)
    _ph_terrain(b.x + b.ex, b.z + b.ez)
    return max(top, _ph_th) + PHYS_MARGIN + 0.5


def _ph_terrain(x, z):
    """Height of the heightmap at (x, z) in _ph_th, between the samples, and its normal
    in _ph_tnx, _ph_tny, _ph_tnz."""
    global _ph_th, _ph_tnx, _ph_tny, _ph_tnz
    hm = _ph_hm
    step = hm[2]
    n = hm[3]
    fx = min(max((x - hm[0]) / step, 0), n - 1.001)
    fz = min(max((z - hm[1]) / step, 0), n - 1.001)
    i = floor(fx)
    j = floor(fz)
    tx = fx - i
    tz = fz - j
    h = hm + 4 + j * n + i
    h00 = h[0]
    h10 = h[1]
    h01 = h[n]
    h11 = h[n + 1]
    top = h00 + (h10 - h00) * tx
    bottom = h01 + (h11 - h01) * tx
    _ph_th = top + (bottom - top) * tz
    gx = ((h10 - h00) * (1 - tz) + (h11 - h01) * tz) / step
    gz = (bottom - top) / step
    l = sqrt(gx * gx + gz * gz + 1)
    _ph_tnx = -gx / l
    _ph_tny = 1 / l
    _ph_tnz = -gz / l
