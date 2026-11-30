"""A torch-lit stone hall drawn pixel by pixel with the raster library, with physics.

Textures stay sharp at any distance and the light is smooth across walls and floor.
Pillars and walls block you, crates can be pushed, kicked and stacked.

WASD moves, arrows look around, space jumps, F kicks the crate you look at.
Raise RES to 2 for half resolution if it runs slow.
"""
tw_config(framerate=60)

from raster import *
from phys import *
from input import *
from text import *

RES = 1
TEX = Path("assets", "tex64")       # tex128 for 128 px textures, tex for 16 px
SHADES = 16
FLOOR = load(TEX / "paving.png", pixels=1, shades=SHADES)
WALL = load(TEX / "bricks.png", pixels=1, shades=SHADES)
ROOF = load(TEX / "planks.png", pixels=1, shades=SHADES)
STONE = load(TEX / "stone.png", pixels=1, shades=SHADES)
CRATE = load(TEX / "crate.png", pixels=1, shades=SHADES)
CRATES = 6
EYE = 0.7                           # camera height above the player's center
SPEED = 3

raster_init(70, RES)
raster_detail(0.5)                  # slightly softer far away, for fewer pen lines
raster_light(0.3, 1, 0.2, 0.1, 0.12)
raster_background(0x05060A)

floor_mesh = raster_grid(16, 16, 16, 16, 0.5)
wall_mesh = raster_grid(16, 4, 16, 4, 1)
pillar_mesh = raster_box(0.35, 2, 0.35, 0.5)
crate_mesh = raster_box(0.45, 0.45, 0.45, 0)

M_FLOOR = mat_new()
M_ROOF = mat_new()
transform(M_ROOF, 0, 4, 0, 180, 0, 0, 1)
walls = array(4)
pillars = array(8)
crates = array(CRATES)
crate_models = array(CRATES)
CRATE_SPOTS = static([5.5, -6, 6, -5.2, 5.6, 5, -6, 4.5, 1.5, -1, 1.5, -1])

phys_init(32)
for k in range(4):
    walls[k] = mat_new()
    transform(walls[k], 8 * sin(k * 90), 2, 8 * cos(k * 90), -90, k * 90, 0, 1)
    phys_box(8.25 * sin(k * 90), 2, 8.25 * cos(k * 90),
             0.25 + 8.25 * (k % 2 == 0), 2, 0.25 + 8.25 * (k % 2), 0)
for k in range(8):
    px = (k % 2) * 8 - 4
    pz = floor(k / 2) * 4 - 6
    pillars[k] = mat_new()
    transform(pillars[k], px, 2, pz, 0, 0, 0, 1)
    phys_box(px, 2, pz, 0.35, 2, 0.35, 0)
for k in range(CRATES):
    c = phys_box(CRATE_SPOTS[k * 2], 0.45 + (k == 5) * 0.9, CRATE_SPOTS[k * 2 + 1], 0.45, 0.45, 0.45, 8)
    phys_material(c, 0.1, 0.6)
    crates[k] = c
    crate_models[k] = mat_new()
player = phys_box(0, 0.85, 6.5, 0.3, 0.85, 0.3, 80)
phys_material(player, 0, 0)
phys_lock_rotation(player)

yaw = 0
pitch = 0
t = 0


def kick(dx, dy, dz):
    hit = phys_raycast(player.x, player.y + EYE, player.z, dx, dy, dz, 3, player)
    if hit:
        phys_wake(hit)
        phys_push(hit, dx * 50, 20, dz * 50)


while True:
    dt = frame_sync(60)
    t += dt
    input_update()
    yaw -= axis("left arrow", "right arrow") * 120 * dt
    pitch = min(max(pitch + axis("down arrow", "up arrow") * 90 * dt, -60), 60)
    wx = -sin(yaw)
    wz = -cos(yaw)
    walk = axis("s", "w") * SPEED
    side = axis("a", "d") * SPEED
    phys_set_velocity(player, wx * walk - wz * side, player.vy, wz * walk + wx * side)
    if key_hit("space") and player.on_ground:
        phys_set_velocity(player, player.vx, 4.5, player.vz)
    if key_hit("f"):
        kick(-sin(yaw) * cos(pitch), sin(pitch), -cos(yaw) * cos(pitch))
    phys_step(dt)

    raster_point(0, -7.4, 2.6, -2, 7.5, 1.4 + 0.1 * sin(t * 900))
    raster_point(1, 7.4, 2.6, 2, 7.5, 1.4 + 0.1 * sin(t * 1100 + 40))
    raster_point(2, 0, 3.4, -7.4, 8.5, 1.5 + 0.08 * sin(t * 700 + 90))
    camera(player.x, player.y + EYE, player.z, yaw, pitch)
    raster_draw(floor_mesh, FLOOR, M_FLOOR)
    raster_draw(floor_mesh, ROOF, M_ROOF)
    for k in range(4):
        raster_draw(wall_mesh, WALL, walls[k])
    for k in range(8):
        raster_draw(pillar_mesh, STONE, pillars[k])
    for k in range(CRATES):
        phys_model(crates[k], crate_models[k])
        raster_draw(crate_mesh, CRATE, crate_models[k])
    tris = raster_triangles()
    raster_present()
    draw_text(f"{round(frame_rate())} fps  {tris} triangles  {raster_runs()} lines", 8 - stage_width() / 2, stage_height() / 2 - 16, 10, 0xFFFFFF)
