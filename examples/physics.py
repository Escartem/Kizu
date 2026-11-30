"""Physics playground: a walled courtyard with crates, balls, a campfire and a fountain.

WASD to walk, arrows or mouse drag to look around, space to jump.
E throws a ball, F kicks what you look at, R puts everything back, X turns textures off.

Walls, crates and balls are phys bodies, and so is the player, a box that walls stop
and that pushes crates. Balls float in the pond and make waves. The fire, smoke, sparks,
fountain drops and impact dust are fx particles.
"""
tw_config(framerate=60, hq=True, width=640, height=360)

from phys import *
from fx import *
from text import *
from input import *

TEX = Path("assets", "tex")
BRICKS = load(TEX / "bricks.png")
CRATE = load(TEX / "crate.png", split=0)
PAVING = load(TEX / "paving.png")

HALF = 12                   # the courtyard spans -HALF to HALF in x and z
WALL_H = 2.5
TILE = 3
POND_X = -10                # pond corner and size
POND_Z = 3
POND = 6
POND_LEVEL = 0.68           # just under the rim top
FIRE_X = 6
FIRE_Z = 6
EYE = 0.7                   # camera height above the player's center
SPEED = 5
THROWN = 6                  # balls in the throwing pool
CRATES = 10

crate_x = array([-3, -2, -1, -2.5, -1.5, -2, 5, 5, 5, 5])
crate_y = array([0.45, 0.45, 0.45, 1.35, 1.35, 2.25, 0.45, 1.35, 2.25, 3.15])
crate_z = array([-4, -4, -4, -4, -4, -4, -5, -5, -5, -5])


def wall_mesh(length, height) -> Mesh:
    """Inner face of a wall, facing +z, as two rows of textured tiles, plus a flat top
    strip. Small tiles also keep the depth sorting right next to crates and balls."""
    ny = 2
    nx = round(length / (height / ny))
    m = mesh_new((nx + 1) * (ny + 1) + 4, 2)
    mesh_quads(m, nx * ny)
    w = length / nx
    for i in range(nx + 1):
        for j in range(ny + 1):
            mesh_vertex(m, i * (ny + 1) + j, -length / 2 + i * w, -height / 2 + j * height / ny, 0)
    for i in range(nx):
        for j in range(ny):
            a = i * (ny + 1) + j
            mesh_tex_quad(m, i * ny + j, a, a + ny + 1, a + ny + 2, a + 1, BRICKS)
    top = (nx + 1) * (ny + 1)
    mesh_vertex(m, top, -length / 2, height / 2, 0)
    mesh_vertex(m, top + 1, length / 2, height / 2, 0)
    mesh_vertex(m, top + 2, length / 2, height / 2, -0.5)
    mesh_vertex(m, top + 3, -length / 2, height / 2, -0.5)
    mesh_quad(m, 0, top, top + 1, top + 2, top + 3, 0x8A6A58)
    return m


def floor_mesh() -> Mesh:
    """Paving tiles covering the courtyard."""
    n = HALF * 2 / TILE
    m = mesh_new((n + 1) * (n + 1), 0)
    mesh_quads(m, n * n)
    for i in range(n + 1):
        for j in range(n + 1):
            mesh_vertex(m, i * (n + 1) + j, -HALF + j * TILE, 0, -HALF + i * TILE)
    for i in range(n):
        for j in range(n):
            a = (i + 1) * (n + 1) + j
            mesh_tex_quad(m, i * n + j, a, a + 1, a - n, a - n - 1, PAVING)
    return m


def add_static(x, y, z, hx, hy, hz, color, hidden):
    """A static box with a matching flat mesh. hidden is the face to leave out, from 0 to 5
    in the order +x, -x, +y, -y, +z, -z, or -1 for none."""
    b = phys_box(x, y, z, hx, hy, hz, 0)
    m = mesh_box(hx, hy, hz, color)
    if hidden >= 0:
        # a triangle with all three corners on one vertex is never drawn
        for k in range(2):
            t = m.tri + (hidden * 2 + k) * 4
            t[1] = t[0]
            t[2] = t[0]
    b.tag = m


