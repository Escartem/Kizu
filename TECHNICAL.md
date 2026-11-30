# Technical details

How Kizu turns Python into a Scratch project, and how its libraries draw with the pen.
For the list of functions, see [API.md](API.md).

## Pipeline

```mermaid
---
config:
  theme: redux-color
  look: neo
  layout: dagre
---
flowchart LR
  subgraph Input
    SRC[Your code]
    LIB[Libraries]
    ASSETS[Your assets]
  end

  subgraph Frontend
    LOAD[Load modules]
    FOLD[Fold constants]
    TYPES[Resolve types]
  end

  subgraph Codegen
    EMIT[Emit blocks]
    ASSET[Load assets]
  end

  subgraph Backend
    OPT[Remove dead code]
    WRITE[Write project]
  end

  SRC --> LOAD
  LIB --> LOAD
  LOAD --> FOLD --> TYPES --> EMIT
  ASSETS --> ASSET
  ASSET -->|static data, costumes, sounds| EMIT
  EMIT --> OPT --> WRITE --> SB3[.sb3 file]
```

1. **Load**: the entry file and everything it imports are parsed with Python's `ast`
   module. Imports are looked up next to the importing file, then in `src/lib`.
2. **Fold**: `ALL_CAPS` names assigned once with a constant become compile-time constants.
   `if CONST:` keeps only the branch taken, so unused library code is never compiled.
3. **Types**: struct, string and list types are inferred from constructors and annotations.
4. **Emit**: the main code becomes the green flag script. Functions become custom blocks,
   compiled only when something calls them.
5. **Load assets**: each `load(...)` turns a file into static data, costumes or sounds.
6. **Clean up**: variables and lists that are written but never read are removed with
   their writes, and empty `if` and `repeat` blocks go away.
7. **Write**: blocks, costumes and sounds are zipped into the `.sb3`. Names are shortened
   unless `--names` is given. A comment on the stage records the Kizu version, the build
   time, the source file and the project stats, unless `--no-note` is given.

## How Python maps to Scratch

| Python | Scratch |
|---|---|
| top-level code | the green flag script, globals reset to 0 at start |
| `NAME = 3` (ALL_CAPS, assigned once) | the value, inlined |
| `def f(a, b)` | a custom block; `return x` sets the variable `f.ret` |
| local variables | variables named `f.name` |
| `if`, `while`, `while True`, `for i in range(...)` | `if`, `repeat until`, `forever`, `repeat` |
| `for x in arr`, `for k, v in d.items()` | a loop over the list index |
| `array(n)`, `array([1, 2])` | a list, indexed from 0 in the source |
| `{}`, `dict()` | two lists, one for keys and one for values |
| `@recursive` | locals and temps saved on a `_stack` list around calls |
| `@nowarp` | a custom block with screen refresh; other blocks run without it |
| `x ** 2`, `x ** 0.5`, `x ** k` | `x * x`, square root, `e ^ (k * ln x)` |
| `a // b`, `a % b` | `floor(a / b)`, Scratch `mod` (same sign rule as Python) |
| `is`, `is not` | `=`, `not =` |
| `a, b = b, a` | assignment through temporary variables |
| `x * (x > 0)` | booleans count as 0 or 1, a branchless `max(x, 0)` |
| `inf` | `Infinity`, since Scratch reads the text `inf` as a string |

Nested calls such as `f(g(1)) + h(2)` are split into separate calls that store their
results in temporary variables. Early `return` statements in `if` branches are rewritten
so each branch ends with its return.

## Memory

Everything that is not a plain variable lives in `mem`, Scratch lists used as linear
memory. A pointer is a 0-based index into it, and 0 is null.

```
mem[0]            null word
static data       baked into the project, rebuilt at each green flag
heap              grows at the end
```

* **Static data**: `static([...])` and every `load(...)` result live at fixed addresses,
  so their pointers are constants.
* **alloc(n)**: each block has a size word just before it. Freed blocks go on a free list
  per size, so allocating and freeing same-sized objects is O(1) and reuses memory.
* **heap_mark / heap_release**: free everything allocated after a mark in one go.
* **Structs**: one word per field, in declaration order. `p.x` reads `mem[p + offset]`.
  `Struct.array(n)` is one block of `n * size` words, and `pts[i]` is an address.

* **Overflow**: `alloc` checks the size first and calls `panic`, which shows the message in
  an `error` monitor and stops the project. Without it, adding to a full list does
  nothing and later blocks would overlap.

### Heap banks

Scratch lists stop growing at 200,000 items, so one list caps the heap at 200,000 words.
`--heap-banks N` splits it over N lists: `mem`, `_mem1`, `_mem2`... Word `a` lives in
bank `a // 200000`. A block can only name a fixed list, so every access reaches all
banks and relies on two Scratch rules:

