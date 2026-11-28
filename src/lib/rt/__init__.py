"""Ray casting, picking and path tracing over a scene that r3d can also rasterize.

Import the package, not its parts:
    scene       materials, objects and the floor
    raycast     ray casting, camera rays and picking
    pathtracer  progressive path tracing
    sharp       deterministic ray tracing at full resolution
"""

from r3d import *
from rt.scene import *
from rt.raycast import *
from rt.pathtracer import *
from rt.sharp import *
