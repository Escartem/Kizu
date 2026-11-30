"""Software rasterizer: textured triangles drawn pixel by pixel into a color buffer and a
depth buffer, then put on the stage with the pen. See TECHNICAL.md for how it works.

Every pixel gets the exact texel for its depth, so textures stay sharp and steady at any
distance. The cost grows with the number of pixels, so lower the resolution with
raster_init for big stages or slow machines.

Uses the r3d camera: right-handed, y up, the camera looks down -z, front faces are
counter-clockwise.

Import the package, not its parts:
    setup       raster_init and settings
    light       sun, ambient and point lights for textures with shades
    mesh        meshes with texture coordinates
    fill        near plane clipping, projection and the pixel filler
    draw        meshes: transform, culling and lighting
    world       worlds from Blender: chunks, materials, a baked lightmap, heights, prop shadows
    present     drawing the buffer with the pen, and the sky
    dots        see-through dots over the frame, for particles
    skin        bone animations moving mesh vertices
"""

from gfx import *
from r3d.camera import *
from raster.light import *
from raster.setup import *
from raster.mesh import *
from raster.fill import *
from raster.draw import *
from raster.world import *
from raster.present import *
from raster.dots import *
from raster.skin import *
