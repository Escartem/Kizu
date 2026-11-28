"""Rigid body physics: spheres and boxes with gravity, bounce, friction, a ground plane,
sleeping, a water region, raycasts and contact events. Boxes are axis-aligned and never
rotate, which keeps stacks stable and the math cheap. See TECHNICAL.md.

Import the package, not its parts:
    world       bodies, the world settings and the simulation step
    collide     contact tests between bodies
    query       raycasts, contact events and drawing helpers
"""

from phys.world import *
from phys.collide import *
from phys.query import *
