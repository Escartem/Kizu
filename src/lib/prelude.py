"""Heap allocator, always loaded. See TECHNICAL.md for the memory layout."""


def alloc(n):
    """Allocate n zeroed words and return a pointer to them."""
    if n < 1:
        n = 1
    p = 0
    if n < len(_free):
        p = _free[n]
    if p:
        _free[n] = mem[p]
        for i in range(n):
            mem[p + i] = 0
    else:
        append(mem, n)
        p = len(mem)
        for i in range(n):
            append(mem, 0)
    return p


def free(p):
    n = mem[p - 1]
    while len(_free) <= n:
        append(_free, 0)
    mem[p] = _free[n]
    _free[n] = p


def heap_mark():
    return len(mem)


def heap_release(mark):
    for i in range(len(mem) - mark):
        del mem[-1]


def memcpy(dst, src, n):
    for i in range(n):
        dst[i] = src[i]


def memset(dst, value, n):
    for i in range(n):
        dst[i] = value


def asset_kind(p):
    """Kind of a loaded asset, one of the ASSET_* constants."""
    return mem[p - 1]
