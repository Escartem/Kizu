"""Draw a frame recorded by vmrun.js to a PNG.

    python render.py result.json out.png [project.sb3] [--lq]

Pen lines are antialiased like TurboWarp's high quality pen (--lq for Scratch's default
pen). Stamps need the .sb3 for costume images. The size clamp and fencing are emulated,
and stamps they would alter are counted.
"""
import io
import json
import math
import sys
import zipfile

from PIL import Image, ImageDraw

argv = [a for a in sys.argv[1:] if not a.startswith('--')]
LQ = '--lq' in sys.argv
S = 1 if LQ else 4
r = json.load(open(argv[0]))
SVG_RES = 4


def svg_image(svg):
    """Draw the simple glyph SVGs the compiler writes (one path, one fill)."""
    import re
    from PIL import ImageChops
    W = float(re.search(r'width="([0-9.]+)"', svg).group(1))
    H = float(re.search(r'height="([0-9.]+)"', svg).group(1))
    fill = re.search(r'<path d="([^"]*)" fill="#([0-9a-fA-F]{6})"', svg)
    out = Image.new('RGBA', (int(W * SVG_RES), int(H * SVG_RES)), (0, 0, 0, 0))
    if not fill:
        return out
    d, col = fill.group(1), int(fill.group(2), 16)
    mask = Image.new('1', out.size, 0)
    toks = re.findall(r'[MLQZ]|-?[0-9.]+', d)
    i, contour, cur = 0, [], (0, 0)
    contours = []
    while i < len(toks):
        t = toks[i]
        if t == 'M':
            if contour:
                contours.append(contour)
            cur = (float(toks[i + 1]), float(toks[i + 2]))
            contour = [cur]
            i += 3
        elif t == 'L':
            cur = (float(toks[i + 1]), float(toks[i + 2]))
            contour.append(cur)
            i += 3
        elif t == 'Q':
            c1 = (float(toks[i + 1]), float(toks[i + 2]))
            end = (float(toks[i + 3]), float(toks[i + 4]))
            for k in range(1, 9):
                u = k / 8
                contour.append(((1 - u) ** 2 * cur[0] + 2 * (1 - u) * u * c1[0] + u * u * end[0],
                                (1 - u) ** 2 * cur[1] + 2 * (1 - u) * u * c1[1] + u * u * end[1]))
            cur = end
            i += 5
        else:
            i += 1
    if contour:
        contours.append(contour)
    for c in contours:
        if len(c) > 2:
            m = Image.new('1', out.size, 0)
            ImageDraw.Draw(m).polygon([(x * SVG_RES, y * SVG_RES) for x, y in c], fill=1)
            mask = ImageChops.logical_xor(mask, m)
    out.paste(Image.new('RGBA', out.size, ((col >> 16) & 255, (col >> 8) & 255, col & 255, 255)),
              mask=mask.convert('L'))
    return out


costumes, images = [], {}
SW, SH = 480, 360
if len(argv) > 2:
    z = zipfile.ZipFile(argv[2])
    proj = json.loads(z.read('project.json'))
    stage = next(t for t in proj['targets'] if t['isStage'])
    for c in stage.get('comments', {}).values():
        if c['text'].rstrip().endswith('// _twconfig_'):
            opts = json.loads(c['text'].rstrip().splitlines()[-1][:-len(' // _twconfig_')])
            SW, SH = opts.get('width', SW), opts.get('height', SH)
    costumes = next(t for t in proj['targets'] if not t['isStage'])['costumes']
    for c in costumes:
        if c['md5ext'] in images:
            continue
        if c['dataFormat'] == 'png':
            images[c['md5ext']] = (Image.open(io.BytesIO(z.read(c['md5ext']))).convert('RGBA'), 1)
        elif c['dataFormat'] == 'svg' and b'<path' in z.read(c['md5ext']):
            images[c['md5ext']] = (svg_image(z.read(c['md5ext']).decode()), SVG_RES)

HW, HH = SW / 2, SH / 2
img = Image.new('RGBA', (SW * S, SH * S), (255, 255, 255, 255))
d = ImageDraw.Draw(img)
clamped = fenced = stamps = 0


