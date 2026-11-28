"""Interactive ray tracing with r3d and rt, in two modes.

Drag with the mouse to orbit. The scene is ray traced over a rasterized frame, and the
image restarts whenever the view changes. M switches between the sharp mode (ray_render,
no noise) and path tracing (path_trace, light bounces between surfaces). T turns tracing
off, space toggles depth of field in path tracing. Hover an object to see its name.
"""

tw_config(framerate=60, hq=True, width=480, height=360)

from rt import *
from text import *
from input import *

r3d_init(3000, 34)
set_light(-0.45, 0.75, -0.48, 0.32)
set_sky(0x7FA6DC, 0xD2DEEC, 0x4A4540)
set_fog(0.02)
rt_init(16)
pt_init(2)
pt_settings(0.6, 4)
ray_init()

mirror = material(0xF2F2F2, METAL, 0, 0)
gold = material(0xE9B44C, METAL, 0.25, 0)
red = material(0xD8342C, GLOSSY, 0, 0)
green = material(0x3DBE6B, GLOSSY, 0, 0)
purple = material(0x8E6BD8, GLOSSY, 0, 0)
blue = material(0x2F6FD6, DIFFUSE, 0, 0)
white = material(0xEDEDED, DIFFUSE, 0, 0)
glow = material(0xFFA040, LIGHT, 0, 4)
glass = material(0xF4FAFF, GLASS, 0, 0)

scene_floor(0, 0xCCCCC7, 0x383B42)
scene_sphere(0, 1, 0, 1, mirror, "mirror ball")
scene_sphere(-2.15, 0.7, 0.6, 0.7, red, "red paint")
scene_sphere(2.0, 0.75, 0.3, 0.75, blue, "matte blue")
scene_sphere(1.05, 0.35, 1.75, 0.35, gold, "brushed gold")
scene_sphere(0.15, 0.22, 2.3, 0.22, glow, "lamp")
scene_sphere(3.2, 1.2, -2.2, 1.2, purple, "purple paint")
scene_sphere(-0.3, 0.45, 2.9, 0.45, glass, "glass ball")
gem = mesh_from_data(load(Path("assets", "gem.obj"), color=0x3DBE6B, fit=0.45))
gem_model = mat_new()
transform(gem_model, -0.95, 0.54, 1.85, 0, 20, 0, 1)
scene_mesh(gem, gem_model, green, 0, "gem (mesh)")
cube = mesh_cube(0.45, 0xEDEDED)
cube_model = mat_new()
transform(cube_model, -1.1, 0.45, -1.6, 0, 30, 0, 1)
scene_mesh(cube, cube_model, white, 0, "white cube (mesh)")

yaw = 4
pitch = -11
dist = 6.4
TARGET_X = 0
TARGET_Y = 0.75
TARGET_Z = 0.6


def place_camera():
    # orbit around the target
    camera(TARGET_X + sin(yaw) * cos(pitch) * dist, TARGET_Y - sin(pitch) * dist,
           TARGET_Z + cos(yaw) * cos(pitch) * dist, yaw, pitch)


def raster_frame():
    place_camera()
    begin_frame()
    rt_draw()
    end_frame()


def hud(label: str):
    pen_color(0x000000)
    pen_size(20)
    goto(-stage_width() / 2 + 8, stage_height() / 2 - 13)
    pen_down()
    goto(-stage_width() / 2 + 14 + text_width(label, 10), stage_height() / 2 - 13)
    pen_up()
    draw_text(label, -stage_width() / 2 + 6, stage_height() / 2 - 18, 10, 0xFFFFFF)


dof = 0
tracing = 1
sharp = 1
changed = 1
while True:
    dt = frame_sync(60)
    input_update()
    if mouse_held() and (mouse_dx() != 0 or mouse_dy() != 0):
        yaw -= mouse_dx() * 0.4
        pitch = max(-40, min(-2, pitch + mouse_dy() * 0.3))
        changed = 1
    if key_hit("space"):
        dof = 1 - dof
        pt_lens(0.06 * dof, 5.6)
        changed = 1
    if key_hit("t"):
        tracing = 1 - tracing
        changed = 1
    if key_hit("m"):
        sharp = 1 - sharp
        changed = 1
    if changed:
        raster_frame()
        pt_reset()
        ray_reset()
        changed = 0
    if tracing:
        if sharp:
            ray_render(0.7 / 60)
        else:
            path_trace(0.7 / 60)
    o = pick(mouse_x(), mouse_y())
    hover = o.name if o else "floor / sky"
    mode = "raster"
    if tracing and sharp:
        mode = f"sharp {round(ray_progress() * 100)}%"
    elif tracing:
        mode = f"path {round(pt_passes() * 10) / 10} spp"
    hud(f"{mode}   {round(frame_rate())} fps   {hover}   M: mode   T: tracing")
