"""3D renderer with the pen. See TECHNICAL.md for how it works.

Right-handed, y up, the camera looks down -z, angles in degrees, front faces are
counter-clockwise. Matrices are affine 3x4, row-major, 12 words on the heap.

Import the package, not its parts:
    mesh        Vec3, Mesh and mesh builders
    camera      matrices, model transforms and the camera
    setup       r3d_init and renderer settings
    pipeline    per-frame transform, culling, lighting, sorting and drawing
    clip        clipping against the near plane and the guard band
    sky         gradient sky, ambient light and fog
    textured    textured quads
"""

from gfx import *
from r3d.mesh import *
from r3d.camera import *
from r3d.setup import *
from r3d.pipeline import *
from r3d.clip import *
from r3d.sky import *
from r3d.textured import *
