"""Minimal TrueType reader: metrics, character map and glyph outlines as SVG paths.

Supports glyf outlines (including composite glyphs) and cmap formats 4 and 12.
CFF-based OpenType fonts are not supported.
"""
import struct



class FontError(Exception):
    pass


class TrueType:
    def __init__(self, data):
        self.d = data
        tag = data[:4]
        if tag == b'OTTO':
            raise FontError('CFF (PostScript-outline) OpenType fonts are not supported: use a .ttf')
        if tag not in (b'\x00\x01\x00\x00', b'true'):
            raise FontError('not a TrueType font')
        n = struct.unpack('>H', data[4:6])[0]
        self.tables = {}
        for i in range(n):
            rec = data[12 + 16 * i: 28 + 16 * i]
            name = rec[:4].decode('latin-1')
            off, length = struct.unpack('>II', rec[8:16])
            self.tables[name] = (off, length)
        for t in ('head', 'hhea', 'hmtx', 'maxp', 'cmap', 'loca', 'glyf'):
            if t not in self.tables:
                raise FontError(f'missing table {t!r}')
        head = self.table('head')
        self.units = struct.unpack('>H', head[18:20])[0]
        self.long_loca = struct.unpack('>h', head[50:52])[0] == 1
        hhea = self.table('hhea')
        self.ascender, self.descender, self.line_gap = struct.unpack('>hhh', hhea[4:10])
        self.n_hmetrics = struct.unpack('>H', hhea[34:36])[0]
        self.n_glyphs = struct.unpack('>H', self.table('maxp')[4:6])[0]
        self.cap_height = None
        if 'OS/2' in self.tables:
            os2 = self.table('OS/2')
            if struct.unpack('>H', os2[:2])[0] >= 2 and len(os2) >= 90:
                self.cap_height = struct.unpack('>h', os2[88:90])[0] or None
        self.cmap = self._read_cmap()

    def table(self, name):
        off, length = self.tables[name]
        return self.d[off:off + length]

    # Character map
    def _read_cmap(self):
        c = self.table('cmap')
        n = struct.unpack('>H', c[2:4])[0]
        best = None
        for i in range(n):
            pid, eid, off = struct.unpack('>HHI', c[4 + 8 * i: 12 + 8 * i])
            fmt = struct.unpack('>H', c[off:off + 2])[0]
            rank = {(3, 10): 0, (0, 4): 1, (3, 1): 2, (0, 3): 3}.get((pid, eid), 9 if pid == 0 else 99)
            if fmt in (4, 12) and (best is None or rank < best[0]):
                best = (rank, off, fmt)
        if best is None:
            raise FontError('no Unicode cmap (format 4 or 12)')
        _, off, fmt = best
        out = {}
        if fmt == 12:
            ngroups = struct.unpack('>I', c[off + 12:off + 16])[0]
            for g in range(ngroups):
                start, end, gid = struct.unpack('>III', c[off + 16 + 12 * g: off + 28 + 12 * g])
                for ch in range(start, min(end, 0xFFFF) + 1):
                    out[ch] = gid + ch - start
            return out
        seg2 = struct.unpack('>H', c[off + 6:off + 8])[0]
        segs = seg2 // 2
        ends = off + 14
        starts = ends + seg2 + 2
        deltas = starts + seg2
        ranges = deltas + seg2
        for s in range(segs):
            end = struct.unpack('>H', c[ends + 2 * s: ends + 2 * s + 2])[0]
            start = struct.unpack('>H', c[starts + 2 * s: starts + 2 * s + 2])[0]
            delta = struct.unpack('>h', c[deltas + 2 * s: deltas + 2 * s + 2])[0]
            ro = struct.unpack('>H', c[ranges + 2 * s: ranges + 2 * s + 2])[0]
            for ch in range(start, min(end, 0xFFFE) + 1):
                if ro == 0:
                    gid = (ch + delta) & 0xFFFF
                else:
                    addr = ranges + 2 * s + ro + 2 * (ch - start)
                    gid = struct.unpack('>H', c[addr:addr + 2])[0]
                    if gid:
                        gid = (gid + delta) & 0xFFFF
                if gid:
                    out[ch] = gid
        return out

    def glyph_id(self, ch):
        return self.cmap.get(ord(ch), 0)

    def advance(self, gid):
        hm = self.table('hmtx')
        i = min(gid, self.n_hmetrics - 1)
        return struct.unpack('>H', hm[4 * i: 4 * i + 2])[0]

    # Outlines
    def _glyph_range(self, gid):
        loca = self.table('loca')
        if self.long_loca:
            a, b = struct.unpack('>II', loca[4 * gid: 4 * gid + 8])
        else:
            a, b = (2 * x for x in struct.unpack('>HH', loca[2 * gid: 2 * gid + 4]))
        return a, b

    def contours(self, gid, depth=0):
        """Contours as lists of (x, y, on_curve) in font units, y up."""
        a, b = self._glyph_range(gid)
        if a == b:
            return []
        g = self.table('glyf')[a:b]
        nc = struct.unpack('>h', g[:2])[0]
        if nc >= 0:
            return self._simple(g, nc)
        if depth > 8:
            return []
        return self._composite(g, depth)

    def _simple(self, g, nc):
        ends = struct.unpack('>' + 'H' * nc, g[10:10 + 2 * nc])
        npts = ends[-1] + 1 if nc else 0
        pos = 10 + 2 * nc
        ilen = struct.unpack('>H', g[pos:pos + 2])[0]
        pos += 2 + ilen
        flags = []
        while len(flags) < npts:
            f = g[pos]
            pos += 1
            flags.append(f)
            if f & 8:
                r = g[pos]
                pos += 1
                flags.extend([f] * r)
        xs, ys = [], []
        for coords, short, same in ((xs, 2, 16), (ys, 4, 32)):
            v = 0
            for f in flags[:npts]:
                if f & short:
                    d = g[pos]
                    pos += 1
                    v += d if f & same else -d
                elif not f & same:
                    v += struct.unpack('>h', g[pos:pos + 2])[0]
                    pos += 2
                coords.append(v)
        out, start = [], 0
        for e in ends:
            out.append([(xs[i], ys[i], bool(flags[i] & 1)) for i in range(start, e + 1)])
            start = e + 1
        return out

    def _composite(self, g, depth):
        out = []
        pos = 10
        while True:
            flags, gid = struct.unpack('>HH', g[pos:pos + 4])
            pos += 4
            if flags & 1:
                dx, dy = struct.unpack('>hh', g[pos:pos + 4])
                pos += 4
            else:
                dx, dy = struct.unpack('>bb', g[pos:pos + 2])
                pos += 2
            if not flags & 2:          # point-matching anchors are ignored
                dx = dy = 0
            xx, xy, yx, yy = 1.0, 0.0, 0.0, 1.0
            if flags & 8:
                xx = yy = struct.unpack('>h', g[pos:pos + 2])[0] / 16384
                pos += 2
            elif flags & 0x40:
                xx, yy = (v / 16384 for v in struct.unpack('>hh', g[pos:pos + 4]))
                pos += 4
            elif flags & 0x80:
                xx, xy, yx, yy = (v / 16384 for v in struct.unpack('>hhhh', g[pos:pos + 8]))
                pos += 8
            for c in self.contours(gid, depth + 1):
                out.append([(x * xx + y * yx + dx, x * xy + y * yy + dy, on) for x, y, on in c])
            if not flags & 0x20:
                return out


