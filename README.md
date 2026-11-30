# Kizu

> Pushing Scratch to its limits~

Kizu compiles Python code into Scratch 3 projects (`.sb3`). It comes with libraries for
3D rendering, text, textures, sound and input, so you can build games and demos in Python
and run them in Scratch or TurboWarp.

## Examples

#### Raytracing and materials effects
<img src="https://bin.escartem.moe/2026/11/28/6eh68Z54XKyLUk2f.gif" width="500"/>

#### Free roaming with skyboxes, day/night cycle, streamed textures and objects
<img src="https://bin.escartem.moe/2026/11/28/WYE2KcfxnuUQ06Vf.gif" width="500"/>

#### Physics simulation
<img src="https://bin.escartem.moe/2026/11/28/gFvvKhyWzfRM3g0I.gif" width="500"/>

The sources of these demos, and smaller ones, are in [`examples/`](examples).

## Quick start

You only need Python 3 (tested with 3.11). There is nothing to install.

Write a program:

```python
from gfx import *

angle = 0
while True:
    dt = frame_sync(30)
    pen_clear()
    fill_triangle(150 * cos(angle), 150 * sin(angle),
                  150 * cos(angle + 120), 150 * sin(angle + 120),
                  150 * cos(angle + 240), 150 * sin(angle + 240), 0x44DD88)
    angle += 90 * dt
```

