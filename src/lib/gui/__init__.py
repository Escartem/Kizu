"""Menus and HUDs from .ui layout files: panels, labels, buttons, bars, sliders and toggles.

    MENU = load(Path("menu.ui"))
    play = ui_id(MENU, "play")          # element pointer, checked at compile time
    while True:
        ui_update(MENU)                 # mouse: hover, clicks, dragging
        if ui_clicked(play):
            ...
        ui_draw(MENU)

See API.md for the file format.

Import the package, not its parts:
    widgets     the element record, reading and changing elements
    draw        layout and drawing
    update      mouse handling
"""

from gfx import *
from text import *
from gui.widgets import *
from gui.draw import *
from gui.update import *