* `item i of list` gives an empty string when `i` is out of range, and the empty string
  counts as 0. A read is the sum of `item a + 1 - k * 200000` of each bank `k`: one
  term is the word, the others are 0. Text fields are joined instead of added.
* `replace item i` does nothing when `i` is out of range, so a write goes to every bank.

Constant addresses, like static data, go straight to their bank. `alloc` appends to
the first bank that is not full, and the static data is split into one `_rom` list per
bank. With one bank the code is the same as before.

Each access costs one lookup per bank. The physics demo in scratch-vm runs at 5.5 fps
with 1 bank, 3.3 with 2 and 1.6 with 4.

Only the prelude and the compiler touch the lists. With more than one bank, `mem` is
not a name programs can use; the `sys` library reads the sizes.

## Assets

`load(Path(...))` picks a reader from the file extension. The word before the returned
pointer holds the asset kind, so libraries can check what they receive.

| Extension | Kind | Data |
|---|---|---|
| `.obj` | `ASSET_MESH` | `[nv, nt, x y z per vertex, a b c color per triangle]` |
| `.jhf` | `ASSET_STROKE_FONT` | glyph polylines |
| `.ttf` | `ASSET_VECTOR_FONT` | one SVG costume per character and color, plus metrics |
| `.png` | `ASSET_TEXTURE` | row strip costumes, plus a descriptor |
| `.png`, `pixels=1` | `ASSET_PIXELS` | `[w, h, shades, levels, first texel, width, height per level]`, texels in `_texels` |
| `.ui` | `ASSET_UI` | `[count, mouse state, one UiEl record per element]`, texts in `_ui_text` |
| `.world` | `ASSET_WORLD` | header, material and chunk pointers, chunks, props, colliders, zones, heightmap (see `src/compiler/assets/world.py`); its textures and lightmap are loaded as separate assets |
| `.obj`, `uv=1` | `ASSET_UV_MESH` | `[nv, nt, center, radius, x y z per vertex, a b c u0 t0 u1 t1 u2 t2 wrap per triangle]` |
| `.wav`, `.mp3` | `ASSET_SOUND` | `[sound number, length in seconds]` |
| `.skin` | `ASSET_SKIN` | `[vertices, bones, first number]`, in `_anim` per vertex: rest x y z, n, then n pairs (bone * 12, weight) |
| `.anim` | `ASSET_ANIM` | `[frames, bones, fps, first number]`, in `_anim` per frame a 3x4 matrix per bone |

All readers use only the Python standard library. WAV files can be PCM, IMA ADPCM or
float. TrueType fonts must use `glyf` outlines; CFF-based OpenType is not supported.

## Filling triangles

The pen has no fill, so `fill_triangle` builds one out of thick strokes. A pen stroke of
width `w` covers every point within `w / 2` of its segment. With `I` the incenter and `r`
the inradius:

1. A dot of size `2r` at `I` covers the inscribed circle.
2. The triangle shrunk towards `I` is outlined with a thick pen. The band it covers
   reaches the real edges and leaves only the corner tips.
3. Step 2 repeats with a thinner pen each time, until the pen is below 1 px.
4. If the last ring leaves corner tips too wide, one more 1 px ring closes them.
5. A 1 px outline of the real triangle finishes the edges.

This takes a number of strokes that grows with the log of the size instead of one per
pixel row. On the 16-triangle test, it uses 243 strokes instead of about 1300 for a
scanline fill, with no interior pixel under 90% coverage.

## 3D renderer

Each frame, `draw_mesh` transforms the vertices into view space, removes back faces and
faces outside the view, and lights the rest. `end_frame` then sorts and draws them.

* **Sorting**: faces go into 1024 depth buckets (an ordering table, as on the PlayStation),
  then buckets are drawn far to near. Sorting cost grows linearly with the face count.
  Faces sort by their center, so a large face next to a small object can sort the wrong
  way: split walls and other big faces into tiles about the size of nearby objects.
* **Ground**: `draw_ground` faces are drawn before all others, so a large floor triangle
  never covers small objects standing on it.
* **Clipping**: only faces that cross the near plane or a guard band about 800 px around
  the stage are clipped (Sutherland-Hodgman). The pen costume is large, so the pen can
  reach the whole guard band.
* **Lighting**: flat shading with one directional light. With `set_sky`, ambient light
  takes the sky color in the direction the face points to. `set_fog` fades faces to the
  horizon color with distance. The sky is drawn as 4 px bands, each colored by the view
  direction through it. `set_ground` adds an endless ground to those bands: each band
  below the horizon gets the exact fog for its distance, so it shows no grid. `set_sun`
  and `set_stars` are drawn over the sky and under the ground, before any face. With an ambient of 1, faces are lit by the sky colors
  only, which gives dark nights without a separate light strength.
