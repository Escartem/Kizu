"""Menus and a HUD from .ui files: a small bubble popping game.

The menu has options with sliders and toggles. In game, click bubbles before the health
bar runs out; popping one gives some back.
"""
tw_config(framerate=60, hq=True)

from gfx import *
from gui import *

MENU = load(Path("ui", "menu.ui"))
HUD = load(Path("ui", "hud.ui"))
POP = synth("sine", 900, 1500, 0.12, 0.6)
BALLS = 8

main = ui_id(MENU, "main")
settings = ui_id(MENU, "settings")
volume = ui_id(MENU, "volume")
volume_label = ui_id(MENU, "volume_label")
speed = ui_id(MENU, "speed")
speed_label = ui_id(MENU, "speed_label")
show_fps = ui_id(MENU, "show_fps")
trails = ui_id(MENU, "trails")
health = ui_id(HUD, "health")
score_label = ui_id(HUD, "score")
fps_label = ui_id(HUD, "fps")
over = ui_id(HUD, "over")
final = ui_id(HUD, "final")

bx = array(BALLS)
by = array(BALLS)
bvx = array(BALLS)
bvy = array(BALLS)
br = array(BALLS)
bc = array(BALLS)
playing = 0
score = 0


def spawn(i):
    br[i] = random(12, 26.0)
    bx[i] = random(-200, 200)
    by[i] = random(-150, 130)
    a = random(0, 360)
    bvx[i] = cos(a) * random(60, 140)
    bvy[i] = sin(a) * random(60, 140)
    bc[i] = rgb_hsv(random(0, 360), 0.55, 1)


def rgb_hsv(h, s, v):
    """0xRRGGBB from a hue in degrees, saturation and value from 0 to 1."""
    c = v * s
    x = c * (1 - abs((h / 60) % 2 - 1))
    m = v - c
    r = c
    g = x
    b = 0
    if h >= 60:
        r = x
        g = c
    if h >= 120:
        r = 0
        g = c
        b = x
    if h >= 180:
        g = x
        b = c
    if h >= 240:
        r = x
        g = 0
        b = c
    if h >= 300:
        r = c
        b = x
    return floor((r + m) * 255) * 65536 + floor((g + m) * 255) * 256 + floor((b + m) * 255)


def start():
    global playing, score
    playing = 1
    score = 0
    ui_set_value(health, 1)
    ui_show(over, 0)
    for i in range(BALLS):
        spawn(i)


def game(dt, click):
    global score
    k = ui_value(speed)
    alive = ui_value(health) > 0
    if alive:
        ui_set_value(health, ui_value(health) - dt * 0.06 * k)
    for i in range(BALLS):
        bx[i] += bvx[i] * dt * k * alive
        by[i] += bvy[i] * dt * k * alive
        if abs(bx[i]) > 240 - br[i]:
            bvx[i] = -bvx[i]
            bx[i] = (240 - br[i]) * (1 if bx[i] > 0 else -1)
        if by[i] > 146 - br[i] or by[i] < br[i] - 180:
            bvy[i] = -bvy[i]
            by[i] = min(max(by[i], br[i] - 180), 146 - br[i])
        dx = mouse_x() - bx[i]
        dy = mouse_y() - by[i]
        if click and alive and dx * dx + dy * dy < br[i] * br[i]:
            score += 1
            ui_set_value(health, ui_value(health) + 0.08)
            play_sound(POP)
            spawn(i)
        pen_color(bc[i])
        pen_size(br[i] * 2)
        goto(bx[i], by[i])
        pen_down()
        pen_up()
    ui_set_text(score_label, f"Score {score}")
    if not alive and not ui_visible(over):
        ui_show(over, 1)
        ui_set_text(final, f"Score {score}")


mouse_was = 0
while True:
    dt = frame_sync(60)
    if ui_value(trails):
        fill_background(0x50101420)
    else:
        pen_clear()
        fill_background(0x101420)
    set_volume(ui_value(volume))
    ui_set_text(volume_label, f"Volume {round(ui_value(volume))}")
    ui_set_text(speed_label, f"Speed {round(ui_value(speed) * 10) / 10}")
    down = mouse_down() * 1
    click = down and not mouse_was
    mouse_was = down
    if playing:
        busy = ui_update(HUD)
        if ui_clicked(ui_id(HUD, "menu")):
            playing = 0
            ui_show(main, 1)
        if ui_clicked(ui_id(HUD, "restart")):
            start()
        game(dt, click and not busy)
        fps = ""
        if ui_value(show_fps):
            fps = f"{round(frame_rate())} fps"
        ui_set_text(fps_label, fps)
        ui_draw(HUD)
    else:
        ui_update(MENU)
        if ui_clicked(ui_id(MENU, "play")):
            start()
        if ui_clicked(ui_id(MENU, "options")):
            ui_show(main, 0)
            ui_show(settings, 1)
        if ui_clicked(ui_id(MENU, "back")):
            ui_show(settings, 0)
            ui_show(main, 1)
        ui_draw(MENU)
