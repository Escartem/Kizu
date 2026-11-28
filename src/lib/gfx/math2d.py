"""2D math helpers."""


def atan2(y, x):
    """Angle of (x, y) in degrees, from -180 to 180."""
    if x > 0:
        return atan(y / x)
    if x < 0:
        if y >= 0:
            return atan(y / x) + 180
        return atan(y / x) - 180
    if y > 0:
        return 90
    if y < 0:
        return -90
    return 0
