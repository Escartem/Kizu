"""Stage size, fencing and frame pacing."""

_hw = STAGE_W / 2     # half stage size, measured by stage_init
_hh = STAGE_H / 2
_frame_started = 0
_frame_next = 0
_frame_last = 0
_fps = 0
_fps_count = 0
_fps_since = 0


def stage_init():
    """Measure the stage and lift fencing. Call once, before drawing.

    The sizer costume stops exactly at the stage edge, so its position after a far
    goto gives the stage size. If fencing is already off, the tw_config size is kept.
    """
    global _hw, _hh
    pen_up()
    costume(2)
    set_size(100)
    point(90)
    goto(100000, 100000)
    w = x_position()
    h = y_position()
    if w < 10000:
        _hw = w
        _hh = h
    unfence()
    goto(0, 0)


def stage_width():
    return _hw * 2


def stage_height():
    return _hh * 2


@nowarp
def frame_sync(fps):
    """Cap the main loop at fps frames per second and return the seconds since the
    previous frame. Call once per frame from main code, not from inside a function."""
    global _frame_started, _frame_next, _frame_last, _fps, _fps_count, _fps_since
    now = clock()
    if not _frame_started:
        _frame_started = 1
        _frame_next = now
        _frame_last = now - 1 / fps
        _fps_since = now
    _frame_next += 1 / fps
    if _frame_next > now + 0.5 / fps:
        # only wait on a large lead, so normal mode never loses a whole tick
        wait(_frame_next - now)
    elif _frame_next < now - 0.25:
        _frame_next = now                    # far behind: skip ahead
    now = clock()
    dt = min(max(now - _frame_last, 0.001), 0.25)
    _frame_last = now
    _fps_count += 1
    if now - _fps_since >= 0.5:
        _fps = _fps_count / (now - _fps_since)
        _fps_count = 0
        _fps_since = now
    return dt


def frame_rate():
    """Measured frames per second, updated twice a second by frame_sync."""
    return _fps