def svg_path(contours, k, ox, oy):
    """SVG path data for contours, scaled by k, with the origin at (ox, oy) and y down."""
    def P(x, y):
        return f'{ox + x * k:.2f} {oy - y * k:.2f}'

    parts = []
    for c in contours:
        if len(c) < 2:
            continue
        # start on an on-curve point, or between two off-curve ones
        i0 = next((i for i, p in enumerate(c) if p[2]), None)
        if i0 is None:
            a, b = c[-1], c[0]
            pts = [((a[0] + b[0]) / 2, (a[1] + b[1]) / 2, True)] + c
        else:
            pts = c[i0:] + c[:i0]
        x0, y0 = pts[0][0], pts[0][1]
        d = ['M' + P(x0, y0)]
        n = len(pts)
        i = 1
        while i <= n:
            x, y, on = pts[i % n]
            if on:
                d.append('L' + P(x, y))
                i += 1
            else:
                nx, ny, non = pts[(i + 1) % n]
                if non:
                    d.append('Q' + P(x, y) + ' ' + P(nx, ny))
                    i += 2
                else:
                    d.append('Q' + P(x, y) + ' ' + P((x + nx) / 2, (y + ny) / 2))
                    i += 1
        d.append('Z')
        parts.append(''.join(d))
    return ''.join(parts)
