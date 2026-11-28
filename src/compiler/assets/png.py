"""Minimal PNG reader and writer for textures and costumes.

Reads 8-bit non-interlaced grey, grey with alpha, RGB, RGBA and palette images.
Writes RGBA. Pixels are lists of rows of (r, g, b, a) tuples.
"""
import struct


import zlib

SIG = b'\x89PNG\r\n\x1a\n'


class PNGError(Exception):
    pass


def _chunks(data):
    if data[:8] != SIG:
        raise PNGError('not a PNG file')
    pos = 8
    while pos < len(data):
        n, kind = struct.unpack('>I4s', data[pos:pos + 8])
        yield kind, data[pos + 8:pos + 8 + n]
        pos += 12 + n


def _paeth(a, b, c):
    p = a + b - c
    pa, pb, pc = abs(p - a), abs(p - b), abs(p - c)
    if pa <= pb and pa <= pc:
        return a
    return b if pb <= pc else c


def decode(data):
    """Return (width, height, rows of RGBA tuples)."""
    ihdr, idat, plte, trns = None, b'', None, None
    for kind, body in _chunks(data):
        if kind == b'IHDR':
            ihdr = struct.unpack('>IIBBBBB', body)
        elif kind == b'IDAT':
            idat += body
        elif kind == b'PLTE':
            plte = [tuple(body[i:i + 3]) for i in range(0, len(body), 3)]
        elif kind == b'tRNS':
            trns = body
    w, h, depth, ctype, _, _, interlace = ihdr
    if depth != 8 or interlace:
        raise PNGError('only 8-bit, non-interlaced PNGs are supported (re-save the texture)')
    bpp = {0: 1, 2: 3, 3: 1, 4: 2, 6: 4}[ctype]
    raw = zlib.decompress(idat)
    stride = w * bpp
    prev = bytearray(stride)
    rows, pos = [], 0
    for _ in range(h):
        f = raw[pos]
        line = bytearray(raw[pos + 1:pos + 1 + stride])
        pos += 1 + stride
        for i in range(stride):
            a = line[i - bpp] if i >= bpp else 0
            b = prev[i]
            c = prev[i - bpp] if i >= bpp else 0
            if f == 1:
                line[i] = (line[i] + a) & 255
            elif f == 2:
                line[i] = (line[i] + b) & 255
            elif f == 3:
                line[i] = (line[i] + (a + b) // 2) & 255
            elif f == 4:
                line[i] = (line[i] + _paeth(a, b, c)) & 255
        prev = line
        px = []
        for x in range(w):
            p = line[x * bpp:(x + 1) * bpp]
            if ctype == 0:
                px.append((p[0], p[0], p[0], 255))
            elif ctype == 4:
                px.append((p[0], p[0], p[0], p[1]))
            elif ctype == 2:
                px.append((p[0], p[1], p[2], 255))
            elif ctype == 6:
                px.append(tuple(p))
            else:
                r, g, bb = plte[p[0]]
                alpha = trns[p[0]] if trns and p[0] < len(trns) else 255
                px.append((r, g, bb, alpha))
        rows.append(px)
    return w, h, rows


def encode(w, h, rows):
    """Encode rows of RGBA tuples as PNG bytes."""
    raw = b''.join(b'\x00' + bytes(c for px in row for c in px) for row in rows)

    def chunk(kind, body):
        return struct.pack('>I', len(body)) + kind + body + struct.pack('>I', zlib.crc32(kind + body))
    return (SIG + chunk(b'IHDR', struct.pack('>IIBBBBB', w, h, 8, 6, 0, 0, 0))
            + chunk(b'IDAT', zlib.compress(raw, 9)) + chunk(b'IEND', b''))