* **Field of view**: the fov is vertical, so a wider stage shows more of the scene.

## Textures

A stamp can only move, rotate and uniformly scale a costume, so a projected face, which
needs shearing and stretching, cannot be one stamp. A single row of texels has no
vertical detail though, so a stamp can place it exactly from a direction, a length and
a thickness.

At compile time, each texture is cut into rows one texel tall. Each row exists in several
thickness variants (length divided by 1, 2, 4, ...) on a square canvas, which keeps
Scratch's size limits happy. Bitmaps are drawn without smoothing, so texels stay sharp.
The same is done for mipmaps: copies of the texture at half, quarter, ... size, and for
the full size rows cut in 2 and 4 pieces (skipped with `load(..., split=0)`). All of it
is done twice, for the rows and for the columns of the texture.

At run time, the row boundaries are projected from the face edges, which gives correct
perspective between rows. Each row is stamped with the thickest variant that fits,
usually twice. Rows that would overshoot a slanted face by more than `set_tex_quality`
pixels are split into thinner strips. Rows overlap by 0.35 px to hide seams.

* **Perspective along a strip**: a stamp spreads its texels evenly, which is only right
  when the strip stays at one depth. Each face is drawn in rows or in columns, whichever
  changes less in depth along its strips. When that still changes by more than 25%, the
  strips are cut in 2 or 4 pieces whose corners are placed in 3D before projecting, so
  the error stays small. Faces that are triangles (two corners joined) always use rows.

* **Cost**: about two stamps per row on screen. A face uses the largest mipmap whose rows
  are at least `set_tex_detail` pixels tall, so small faces use few rows. Faces further
  than `set_tex_distance` are filled flat with the average color, and the texture fades
  out (ghost effect) over that flat fill before then.
* **Lighting**: the brightness effect is additive, so a face is shifted so that its
  average texel gets the brightness a flat face would have, including the sky light and
  fog. It cannot tint, so the texture keeps its own hue. Flat stand-ins for textured
  faces, and the ground plane under textured ground, use that same untinted look up
  close and blend to the fully tinted, fogged color over the fade band, so they never
  stand out against the stamps.
* **Close up**: Scratch scales a strip costume to between 5 and about 540 pixels. Shorter
  rows are drawn as a pen line of the average color. Longer rows are stamped in 2 or 4
  pieces. Of a row reaching behind the camera, only the pieces in front are stamped; the
  face is filled flat underneath, or the ground plane shows for `draw_ground` faces.

## Pixel rasterizer

The `raster` library draws like a GPU does, one pixel at a time, into two lists the size
of the buffer: colors and depths. They are declared at the full size of the `tw_config`
stage, so a stage over 200,000 pixels (960 by 720 is 691,200) still gets whole buffers.

* **Textures** live in the `_texels` list, one color per texel. The project file fills it,
  so it is not held to the 200,000 item limit and does not share the heap banks. Each
  `shades` copy is darker by `1 / shades`, and each mipmap level holds all its shades.
* **Backdrop**: `raster_backdrop` copies an image to a list the size of the buffer once.
  After drawing a pixel, `raster_present` resets it from that list instead of the
  background color, so whatever no triangle covers shows the image.
* **Bone animations** live in the `_anim` list, filled by the project file like `_texels`.
  `raster_pose` blends the two nearest frames into one matrix per bone, once per pose.
  `raster_skin` then writes each vertex as the weighted sum of its bones' matrices times
  its rest position, which is Blender's armature deform (without preserve volume). The
  matrices already include the armature's own transform, so a mesh keeps its place.
* **Per mesh**: the bounding sphere is tested against the view first. Then the vertices are
  moved to view space, back faces are dropped and triangles crossing the near plane are
  clipped.
* **Per triangle**: 1 / depth, u / depth and t / depth change linearly across the screen,
  so their gradients along x and y are worked out once from the plane through the three
  corners. Rows are filled between the edges with pixel centers on whole coordinates
  (`ceil`), so neighbors never overlap or leave gaps. The mipmap level comes from the
  ratio of texture area to screen area, rounded to the nearest level.
* **Per pixel**: one depth compare, one division to get back u and t, one texel read. That
  is all; nothing depends on thresholds that switch as the camera moves.
* **Depth**: each frame adds 4096 to the stored depths, so the depth buffer never needs
  clearing: any depth from an older frame is smaller. 1 / depth stays under 1000 since the
  near plane is at least 0.001.
* **Lighting**: with `shades`, the light at each corner (sun, ambient, point lights with a
  squared falloff) becomes a shade index that is interpolated like u and t. The pixel reads
  its texel from that shade copy, so there is no color math per pixel. Baked lighting needs
  nothing: the texture already holds it.