Compile it, then open the `.sb3` in Scratch or [TurboWarp](https://turbowarp.org):

```
python kizu.py examples/spin.py -o spin.sb3
```

| Option | Effect |
|---|---|
| `-o FILE` | output file (default: the source name with `.sb3`) |
| `--names` | keep the original variable and block names instead of reducing them |
| `--json` | write the `project.json` |
| `--keep-vars` | keep unused globals |
| `--no-opt` | skip the dead code cleanup |
| `--no-note` | leave out the build note on the stage (version, build time, stats) |
| `--version` | print the Kizu version |
| `--heap-banks N` | split memory over `N` lists for `N` times 200,000 words; each memory access gets slower |
| `--debug py,pseudo,assets` or `--debug all` | write debug views next to the output |

**Avoid opening compiled projects in the Scratch or TurboWarp editor.** They hold
thousands of blocks, and the editor slows to a crawl showing them. Run them in the
player instead (the TurboWarp player page, or a packaged project).

## Features

* **3D rendering**: meshes, a camera, lighting, sky and fog, textured faces, Wavefront `.obj` models
* **Pixel rendering**: perspective-correct textures with a depth buffer, mipmaps, smooth point lights, and whole worlds from Blender with baked lightmaps
* **Ray tracing**: a sharp, noise-free mode and a path tracer for the same scene, with glass, mirrors and picking of objects under the mouse
* **Physics**: falling, bouncing, tumbling and stacking spheres and boxes, terrain, a first person player that collides, floating in water
* **Effects**: fire, smoke, sparks, dust and water drops as particles, and a rippling water surface
* **Text** with stroke fonts (`.jhf`) or TrueType fonts (`.ttf`)
* **Textures** from `.png` files
* **Sound** from `.wav` and `.mp3` files or made with `synth`, on separate channels, with looping music, fades and positional effects
* **Input**: keyboard and mouse, with pressed and released events
* **Menus and HUDs** from simple `.ui` layout files: buttons, sliders, toggles, bars and labels
* **Memory**: structs, pointers, arrays and dictionaries, with more than 200,000 words using heap banks
* **TurboWarp support**: custom stage size, 60 fps, high quality pen, fencing off

## Writing code

Kizu reads a subset of Python. Most everyday code works as you would expect:

```python
from r3d import *                       # libraries are imported like Python modules

SPEED = 90                              # ALL_CAPS constants are folded into the code
scores = array(10)                      # arrays are 0-indexed
names = {}                              # dictionaries work too

class Ball:                             # a class is a struct stored in memory
    x: float
    y: float
    def move(self, dx):
        self.x += dx

def total():
    t = 0
    for s in scores:
        t += s
    return t

b = Ball(0, 0)
b.move(SPEED)
label = f"total: {total()}"
```

Things to know:

* Trigonometry uses degrees, like Scratch.
* `return` can be early in `if` branches, but not inside loops. There is no `break` or `continue`.
* `and` and `or` always evaluate both sides.
* Arrays and dictionaries must be declared at the top level of a file.
* Functions are not re-entrant unless marked `@recursive`.
* Functions run without screen refresh. Mark a function `@nowarp` if it needs to wait.
* Scratch compares text without case, so the dictionary keys `"A"` and `"a"` are the same.
* Memory holds 200,000 words. `--heap-banks N` raises that to `N` times 200,000, and
  `alloc` stops the project with an `error` message when it runs out.

[API.md](API.md) lists every function. [TECHNICAL.md](TECHNICAL.md) explains how the
compiler and the renderers work.

## Libraries

| Import | What it does |
|---|---|
| `gfx` | 2D drawing: lines, filled triangles, background, stage size, frame pacing |
| `r3d` | 3D renderer: meshes, camera, lights, sky, fog, textures |
| `raster` | pixel rasterizer: sharp perspective textures, depth buffer, point lights, baked lighting, a sky with sun and clouds, particle dots, screen backdrops, bone animations |
| `rt` | ray casting, picking, sharp ray tracing and path tracing on top of `r3d` |
| `phys` | rigid body physics: spheres and boxes that tip over and roll, terrain, a player body, water, raycasts |
| `fx` | particles (fire, smoke, sparks, drops, dust) and a water surface, drawn with `r3d` |
| `text` | text with stroke or TrueType fonts |
| `input` | keyboard and mouse with pressed and released events |
| `gui` | menus and HUDs from `.ui` files: panels, labels, buttons, bars, sliders, toggles |
| `sound` | effects and music on separate channels, master volume, fades, positional sound |
| `sys` | read-only system values: heap usage, static data size, free lists, stack depth |

The libraries are written in the same Python subset, in `src/lib/`. Only the functions
your program calls end up in the project.

## Assets

Files are loaded at compile time with `load` and a `Path`, relative to the source file:

```python
ASSETS = Path("assets")
CRATE = load(ASSETS / "tex" / "crate.png")
JUMP = load(ASSETS / "sfx" / "jump.wav")
TITLE = load(LIB / "fonts" / "DejaVuSans-Bold.ttf", colors=[0xFFFFFF])
GEM = load(ASSETS / "gem.obj", color=0x2ECC71, fit=0.7)
BRICKS = load(ASSETS / "tex" / "bricks.png", pixels=1, shades=16)   # for raster
ROOM = load(ASSETS / "room.obj", uv=1, zup=1)                       # for raster
WALK = load(ASSETS / "walk.anim")                                   # bones, for raster
```

`LIB` points to the bundled `src/lib` folder.

## TurboWarp

`tw_config` tells the compiler which TurboWarp settings the project is made for, and
stores them in the project:

```python
tw_config(framerate=60, hq=True, width=640, height=360)
```

Other options are `turbo`, `interpolation`, `fencing`, `max_clones` and `misc_limits`.

In the main loop, call `dt = frame_sync(60)` once per frame. It keeps the same speed in
Scratch, TurboWarp and turbo mode, and returns the frame time to animate with.

## Credits

* Hershey Simplex Roman font by Dr. A. V. Hershey (public domain), `.jhf` conversion by James Hurt
* DejaVu Sans Bold font (Bitstream Vera license, see `src/lib/fonts/LICENSE_DEJAVU.txt`)
* [scratch-vm](https://github.com/scratchfoundation/scratch-vm), used to run the tests
* `examples/assets/tex64` and `tex128` are generated by `src/tools/gen_textures.py`

The fonts keep their own licenses.

## Contributing

Everyone is welcome to contribute: open an issue or a pull request on
[GitHub](https://github.com/Escartem/Kizu). Before sending code, run the tests and
follow the checklist at the end of [TECHNICAL.md](TECHNICAL.md).

## License

Kizu is licensed under [CC BY-NC 4.0](LICENSE): you can use, share and modify it for
non-commercial purposes, as long as you give credit. This also covers projects made with
Kizu, since they contain its libraries.

If you use Kizu, in a project or in your own work, credit it with a link to
[github.com/Escartem/Kizu](https://github.com/Escartem/Kizu).
