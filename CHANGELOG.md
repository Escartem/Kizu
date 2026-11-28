# Changelog

Versions follow `MAJOR.MINOR.PATCH`. The number lives in `src/compiler/version.py` and is
written into every compiled project.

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