* **Output**: each row is drawn with one pen line per run of same-colored pixels, from the
  center of its first pixel to the center of its last. scratch-render colors a pixel by
  `clamp((width + 1) / 2 - distance, 0, 1)`, so with the normal pen any width above 1
  bleeds into the next row (21 percent at 1.42). The high quality pen works on scaled up
  pixels, where a line 1 pixel wide leaves the corners between runs and part of the row
  seams uncovered, and those keep the last frame: they look like specks drifting over the
  image. `raster_hq` switches the width, 1.001 or 1.75, which covers the corners up to 4
  times scaling.
* **Clipping**: a triangle edge crossing the near plane is always cut starting from its
  corner in front, so two triangles sharing the edge get the same point and no crack.
  Reading a pixel also resets it to the background color for the next frame.

**Worlds and lightmaps.** A `.world` is a scene exported from Blender, with a lightmap
baked by Cycles. Every material texture is stored in 12 shades whose brightness goes
from 1.3 down to 0.03 in equal ratios, so dark rooms get as many steps as bright ones.
The lightmap is stored as the index of the nearest shade, worked out at compile time with
a table of the 256 gray levels. Triangles carry a second pair of coordinates for the
lightmap, interpolated like u and t; each pixel reads its shade from the lightmap, then
the texel of that shade. The world loader loads its textures and lightmap first, so its
own pointer is only known after them; `load_asset` takes it from `info['ptr']`.

**Moving props.** The bake leaves the props out (they cast no shadow and bounce no light),
then bakes each prop on its own, so the lightmap has no shadow that stays behind when they
move. Their shadows are written into the lightmap at run time instead, so drawing costs
nothing more:

* **Receivers**: at compile time, every triangle facing up becomes a receiver: the texels
  it covers, the world point of each texel, and its three edges in texels. Edges shared
  with a neighbor in the same lightmap island go through the corners and only one side
  takes the texels on them; the others are pushed out by 0.75 texel, since pixels near an
  edge read texels whose centers are just outside. A grid of 4 m cells lists the
  receivers. Sampling 46,320 points on the game's floors, every texel read is covered.
* **Stamping**: `world_prop_move` takes the prop's shadow out of the lightmap when it
  moved, then darkens the texels under its new footprint and logs each change, so taking
  it out again restores the exact values even where shadows overlap. The footprint is the
  rectangle of the box's two least upright axes. Right under the box the ground gets 2
  shades darker, fading with height, so overlapping props add up slowly instead of
  going black; where the sun reaches, the ground
  goes down to the shade level of open shade (measured on the bake: 0.57 outside, 0.3
  indoors) over the box's outline shifted along the sun at its bottom, middle and top.
  The game's props darken 13 to 982 texels each.
* **Prop light**: the prop's own texels keep their bake, shifted by the difference in
  shade between the ground under it now and where it was baked. The ground is read at
  five points without the props' shadows (each logged change there is taken back out)
  and the median is kept, so a point under a wall or in another prop's shadow does not
  make it jump. Outside, the sky lights
  every side, so no face of a moved prop gets darker than one step past the shade level.

**Sky.** With `raster_sun` or `raster_clouds`, the pixels nothing covers are left at -1
when the buffer is reset, and `raster_present` works out their color while it reads them:
the ray through the pixel moves by a fixed step along a row, so it costs three additions
per pixel, plus for the sky one division to reach the cloud layer, a look into a 64 by 64
map of cloud levels (value noise in three octaves that tiles), and a dot product against
the sun. Every other sky pixel repeats the one before it. Each row's four cloud colors and
the glow are mixed once per row. A frame of only sky takes 1,166 ms to present in
scratch-vm, against 287 ms with the plain gradient.

**Dots.** Particles are queued with `raster_dot` and drawn after the frame with the pen, as
round see-through dots far to near. The depth buffer is still there, so a dot whose center
pixel holds something nearer than its front is dropped.

Chunks are 10 by 10 m. `raster_world` tests each chunk's bounding sphere against the
view and draws the visible ones nearest first, so the depth test skips most of the pixels
behind them. `raster_sky` colors each row by the elevation of the view through it, when
`raster_present` resets the color buffer; the next frame shows it, one frame late, which
cannot be seen.

**Crisp or grainy.** Two things decide how clean a raster frame looks. Lightmap noise:
with 12 to 16 shades, each step is 18 to 29 percent brighter than the next, so a few
percent of bake noise flips pixels between steps and shows as grain; the game's bake is
denoised, which took the noise in dark areas from 9 to 3.5 percent. Texel size on screen:
when a texel covers several pixels the image looks crisp, when it covers one or two,
photographic textures look grainy. The reference room spreads one 512 px atlas over a whole
room, so its texels are large; the game uses 32 px repeating textures for the same effect.

