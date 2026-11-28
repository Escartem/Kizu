"""PNG textures to row strip costumes, with mipmaps and split rows."""


def _half(rows):
    """Box-filter a texture to half its width and height (a last odd row stays alone)."""
    out = []
    for y in range(0, len(rows), 2):
        pair = rows[y:y + 2]
        row = []
        for x in range(0, len(rows[0]), 2):
            px = [r[x + k] for r in pair for k in (0, 1)]
            seen = [p for p in px if p[3] > 0]
            if not seen:
                row.append((0, 0, 0, 0))
                continue
            row.append(tuple(round(sum(p[c] for p in seen) / len(seen)) for c in range(3))
                       + (round(sum(p[3] for p in px) / len(px)),))
        out.append(row)
    return out


def _slice_level(w, h, rows, level, out):
    """Append the row strip costumes of one level and return its header
    [w, h, first costume (relative), NV, canvas size per variant].
    A level made of row pieces passes rows already cut, one list per piece."""
    from compiler.assets.png import encode
    l2 = w.bit_length() - 1
    nv = l2 + 4
    widths = [w if j <= l2 else w << (j - l2) for j in range(nv)]
    clear = (0, 0, 0, 0)
    first = len(out)
    for r in range(h):
        for j in range(nv):
            W = widths[j]
            rep = W // w
            T = max(1, w >> j) if j <= l2 else 1
            y0 = (W - T) // 2
            strip = [rows[r][x // rep] for x in range(W)]
            img = [strip if y0 <= y < y0 + T else [clear] * W for y in range(W)]
            out.append((f'tex m{level} r{r} v{j}', encode(W, W, img), W, W, W / 2, y0 + T / 2))
    return [w, h, first, nv] + widths


def _pow2(n):
    return n >= 2 and not n & (n - 1)


def _describe(w, h, rows, split, out, tag):
    """Costumes and descriptor for one orientation (see slice_texture)."""
    headers = [_slice_level(w, h, rows, f'{tag}0', out)]
    lw, lh, lrows = w, h, rows
    while lw >= 4 and lh >= 2:
        lrows = _half(lrows)
        lw, lh = lw // 2, len(lrows)
        headers.append(_slice_level(lw, lh, lrows, f'{tag}{len(headers)}', out))
    pieces = []
    for p in (2, 4) if split else ():
        pw = w // p
        if pw >= 2:
            cut = [row[k * pw:(k + 1) * pw] for row in rows for k in range(p)]
            pieces.append(_slice_level(pw, len(cut), cut, f'{tag}p{p}', out))
    opaque = [p for row in rows for p in row if p[3] > 0] or [(0, 0, 0, 255)]
    avg = [round(sum(p[k] for p in opaque) / len(opaque)) for k in range(3)]
    luma = sum(0.299 * p[0] + 0.587 * p[1] + 0.114 * p[2] for p in opaque) / len(opaque) / 255
    extra = headers[1:]
    desc = headers[0] + [avg[0] * 65536 + avg[1] * 256 + avg[2], round(luma, 4), len(extra)]
    level_at = len(desc)
    desc += [0] * len(extra) + [len(pieces)]
    piece_at = len(desc)
    desc += [0] * len(pieces) + [0]           # the last word links to the column version
    slots = [(2, headers[0][2])]
    for at, group in ((level_at, extra), (piece_at, pieces)):
        for i, hd in enumerate(group):
            desc[at + i] = len(desc)
            slots.append((len(desc) + 2, hd[2]))
            desc += hd
    return desc, slots, piece_at + len(pieces)


def slice_texture(w, h, rows, split=True):
    """Cut a texture into one-texel-tall row strips in NV thickness variants (variant j is
    length / 2**j thick), for every mipmap level, for the rows cut in 2 and 4 pieces
    (unless split is off), then all of it again for the columns. See TECHNICAL.md.

    Returns (costumes, descriptor, slots). The descriptor holds the level 0 header,
    average color, mean luma, level count, level offsets, piece count, piece offsets and
    the column descriptor offset, then the headers, then the column descriptor (same
    layout, offsets relative to itself). slots gives the descriptor index and costume
    index of each header's first costume, made absolute once costume numbers are known.
    """
    if not _pow2(w):
        raise ValueError(f'texture width must be a power of two, got {w}')
    out = []
    desc, slots, link = _describe(w, h, rows, split, out, 'm')
    if _pow2(h):
        cols = [[rows[y][x] for y in range(h)] for x in range(w)]
        cdesc, cslots, _ = _describe(h, w, cols, split, out, 'c')
        base = len(desc)
        desc[link] = base
        desc += cdesc
        slots += [(base + i, k) for i, k in cslots]
    return out, desc, slots
