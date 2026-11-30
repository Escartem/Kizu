"""Asset loading: load(Path(...), options) reads a file at compile time.

The file extension picks the loader. load() evaluates to a pointer to the asset data,
and mem[p - 1] holds its kind (an ASSET_* constant). Paths are relative to the file
that contains the Path(...).
"""
import ast
import os

from compiler.assets.audio import AudioError, probe, synth_wav
from compiler.assets.hershey import parse_jhf
from compiler.assets.mesh import parse_obj, parse_uv_obj
from compiler.assets.skin import SkinError, read_anim, read_skin
from compiler.assets.png import PNGError, decode as png_decode
from compiler.assets.texture import slice_texture
from compiler.assets.ttf import FontError, TrueType, svg_path
from compiler.assets.ui import FIELDS as UI_FIELDS, UIError, parse_ui
from compiler.assets.world import LIGHT_SCALE, build_world, nearest_level, read_world, world_levels
from compiler.model import CompileError


ASSET_KINDS = {'mesh': 1, 'stroke_font': 2, 'vector_font': 3, 'texture': 4, 'sound': 5,
               'pixels': 6, 'uv_mesh': 7, 'ui': 8, 'world': 9, 'lightmap': 10, 'skin': 11, 'anim': 12}
EXT_KIND = {'.obj': 'mesh', '.jhf': 'stroke_font', '.ttf': 'vector_font', '.png': 'texture',
            '.wav': 'sound', '.mp3': 'sound', '.ui': 'ui',
            '.world': 'world', '.skin': 'skin', '.anim': 'anim'}
OPTIONS = {'mesh': {'color', 'fit'}, 'stroke_font': set(), 'vector_font': {'colors'},
           'texture': {'split'}, 'sound': set(), 'pixels': {'shades', 'mips'}, 'uv_mesh': {'fit', 'zup', 'scale'},
           'ui': set(), 'world': {'shades', 'dark', 'peak'}, 'skin': set(), 'anim': set()}
VARIANTS = {('texture', 'pixels'): 'pixels', ('mesh', 'uv'): 'uv_mesh'}   # load(..., pixels=1) and so on


def variant(kind, opts):
    """Asset kind after options that change the format, and the options left."""
    for (base, flag), k in VARIANTS.items():
        if kind == base and opts.get(flag):
            return k, {o: v for o, v in opts.items() if o != flag}
    return kind, opts
GLYPHS = [chr(c) for c in range(33, 127)]     # printable ASCII except space
EM_PX = 100                                  # glyph costume pixels per em


