"""Read-only system information: heap, static data, free lists, stack and limits.

Sizes are in words (one list item each). See TECHNICAL.md for the memory layout.
"""


def heap_used():
    """Words in use, static data and freed blocks included."""
    return _heap_len()


def heap_capacity():
    """Words the heap can hold: banks times the list limit."""
    return HEAP_LIMIT


def heap_left():
    """Words that can still be allocated past the end of the heap."""
    return HEAP_LIMIT - _heap_len()


def heap_banks():
    """Lists the heap is split over (the --heap-banks option)."""
    return HEAP_BANKS


def bank_size():
    """Words one bank holds."""
    return LIST_LIMIT


def bank_used(b):
    """Words in use in bank b."""
    return min(max(_heap_len() - b * LIST_LIMIT, 0), LIST_LIMIT)


def rom_size():
    """Words of static data: the null word, static() and load() results."""
    return _rom_size()


def heap_dynamic():
    """Words allocated at run time, past the static data."""
    return _heap_len() - _rom_size()


def free_blocks():
    """Freed blocks waiting to be reused."""
    count = 0
    for n in range(len(_free)):
        p = _free[n]
        while p:
            count += 1
            p = p[0]
    return count


def free_words():
    """Words held by freed blocks, size words included."""
    words = 0
    for n in range(len(_free)):
        p = _free[n]
        while p:
            words += n + 1
            p = p[0]
    return words


def stack_depth():
    """Words on the @recursive save stack and push()/pop() stack."""
    return _stack_depth()


def sound_channels():
    """Sounds that can play at the same time."""
    return SOUND_CHANNELS
