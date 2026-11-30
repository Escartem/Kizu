# Changelog

Versions follow `MAJOR.MINOR.PATCH`. The number lives in `src/compiler/version.py` and is
written into every compiled project.

## 0.6.0

* Bone animations: `.skin` (bone weights of a `uv=1` mesh) and `.anim` (a matrix per bone
  per frame) files, kept in the `_anim` list. `raster_pose` and `raster_skin` move a mesh
  to a pose, blending between frames, and `raster_pose_mix` cross-fades two animations.
* `array(n)` with a constant `n` over 200,000 items works: the project file makes the list,
  since adding items stops at the list limit. The raster buffers use it, so stages over
  200,000 pixels (such as 960 by 720) render whole instead of only their bottom rows.
* `raster_backdrop(tex)`: an image behind everything, fixed to the screen, such as a
  gradient with a glow and a vignette. It is copied once, then costs a list read per pixel.

## 0.5.0

* Worlds: `load(Path("x.world"))` loads a scene exported from Blender with its textures
  and a baked lightmap; `raster_world` draws it with chunk culling, nearest first.
* `raster_sky(zenith, horizon, ground)`: a sky gradient for the pixels nothing covers.
* `raster_hq(on)` and the `TW_HQ` constant: the high quality pen gets wider lines, which
  stops old pixels showing between runs.
* Near plane clipping cuts shared edges the same way for both triangles, so no cracks.
* `world_height`, `world_colliders`, `world_spawn` for walking around a world, and zones:
  `world_surface` and `world_indoor` say what the ground is and whether a point is inside.
* World props: objects physics moves, each with its weight, drawn with `raster_world_prop`.
* Physics: friction between two bodies pushed them along instead of holding them back, so
  boxes resting on static boxes sped up forever. The ground plane was not affected.
* Physics: bodies turn. Boxes tip over and tumble and spheres roll, with contact points
  from face clipping, so boxes rest flat and stacks hold. `phys_push_at`, `phys_set_spin`,
  `phys_set_rotation`, `phys_lock_rotation` for players, and `phys_model` turns the mesh.
* Physics: `phys_terrain` collides with a heightmap, such as `world_heightmap(w)`, and
  `skip_ground` lets a body through the ground and the terrain.
* Worlds: props cast their shadows into the lightmap where they are, with
  `world_prop_move`, and take the light of the ground under them, read without the
  other props' shadows. The compiler finds the
  surfaces facing up that receive them. `raster_world_prop` takes a model matrix, and
  `world_light` reads the light of the ground at a point.
* Sky: `raster_sun` and `raster_clouds` add a sun and drifting clouds to `raster_sky`,
  worked out per pixel where nothing is drawn.
* `raster_dot` and `raster_dots`: see-through dots over the frame for particles, hidden
  behind nearer surfaces. `fx_particle` reads particles out for them, `fx_emitter_size`
  scales an emitter, and `water_sim` runs the waves without an r3d mesh.
* Worlds: markers, places Blender marks for effects (`world_markers`, `world_marker`).
* Physics events name the two bodies, and `phys_event_speed` sets the speed they start at.
  `sfx_at_with` plays a positional sound with its own volume and pitch.
* MP3 lengths are exact: every frame is counted and the encoder's padding is taken off.
* Sound loops: `SOUND_LOOPS` channels for music and ambience, with `loop_play`, `loop_fade`
  and `loop_stop`.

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