def half_size(img):
    """Image at half the width and height, each pixel the average of up to 2 by 2."""
    h, w = len(img), len(img[0])
    nh, nw = max(h // 2, 1), max(w // 2, 1)
    out = []
    for y in range(nh):
        row = []
        for x in range(nw):
            px = [img[min(y * 2 + dy, h - 1)][min(x * 2 + dx, w - 1)] for dy in (0, 1) for dx in (0, 1)]
            row.append(tuple(sum(p[c] for p in px) / 4 for c in range(3)))
        out.append(row)
    return out


class AssetMixin:
    # Compile-time paths
    def path_eval(self, n, quiet=False):
        """Absolute path of a compile-time path expression, or None when quiet."""
        base = os.path.dirname(os.path.abspath(self.path))
        if isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and n.func.id == 'Path':
            parts = []
            for a in n.args:
                if isinstance(a, ast.Constant) and isinstance(a.value, str):
                    parts.append(a.value)
                else:
                    sub = self.path_eval(a, True)
                    if sub is None:
                        if quiet:
                            return None
                        self.err(n, 'Path(...) takes string literals or other paths')
                    parts.append(sub)
            return os.path.normpath(os.path.join(base, *parts))
        if isinstance(n, ast.Name) and n.id in self.paths:
            return self.paths[n.id]
        if isinstance(n, ast.BinOp) and isinstance(n.op, ast.Div):
            left = self.path_eval(n.left, quiet)
            if left is None:
                return None
            if isinstance(n.right, ast.Constant) and isinstance(n.right.value, str):
                return os.path.normpath(os.path.join(left, n.right.value))
            right = self.path_eval(n.right, quiet)
            return None if right is None else os.path.normpath(os.path.join(left, right))
        if isinstance(n, ast.Constant) and isinstance(n.value, str):
            return os.path.normpath(os.path.join(base, n.value))
        if quiet:
            return None
        self.err(n, 'expected a path: Path("file"), a Path constant, or path / "name"')

    def is_path_expr(self, n):
        return (isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and n.func.id == 'Path') or (
            isinstance(n, ast.BinOp) and isinstance(n.op, ast.Div) and self.is_path_expr(n.left)) or (
            isinstance(n, ast.Name) and n.id in self.paths)

    def asset_kind_of(self, call):
        """Kind of asset a load call produces, without loading it."""
        fn = call.func.id
        legacy = {'load_obj': 'mesh', 'load_font': 'stroke_font', 'load_texture': 'texture'}
        if fn in legacy:
            return legacy[fn]
        if fn == 'synth':
            return 'sound'
        if fn == 'load' and call.args:
            p = self.path_eval(call.args[0], True)
            if p:
                flags = {kw.arg: self.const_eval(kw.value) for kw in call.keywords}
                return variant(EXT_KIND.get(os.path.splitext(p)[1].lower()), flags)[0]
        return None

    # Loading
    def bi_load(self, n):
        if len(n.args) != 1:
            self.err(n, 'load(Path("file.ext"), option=value, ...)')
        path = self.path_eval(n.args[0])
        opts = {}
        for kw in n.keywords:
            v = kw.value
            if isinstance(v, (ast.List, ast.Tuple)):
                vals = [self.const_eval(e) for e in v.elts]
                if None in vals:
                    self.err(n, f'load: {kw.arg}= must be constants')
                opts[kw.arg] = vals
            else:
                c = self.const_eval(v)
                if c is None:
                    self.err(n, f'load: {kw.arg}= must be a constant')
                opts[kw.arg] = c
        return ('num', self.load_asset(path, opts, n))

    def load_asset(self, path, opts, node):
        ext = os.path.splitext(path)[1].lower()
        kind = EXT_KIND.get(ext)
        rel = os.path.relpath(path, os.path.dirname(self.entry))
        if kind is None:
            self.err(node, f'load: no loader for {ext!r} files ({", ".join(sorted(EXT_KIND))})')
        kind, opts = variant(kind, opts)
        bad = set(opts) - OPTIONS[kind]
        if bad:
            self.err(node, f'load: {kind} assets take no option(s) {", ".join(sorted(bad))}'
                           f' (valid: {", ".join(sorted(OPTIONS[kind])) or "none"})')
        if not os.path.exists(path):
            self.err(node, f'load: cannot find {rel}')
        key = (path, repr(sorted(opts.items())))
        if key in self.asset_cache:
            return self.asset_cache[key]
        ptr = len(self.rom) + 1          # after the kind word
        info = {'path': rel, 'kind': kind, 'ptr': ptr, 'costumes': 0, 'sounds': 0,
                'bytes': os.path.getsize(path)}
        try:
            data = getattr(self, 'asset_' + kind)(path, opts, ptr, info)
        except (PNGError, FontError, AudioError, UIError, ValueError, KeyError, IndexError) as e:
            raise CompileError(f'{self.path}:{getattr(node, "lineno", "?")}: {rel}: {e}')
        ptr = info['ptr']               # a loader that loads other files first moves it
        self.rom.append(ASSET_KINDS[kind])
        self.rom.extend(data)
        info['words'] = len(data) + 1
        self.assets.append(info)
        self.asset_cache[key] = ptr
        return ptr

    # Loaders: (path, options, future pointer, info) to data words
    def asset_mesh(self, path, opts, ptr, info):
        return parse_obj(path, int(opts.get('color', 0xCCCCCC)), opts.get('fit', 0))

    def asset_uv_mesh(self, path, opts, ptr, info):
        return parse_uv_obj(path, opts.get('fit', 0), bool(opts.get('zup', 0)), opts.get('scale', 1))

    def asset_pixels(self, path, opts, ptr, info):
        """Texels in the _texels list, which the project file fills without the list limit.
        Returns [w, h, shades, levels, then first texel, width, height per level].
        shades=n stores n copies of each level, from full brightness down to 1/n.
        Levels are mipmaps, each half the size of the one before (mips=0 for one)."""
        shades = max(int(opts.get('shades', 1)), 1)
        return self.pixel_texture(path, [(shades - k) / shades for k in range(shades)],
                                  opts.get('mips', 1), info)

    def pixel_texture(self, path, brightness, mips, info):
        """Store a PNG in _texels: one copy per brightness, for each mipmap level."""
        with open(path, 'rb') as fh:
            w, h, rows = png_decode(fh.read())
        levels = [[[px[:3] for px in row] for row in rows]]
        while mips and (len(levels[-1]) > 1 or len(levels[-1][0]) > 1):
            levels.append(half_size(levels[-1]))
        texels = self.p.list_init.setdefault('_texels', [])
        self.p.lst('_texels')
        first = len(texels)
        desc = [w, h, len(brightness), len(levels)]
        for img in levels:
            desc += [len(texels), len(img[0]), len(img)]
            for f in brightness:
                for row in img:
                    for px in row:
                        r, g, b = (min(int(c * f + 0.5), 255) for c in px)
                        texels.append(r * 65536 + g * 256 + b)
        info['texels'] = len(texels) - first
        return desc

    def anim_data(self, values, info):
        """Append numbers to the _anim list, which the project file fills without the list
        limit, like _texels; returns the index of the first one."""
        data = self.p.list_init.setdefault('_anim', [])
        self.p.lst('_anim')
        first = len(data)
        data.extend(values)
        info['anim'] = len(values)
        return first

    def asset_skin(self, path, opts, ptr, info):
        """Bone weights for a uv mesh: [vertices, bones, first number in _anim].
        See src/compiler/assets/skin.py for the per vertex layout."""
        try:
            nv, bones, values = read_skin(path)
        except SkinError as e:
            raise CompileError(str(e))
        return [nv, bones, self.anim_data(values, info)]

    def asset_anim(self, path, opts, ptr, info):
        """Bone animation: [frames, bones, fps, first number in _anim]. Each frame holds a
        3x4 matrix (12 numbers, row by row) per bone."""
        try:
            frames, bones, fps, values = read_anim(path)
        except SkinError as e:
            raise CompileError(str(e))
        return [frames, bones, fps, self.anim_data(values, info)]

    def asset_world(self, path, opts, ptr, info):
        """A world exported by Blender (see src/compiler/assets/world.py). Its textures and
        lightmap are loaded first, so the world's own pointer is only known afterwards."""
        shades = max(int(opts.get('shades', 12)), 2)
        levels = world_levels(shades, opts.get('dark', 0.03), opts.get('peak', 1.3))
        doc = read_world(path)
        folder = os.path.dirname(path)
        mats = []
        for m in doc['materials']:
            mats.append(self.load_sub(os.path.join(folder, m['texture']), 'pixels',
                                      lambda p, i: self.pixel_texture(p, levels, 1, i)))
        lm = self.load_sub(os.path.join(folder, doc['lightmap']), 'lightmap',
                           lambda p, i: self.lightmap_texture(p, levels, i))
        base = len(self.rom) + 1
        info['ptr'] = base
        return build_world(doc, base, mats, lm, (self.rom[lm], self.rom[lm + 1]), levels)

    def load_sub(self, path, kind, loader):
        """Load a file that belongs to another asset into the static data; returns its pointer."""
        rel = os.path.relpath(path, os.path.dirname(self.entry))
        if not os.path.exists(path):
            raise CompileError(f'{self.path}: cannot find {rel}')
        ptr = len(self.rom) + 1
        info = {'path': rel, 'kind': kind, 'ptr': ptr, 'costumes': 0, 'sounds': 0,
                'bytes': os.path.getsize(path)}
        data = loader(path, info)
        self.rom.append(ASSET_KINDS[kind])
        self.rom.extend(data)
        info['words'] = len(data) + 1
        self.assets.append(info)
        return ptr

    def lightmap_texture(self, path, levels, info):
        """Grayscale lightmap (light stored with a 2.2 gamma) as shade indices in _texels:
        [w, h, first texel]."""
        with open(path, 'rb') as fh:
            w, h, rows = png_decode(fh.read())
        texels = self.p.list_init.setdefault('_texels', [])
        self.p.lst('_texels')
        first = len(texels)
        table = [nearest_level(levels, (g / 255) ** 2.2 * LIGHT_SCALE) for g in range(256)]
        for row in rows:
            texels.extend(table[px[0]] for px in row)
        info['texels'] = w * h
        return [w, h, first]

    def asset_ui(self, path, opts, ptr, info):
        """[count, mouse state, then one record of UI_FIELDS words per element]. Texts go
        in the _ui_text list, and ids are kept for ui_id()."""
        records, texts, ids = parse_ui(path)
        size = len(UI_FIELDS)
        lines = self.p.list_init.setdefault('_ui_text', [])
        self.p.lst('_ui_text')
        base = len(lines)
        lines.extend(texts)
        first = ptr + 2
        out = [len(records), 0]
        for r in records:
            r = list(r)
            r[UI_FIELDS.index('text')] += base
            k = UI_FIELDS.index('parent')
            r[k] = 0 if r[k] < 0 else first + r[k] * size
            out.extend(r)
        self.ui_ids[ptr] = {name: first + i * size for name, i in ids.items()}
        return out

    def bi_ui_id(self, n):
        """ui_id(UI, "name"): pointer to the element with that id, resolved at compile time."""
        if len(n.args) != 2 or not (isinstance(n.args[1], ast.Constant) and isinstance(n.args[1].value, str)):
            self.err(n, 'ui_id(UI, "element id")')
        ui = self.expr(n.args[0])
        if ui[0] != 'num' or int(ui[1]) not in self.ui_ids:
            self.err(n, 'ui_id: the first argument must be a loaded .ui file')
        ids = self.ui_ids[int(ui[1])]
        name = n.args[1].value
        if name not in ids:
            self.err(n, f'ui_id: no element {name!r} (ids: {", ".join(sorted(ids)) or "none"})')
        return ('num', ids[name])

    def asset_stroke_font(self, path, opts, ptr, info):
        return parse_jhf(path, ptr)

    def asset_texture(self, path, opts, ptr, info):
        with open(path, 'rb') as fh:
            w, h, rows = png_decode(fh.read())
        costumes, desc, slots = slice_texture(w, h, rows, bool(opts.get('split', 1)))
        tag = f'T{len(self.assets)}'
        for slot, k in slots:          # first costume of each mipmap level
            self.costume_patches.append((ptr + slot, len(self.p.bitmaps) + k))
        self.p.bitmaps += [(f'{tag} {c[0]}',) + tuple(c[1:]) for c in costumes]
        info['costumes'] = len(costumes)
        return desc

    def asset_vector_font(self, path, opts, ptr, info):
        """One SVG costume per printable character and color. All glyphs share one canvas,
        with the rotation center on the baseline at the left edge."""
        with open(path, 'rb') as fh:
            tt = TrueType(fh.read())
        colors = [int(c) for c in opts.get('colors', [0xFFFFFF])]
        k = EM_PX / tt.units
        asc, desc = tt.ascender * k, -tt.descender * k
        cap = tt.cap_height
        if not cap:
            hc = tt.contours(tt.glyph_id('H'))
            cap = max((p[1] for c in hc for p in c), default=tt.ascender * 0.7)
        cap *= k
        adv = [tt.advance(tt.glyph_id(chr(c))) * k for c in range(32, 127)]
        pad = 4
        W = int(max(adv) * 1.25 + 2 * pad + 0.999)
        H = int(asc + desc + 2 * pad + 0.999)
        ox, oy = pad + max(adv) * 0.125, pad + asc
        paths = [svg_path(tt.contours(tt.glyph_id(ch)), k, ox, oy) for ch in GLYPHS]
        tag = f'F{len(self.assets)}'
        self.costume_patches.append((ptr, len(self.p.bitmaps)))      # desc[0] is the first costume
        for ci, col in enumerate(colors):
            for ch, d in zip(GLYPHS, paths):
                svg = (f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" '
                       f'viewBox="0 0 {W} {H}"><rect width="{W}" height="{H}" fill="#000" '
                       f'fill-opacity="0"/><path d="{d}" fill="#{col & 0xFFFFFF:06x}"/></svg>')
                self.p.bitmaps.append((f'{tag} {ci} {ch}', svg.encode(), W, H, ox, oy, 'svg'))
        info['costumes'] = len(colors) * len(GLYPHS)
        # [first costume, color count, em px, cap px, ascent, descent, canvas w, canvas h,
        #  95 advances for chars 32 to 126, colors]
        return ([0, len(colors), EM_PX, round(cap, 3), round(asc, 3), round(desc, 3), W, H]
                + [round(a, 3) for a in adv] + colors)

    def asset_sound(self, path, opts, ptr, info):
        with open(path, 'rb') as fh:
            data = fh.read()
        fmt, rate, samples = probe(data, os.path.splitext(path)[1].lower())
        return self.add_sound(os.path.splitext(os.path.basename(path))[0], data, fmt, rate, samples, info)

    def bi_synth(self, n):
        """synth(wave, start_hz, end_hz, seconds, volume): a sound made at compile time.
        wave is "sine", "square", "saw", "triangle" or "noise"; the pitch slides from
        start_hz to end_hz and the sound fades out."""
        if len(n.args) != 5:
            self.err(n, 'synth(wave, start_hz, end_hz, seconds, volume)')
        args = self.const_args(n, 'synth')
        key = ('synth', repr(args))
        if key in self.asset_cache:
            return ('num', self.asset_cache[key])
        wave, f0, f1, seconds, volume = args
        try:
            data, rate, samples = synth_wav(wave, f0, f1, seconds, volume)
        except ValueError as e:
            self.err(n, f'synth: {e}')
        ptr = len(self.rom) + 1
        info = {'path': f'synth {wave} {f0}-{f1} Hz', 'kind': 'sound', 'ptr': ptr, 'costumes': 0,
                'sounds': 0, 'bytes': len(data)}
        words = self.add_sound(f'synth {len(self.p.sounds) + 1}', data, 'wav', rate, samples, info)
        self.rom.append(ASSET_KINDS['sound'])
        self.rom.extend(words)
        info['words'] = len(words) + 1
        self.assets.append(info)
        self.asset_cache[key] = ptr
        return ('num', ptr)

    def add_sound(self, name, data, fmt, rate, samples, info):
        """Add a sound to the project and return its data words [sound number, seconds]."""
        names = {s['name'] for s in self.p.sounds}
        base, i = name, 2
        while name in names:
            name = f'{base}{i}'
            i += 1
        self.p.sounds.append({'name': name, 'data': data, 'format': fmt, 'rate': rate,
                              'samples': samples})
        info['sounds'] = 1
        return [len(self.p.sounds), round(samples / rate, 4)]

    # Shorthand loaders
    def _legacy_path(self, n, what):
        if not n.args or not isinstance(n.args[0], ast.Constant) or not isinstance(n.args[0].value, str):
            self.err(n, f'{what}("file", ...)')
        return self.path_eval(n.args[0])

    def bi_load_font(self, n):
        """load_font("file.jhf") is load(Path("file.jhf"))."""
        return ('num', self.load_asset(self._legacy_path(n, 'load_font'), {}, n))

    def bi_load_texture(self, n):
        """load_texture("file.png") is load(Path("file.png"))."""
        return ('num', self.load_asset(self._legacy_path(n, 'load_texture'), {}, n))

    def bi_load_obj(self, n):
        """load_obj("file.obj", color, fit) is load(Path("file.obj"), color=color, fit=fit)."""
        path = self._legacy_path(n, 'load_obj')
        rest = [self.const_eval(a) for a in n.args[1:]]
        if not 1 <= len(rest) <= 2 or None in rest:
            self.err(n, 'load_obj("file.obj", color) or load_obj("file.obj", color, fit_radius)')
        opts = {'color': rest[0]}
        if len(rest) == 2:
            opts['fit'] = rest[1]
        return ('num', self.load_asset(path, opts, n))
