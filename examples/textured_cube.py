"""A spinning cube with a different texture on each face."""

from r3d import *
from text import *

tw_config(framerate=60, hq=True, width=640, height=360)

TEX = Path("assets", "tex")
BRICKS = load(TEX / "bricks.png", split=0)
PLANKS = load(TEX / "planks.png", split=0)
CRATE = load(TEX / "crate.png", split=0)
STONE = load(TEX / "stone.png", split=0)
ARROW = load(TEX / "arrow.png", split=0)
DICE = load(TEX / "dice.png", split=0)

r3d_init(200, 60)
set_light(-0.4, 0.8, 0.7, 0.35)
set_background(0x20242E)
set_edges(0x101014)
cube = mesh_textured_cube(1, BRICKS, PLANKS, CRATE, STONE, ARROW, DICE)
model = mat_new()


def frame(t):
    camera(0, 0, 4.2, 0, 0)
    begin_frame()
    transform(model, 0, 0, 0, t * 0.7, t, t * 0.3, 1)
    draw_mesh(cube, model)
    end_frame()


def hud(fps):
    draw_text_shadow(f"{round(fps)} fps", 10 - stage_width() / 2, stage_height() / 2 - 18, 11, 0xFFFFFF, 0x000000)


t = 20
while True:
    dt = frame_sync(60)          # same speed at any frame rate
    frame(t)
    hud(frame_rate())
    t += 60 * dt                 # 60 degrees per second
