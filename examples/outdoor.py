"""First person walk through an endless textured forest, with a day and night cycle.

WASD to walk, arrows or mouse drag to look around, space to jump.
Hold T to speed up time, P to pause it, X to turn textures on or off.

The ground near the player is a grid of small textured tiles that fade into an endless
ground plane drawn with the sky (set_ground). Trees and rocks are culled at VIEW, where
the fog already hides them.
"""
tw_config(framerate=60, hq=True, width=640, height=360)

from r3d import *
from text import *
from input import *

TEX = Path("assets", "tex")             # split=0: no extra costumes for close views
GRASS = load(TEX / "grass.png")
FLOWERS = load(TEX / "grass_flowers.png")
BARK = load(TEX / "bark.png", split=0)
LEAVES = load(TEX / "leaves.png", split=0)
ROCK = load(TEX / "rock.png", split=0)

WORLD = 96              # the forest repeats every WORLD units in x and z
VIEW = 46               # trees and rocks further than this are not drawn
FOG = 0.065             # 95% fog at VIEW
TEX_DISTANCE = 11
TEX_FADE = 5
TREES = 60
ROCKS = 20
EYE = 1.7
SPEED = 6
GRAVITY = -18
TILE = 2                # textured ground tile size
NEAR = 7                # textured tiles per side from the center, so +-14 units

tree_x = array(TREES)
tree_z = array(TREES)
tree_s = array(TREES)
tree_r = array(TREES)
rock_x = array(ROCKS)
rock_z = array(ROCKS)
rock_s = array(ROCKS)
rock_r = array(ROCKS)


def make_tree() -> Mesh:
    """A square bark trunk under two stacked five-sided leafy cones."""
    m = mesh_new(22, 10)
    mesh_quads(m, 14)
    for i in range(4):
        a = 45 + 90 * i
        mesh_vertex(m, i, 0.2 * cos(a), 0, 0.2 * sin(a))
        mesh_vertex(m, i + 4, 0.15 * cos(a), 1.1, 0.15 * sin(a))
    for i in range(4):
        j = (i + 1) % 4
        mesh_tex_quad(m, i, j, i, i + 4, j + 4, BARK)
    for c in range(2):
        base = 8 + c * 6
        y = 0.8 + c * 1.1
        r = 1.25 - c * 0.35
        for i in range(5):
            a = 72 * i + c * 36
            mesh_vertex(m, base + i, r * cos(a), y, r * sin(a))
        mesh_vertex(m, base + 5, 0, y + 1.7, 0)
        mesh_vertex(m, 20 + c, 0, y, 0)
        for i in range(5):
            mesh_tri(m, c * 5 + i, 20 + c, base + i, base + (i + 1) % 5, 0x24592C)   # underside
        for i in range(5):
            # a quad whose top corners meet at the tip is a textured triangle
            mesh_tex_quad(m, 4 + c * 5 + i, base + (i + 1) % 5, base + i, base + 5, base + 5, LEAVES)
    return m


def make_rock() -> Mesh:
    """A box narrowed at the top, resting on y = 0."""
    m = mesh_textured_cube(0.5, ROCK, ROCK, ROCK, ROCK, ROCK, ROCK)
    for i in range(8):
        v = m.pos[i]
        if v.y > 0:
            v.x *= 0.65
            v.z *= 0.7
            v.y = 0.7
        else:
            v.y = 0
    return m


def make_near_ground() -> Mesh:
    n = NEAR * 2
    m = mesh_new((n + 1) * (n + 1), 0)
    mesh_quads(m, n * n)
    for i in range(n + 1):
        for j in range(n + 1):
            mesh_vertex(m, i * (n + 1) + j, (j - NEAR) * TILE, 0, (i - NEAR) * TILE)
    return m


def noise(x, z):
    """Pseudo-random value from 0 to 1 for a world position."""
    v = sin(x * 12.9898 + z * 78.233) * 43758.5453
    return v - floor(v)


def mix_color(a, b, t):
    return (round(floor(a / 65536) + (floor(b / 65536) - floor(a / 65536)) * t) * 65536
            + round(floor(a / 256) % 256 + (floor(b / 256) % 256 - floor(a / 256) % 256) * t) * 256
            + round(a % 256 + (b % 256 - a % 256) * t))


def place_ground(x0, z0):
    """Pick tile textures for the ground grid whose corner is (x0, z0)."""
    n = NEAR * 2
    for i in range(n):
        for j in range(n):
            a = (i + 1) * (n + 1) + j
            t = GRASS
            if noise(x0 + j * TILE, z0 + i * TILE) < 0.18:
                t = FLOWERS
            mesh_tex_quad(near_ground, i * n + j, a, a + 1, a - n, a - n - 1, t)


def wrap(d):
    """Shortest offset on the repeating world, from -WORLD/2 to WORLD/2."""
    return d - WORLD * floor(d / WORLD + 0.5)