def build():
    """Walls, crates, balls, the pond rim, the fountain and the campfire."""
    global player
    # walls: the bodies, then one mesh per wall turned to face the courtyard
    for k in range(4):
        a = k * 90
        b = phys_box(-sin(a) * (HALF + 0.25), WALL_H / 2, -cos(a) * (HALF + 0.25),
                     HALF + 0.5, WALL_H / 2, 0.25, 0)
        if k % 2 == 1:
            b.hx = 0.25
            b.hz = HALF + 0.5
    for i in range(CRATES):
        c = phys_box(crate_x[i], crate_y[i], crate_z[i], 0.45, 0.45, 0.45, 8)
        c.tag = crate
        phys_material(c, 0.1, 0.6)
    for i in range(4):
        b = phys_sphere(-1 + i * 1.5, 0.5, 2, 0.3 + i * 0.07, 2 + i)
        b.tag = balls[i]
        phys_material(b, 0.6, 0.4)
    for i in range(THROWN):
        b = phys_sphere(100 + i * 2, 0.35, 100, 0.25, 1.5)
        b.tag = balls[i % 4]
        phys_material(b, 0.55, 0.4)
        pool[i] = b
    # pond rim, low enough to throw balls in; the faces under the water are left out
    add_static(POND_X + POND / 2, 0.35, POND_Z - 0.15, POND / 2 + 0.3, 0.35, 0.15, 0x8C8577, 4)
    add_static(POND_X + POND / 2, 0.35, POND_Z + POND + 0.15, POND / 2 + 0.3, 0.35, 0.15, 0x8C8577, 5)
    add_static(POND_X - 0.15, 0.35, POND_Z + POND / 2, 0.15, 0.35, POND / 2, 0x8C8577, 0)
    add_static(POND_X + POND + 0.15, 0.35, POND_Z + POND / 2, 0.15, 0.35, POND / 2, 0x8C8577, 1)
    add_static(POND_X + POND / 2, 0.55, POND_Z + POND / 2, 0.22, 0.55, 0.22, 0x9C968A, -1)
    # campfire stones
    for i in range(7):
        a = i * 360 / 7
        add_static(FIRE_X + cos(a) * 0.65, 0.1, FIRE_Z + sin(a) * 0.65, 0.14, 0.1, 0.14, 0x6E6A64, -1)
    player = phys_box(0, 0.85, 9, 0.3, 0.85, 0.3, 80)
    phys_material(player, 0, 0)
    phys_lock_rotation(player)


def reset():
    """Put the crates and balls back where they started."""
    k = 4
    for i in range(CRATES):
        b = phys_body(k + i)
        phys_move(b, crate_x[i], crate_y[i], crate_z[i])
        phys_set_velocity(b, 0, 0, 0)
        phys_set_spin(b, 0, 0, 0)
        phys_set_rotation(b, 0, 1, 0, 0)
    for i in range(4):
        b = phys_body(k + CRATES + i)
        phys_move(b, -1 + i * 1.5, 0.5, 2)
        phys_set_velocity(b, 0, 0, 0)
        phys_set_spin(b, 0, 0, 0)


def draw_scene():
    draw_ground(floor, identity)
    for k in range(4):
        transform(model, -sin(k * 90) * HALF, WALL_H / 2, -cos(k * 90) * HALF, 0, k * 90, 0, 1)
        draw_mesh(wall, model)
    transform(model, 0, 0, 0, 0, 0, 0, 1)
    draw_mesh(pond, identity)
    for i in range(4, phys_count()):
        b = phys_body(i)
        if b.tag and b != player:
            phys_model(b, model)
            draw_mesh(b.tag, model)
    fx_draw()


def splash_and_dust():
    """Waves and splashes for bodies falling into the pond, dust for hard impacts."""
    for i in range(4, phys_count()):
        b = phys_body(i)
        wet = b.in_water > 0
        if wet and not in_water[i] and b.vy < -0.5:
            water_drop(b.x, b.z, min(0.03 * -b.vy, 0.12))
            fx_burst(DROP, b.x, POND_LEVEL, b.z, 10, 2.5)
        in_water[i] = wet
    for i in range(phys_event_count()):
        e = phys_event(i)
        if e[3] > 4 and e[1] > POND_LEVEL - 0.1:
            fx_burst(DUST, e[0], e[1], e[2], 4, 1.2)


def throw(dx, dy, dz):
    """Throw the next ball of the pool in direction (dx, dy, dz)."""
    global next_ball
    b = pool[next_ball]
    next_ball = (next_ball + 1) % THROWN
    phys_move(b, player.x + dx * 0.7, player.y + EYE + dy * 0.7, player.z + dz * 0.7)
    phys_set_velocity(b, dx * 10 + player.vx, dy * 10 + 2, dz * 10 + player.vz)


