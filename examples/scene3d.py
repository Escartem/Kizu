"""A small 3D scene: a floor, a cube, a torus and a model loaded from an .obj file,
under a moving camera.
"""

from r3d import *
from text import *

r3d_init(1500, 60)
set_light(-0.5, 0.9, 0.6, 0.25)
set_background(0x1B1F2A)

floor_mesh = mesh_grid(8, 4, 0x3A4458, 0x2C3446)
cube = mesh_cube(0.6, 0xFF7A1A)
torus = mesh_torus(1.1, 0.38, 20, 10, 0x2E86DE, 0x9B59B6)
gem = mesh_from_data(load(Path("assets", "gem.obj"), color=0x2ECC71, fit=0.7))

m_floor = mat_new()
m_cube = mat_new()
m_torus = mat_new()
m_gem = mat_new()
transform(m_floor, 0, -1.2, 0, 0, 0, 0, 1)


def frame(t):
    camera(5.5 * sin(t * 0.3), 1.8, 5.5 * cos(t * 0.3), t * 0.3, -14)
    begin_frame()
    draw_mesh(floor_mesh, m_floor)
    transform(m_torus, 0, 0, 0, 70 + t, t * 0.8, 0, 1)
    draw_mesh(torus, m_torus)
    transform(m_cube, 0, 0, 0, t * 1.3, t * 2, 0, 1)
    draw_mesh(cube, m_cube)
    transform(m_gem, 2.2 * cos(t * 2), 0.4 + 0.3 * sin(t * 4), 2.2 * sin(t * 2), 0, -t * 3, 0, 1)
    draw_mesh(gem, m_gem)
    end_frame()


def hud(fps):
    # top left corner, on any stage size
    draw_text_shadow(f"{round(fps)} fps   {faces_drawn()} faces", 10 - stage_width() / 2, stage_height() / 2 - 18, 11, 0xFFFFFF, 0x000000)


t = 20
while True:
    dt = frame_sync(60)          # same speed at any frame rate
    frame(t)
    hud(frame_rate())
    t += 60 * dt                 # 60 degrees per second