def set_time(hour):
    """Sun position, sky colors, light and fog for an hour from 0 to 24."""
    a = (hour - 6) * 15                     # 0 at sunrise, 90 at noon
    sx = cos(a)
    sy = sin(a)
    sz = 0.35
    if sy >= 0:
        t = min(sy / 0.4, 1)
        zen = mix_color(0x3B4E8C, 0x3C78D0, t)
        hor = mix_color(0xF0A060, 0xC4DAEE, t)
        gnd = mix_color(0x4A3A3A, 0x6A7A5A, t)
        sun = mix_color(0xFF9A50, 0xFFF4D6, t)
        amb = 0.55 - 0.2 * t
        set_light(sx, sy + 0.02, sz, amb)
        set_sun(26 - 6 * t, sun)
        set_stars(160, 0)
    else:
        t = min(-sy / 0.3, 1)
        zen = mix_color(0x3B4E8C, 0x060914, t)
        hor = mix_color(0xF0A060, 0x182038, t)
        gnd = mix_color(0x4A3A3A, 0x0E1210, t)
        amb = 0.55 + 0.45 * t
        set_light(-sx, -sy, -sz, amb)      # the moon, opposite the sun
        set_sun(16 * t, 0xDCE4FF)
        set_stars(160, t)
    set_sky(zen, hor, gnd)
    set_fog(FOG)
    dark = t * (sy < 0)                     # textures show less in the dark
    set_tex_distance((TEX_DISTANCE - 6 * dark) * textures, TEX_FADE - 2 * dark)


def draw_world(px, pz, fx, fz):
    """Queue the ground, trees and rocks around (px, pz); fx, fz is the view direction."""
    global ground_x, ground_z
    cx = floor(px / TILE) * TILE
    cz = floor(pz / TILE) * TILE
    if cx != ground_x or cz != ground_z:
        ground_x = cx
        ground_z = cz
        place_ground(cx - NEAR * TILE, cz - NEAR * TILE)
    transform(model, cx, 0, cz, 0, 0, 0, 1)
    draw_ground(near_ground, model)
    for i in range(TREES):
        dx = wrap(tree_x[i] - px)
        dz = wrap(tree_z[i] - pz)
        if dx * dx + dz * dz < VIEW * VIEW and dx * fx + dz * fz > -2:
            transform(model, px + dx, 0, pz + dz, 0, tree_r[i], 0, tree_s[i])
            draw_mesh(tree, model)
    for i in range(ROCKS):
        dx = wrap(rock_x[i] - px)
        dz = wrap(rock_z[i] - pz)
        if dx * dx + dz * dz < VIEW * VIEW and dx * fx + dz * fz > -2:
            transform(model, px + dx, 0, pz + dz, 0, rock_r[i], 0, rock_s[i])
            draw_mesh(rock, model)


r3d_init(1500, 70)
set_tex_detail(4)                   # texel rows at least 4 px tall on screen
set_tex_quality(3)
set_ground(0, GRASS[4 + GRASS[3]])     # the average color of the grass texture
near_ground = make_near_ground()
tree = make_tree()
rock = make_rock()
model = mat_new()
ground_x = 0.5
ground_z = 0.5

for i in range(TREES):
    tree_x[i] = random(0, WORLD * 1.0)
    tree_z[i] = random(0, WORLD * 1.0)
    tree_s[i] = random(0.8, 1.5)
    tree_r[i] = random(0, 360)
    if abs(wrap(tree_x[i])) < 3 and abs(wrap(tree_z[i])) < 3:
        tree_x[i] += 6
for i in range(ROCKS):
    rock_x[i] = random(0, WORLD * 1.0)
    rock_z[i] = random(0, WORLD * 1.0)
    rock_s[i] = random(0.5, 1.3)
    rock_r[i] = random(0, 360)

x = 0
z = 0
y = EYE
vy = 0
yaw = 70
pitch = 4
hour = 17.4
paused = 0
textures = 1

while True:
    dt = frame_sync(60)
    input_update()
    if key_hit("p"):
        paused = 1 - paused
    if key_hit("x"):
        textures = 1 - textures
    if key_held("t"):
        hour += dt * 2
    elif not paused:
        hour += dt / 20                    # a full day in 8 minutes
    hour = hour % 24

    yaw -= axis("left arrow", "right arrow") * 100 * dt
    pitch += axis("down arrow", "up arrow") * 70 * dt
    if mouse_held():
        yaw -= mouse_dx() * 0.3
        pitch += mouse_dy() * 0.3
    pitch = max(-60, min(60, pitch))

    fx = -sin(yaw)                         # forward and right on the ground
    fz = -cos(yaw)
    walk = axis("s", "w") * SPEED * dt
    side = axis("a", "d") * SPEED * dt
    x += fx * walk - fz * side
    z += fz * walk + fx * side
    if key_hit("space") and y <= EYE:
        vy = 6.5
    vy += GRAVITY * dt
    y += vy * dt
    if y < EYE:
        y = EYE
        vy = 0

    set_time(hour)
    camera(x, y, z, yaw, pitch)
    begin_frame()
    draw_world(x, z, fx, fz)
    end_frame()
    h = floor(hour)
    m = floor((hour - h) * 60)
    clock_text = f"{h}:0{m}" if m < 10 else f"{h}:{m}"
    draw_text_shadow(f"{clock_text}   {round(frame_rate())} fps   {faces_drawn()} faces",
                     10 - stage_width() / 2, stage_height() / 2 - 18, 11, 0xFFFFFF, 0x000000)
    draw_text_shadow("WASD walk   arrows or drag look   space jump   hold T time   P pause   X textures",
                     10 - stage_width() / 2, 10 - stage_height() / 2, 8, 0xE0E0E0, 0x000000)
