# API reference

Every function available to Kizu programs. Built-ins are always available. Library
functions need an import, such as `from r3d import *`.

**Conventions**

* Coordinates are stage pixels, with (0, 0) at the center and y up. The default stage
  is 480 by 360.
* Colors are `0xRRGGBB` numbers.
* Angles are in degrees.
* Booleans are 1 and 0, and can be used in arithmetic.
* A pointer is a number: an index into memory, with 0 (or `None`) as null.

**Contents**

* Built-ins: [Math](#math), [Text](#text), [Arrays](#arrays), [Dictionaries](#dictionaries),
  [Memory](#memory), [Time](#time), [Pen and sprite](#pen-and-sprite), [Input](#input),
  [Sound](#sound), [Assets](#assets), [Project](#project)
* Libraries: [gfx](#gfx), [input](#input-library), [text](#text-library), [sound](#sound-library),
  [gui](#gui), [r3d](#r3d), [raster](#raster), [rt](#rt), [phys](#phys), [fx](#fx), [sys](#sys)

## Built-ins

### Math

| Function | Description |
|---|---|
| `abs(x)`, `floor(x)`, `ceil(x)`, `round(x)` | rounding and absolute value |
| `sqrt(x)`, `exp(x)`, `ln(x)`, `log(x)` | `log` is base 10 |
| `sin(a)`, `cos(a)`, `tan(a)` | angles in degrees |
| `asin(x)`, `acos(x)`, `atan(x)` | results in degrees |
| `min(a, b, ...)`, `max(a, b, ...)` | two or more arguments |
| `random(a, b)` | random number from `a` to `b` inclusive; whole unless an argument is a float, like `random(0, 1.0)` |
| `rnd()` | random float from 0 to 1 |
| `pi`, `e`, `inf` | constants |

The same functions also work with a `math.` prefix, like `math.sqrt(x)` or `math.pi`.

Operators: `+ - * / // % **`, comparisons, `and`, `or`, `not`, `x if c else y`.
There are no bitwise operators. `x ** k` needs `x > 0` unless `k` is a small whole number
or 0.5.

### Text

| Function | Description |
|---|---|
| `s + t`, `f"x = {x}"` | join text; f-strings without format specs |
| `s[i]` | character at index `i` |
| `len(s)` | length |
| `str(x)` | number to text |
| `int(x)` | text or number to a whole number, rounded towards zero |
| `float(x)` | text to a number |
| `ord(c)` | code of a printable ASCII character, 32 for any other |
| `chr(n)` | character for a code from 32 to 126 |

Annotate text parameters as `str` so `len` and indexing treat them as text:
`def greet(name: str)`.

### Arrays

Arrays are Scratch lists, declared at the top level of a file and indexed from 0.

| Code | Description |
|---|---|
| `a = array(n)` | `n` zeros; a constant `n` may pass the 200,000 item list limit |
| `a = array([1, 2, 3])` | given items |
| `a[i]`, `a[i] = v`, `a[-1]` | read and write items; `-1` is the last item |
| `len(a)` | number of items |
| `a.append(v)` | add at the end (also `append(a, v)`) |
| `a.insert(i, v)` | insert before index `i` |
| `a.pop()` | remove and return the last item |
| `a.index(v)` | index of `v`, or -1 |
| `a.clear()` | remove every item |
| `del a[i]` | remove item `i` |
| `v in a` | 1 if `a` contains `v` |
| `for v in a:` | loop over the items |

### Dictionaries

Dictionaries are declared at the top level of a file. Keys are compared without case.

| Code | Description |
|---|---|
| `d = {}`, `d = dict()`, `d = {"a": 1}` | create |
| `d[k]`, `d[k] = v`, `d[k] += 1` | read and write; a missing key reads as `""` |
| `d.get(k, default)` | value, or `default` when missing (0 when omitted) |
| `k in d` | 1 if the key exists |
| `del d[k]` | remove a key |
| `len(d)`, `d.clear()` | size, remove every key |
| `for k in d:`, `for v in d.values():`, `for k, v in d.items():` | loops |

### Memory

| Code | Description |
|---|---|
| `alloc(n)` | allocate `n` zeroed words, returns a pointer |
| `free(p)` | free a block from `alloc` |
| `heap_mark()` | remember the current end of the heap |
| `heap_release(mark)` | free everything allocated since `mark` |
| `memcpy(dst, src, n)` | copy `n` words |
| `memset(dst, v, n)` | set `n` words to `v` |
| `p[i]`, `p[i] = v` | read and write word `i` of a pointer |
| `static([1, 2, 3])` | pointer to constant data stored in the project |
| `push(v)`, `pop()` | a shared stack |
| `panic(msg)` | show `msg` in an `error` monitor and stop the project; `alloc` calls it when the heap is full |
| `HEAP_LIMIT` | words the heap can hold, 200,000 per bank |
| `HEAP_BANKS` | lists the heap is split over, from `--heap-banks` |
| `LIST_LIMIT` | items a Scratch list can hold, 200,000 |

**Structs**: a class with typed fields is a struct stored in memory.

```python
class Vec3:
    x: float
    y: float
    z: float = 1                # numeric defaults
    def length(self):           # methods
        return sqrt(self.x * self.x + self.y * self.y + self.z * self.z)

class Node:
    value: int
    next: Node                  # pointer to another struct

v = Vec3(1, 2)                  # allocate; missing fields take their default or 0
v.x += 1
pts = Vec3.array(100)           # 100 structs in one block
pts[3].y = 5
n: Node = None                  # annotate when the type can't be inferred
```

| Code | Description |
|---|---|
| `Struct(a, b, ...)` | allocate and set the first fields |
| `Struct.array(n)` | allocate `n` structs in a row |
| `sizeof(Struct)`, `Struct.size` | number of words |

Functions can annotate parameters and returns with struct types: `def f(p: Node) -> Node`.

### Time

| Function | Description |
|---|---|
| `wait(seconds)` | pause; use from main code or `@nowarp` functions |
| `timer()` | Scratch timer, in seconds; changes once per frame |
| `clock()` | wall clock in seconds; changes within a frame |

### Pen and sprite

All drawing is done by one sprite with the pen.

| Function | Description |
|---|---|
| `pen_down()`, `pen_up()` | start or stop drawing |
| `pen_clear()` | erase everything drawn |
| `pen_size(w)` | pen width in pixels |
| `pen_color(color)` | pen color, `0xRRGGBB`, or `0xAARRGGBB` with an alpha byte from 1 (almost invisible) to 255 |
| `pen_rgb(r, g, b)` | pen color from 0 to 255 channels |
| `goto(x, y)` | move the sprite |
| `stamp()` | stamp the current costume |
| `x_position()`, `y_position()` | sprite position |
| `costume(k)` | switch to costume number `k` (1 is the pen costume) |
| `set_size(percent)` | sprite size |
| `point(direction)` | direction in Scratch degrees: 90 is right, 0 is up |
| `set_brightness(v)` | brightness effect, from -100 to 100 |
| `set_ghost(v)` | transparency, from 0 (opaque) to 100 (invisible) |
| `unfence()` | let the sprite go anywhere, even off stage |

### Input

| Function | Description |
|---|---|
| `mouse_x()`, `mouse_y()` | mouse position |
| `mouse_down()` | 1 while the button is down |
| `key_pressed(key)` | 1 while the key is down |
| `ask(question)` | show Scratch's prompt and return the answer; use from main code or `@nowarp` functions |

Key names are Scratch's: `"a"` to `"z"`, `"0"` to `"9"`, `"space"`, `"enter"`,
`"left arrow"`, `"right arrow"`, `"up arrow"`, `"down arrow"` and `"any"`.

### Sound

Sounds come from `load(Path("file.wav"))` or `synth(...)`. The [sound library](#sound-library)
builds effects, music and fades on top of these.

| Function | Description |
|---|---|
| `synth(wave, start_hz, end_hz, seconds, volume)` | a sound made at compile time: `"sine"`, `"square"`, `"saw"`, `"triangle"` or `"noise"`, sliding from `start_hz` to `end_hz` and fading out; volume from 0 to 1 |
| `play_sound_on(channel, s, volume, pitch, pan)` | play on a channel with its own volume, pitch and pan; `None` as the sound only changes the settings; one sound per channel per frame |
| `play_sound(s)` | start a sound |
| `play_sound_wait(s)` | play a sound to the end; use from main code or `@nowarp` functions |
| `stop_sounds()` | stop all sounds, channels included |
| `set_volume(v)` | volume from 0 to 100 |
| `set_pitch(v)` | pitch effect, 10 per semitone, 0 is normal |
| `set_pan(v)` | from -100 (left) to 100 (right) |
| `sound_length(s)` | length in seconds |
| `SOUND_CHANNELS` | number of channels, 4 by default; assign it at the top of the program to change it |

`set_volume`, `set_pitch` and `set_pan` change every sound started with `play_sound`,
including the ones already playing, because Scratch applies them to the whole sprite.
Channels each have their own. They only do something when the value changes, so they are
safe to call every frame: the Scratch blocks behind them wait a frame.

```python
LASER = synth("square", 1200, 300, 0.25, 0.5)
COIN = synth("sine", 990, 1980, 0.15, 0.6)
HIT = synth("noise", 800, 100, 0.3, 0.8)
play_sound_on(1, LASER, 100, 0, -60)        # on the left
play_sound_on(2, COIN, 70, 5, 60)           # half a semitone up, on the right
```

### Assets

| Code | Description |
|---|---|
| `Path("a", "b") / "c.png"` | a path relative to the current file, known at compile time |
| `NAME = Path(...)` | a path constant |
| `LIB` | path of the bundled library folder, `src/lib` |
| `load(path, options)` | load a file at compile time; returns a pointer to its data |
| `asset_kind(p)` | kind of a loaded asset |
| `load_obj("file.obj", color, fit)` | shorthand for `load(Path("file.obj"), color=..., fit=...)` |
| `load_texture("file.png")`, `load_font("file.jhf")` | shorthands for `load` |

| Extension | Kind constant | Options |
|---|---|---|
| `.obj` | `ASSET_MESH` | `color`: triangle color; `fit`: scale the model to this radius |
| `.obj` with `uv=1` | `ASSET_UV_MESH` | for `raster`: `fit`; `zup`: 1 for Z-up files such as Blender's; `scale` |
| `.jhf` | `ASSET_STROKE_FONT` | |
| `.ttf` | `ASSET_VECTOR_FONT` | `colors`: list of colors to draw text in |
| `.png` | `ASSET_TEXTURE` | `split`: 0 skips the extra costumes used for close views, for a smaller project |
| `.png` with `pixels=1` | `ASSET_PIXELS` | for `raster`: `shades`: copies for lighting, 16 is smooth; `mips`: 0 for no mipmaps |
| `.wav`, `.mp3` | `ASSET_SOUND` | |
| `.ui` | `ASSET_UI` | see [gui](#gui) |
| `.world` | `ASSET_WORLD` | for `raster`: `shades` (default 12), `dark` and `peak`: the darkest and brightest shade |
| `.skin` | `ASSET_SKIN` | bone weights for a `uv=1` mesh, see [raster](#raster) |
| `.anim` | `ASSET_ANIM` | a bone animation, see [raster](#raster) |

An asset assigned to an ALL_CAPS name is only included if the name is used.
`TEXTURES`, `VECTOR_FONTS` and `SOUNDS` hold how many of each the program uses.

### Project

| Code | Description |
|---|---|
| `tw_config(...)` | TurboWarp settings, at the top level: `framerate`, `turbo`, `interpolation`, `hq`, `width`, `height`, `fencing`, `max_clones`, `misc_limits` |
| `STAGE_W`, `STAGE_H` | stage size from `tw_config`, 480 by 360 by default |
| `TW_HQ` | 1 when `tw_config(hq=True)` is set |
| `@recursive` | the function may call itself, directly or not |
| `@nowarp` | the function runs with screen refresh, so it can wait |

## gfx

`from gfx import *`. Also imported by `r3d`, `rt` and `text`.

| Function | Description |
|---|---|
| `stage_init()` | measure the stage and lift fencing; call once before drawing (`r3d_init` calls it) |
| `stage_width()`, `stage_height()` | measured stage size |
| `frame_sync(fps)` | cap the main loop at `fps` and return the seconds since the last frame; call once per frame from main code |
| `frame_rate()` | measured frames per second |
| `draw_line(x0, y0, x1, y1, color)` | 1 px line |
| `fill_triangle(ax, ay, bx, by, cx, cy, color)` | filled triangle |
| `fill_triangle_scanline(ax, ay, bx, by, cx, cy, color)` | slower filled triangle, one line per pixel row |
| `stroke_triangle(ax, ay, bx, by, cx, cy, color)` | triangle outline |
| `fill_background(color)` | fill the stage |
| `atan2(y, x)` | angle of (x, y), from -180 to 180 |
| `HAIRLINE` | pen width for sharp 1 px lines |

A typical main loop:

```python
t = 0
while True:
    dt = frame_sync(60)
    t += 90 * dt            # 90 degrees per second at any frame rate
```

## input library

`from input import *`. Adds pressed and released events on top of the input built-ins.
Call `input_update()` once per frame before reading.

| Function | Description |
|---|---|
| `input_update()` | sample the keys and the mouse |
| `key_held(key)` | 1 while the key is down |
| `key_hit(key)` | 1 on the frame the key went down |
| `key_released(key)` | 1 on the frame the key came up |
| `axis(negative, positive)` | -1, 0 or 1 from two keys, like `axis("left arrow", "right arrow")` |
| `mouse_held()` | 1 while the button is down |
| `mouse_hit()` | 1 on the frame the button went down |
| `mouse_released()` | 1 on the frame the button came up |
| `mouse_dx()`, `mouse_dy()` | mouse movement since the last update |

## text library

`from text import *`. Sizes are the height of a capital letter in pixels.

| Function | Description |
|---|---|
| `draw_text(s, x, y, size, color)` | draw text with its baseline starting at (x, y); returns the x after it |
| `draw_text_centered(s, x, y, size, color)` | draw text centered on (x, y) |
| `draw_text_shadow(s, x, y, size, color, shadow)` | draw text over a drop shadow of color `shadow` |
| `text_width(s, size)` | width in pixels |
| `set_font(font)` | use a loaded font, or 0 for the default |
| `current_font()` | the font in use |
| `text_weight(w)` | line width of stroke fonts, as a fraction of the size (default 0.09) |
| `DEFAULT_FONT` | the built-in Hershey stroke font |

Stroke fonts (`.jhf`) are drawn with the pen in any color. TrueType fonts (`.ttf`) are
stamped as costumes, in the colors given to `load`:

```python
TITLE = load(LIB / "fonts" / "DejaVuSans-Bold.ttf", colors=[0xFFFFFF, 0xFFC040])
set_font(TITLE)
draw_text_centered("GAME OVER", 0, 0, 40, 0xFFC040)
```

Characters outside printable ASCII are drawn as spaces.

## gui

Menus and HUDs described in `.ui` files and built at run time: panels, labels, buttons,
bars, sliders and toggles, drawn with the pen and driven by the mouse.

```
# menu.ui: one element per line, children indented under their panel
theme button w=200 h=34 radius=8 color=#2B3245 hover=#3B4562 press=#1E2433

panel main w=260 layout=column gap=10 padding=18
  label title text="POP" size=28 color=#FFC94A
  button play text="Play"
  slider volume w=220 min=0 max=100 value=80
  toggle show_fps text="Show fps" value=yes
```

```python
from gui import *

MENU = load(Path("menu.ui"))
play = ui_id(MENU, "play")              # checked at compile time
while True:
    busy = ui_update(MENU)              # 1 when the mouse is over the UI
    if ui_clicked(play):
        start_game()
    set_volume(ui_value(ui_id(MENU, "volume")))
    ui_draw(MENU)
```

**File format**: each line is a type, an optional id, then `key=value` pairs. Text with
spaces goes in quotes. Lines starting with `#` are comments. `theme <type> key=value`
sets the defaults of the elements after it.

| Type | What it is | Keys besides the common ones |
|---|---|---|
| `panel` | a box that holds the elements indented under it | `radius`, `border`, `border_color`, `layout=column`, `gap`, `padding` |
| `label` | text | `text`, `size` |
| `button` | clickable box with text | `text`, `size`, `hover`, `press`, `text_color`, `radius` |
| `bar` | progress or health bar | `value`, `min`, `max`, `back`, `radius` |
| `slider` | draggable value | `value`, `min`, `max`, `back`, `knob`, `radius` |
| `toggle` | checkbox with text | `text`, `value`, `size`, `back`, `text_color` |

Common keys: `anchor` (`center`, `top`, `bottom`, `left`, `right`, `top_left`, `top_right`,
`bottom_left`, `bottom_right`) picks the point of the parent, or of the stage, and the
same point of the element, which are put together; `x` and `y` move it from there.
`w`, `h`, `color` (`#RRGGBB` or `0xRRGGBB`) and `visible` (`yes` or `no`). With
`layout=column`, children are stacked from the top of the panel, and the panel takes the
height of its content unless `h` is set.

| Function | Description |
|---|---|
| `ui_id(ui, "id")` | element pointer for an id, checked at compile time |
| `ui_update(ui)` | handle the mouse for this frame; returns 1 when the mouse is over a shown element other than a label |
| `ui_draw(ui)` | draw the shown elements |
| `ui_clicked(e)` | 1 when a button or toggle was clicked during the last `ui_update` |
| `ui_hovered(e)`, `ui_changed(e)` | mouse over it; a slider or toggle value changed |
| `ui_value(e)`, `ui_set_value(e, v)` | value of a bar, slider or toggle |
| `ui_text(e)`, `ui_set_text(e, s)` | text of a label, button or toggle |
| `ui_show(e, on)`, `ui_visible(e)` | show or hide an element and what it holds |
| `ui_set_color(e, c)`, `ui_move(e, x, y)` | change the color or the offset |
| `ui_count(ui)`, `ui_element(ui, i)` | elements in file order |
| `ui_box(cx, cy, w, h, r, color)` | the rounded box the elements are drawn with |

Several UIs can be updated and drawn in the same frame, such as a HUD under a pause menu.

## sound library

`from sound import *`. Effects, looping music and ambience on separate channels, a master
volume, fades and positional sound. Call `sound_update()` once per frame. The first
`SOUND_LOOPS` channels play loops (channel 0 is the music); effects take turns on the
others.

```python
JUMP = synth("square", 300, 900, 0.18, 0.5)
MUSIC = synth("triangle", 110, 110, 2, 0.3)    # or load(Path("music.mp3"))
music_play(MUSIC, 60)
sound_volume(80)
while True:
    dt = frame_sync(60)
    sound_update()
    if key_pressed("space"):
        sfx_varied(JUMP, 15)
```

| Function | Description |
|---|---|
| `sfx(s)` | play an effect; the same effect is not restarted within `SFX_GAP` (0.05 s) |
| `sfx_with(s, volume, pitch, pan)` | play an effect with its own volume (0 to 100), pitch (10 per semitone) and pan (-100 to 100) |
| `sfx_varied(s, spread)` | play an effect with a random pitch, up to `spread` either way |
| `sfx_at(s, x, y, z)` | play an effect from a point of the r3d scene: quieter with distance, panned to its side |
| `sfx_at_with(s, x, y, z, volume, pitch)` | `sfx_at` with its own volume and pitch |
| `loop_play(k, s, volume)` | loop `s` on loop channel `k` (0 is the music) |
| `loop_fade(k, volume, seconds)` | move loop `k` to `volume`; calling it again with the same volume changes nothing, so it can run every frame |
| `loop_stop(k)`, `loop_volume(k)` | silence loop `k`; its volume right now |
| `music_play(s, volume)` | loop `s` on channel 0 |
| `music_volume(volume)` | change the music volume while it plays |
| `music_stop()` | silence the music |
| `sound_volume(volume)` | master volume for effects and music, from 0 to 100 |
| `sound_fade(volume, seconds)` | move the master volume to `volume` over `seconds` |
| `sound_mute(on)` | 1 silences everything, 0 brings it back |
| `sound_master()` | the current master volume, 0 when muted |
| `sound_update()` | run fades and loop the music; call once per frame |

`SOUND_RANGE` (default 6) is the distance up to which `sfx_at` plays at full volume.
`SOUND_LOOPS` (default 1) is the number of loop channels; set it at the top of the program,
like `SOUND_CHANNELS`, to play ambience next to the music.
Scratch cannot stop a single sound, so `music_stop` mutes the music channel until the
track ends.

## r3d

`from r3d import *`. Right-handed, y up, the camera looks down -z. Front faces are
counter-clockwise.

```python
r3d_init(2000, 70)
cube = mesh_cube(1, 0xFF8844)
model = mat_new()
t = 0
while True:
    dt = frame_sync(60)
    camera(0, 1, 5, 0, -10)
    begin_frame()
    transform(model, 0, 0, 0, 0, t, 0, 1)
    draw_mesh(cube, model)
    end_frame()
    t += 60 * dt
```

**Setup**

| Function | Description |
|---|---|
| `r3d_init(max_faces, fov)` | set up for `max_faces` faces per frame, with a vertical field of view |
| `set_light(x, y, z, ambient)` | light coming from direction (x, y, z); ambient from 0 to 1 |
| `set_background(color)` | background color |
| `set_sky(zenith, horizon, ground)` | gradient sky that also tints the ambient light |
| `set_fog(density)` | fade to the horizon color with distance |
| `sky_color(dy)` | sky color for a direction with vertical component `dy` |
| `set_sun(size, color)` | draw a sun or moon disc of `size` pixels in the `set_light` direction; 0 hides it |
| `set_stars(count, brightness)` | scatter `count` stars over the sky; brightness from 0 (hidden) to 1 |
| `set_ground(y, color)` | endless flat ground at height `y`, drawn with the sky, lit and fogged; textured `draw_ground` faces fade into it; -1 removes it |
| `set_near(distance)` | near clipping distance (default 0.05) |
| `set_edges(color)` | outline textured faces, or -1 for none |
| `set_tex_quality(px)` | how far texture rows may overshoot slanted faces (default 1); lower is cleaner but slower |
| `set_tex_detail(px)` | smallest on-screen height of a texel row before a smaller mipmap is used (default 2); higher is faster |
| `set_tex_distance(far, fade)` | draw textured faces beyond `far` units flat with their average color; the texture fades out over the last `fade` units |

**Frame**

| Function | Description |
|---|---|
| `camera(x, y, z, yaw, pitch)` | place the camera; call once per frame |
| `begin_frame()` | start a frame |
| `draw_ground(mesh, model)` | queue a floor mesh, drawn before everything else |
| `draw_mesh(mesh, model)` | queue a mesh |
| `end_frame()` | clear the screen and draw the queued faces |
| `faces_drawn()` | faces drawn by the last frame |
| `draw_particle(x, y, z, size, color, alpha)` | queue a round dot of `size` world units, sorted with the faces and fogged; alpha from 0 to 1 |

**Matrices**

| Function | Description |
|---|---|
| `mat_new()` | new identity matrix |
| `mat_identity(m)` | reset to identity |
| `transform(m, tx, ty, tz, rx, ry, rz, scale)` | set position, rotation and uniform scale |
| `mat_mul(out, a, b)` | `out = a * b`; `out` must be a different matrix |

**Meshes**

| Function | Description |
|---|---|
| `mesh_cube(h, color)` | cube from -h to h |
| `mesh_box(hx, hy, hz, color)` | box from -hx to hx, -hy to hy and -hz to hz |
| `mesh_sphere(r, nu, nv, color)` | sphere with `nu` segments and `nv` rings |
| `mesh_torus(big, small, nu, nv, color1, color2)` | checkered torus around the y axis |
| `mesh_grid(n, size, color1, color2)` | flat checkerboard, n by n squares, from -size to size |
| `mesh_textured_cube(h, px, nx, py, ny, pz, nz)` | cube with one texture per face |
| `mesh_from_data(load(...))` | mesh from a loaded `.obj` |
| `mesh_new(nv, nt)` | empty mesh with `nv` vertices and `nt` triangles |
| `mesh_vertex(m, i, x, y, z)` | set vertex `i` |
| `mesh_tri(m, i, a, b, c, color)` | set triangle `i` |
| `mesh_quad(m, i, a, b, c, d, color)` | set triangles `i` and `i + 1` from a quad |
| `mesh_quads(m, n)` | make room for `n` textured quads |
| `mesh_tex_quad(m, i, a, b, c, d, texture)` | set textured quad `i`: bottom left, bottom right, top right, top left |

`Vec3` (`x`, `y`, `z`) and `Mesh` (`nv`, `nt`, `pos`, `tri`, `view`, `nq`, `quad`) are
structs you can read directly.

## raster

Software rasterizer: every pixel is textured with perspective and depth tested, then the
frame is drawn with the pen. Textures stay sharp at any distance and nothing shifts as the
camera moves. The cost grows with the number of pixels on screen, not with the scene.
It uses the `r3d` camera: `camera`, `mat_new` and `transform` work the same.

```python
from raster import *

FLOOR = load(Path("floor.png"), pixels=1, shades=16)     # lit by raster_light and raster_point
ROOM = load(Path("room.obj"), uv=1, zup=1)                # a mesh with texture coordinates
BAKED = load(Path("room.png"), pixels=1)                  # lighting baked into the texture

raster_init(70, 1)
floor = raster_grid(16, 16, 16, 16, 1)
model = mat_new()
while True:
    camera(0, 1.6, 6, 0, 0)
    raster_draw(floor, FLOOR, model)
    raster_draw(ROOM, BAKED, model)
    raster_present()
```

| Function | Description |
|---|---|
| `raster_init(fov, res)` | set up the buffers; vertical `fov` in degrees; `res` stage pixels per buffer pixel (1 full, 2 half) |
| `raster_draw(mesh, tex, model)` | draw a mesh with a `pixels=1` texture, placed by `model`; returns 0 when out of view |
| `raster_present()` | put the frame on the stage and start the next one |
| `raster_background(color)` | color where nothing is drawn |
| `raster_hq(on)` | pen width for TurboWarp's high quality pen; on by default with `tw_config(hq=True)` |
| `raster_sky(zenith, horizon, ground)` | a sky gradient instead, following the camera; it costs a few operations per row |
| `raster_backdrop(tex)` | a `pixels=1` texture behind everything, stretched over the screen and fixed to it; a smooth image costs a pen line per color change, so merge nearly equal neighbours |
| `raster_sun(x, y, z, size, color)` | a sun disc towards (x, y, z), `size` degrees wide, with a glow; needs `raster_sky` |
| `raster_clouds(cover, height, scale, wind_x, wind_z, color)` | clouds on a layer `height` above the camera, covering `cover` (0 to 1) of the sky, a map `scale` meters across, drifting with the wind in meters per second; needs `raster_sky` |
| `raster_dot(x, y, z, size, color, alpha)` | queue a round see-through dot, `size` wide in world units, for particles; hidden when the pixel at its center is nearer. Call before `raster_present` |
| `raster_dots()` | draw the queued dots far to near over the frame; call after `raster_present` |
| `raster_dot_count()` | dots queued this frame |
| `raster_near(d)` | near plane distance (default 0.05) |
| `raster_light(x, y, z, strength, ambient)` | sun towards (x, y, z), plus ambient light |
| `raster_point(i, x, y, z, radius, strength)` | point light `i` (0 to 3), fading to 0 at `radius`; strength 0 turns it off |
| `raster_detail(bias)` | mipmap bias: 0 is sharpest, 1 uses textures half as detailed for fewer pen lines |
| `raster_triangles()` | triangles filled this frame |
| `raster_runs()` | pen lines the last `raster_present` drew, the main cost of detailed textures |
| `raster_size()` | buffer pixels per frame |

Lighting only applies to textures loaded with `shades`. It is computed at the corners of
each triangle, so split big surfaces into cells (`raster_grid`) to light them smoothly.
Textures without `shades` show as they are, which suits lighting baked in Blender.

**Worlds**: a `.world` file holds a whole scene exported from Blender: chunks of
triangles, a texture per material, a baked lightmap, box colliders, zones (boxes that say
what the ground is made of and whether it is indoors), props (objects physics moves), a
terrain heightmap, a spawn point and the sun's direction. Its format is described in
`src/compiler/assets/world.py`.

| Function | Description |
|---|---|
| `raster_world(w)` | draw a world loaded with `load(Path("x.world"))`, nearest chunks first |
| `raster_world_chunks()` | chunks drawn in the last `raster_world` |
| `world_spawn(w)` | pointer to the spawn point: x, y, z, yaw |
| `world_colliders(w)`, `world_collider(w, i)` | box colliders, each `[x, y, z, hx, hy, hz]` |
| `world_height(w, x, z)` | terrain height, between the heightmap samples |
| `world_zone(w, x, y, z)` | the smallest zone holding a point, `[x y z hx hy hz surface indoor]`, or 0 |
| `world_surface(w, x, y, z)` | the ground there: `SURFACE_DIRT`, `SURFACE_STONE`, `SURFACE_WOOD`, `SURFACE_WATER`, `SURFACE_SNOW` or `SURFACE_GRASS` |
| `world_heightmap(w)` | the heightmap, for `phys_terrain` |
| `world_props(w)`, `world_prop(w, i)` | objects meant for physics, each `[chunk, mass, x, y, z, hx, hy, hz]` at its starting place |
| `world_prop_move(w, i, m)` | tell the world where prop `i` is, as a model matrix (from `phys_model`): its shadow in the lightmap and its own light follow it. Call before `raster_world` |
| `raster_world_prop(w, i, m)` | draw prop `i` placed by model matrix `m` |
| `world_light(w, x, y, z)` | lightmap shade of the highest upward surface at `(x, z)` below `y`, 0 being the brightest, or -1 |
| `world_indoor(w, x, y, z)` | 1 inside a zone marked indoors |
| `world_markers(w)`, `world_marker(w, i)` | places marked in Blender for effects, each `[kind, x, y, z, size]` with kind `MARKER_FIRE`, `MARKER_TORCH` or `MARKER_WATER` |

**Meshes**

| Function | Description |
|---|---|
| `raster_grid(w, d, nx, nz, tile)` | flat grid facing up, `nx` by `nz` cells; the texture repeats `tile` times per unit |
| `raster_box(hx, hy, hz, tile)` | box with half sizes; `tile` 0 puts the whole texture on each face |
| `raster_mesh_new(nv, nt)` | empty mesh |
| `raster_vertex(m, i, x, y, z)` | set vertex `i` |
| `raster_triangle(m, i, a, b, c, u0, t0, u1, t1, u2, t2)` | set triangle `i`, counter-clockwise from the front; `u`, `t` from 0 to 1, `t` from the top |
| `raster_quad(m, i, a, b, c, d, us, ts)` | triangles `i` and `i + 1`; the texture repeats `us` by `ts` times |
| `raster_bounds(m)` | compute the bounding sphere once the vertices are set |

**Bone animation**: a `.skin` file holds the bone weights of a `uv=1` mesh and a `.anim`
file a bone animation, both exported from Blender (the formats are in
`src/compiler/assets/skin.py`). Every frame, set the pose, then move each mesh to it:

```python
BODY = load(Path("body.obj"), uv=1)
BODY_SKIN = load(Path("body.skin"))
IDLE = load(Path("idle.anim"))

raster_pose(IDLE, t)
raster_skin(BODY, BODY_SKIN)
raster_draw(BODY, BODY_TEX, model)
```

| Function | Description |
|---|---|
| `raster_pose(anim, t)` | pose the bones as `anim` at `t` seconds, looping, blending the two nearest frames |
| `raster_pose_mix(anim, t, w)` | blend `anim` at `t` seconds into the pose by `w` (0 keeps it, 1 replaces it), for cross-fades; call after `raster_pose` |
| `raster_skin(m, skin)` | move the vertices of mesh `m` to the current pose, and update its bounds |
| `raster_anim_length(anim)` | length of an animation in seconds |

## rt

`from rt import *`. Includes `r3d`. One scene can be drawn three ways:

* **Rasterized** with `rt_draw`: real time, flat shaded.
* **Sharp mode** with `ray_render`: a deterministic ray tracer at full stage resolution.
  Sharp, noise free, with mirrors, glass, soft shadows and a reflective floor. It
  finishes in one pass, but light does not bounce between matte surfaces.
* **Path tracing** with `path_trace`: physically based, so light bounces everywhere
  (color bleeding, soft light from emissive objects), but it starts noisy and converges
  over many passes, at a lower resolution.

```python
r3d_init(3000, 40)
set_sky(0x6E9BD8, 0xC9D8EA, 0x4A4540)
rt_init(32)
scene_floor(0, 0xCCCCC7, 0x383B42)
ball = scene_sphere(0, 1, 0, 1, material(0xF2F2F2, METAL, 0, 0), "mirror")
lens = scene_sphere(1.5, 0.5, 1, 0.5, material(0xF4FAFF, GLASS, 0, 0), "glass")
ray_init()
while True:
    camera(0, 1.5, 6, 0, -8)
    if moving:
        begin_frame()
        rt_draw()
        end_frame()
        ray_reset()
    else:
        ray_render(0.75 / 60)
```

**Scene**

| Function | Description |
|---|---|
| `rt_init(max_objects)` | set up the scene |
| `material(color, kind, rough, emission)` | new material; `kind` is `DIFFUSE`, `METAL`, `GLOSSY`, `LIGHT` or `GLASS` (clear, refracting, tinted by `color`) |
| `scene_sphere(x, y, z, r, material, name)` | add a sphere |
| `scene_mesh(mesh, model, material, own_colors, name)` | add a mesh; `own_colors` 1 keeps the triangle colors |
| `scene_moved(obj)` | update a mesh object after changing its matrix |
| `scene_floor(y, color1, color2)` | infinite checkerboard floor |
| `rt_sun(power, softness)` | sun strength and shadow softness for the path tracer |
| `rt_draw()` | rasterize the scene, between `begin_frame` and `end_frame` |

**Rays**

| Function | Description |
|---|---|
| `ray_cast(ox, oy, oz, dx, dy, dz)` | distance to the closest hit, or `inf`; the direction must have length 1 |
| `camera_ray(sx, sy)` | ray through a stage point, stored in `ray_ox`, `ray_oy`, `ray_oz`, `ray_dx`, `ray_dy`, `ray_dz` |
| `pick(sx, sy)` | object under a stage point, or `None` |

After `ray_cast`: `hit_t` (distance), `hit_obj` (object or `None`), `hit_floor` (1 if
the floor was hit), `hit_nx`, `hit_ny`, `hit_nz` (normal), `hit_r`, `hit_g`, `hit_b`
(color from 0 to 1). Objects have a `name` field.

**Sharp mode**

| Function | Description |
|---|---|
| `ray_init()` | set up the image buffer for the stage; call after `r3d_init` and `rt_init` |
| `ray_render(seconds)` | work on the image for about `seconds`, then return |
| `ray_reset()` | restart after the camera or scene changed |
| `ray_done()` | 1 once the image is finished |
| `ray_progress()` | how far the image is, from 0 to 1 |
| `ray_settings(bounces, antialias)` | mirror and glass bounces per ray (default 6); antialias 1 (default) smooths edges at the end |
| `ray_traced()` | rays traced since the last reset |

The exposure set by `pt_settings` and the sun strength set by `rt_sun` apply to both
modes. Metal roughness is ignored in sharp mode: metals are perfect mirrors.

**Path tracer**

| Function | Description |
|---|---|
| `pt_init(px)` | set up the image; one traced pixel covers px by px stage pixels; px is raised if the image would not fit Scratch's 200,000 item lists (on a 640 by 360 stage, px is at least 2) |
| `path_trace(seconds)` | refine the image for about `seconds`, then return |
| `pt_reset()` | restart after the camera or scene changed |
| `pt_settings(exposure, bounces)` | exposure (default 0.6) and light bounces (default 4) |
| `pt_lens(aperture, focus_distance)` | depth of field; aperture 0 turns it off |
| `pt_passes()` | samples per pixel so far |

## phys

`from phys import *`. Spheres and boxes with gravity, bounce, friction, a ground plane and
a terrain heightmap. Bodies turn: boxes tip over and tumble, spheres roll. Bodies that
stop moving fall asleep and cost almost nothing until something touches them.

```python
phys_init(32)
ball = phys_sphere(0, 3, 0, 0.5, 2)             # x, y, z, radius, mass
crate = phys_box(2, 0.5, 0, 0.5, 0.5, 0.5, 8)   # x, y, z, half sizes, mass
wall = phys_box(0, 1, -5, 6, 1, 0.25, 0)       # mass 0: static
player = phys_box(0, 0.9, 4, 0.3, 0.9, 0.3, 80)
phys_material(player, 0, 0)                    # no bounce, no friction
phys_lock_rotation(player)                     # stays upright
t = 0
while t < 5:
    dt = frame_sync(60)
    phys_set_velocity(player, 0, player.vy, -2)  # walk; walls stop it, crates get pushed
    phys_step(dt)
    t += dt
```

**World**

| Function | Description |
|---|---|
| `phys_init(max_bodies)` | set up the world, with a ground plane at y = 0 |
| `phys_step(dt)` | advance by `dt` seconds; frames longer than 1/20 s run in slow motion |
| `phys_gravity(g)` | vertical acceleration (default -9.8) |
| `phys_ground(on, y)` | turn the ground plane on or off, at height `y` |
| `phys_terrain(hm)` | collide with a heightmap `[x0, z0, step, n, n * n heights]`, such as `world_heightmap(w)`; 0 turns it off |
| `phys_water(x0, z0, x1, z1, level, buoyancy, drag)` | water up to `level` in that rectangle; buoyancy 1 is neutral, 2 floats half submerged |

**Bodies**

| Function | Description |
|---|---|
| `phys_sphere(x, y, z, r, mass)` | add a sphere; mass 0 makes it static |
| `phys_box(x, y, z, hx, hy, hz, mass)` | add a box with half sizes `hx`, `hy`, `hz`; mass 0 makes it static |
| `phys_material(b, bounce, friction)` | bounce from 0 to 1, friction from 0 to about 1; a contact uses the lower values of its two bodies |
| `phys_push(b, ix, iy, iz)` | apply an impulse (velocity changes by impulse / mass) |
| `phys_push_at(b, ix, iy, iz, px, py, pz)` | apply an impulse at a point; off center it also spins the body |
| `phys_set_velocity(b, vx, vy, vz)` | set the velocity |
| `phys_set_spin(b, wx, wy, wz)` | set the spin, in degrees per second around each axis |
| `phys_set_rotation(b, ax, ay, az, angle)` | turn a body to `angle` degrees around the unit axis `(ax, ay, az)`, from upright |
| `phys_lock_rotation(b)` | keep a body upright, for players and characters |
| `phys_move(b, x, y, z)` | teleport |
| `phys_wake(b)` | wake a sleeping body |
| `phys_count()`, `phys_body(i)` | the bodies, in the order they were added |
| `phys_awake()` | number of moving bodies |

A `Body` has fields you can read: `x`, `y`, `z`, `vx`, `vy`, `vz`, `hx`, `hy`, `hz`, `asleep`,
`on_ground` (1 if something held it up during the last step), `in_water` (submerged
fraction), the spin `wx`, `wy`, `wz` in radians per second, the rotation matrix `r0` to `r8`
(rows first: its columns are the body's own axes) and `tag`, which is free for the
program. Setting `skip_ground` to 1 lets a body through the ground plane and the terrain,
for players that follow the ground themselves.

**Queries**

| Function | Description |
|---|---|
| `phys_raycast(ox, oy, oz, dx, dy, dz, max_dist, skip)` | first body along a ray with a unit direction, ignoring `skip` (or `None`); sets `phys_hit_t` and `phys_hit_nx`, `phys_hit_ny`, `phys_hit_nz` |
| `phys_event_count()`, `phys_event(i)` | impacts of the last step; `phys_event(i)` points to `[x, y, z, speed, a, b]`, the two bodies, `a` being 0 for the ground and the terrain |
| `phys_event_speed(speed)` | impacts faster than this are recorded (default 2.5 units per second) |
| `phys_model(b, m)` | set matrix `m` to draw a mesh on body `b`, turned with it: a radius 1 mesh for spheres (scaled), `mesh_box(hx, hy, hz, ...)` for boxes |

## fx

`from fx import *`. Includes `r3d`. Particles are queued as faces, so count them in
`r3d_init`.

```python
r3d_init(1200, 70)
fx_init(200, 4)
fx_emitter(FIRE, 0, 0.1, 0, 30, 0.3)            # kind, x, y, z, per second, radius
fx_emitter(SMOKE, 0, 1, 0, 5, 0.2)
pond = water_init(-4, -4, 4, 10, 0.2, 0x1F5F8C)
model = mat_new()
while True:
    dt = frame_sync(60)
    fx_update(dt)
    camera(0, 1.6, 6, 0, -10)
    water_update(dt)
    begin_frame()
    draw_mesh(pond, model)
    fx_draw()
    end_frame()
```

**Particles**

| Function | Description |
|---|---|
| `fx_init(max_particles, max_emitters)` | set up the pools; when full, new particles replace the oldest |
| `fx_emitter(kind, x, y, z, rate, radius)` | add an emitter of `FIRE`, `SMOKE`, `SPARK`, `DROP` (a fountain) or `DUST`; returns an `Emitter` with `x`, `y`, `z`, `rate` and `on` fields |
| `fx_spawn(kind, x, y, z, vx, vy, vz)` | add one particle |
| `fx_burst(kind, x, y, z, count, speed)` | `count` particles flying out, mostly upwards |
| `fx_update(dt)` | spawn from the emitters and move the particles |
| `fx_draw()` | queue the particles, between `begin_frame` and `end_frame` |
| `fx_emitter_size(e, size)` | scale an emitter's particles and their speed: 0.3 turns a campfire into a torch |
| `fx_capacity()`, `fx_particle(i)` | for other renderers: `fx_particle(i)` is 1 when particle `i` is alive and sets `fx_px`, `fx_py`, `fx_pz`, `fx_psize`, `fx_pcolor` and `fx_palpha`, for instance for `raster_dot` |
| `fx_count()` | live particles |
| `fx_wind(x, z)` | wind for fire and smoke (default 0.3, 0) |
| `fx_floor(y)` | height where falling particles stop (default 0) |

**Water**

| Function | Description |
|---|---|
| `water_init(x0, z0, size, n, level, color)` | a square of water from (x0, z0), `n` cells per side, `color` when seen from above; returns its mesh, drawn with `draw_mesh` and an identity matrix |
| `water_sim(x0, z0, size, n, level)` | the wave simulation alone, without a mesh, for drawing the surface another way from `water_height` |
| `water_update(dt)` | run the wave simulation and shade the surface for the camera: call it after `camera` |
| `water_drop(x, z, strength)` | start waves at (x, z): 0.02 is a raindrop, 0.15 a stone; `DROP` particles do it when they land |
| `water_height(x, z)` | surface height |

## sys

Read-only system information. Sizes are in words, one list item each.

```python
from sys import *

draw_text(f"heap: {heap_used()} / {heap_capacity()}", -220, 150, 12, 0xFFFFFF)
```

| Function | Description |
|---|---|
| `heap_used()` | words in use, static data and freed blocks included |
| `heap_capacity()` | words the heap can hold |
| `heap_left()` | words that can still be allocated past the end of the heap |
| `heap_banks()` | lists the heap is split over |
| `bank_size()` | words one bank holds |
| `bank_used(b)` | words in use in bank `b` |
| `rom_size()` | words of static data: the null word, `static()` and `load()` results |
| `heap_dynamic()` | words allocated at run time |
| `free_blocks()` | freed blocks waiting to be reused |
| `free_words()` | words held by freed blocks, size words included |
| `stack_depth()` | words on the `push`/`pop` and `@recursive` stack |
| `sound_channels()` | sounds that can play at the same time |