**Texture size.** A pixel reads one texel whatever the texture size, so big textures cost
storage, not fill time. They do cost pen lines: finer detail means shorter runs of one
color. Measured on the hall demo at 480 by 360 (5 textures, 1164 triangles drawn):

| Textures | Shades | Texels | project.json | Pen lines per frame |
|---|---|---|---|---|
| 16 px | 16 | 27,280 | 1.3 MB | 47,721 |
| 64 px | 8 | 218,440 | 2.8 MB | 76,010 |
| 64 px | 16 | 436,880 | 4.5 MB | 74,297 |
| 128 px | 8 | 873,800 | 8.0 MB | 81,485 |
| 128 px | 16 | 1,747,600 | 14.9 MB | 78,499 |

The baked room from the reference project draws 51,707 lines in its first view. With 64 px
textures and 16 shades, `raster_detail(0.5)` brings the hall to 67,541 and `raster_detail(1)`
to 54,725. Each texture costs `w * h * shades * 4 / 3` texels with mipmaps, about 8.5 bytes
each in `project.json`. Shades do not change the pen lines, only the storage; with 8 shades
the light shows bands.

Without TurboWarp, scratch-vm runs the blocks one by one and the full-stage demos draw
about one frame per second. TurboWarp compiles them to JavaScript; the room this design
comes from runs at 60 fps there at 480 by 360.

## Ray tracing

`rt` keeps one scene that three renderers share: `rt_draw` rasterizes it with `r3d`,
and `ray_render` (sharp mode) and `path_trace` trace it from the same camera, sun and sky.

* **Ray casting**: exact spheres, the floor plane, and mesh triangles (Moller-Trumbore)
  behind a bounding sphere test. Every triangle is tested per ray, so keep traced meshes
  to a few hundred triangles.
* **Path tracer**: each pixel keeps a running average. Pixels are visited in a 4x4 Bayer
  order, so the first pass shows a coarse preview that sharpens. Each call runs for a
  fixed time and returns, so the project keeps its frame rate.
* **Materials**: diffuse, metal with a roughness, glossy (diffuse under a clear coat with
  Fresnel reflection), emissive and glass (refraction with an index of 1.5, Fresnel
  reflection, total internal reflection). The sun gives soft shadows. Optional depth of
  field. The image goes through exposure, an ACES tone curve and gamma 2.2.
* **Pixels** are drawn as exact squares made of 1 px pen rows. Scratch shifts 1 px lines
  by half a pixel, which lines them up with the stage pixels, so neighbors never overlap.

### Sharp mode

`ray_render` is a deterministic (Whitted style) ray tracer. Each pixel gets one ray that
follows mirror and glass bounces; every surface it meets is shaded directly. There is no
random sampling, so there is no noise, and it runs at full stage resolution.

* **Shading**: the sun with soft shadows, the sky as hemisphere light with ambient
  occlusion, a highlight on glossy surfaces, and Fresnel reflection (strong at grazing
  angles). Soft shadows and ambient occlusion from spheres are computed in closed form:
  the shadow fades with how close the sun ray passes to a sphere compared to how far it
  travelled, and occlusion comes from the solid angle of each sphere. Meshes cast hard
  shadows through a shadow ray.
* **Floor**: reflective, and its checker fades to its average color with distance, so far
  squares do not shimmer (a cheap prefilter).
* **Passes**: rays on an 8 px grid, drawn as 8 by 8 blocks, then the 4 px and 2 px grids,
  each drawing only its new pixels. Then the remaining pixels of even rows are copied when
  their left and right neighbors match, and traced otherwise; odd rows do the same with
  the rows above and below. Large even areas are filled in without new rays, so only
  edges and details cost rays. Last, pixels that differ from a neighbor by more than a
  threshold get 4 rays on a rotated grid, averaged, which smooths edges.
* **Drawing**: rows are drawn as runs of equal colors, one pen line per run.
* **Memory**: a 640 by 360 stage has 230,400 pixels, more than a Scratch list holds, so
  the image keeps two 24-bit colors per item (`left * 2^24 + right`, exact in a double).
* **Glass** refracts on the way in and on the way out (`ray_cast` returns where a ray
  leaves a sphere when it starts inside it). A glass sphere casts a lighter shadow.

The idea of the coarse-to-fine passes, the neighbor copying, the edge-only
anti-aliasing and the closed-form soft shadows comes from studying another Scratch ray
tracer; the code here is written for Kizu's general scene.

## Physics

