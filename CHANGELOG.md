# Changelog

Versions follow `MAJOR.MINOR.PATCH`. The number lives in `src/compiler/version.py` and is
written into every compiled project.

## 0.4.0

* `gui` library: menus and HUDs from `.ui` layout files, with panels, labels, buttons,
  bars, sliders and toggles, anchors, column layouts and themes.
* `ui_id(UI, "id")` resolves element ids at compile time.
* `examples/gui_demo.py`, a bubble popping game with a menu, options and a HUD.
* `set_volume`, `set_pitch` and `set_pan` only run when the value changes. The Scratch
  blocks wait a frame, which made frames that set them flicker, or stay blank in turbo mode.

## 0.3.0

* `raster` library: a pixel rasterizer with perspective-correct textures, a depth buffer,
  mipmaps, a sun, ambient and point lights through shade copies, and baked lighting.
* `load(png, pixels=1, shades=n, mips=0)` and `load(obj, uv=1, zup=1, scale=s)`.
* `examples/raster_hall.py`, a torch-lit hall with collisions and crates you can push,
  kick and stack, using new 64 and 128 px textures from `src/tools/gen_textures.py`.
* `raster_detail(bias)` and `raster_runs()` to trade texture sharpness for pen lines.

## 0.2.0

* `alloc` stops the project with an `error` message when the heap is full, instead of
  corrupting memory.
* `--heap-banks N` splits the heap over several lists for more than 200,000 words.
* `sys` library: heap usage, static data size, free lists, stack depth.
* `panic(msg)` built-in.
* Compiled projects carry a build note on the stage: version, build time and stats.
* `--version` and `--no-note` options.

## 0.1.0

* First upload: compiler, 3D renderer, ray tracing, physics, effects, text, textures,
  sound, input and TurboWarp support.
