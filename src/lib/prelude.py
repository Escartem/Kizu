"""Heap allocator, always loaded. See TECHNICAL.md for the memory layout."""


def alloc(n):
    """Allocate n zeroed words and return a pointer to them."""
    if n < 1:
        n = 1
    p = 0
    if n < len(_free):
        p = _free[n]
    if p:
        _free[n] = p[0]
        for i in range(n):
            p[i] = 0
    else:
        if _heap_len() + n + 1 > HEAP_LIMIT:
            panic(f"out of heap memory: {n} words asked, {HEAP_LIMIT - _heap_len()} left")
        _heap_push(n)
        p = _heap_len()
        for i in range(n):
            _heap_push(0)
    return p


def free(p):
    n = p[-1]
    while len(_free) <= n:
        append(_free, 0)
    p[0] = _free[n]
    _free[n] = p


def heap_mark():
    return _heap_len()


def heap_release(mark):
    for i in range(_heap_len() - mark):
        _heap_pop()


def memcpy(dst, src, n):
    for i in range(n):
        dst[i] = src[i]


def memset(dst, value, n):
    for i in range(n):
        dst[i] = value


def asset_kind(p):
    """Kind of a loaded asset, one of the ASSET_* constants."""
    return p[-1]