`phys` simulates spheres and boxes that turn: boxes tip over and tumble, spheres roll.
Each frame is split into substeps of at most 1/60 s; frames longer than 1/20 s run in
slow motion rather than letting bodies tunnel through each other.

* **Bodies**: each has a position, a velocity, an orientation (a quaternion, and the
  matching matrix) and a spin. The inertia of a box comes from its size and mass, so a
  long plank turns more easily around its length. `phys_lock_rotation` sets the inverse
  inertia to 0, which keeps players upright.
* **Substep**: gravity, buoyancy and water drag change the velocities. The contacts are
  found once, the solver runs 8 passes over them, then positions and orientations move
  and overlaps are pushed apart.
* **Contacts**: box to box uses the separating axis test over the 3 + 3 face normals and
  the 9 edge cross products. When a face is the best axis, the face of the other box that
  points most against it is clipped to its four sides, which gives up to 8 points, so
  boxes rest flat and stacks stay put. When an edge pair is best, the contact is the
  point between the two closest edges. Spheres touch boxes at the closest point of the
  box. The ground plane and the terrain test each corner of a box, or the lowest point of
  a sphere, against the plane or the heightmap with its slope as the normal.
* **Solver**: impulses at each contact point, so an off center contact also turns the
  bodies. The normal impulse adds up over the passes and never pulls; friction along two
  tangents stays within friction times the normal impulse. Contacts start 2 cm before
  touching: a gap may close in the substep but not more, which keeps resting bodies calm.
  Bounce applies to impacts faster than 1 unit per second. After moving, each touching
  pair is pushed apart by 80% of its deepest overlap beyond a small slop. A contact uses
  the lower bounce and friction of its two bodies; static bodies default to 1.
* **Cost**: only pairs with an awake body are tested, after a check on their bounding
  boxes in the world. A body that stays slow and stops spinning while resting on
  something for half a second falls asleep and counts as static until something moving
  touches it. In the game, the 9 props and the player give 36 contacts while awake, and
  none once the props sleep.
* **Player**: a first person player is a tall box with no bounce or friction and its
  rotation locked. Setting its horizontal velocity each frame walks it. Walls stop it,
  lighter bodies get pushed and turned by the contacts, and `on_ground` tells when it can
  jump. The game's player follows the terrain itself, so it sets `skip_ground`.

## Effects

* **Particles** live in a fixed pool, where new particles replace the oldest. Each kind has
  its own motion (fire accelerates up, smoke drifts with the wind and slows, sparks and
  drops fall) and its own size, color and fade over its life. `draw_particle` queues them
  as faces, so they are depth sorted with the scene and walls hide them. They are drawn
  as pen dots with an alpha byte in the pen color (`0xAARRGGBB`), which Scratch turns
  into pen transparency.
* **Water** is a heightfield on a grid. At 30 steps per second, each inner vertex speeds
  towards the average height of its four neighbors and loses 2.5% of its speed, and the
  border stays flat. That spreads rings of waves that fade in a few seconds. The mesh
  vertices follow the heights. Each triangle is then colored for the camera: it mixes
  towards the reflected sky color the more the camera grazes it (a Fresnel term), and
  turns white where it mirrors the sun. Objects that cross the surface, like a basin
  rim, should leave out their faces under the water: big faces close in depth can sort
  in the wrong order.

## Menus and HUDs

`.ui` files are read at compile time by `src/compiler/assets/ui.py`. Each element becomes a
record of fixed size in the static data, in file order, so parents come before their
children; its text goes in the `_ui_text` list. Column layouts are worked out there,
since they only need the element heights. `ui_id` looks the ids up at compile time, so a
typo is a compile error and the pointer is a constant.

At run time `ui_layout` walks the records in order: each element is placed from its
parent's center and size, which are already known, and is shown only if its parent is.
Labels and toggles measure their text then. `ui_update` keeps the mouse button state of
the last frame in the UI's second word, so each UI sees its own presses and releases.

Rounded boxes are pen strokes as thick as the corners: one loop around the inner
rectangle, which makes the rounded edge, then rows across the inside. Boxes without
rounding use `fill_triangle`.

## Sound

Scratch applies volume, pitch and pan to a whole sprite, and Kizu plays everything from
one sprite, so with the plain built-ins changing the pitch of one effect also changes the
music. Sound channels work around it:

* **Channel sprites**: when `play_sound_on` is used, the project gets `SOUND_CHANNELS`
  hidden sprites with copies of the sound list (the same assets, so no size cost). Each
  has one script, started by its own broadcast: it reads its 4 items of the `_snd` list
  (sound number, volume, pitch, pan), sets its volume and effects, starts the sound if the
  number is above 0, and sets the number back to 0.
