"""Hershey .jhf stroke fonts to static data."""
import json


PEN_UP = -1000


def parse_jhf(path, base):
    """Hershey .jhf stroke font as static data placed at pointer `base`:

        [first_code, count, cap_height, descent, glyph pointers, glyph records]
        glyph record: [advance, npoints, x0, y0, x1, y1, ...], x = PEN_UP lifts the pen

    Font units, y up, baseline at 0.
    """
    cap, basel, bottom = -12, 9, 16
    glyphs = []
    pending = ''
    with open(path, encoding='ascii', errors='replace') as fh:
        for line in fh:
            line = line.rstrip('\r\n')
            if line.startswith('#'):
                meta = json.loads(line[1:])
                cap = meta.get('define_cap_line', cap)
                basel = meta.get('define_base_line', basel)
                bottom = meta.get('define_bottom_line', bottom)
                continue
            pending += line
            if len(pending) < 8:
                continue
            nverts = int(pending[5:8])
            if len(pending) < 8 + 2 * nverts:     # .jhf wraps long glyphs over several lines
                continue
            data, pending = pending[8:8 + 2 * nverts], ''
            left, right = ord(data[0]) - 82, ord(data[1]) - 82
            pts = []
            for k in range(2, len(data), 2):
                if data[k:k + 2] == ' R':
                    pts.append((PEN_UP, 0))
                else:
                    pts.append((ord(data[k]) - 82 - left, basel - (ord(data[k + 1]) - 82)))
            glyphs.append((right - left, pts))
    count = len(glyphs)
    head = [32, count, basel - cap, bottom - basel]
    ptrs, recs = [], []
    ptr = base + len(head) + count
    for adv, pts in glyphs:
        ptrs.append(ptr)
        rec = [adv, len(pts)] + [c for p in pts for c in p]
        recs.extend(rec)
        ptr += len(rec)
    return head + ptrs + recs