def kick(dx, dy, dz):
    """Push whatever is within reach in direction (dx, dy, dz)."""
    hit = phys_raycast(player.x, player.y + EYE, player.z, dx, dy, dz, 4, player)
    if hit:
        if hit.inv_mass > 0:
            phys_push(hit, dx * 70, dy * 70 + 25, dz * 70)
        fx_burst(DUST, player.x + dx * phys_hit_t, player.y + EYE + dy * phys_hit_t,
                 player.z + dz * phys_hit_t, 6, 1.5)


def crosshair():
    pen_color(0xFFFFFF)
    pen_size(HAIRLINE)
    goto(-6, 0)
    pen_down()
    goto(6, 0)
    pen_up()
    goto(0, -6)
    pen_down()
    goto(0, 6)
    pen_up()


r3d_init(1600, 70)
set_sky(0x4A86D8, 0xCCDDEE, 0x7A7468)
set_light(-0.5, 0.8, 0.35, 0.4)
set_sun(20, 0xFFF6DA)
set_fog(0.012)
set_ground(0, PAVING[4 + PAVING[3]])   # the average color of the floor texture
set_tex_detail(4)
set_tex_quality(3)
set_tex_distance(12, 4)
phys_init(48)
phys_water(POND_X, POND_Z, POND_X + POND, POND_Z + POND, POND_LEVEL, 2.2, 3)
fx_init(240, 4)
fx_floor(0)
fx_emitter(FIRE, FIRE_X, 0.15, FIRE_Z, 34, 0.3)
fx_emitter(SMOKE, FIRE_X, 1.1, FIRE_Z, 5, 0.2)
fx_emitter(SPARK, FIRE_X, 0.3, FIRE_Z, 3, 0.2)
fx_emitter(DROP, POND_X + POND / 2, 1.15, POND_Z + POND / 2, 40, 0.08)
identity = mat_new()
model = mat_new()
wall = wall_mesh(HALF * 2, WALL_H)
floor = floor_mesh()
pond = water_init(POND_X, POND_Z, POND, 10, POND_LEVEL, 0x1F5F8C)
crate = mesh_textured_cube(0.45, CRATE, CRATE, CRATE, CRATE, CRATE, CRATE)
balls = array([mesh_sphere(1, 6, 4, 0xE84A3C), mesh_sphere(1, 6, 4, 0xF2C230),
               mesh_sphere(1, 6, 4, 0x3CB371), mesh_sphere(1, 6, 4, 0x5B8DEF)])
pool = array(THROWN)
in_water = array(48)
player: Body = None
next_ball = 0
build()

yaw = 0
pitch = -8
textures = 1
while True:
    dt = frame_sync(60)
    input_update()
    yaw -= axis("left arrow", "right arrow") * 100 * dt
    pitch += axis("down arrow", "up arrow") * 70 * dt
    if mouse_held():
        yaw -= mouse_dx() * 0.3
        pitch += mouse_dy() * 0.3
    pitch = max(-70, min(70, pitch))
    wx = -sin(yaw)                          # walking direction on the ground
    wz = -cos(yaw)
    walk = axis("s", "w") * SPEED
    side = axis("a", "d") * SPEED
    phys_set_velocity(player, wx * walk - wz * side, player.vy, wz * walk + wx * side)
    if key_hit("space") and player.on_ground:
        phys_set_velocity(player, player.vx, 5, player.vz)
    lx = -sin(yaw) * cos(pitch)             # looking direction
    ly = sin(pitch)
    lz = -cos(yaw) * cos(pitch)
    if key_hit("e"):
        throw(lx, ly, lz)
    if key_hit("f"):
        kick(lx, ly, lz)
    if key_hit("r"):
        reset()
    if key_hit("x"):
        textures = 1 - textures
        set_tex_distance(12 * textures, 4)

    phys_step(dt)
    splash_and_dust()
    fx_update(dt)
    camera(player.x, player.y + EYE, player.z, yaw, pitch)
    water_update(dt)                        # after camera: the water is shaded for this view
    begin_frame()
    draw_scene()
    end_frame()
    crosshair()
    draw_text_shadow(f"{round(frame_rate())} fps   {phys_awake()} moving   {fx_count()} particles",
                     10 - stage_width() / 2, stage_height() / 2 - 18, 11, 0xFFFFFF, 0x000000)
    draw_text_shadow("WASD walk   arrows or drag look   space jump   E throw   F kick   R reset   X textures",
                     10 - stage_width() / 2, 10 - stage_height() / 2, 8, 0xE0E0E0, 0x000000)
