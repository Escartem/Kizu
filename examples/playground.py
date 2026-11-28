"""Fonts, input and sound together.

Arrows or WASD move the ball, space jumps, clicking drops a coin to catch,
P and O change the pitch, M toggles sound. Titles use a TrueType font, the help text
uses the default stroke font. Sounds pan to where the ball is, and the landing thud is
made with synth instead of a file.
"""
tw_config(framerate=60, hq=True)

from gfx import *
from text import *
from input import *
from sound import *

ASSETS = Path("assets")
TITLE = load(LIB / "fonts" / "DejaVuSans-Bold.ttf", colors=[0xFFFFFF, 0xFFC94A, 0x7EE0A0])
JUMP = load(ASSETS / "sfx" / "jump.wav")
COIN = load(ASSETS / "sfx" / "coin.wav")
BLIP = load(ASSETS / "sfx" / "blip.wav")
LAND = synth("noise", 300, 60, 0.15, 0.6)

FLOOR = -120
GRAVITY = -900

x = 0
y = FLOOR
vy = 0
coin_x = 0
coin_y = 0
coin_on = 0
score = 0
pitch = 0
muted = 0


def play(s):
    """An effect at the current pitch, panned to the ball's side of the stage."""
    sfx_with(s, 100, pitch, x / (stage_width() / 2) * 100)


def draw(fps):
    pen_clear()
    fill_background(0x161A24)
    # ground
    pen_color(0x2A3245)
    pen_size(6)
    goto(-stage_width() / 2, FLOOR - 13)
    pen_down()
    goto(stage_width() / 2, FLOOR - 13)
    pen_up()
    # ball and coin
    pen_color(0x4AA8FF)
    pen_size(26)
    goto(x, y)
    pen_down()
    pen_up()
    if coin_on:
        pen_color(0xFFC94A)
        pen_size(16)
        goto(coin_x, coin_y)
        pen_down()
        pen_up()
    # text: TrueType titles, stroke-font help
    set_font(TITLE)
    draw_text_centered("Playground", 0, 140, 30, 0xFFFFFF)
    draw_text(f"score {score}", -stage_width() / 2 + 14, 100, 16, 0xFFC94A)
    draw_text(f"pitch {pitch}" if not muted else "muted", stage_width() / 2 - 110, 100, 16, 0x7EE0A0)
    set_font(0)
    draw_text("arrows/WASD move  space jump  click: coin  P/O pitch  M mute",
              -stage_width() / 2 + 14, -stage_height() / 2 + 14, 8, 0x8090B0)
    draw_text(f"{round(fps)} fps", stage_width() / 2 - 50, stage_height() / 2 - 16, 8, 0x8090B0)


stage_init()
sound_volume(70)
while True:
    dt = frame_sync(60)
    input_update()
    sound_update()
    move = axis("left arrow", "right arrow") + axis("a", "d")
    x = max(13 - stage_width() / 2, min(stage_width() / 2 - 13, x + move * 220 * dt))
    if (key_hit("space") or key_hit("up arrow") or key_hit("w")) and y <= FLOOR:
        vy = 480
        play(JUMP)
    vy += GRAVITY * dt
    y += vy * dt
    if y < FLOOR:
        if vy < -200:
            play(LAND)
        y = FLOOR
        vy = 0
    if mouse_hit():
        coin_x = mouse_x()
        coin_y = mouse_y()
        coin_on = 1
        play(BLIP)
    if coin_on:
        coin_y = max(FLOOR - 4, coin_y - 160 * dt)
        if (coin_x - x) ** 2 + (coin_y - y) ** 2 < 21 * 21:
            coin_on = 0
            score += 1
            play(COIN)
    if key_hit("p"):
        pitch = min(120, pitch + 20)
        play(BLIP)
    if key_hit("o"):
        pitch = max(-120, pitch - 20)
        play(BLIP)
    if key_hit("m"):
        muted = 1 - muted
        sound_mute(muted)
    draw(frame_rate())
