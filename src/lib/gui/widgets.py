"""UI elements as load() builds them from a .ui file, and their state.

A loaded UI is [count, mouse state, then one UiEl per element], parents before children.
"""

UI_PANEL = 1
UI_LABEL = 2
UI_BUTTON = 3
UI_BAR = 4
UI_SLIDER = 5
UI_TOGGLE = 6


class UiEl:
    # same order as FIELDS in src/compiler/assets/ui.py
    kind: int
    parent: UiEl            # None for top-level elements, placed on the stage
    anchor: int             # 0 to 8: (horizontal + 1) + (vertical + 1) * 3, each -1, 0 or 1
    x: float                # offset from the anchor point
    y: float
    w: float
    h: float
    visible: int
    text: int               # index in _ui_text
    size: float             # text size
    color: int
    color2: int             # hover color, or the back of bars, sliders and toggles
    color3: int             # pressed color, slider knob, or panel border
    tcolor: int             # text color of buttons and toggles
    radius: float
    border: float
    value: float
    vmin: float
    vmax: float
    hover: int
    pressed: int
    clicked: int            # 1 for the ui_update after a click
    changed: int            # 1 for the ui_update that changed the value
    ax: float               # center on the stage, from the last layout
    ay: float
    shown: int              # visible, and every parent visible too


def ui_count(ui):
    """Number of elements."""
    return ui[0]


def ui_element(ui, i) -> UiEl:
    """Element i, in file order."""
    return ui + 2 + i * sizeof(UiEl)


def ui_clicked(e: UiEl):
    """1 when a button or toggle was clicked during the last ui_update."""
    return e.clicked


def ui_hovered(e: UiEl):
    return e.hover


def ui_changed(e: UiEl):
    """1 when a slider or toggle changed during the last ui_update."""
    return e.changed


def ui_value(e: UiEl):
    """Value of a bar, slider or toggle."""
    return e.value


def ui_set_value(e: UiEl, v):
    e.value = min(max(v, e.vmin), e.vmax) if e.kind != UI_TOGGLE else v


def ui_show(e: UiEl, on):
    """Show or hide an element and everything inside it."""
    e.visible = on


def ui_visible(e: UiEl):
    return e.visible


def ui_text(e: UiEl) -> str:
    return _ui_text[e.text]


def ui_set_text(e: UiEl, s: str):
    _ui_text[e.text] = s


def ui_set_color(e: UiEl, color):
    e.color = color


def ui_move(e: UiEl, x, y):
    """Set the offset from the anchor point."""
    e.x = x
    e.y = y