* **Playing**: the main code writes the 4 items and broadcasts. A broadcast does not wait,
  so it costs nothing in the frame; the channel script runs once the main script yields.
  Writing the same channel twice in a frame keeps the latest settings, and a settings-only
  update (no sound) never cancels a sound still waiting to start.
* **synth**: sounds are computed at compile time as 16-bit mono WAV at 22,050 Hz: an
  oscillator whose frequency slides on a log scale, a 5 ms attack and a fade out. Noise
  holds a random value for one period of the frequency, so its pitch slides too, and is
  seeded from the arguments so builds are identical.
* **Music** loops by starting the track again when `clock()` passes its length, since
  Scratch has no loop option for sounds.

## Scratch and TurboWarp details

These behaviors were checked in the scratch-vm and scratch-render sources.

* **Stage size**: `stage_init` sends a small costume far off stage. Fencing stops it at
  the edge, and its position gives the stage size, including TurboWarp custom sizes.
* **Fencing**: Scratch keeps part of a sprite on stage. Size limits depend on the current
  costume, and switching costumes keeps the size. `unfence` sets a huge size on the small
  sizer costume, then switches back to the pen costume, which can then go anywhere.
* **Pen transparency**: a numeric pen color with an alpha byte (`0xAARRGGBB`) sets the pen
  transparency; with no alpha byte it is reset to opaque.
* **Pen offset**: Scratch shifts pen lines of width exactly 1 or 3 by half a pixel. This
  shows as gaps with TurboWarp's high quality pen, so the libraries use `HAIRLINE = 1.001`.
* **Frame pacing**: `frame_sync` waits only when it is well ahead of schedule, so turbo
  mode is capped. In scratch-vm, the textured cube runs at 59.6 fps in turbo mode with
  the cap, and normal mode is unchanged (38.6 against 37.6 fps).
* **Clock**: `timer` only changes once per frame, while `days since 2000` reads the wall
  clock. `clock()` uses the latter.
* **Waiting**: inside blocks that run without screen refresh, `wait` busy-loops. Code that
  waits must be in main code or in `@nowarp` functions.
* **Case**: Scratch compares text without case, except costume names. `ord()` uses one
  costume per printable character and reads back the costume number.
* **List limit**: only `add to list` and `insert at` stop at 200,000 items. `replace item`
  and `item of` take any index, and an index out of range reads as an empty string or
  writes nothing. Heap banks rely on this, and so does `array(n)` with a constant `n` over
  200,000: the project file holds its zeros and the start resets them with `replace item`.
* **Sound blocks that wait**: `set volume to` and `set sound effect to` wait for the next
  frame (they return a promise in scratch-vm). Run once per frame in the middle of drawing,
  they make the screen show a half drawn frame: flicker in Scratch, an empty screen in
  turbo mode. `set_volume`, `set_pitch` and `set_pan` therefore only run their block when
  the value changes. Channel sprites run their own scripts, so their waits never hold up
  the main one.
* **Stop all** also removes speech bubbles, so `panic` shows its message in a variable
  monitor, which stays.
* **MP3 length**: the frames of a variable bitrate file differ in size, so the length comes
  from walking every frame. The LAME tag in the first frame records the silence the encoder
  added at both ends, which browsers drop; it is taken off so loops restart on time.
* **Random**: `pick random` returns whole numbers unless an input contains a `.`. Kizu
  keeps `1.0` as `1.0` so `random(0, 1.0)` returns fractions.

## Debugging

`--debug` writes text files next to the output:

| View | File | Contents |
|---|---|---|
| `py` | `<name>.debug.py` | the source after lowering: rewritten returns, folded constants, struct layouts |
| `pseudo` | `<name>.debug.pseudo` | the final blocks as readable code, with the original names |
| `assets` | `<name>.debug.assets` | what each loaded file became, and the project totals |

## Tests

`python -m unittest discover tests` compiles small programs, runs them in the real
scratch-vm under Node.js and compares the results. Plain programs also run under CPython,
and every global must match.

* `src/tools/vmrun.js` runs a project without a browser and records pen strokes, stamps
  and variables. `--io` scripts key and mouse events. `--last` keeps the frame still
  being drawn, for renderers that refine one image without clearing it. Node has no
  audio, so sound starts are recorded instead, with the playing sprite, its volume, pitch
  and pan.
* `src/tools/render.py` draws a recorded frame to a PNG. It emulates the pen, stamps, the
  size limits and fencing, and counts stamps that real Scratch would move.

Nothing is tested in a real browser yet: scratch-vm has no renderer or audio under Node.js.

## Checklist for changes

What else to update when the project changes, so nothing gets out of date.

**Any change**
* Run `python -m unittest discover tests` and add a test for new behavior.
* Update `README.md`, `API.md` and this file where they mention the changed part.