def stamp(ci, x, y, size, direction, bright, ghost=0):
    global img, d, clamped, fenced, stamps
    c = costumes[ci]
    entry = images.get(c['md5ext'])
    if entry is None:
        return
    src, res = entry
    stamps += 1
    W, H = src.size[0] / res, src.size[1] / res
    s = size / 100
    lo, hi = min(1, max(5 / W, 5 / H)), min(720 / W, 540 / H)
    if not lo - 1e-9 <= s <= hi + 1e-9:
        clamped += 1
        s = min(max(s, lo), hi)
    th = math.radians(90 - direction)            # costume x axis, counter-clockwise from stage x
    ct, st = math.cos(th), math.sin(th)
    # sprite fencing, as in scratch-render getFencedPositionOfDrawable
    ex = s * (abs(W * ct) + abs(H * st)) / 2
    ey = s * (abs(W * st) + abs(H * ct)) / 2
    inset = math.floor(min(2 * ex, 2 * ey) / 2)
    sx, sy = HW - min(15, inset), HH - min(15, inset)
    if x + ex < -sx or x - ex > sx or y + ey < -sy or y - ey > sy:
        fenced += 1
    if bright:
        k = bright / 100 * 255
        rgb = src.convert('RGB').point(lambda v: max(0, min(255, round(v + k))))
        src = Image.merge('RGBA', (*rgb.split(), src.getchannel('A')))
    if ghost:
        k = 1 - max(0, min(100, ghost)) / 100
        src = Image.merge('RGBA', (*src.split()[:3], src.getchannel('A').point(lambda a: round(a * k))))
    cx, cy = c['rotationCenterX'] * res, c['rotationCenterY'] * res
    s = s / res          # image pixels per costume pixel
    # map each output pixel back to stage, then costume coordinates
    a = ct / (S * s)
    b = -st / (S * s)
    c0 = cx + ((-HW - x) * ct + (HH - y) * st) / s
    dd = st / (S * s)
    e = ct / (S * s)
    f0 = cy - (-(-HW - x) * st + (HH - y) * ct) / s
    layer = src.transform(img.size, Image.AFFINE, (a, b, c0, dd, e, f0),
                          resample=Image.NEAREST if res == 1 else Image.BILINEAR)
    img = Image.alpha_composite(img, layer)
    d = ImageDraw.Draw(img)


for item in r['lines']:
    if item[0] == 'S':
        stamp(*item[1:])
        continue
    x0, y0, x1, y1, col, size = item
    if size in (1, 3):            # scratch-render offsets pen lines of width 1 and 3
        x0, y0, x1, y1 = x0 + 0.5, y0 + 0.5, x1 + 0.5, y1 + 0.5
    alpha = (int(col) >> 24) & 255 or 255
    c = ((int(col) >> 16) & 255, (int(col) >> 8) & 255, int(col) & 255, alpha)
    draw = d
    if alpha < 255:              # translucent strokes blend, so draw them on their own layer
        layer = Image.new('RGBA', img.size, (0, 0, 0, 0))
        draw = ImageDraw.Draw(layer)
    w = max(1.0, min(1200.0, float(size))) * S
    p0 = ((x0 + HW) * S, (HH - y0) * S)
    p1 = ((x1 + HW) * S, (HH - y1) * S)
    h = w / 2
    if p0 != p1:          # exact width body, since PIL rounds line widths
        dx, dy = p1[0] - p0[0], p1[1] - p0[1]
        k = h / math.hypot(dx, dy)
        nx, ny = -dy * k, dx * k
        draw.polygon([(p0[0] + nx, p0[1] + ny), (p1[0] + nx, p1[1] + ny),
                      (p1[0] - nx, p1[1] - ny), (p0[0] - nx, p0[1] - ny)], fill=c)
    for px, py in (p0, p1):
        draw.ellipse([px - h, py - h, px + h, py + h], fill=c)
    if alpha < 255:
        img = Image.alpha_composite(img, layer)
        d = ImageDraw.Draw(img)
img = img.convert('RGB')
img = img.resize((SW * 2, SH * 2), Image.BILINEAR) if LQ else img.resize((SW, SH), Image.LANCZOS)
img.save(argv[1])
msg = f'{len(r["lines"])} items ({stamps} stamps) -> {argv[1]}'
if stamps:
    msg += f'   size-clamped: {clamped}  fenced: {fenced}'
print(msg)
