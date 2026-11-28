"""Keyboard and mouse state sampled once per frame, with pressed and released events.

Call input_update() once per frame, then read keys and the mouse. A key is tracked
from the first time it is asked about.
"""

_keys = {}              # key state at the last input_update
_prev = {}              # key state one update earlier
_mx = 0
_my = 0
_pmx = 0
_pmy = 0
_md = 0
_pmd = 0
_input_started = 0


def input_update():
    """Sample keys and mouse. Call once per frame, before reading any input."""
    global _mx, _my, _pmx, _pmy, _md, _pmd, _input_started
    for k, v in _keys.items():
        _prev[k] = v
        _keys[k] = key_pressed(k) * 1
    _pmx = _mx
    _pmy = _my
    _pmd = _md
    _mx = mouse_x()
    _my = mouse_y()
    _md = mouse_down() * 1
    if not _input_started:
        _input_started = 1
        _pmx = _mx
        _pmy = _my
        _pmd = _md


def _track(k: str):
    if k not in _keys:
        _keys[k] = key_pressed(k) * 1
        _prev[k] = _keys[k]


def key_held(k: str):
    """1 while the key is down."""
    _track(k)
    return _keys[k]


def key_hit(k: str):
    """1 only on the frame the key went down."""
    _track(k)
    return _keys[k] * (1 - _prev[k])


def key_released(k: str):
    """1 only on the frame the key came back up."""
    _track(k)
    return _prev[k] * (1 - _keys[k])


def axis(negative: str, positive: str):
    """-1, 0 or 1 from two keys, for example axis("left arrow", "right arrow")."""
    return key_held(positive) - key_held(negative)


def mouse_held():
    """1 while the button is down."""
    return _md


def mouse_hit():
    """1 on the frame the button went down."""
    return _md * (1 - _pmd)


def mouse_released():
    """1 on the frame the button came back up."""
    return _pmd * (1 - _md)


def mouse_dx():
    """Horizontal mouse movement since the previous input_update, in stage pixels."""
    return _mx - _pmx


def mouse_dy():
    """Vertical mouse movement since the previous input_update."""
    return _my - _pmy