**New built-in function**
* Add `bi_<name>` in the matching file of `src/compiler/codegen/intrinsics/`.
* A plain math function only needs an entry in `MATHOPS` in `src/compiler/tables.py`,
  and in `FOLD1` if Python gives the exact same result as Scratch.
* If it emits a block not used before:
  * `src/compiler/debug.py`: add it to `BIN`, `SIMPLE` or `STMT0`, or `--debug pseudo` shows it raw.
  * `src/compiler/backend/optimize.py`: list blocks must be in `LIST_READS` or `LIST_WRITES`,
    or the cleanup may drop a list that is in use.
  * `src/tools/vmrun.js`: pen and looks blocks need recording there to appear in test renders.
* `API.md`: add it to the built-in tables.

**New library function**
* One-line docstring in `src/lib/`. A new file also goes in the package's `__init__.py`
  imports and its parts list.
* `API.md`: add it to the library's table. Update the samples if usage changes.

**New language feature** (statement, expression, operator, type)
* `st_<Node>` in `codegen/stmts.py` or `x_<Node>` in `codegen/exprs.py`.
* `frontend/typesys.py` (`typeof`) if it produces text, a struct or a list.
* This file: the Python to Scratch table. `README.md`: "Things to know" if it lifts or adds
  a limit. `API.md` if it is user-facing syntax.
* Tests in `tests/test_language.py` (they also run under CPython).

**New asset format**
* `src/compiler/assets/system.py`: `ASSET_KINDS`, `EXT_KIND`, `OPTIONS` and an `asset_<kind>` loader.
  The reader goes in its own file in `src/compiler/assets/`.
* `frontend/loader.py` `count_assets` if libraries need a count constant like `TEXTURES`.
* `API.md` and this file: the asset tables. `README.md`: features and assets.
* Bundled files need a license and a line in the README credits.

**New costume on the pen sprite**
* `backend/project.py`: the costume order (pen, sizer, ord glyphs, bitmaps) is relied on
  by `SIZER_COSTUME`, `first_bitmap_costume` and the libraries calling `costume(k)`.

**New TurboWarp option** in `tw_config`
* `frontend/loader.py` (`tw_config` option maps), `README.md` TurboWarp section, `API.md` Project table.

**New command-line option or debug view**
* `src/cli.py`, plus `VIEWS` in `src/compiler/debug.py` for a view.
* `README.md` options table, this file's Debugging table, `tests/test_debug.py`.

**New Scratch or TurboWarp quirk found**
* This file: "Scratch and TurboWarp details". Emulate it in `src/tools/render.py` or
  `vmrun.js` if tests should catch it.

**Moving files**
* `kizu.py`, `src/__main__.py` and `tests/harness.py` add `src` to the import path.
* `LIB_DIR` in `src/compiler/tables.py` points to `src/lib`.
* `README.md` and this file: the layout tables. Test instructions mention `src/tools`.

**Performance work**
* Measured numbers in this file (triangle strokes, frame rates) must be measured again.

**Release**
* Bump `VERSION` in `src/compiler/version.py` and add an entry to `CHANGELOG.md`.

**GUI**
* `FIELDS` in `src/compiler/assets/ui.py` and the `UiEl` struct in `src/lib/gui/widgets.py`
  must list the same fields in the same order.
* A new element type needs an entry in `KINDS` and `DEFAULTS`, a `UI_*` constant, drawing
  in `_ui_draw`, mouse handling in `ui_update` if it reacts, and its height in `height_of`
  for column layouts.

**Raster library**
* Corners carry 8 values (x, y, depth, u, t, s, p, q). A new per-pixel value needs a slot
  there (`_ra_corner`, `_ra_ci`, `_ra_co`), a gradient pair in `_ra_tri`, a start value in
  `_ra_rows` and a step in the span functions.
* The `.world` layout: `src/compiler/assets/world.py`, `src/lib/raster/world.py`, the
  Blender exporter and the asset table above.
* Changing the `pixels` or `uv_mesh` layouts: `asset_pixels` and `parse_uv_obj`, the raster
  library and the asset table above.
* The `.skin` and `.anim` layouts: `src/compiler/assets/skin.py`, `asset_skin` and
  `asset_anim`, `src/lib/raster/skin.py`, whatever exports them, and the asset table above.
  A `.skin` lists vertices in the order of its `.obj`.

**Heap access**
* Code that reads or writes the heap goes through `mem_read`, `mem_write` and `mem_len` in
  `codegen/emit.py`, or the `_heap_*` built-ins in `codegen/intrinsics/memory.py`, so it
  works with several banks. Never emit list blocks on `mem` directly.
* A new heap test with banks goes in `tests/test_memory.py`, which shrinks the bank size.

**New example**
* Make sure it compiles. Mention it in the README if it shows a new feature.
