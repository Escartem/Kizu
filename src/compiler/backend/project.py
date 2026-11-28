"""The Scratch project being built: block store, naming, sb3 serialization."""
import hashlib
import json
import string
import zipfile

from compiler.tables import LIST_LIMIT
from compiler.version import VERSION


# The pen costume is large and transparent, so fencing lets the pen go far off stage.
SPRITE_HALF = 1000


SVG_SPRITE = ('<svg version="1.1" width="{0}" height="{0}" viewBox="0 0 {0} {0}" '
              'xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink">'
              '<rect width="{0}" height="{0}" fill="#000" fill-opacity="0"/></svg>'
              ).format(2 * SPRITE_HALF)


# Costume 2 is a small "sizer" used by unfence() and to measure the stage.
def _sizer():
    import zlib
    import struct
    raw = b''.join(b'\x00' + b'\x00' * 64 for _ in range(16))

    def chunk(kind, body):
        return struct.pack('>I', len(body)) + kind + body + struct.pack('>I', zlib.crc32(kind + body))
    png = (b'\x89PNG\r\n\x1a\n' + chunk(b'IHDR', struct.pack('>IIBBBBB', 16, 16, 8, 6, 0, 0, 0))
           + chunk(b'IDAT', zlib.compress(raw, 9)) + chunk(b'IEND', b''))
    return (png, 16, 16, 8, 8)


SIZER = _sizer()
SIZER_COSTUME = 2


SVG_STAGE = ('<svg version="1.1" width="480" height="360" viewBox="0 0 480 360" '
             'xmlns="http://www.w3.org/2000/svg" '
             'xmlns:xlink="http://www.w3.org/1999/xlink"></svg>')


def fmt(v):
    if isinstance(v, bool):
        return '1' if v else '0'
    if isinstance(v, int):
        return str(v)
    if isinstance(v, float):
        if v != v:
            return 'NaN'
        if v in (float('inf'), float('-inf')):      # JavaScript spelling, Scratch reads 'inf' as text
            return 'Infinity' if v > 0 else '-Infinity'
        if v.is_integer() and abs(v) < 1e15:
            return str(int(v))
        return repr(v)
    return str(v)


ALPHA = string.ascii_letters


ALNUM = ALPHA + string.digits


def short(n):
    """Short unique name for n: a to Z, then ab, bb, and so on."""
    head, q, tail = ALPHA[n % 52], n // 52, ''
    while q:
        tail = ALNUM[q % 62] + tail
        q //= 62
    return head + tail


class Project:
    def __init__(self, minify=True):
        self.blocks = {}
        self.vars = {}        # logical name: id
        self.lists = {}       # logical name: id
        self.names = {}       # logical name: name shown in Scratch
        self.list_init = {}   # logical list name: initial contents
        self.boolean = set()  # ids of blocks that yield booleans
        self.minify = minify
        self.glyph_costumes = False   # one costume per printable char, for ord()
        self.bitmaps = []             # extra costumes: (name, data, w, h, cx, cy)
        self.tw_options = {}          # TurboWarp project settings (tw_config)
        self.sounds = []              # {'name', 'data', 'format', 'rate', 'samples'}
        self.channels = 0             # sound channel sprites, see channel_sprite
        self.stats = {}
        self.note = None              # build info for the stage note, set by the compiler
        self._n = 0

    def uid(self, p=''):
        self._n += 1
        return short(self._n) if self.minify else f'{p}{self._n}'

    def disp(self, name):
        if name not in self.names:
            self.names[name] = short(len(self.names)) if self.minify else name
        return self.names[name]

    def var(self, name):
        if name not in self.vars:
            self.vars[name] = self.uid('v')
            self.disp(name)
        return self.vars[name]

    def lst(self, name):
        if name not in self.lists:
            self.lists[name] = self.uid('l')
            self.disp(name)
        return self.lists[name]

    def vref(self, name):
        return [self.disp(name), self.var(name)]

    def lref(self, name):
        return [self.disp(name), self.lst(name)]

    def mk(self, opcode, inputs=None, fields=None, mutation=None,
           shadow=False, top=False, pos=(0, 0)):
        bid = self.uid('b')
        b = {'opcode': opcode, 'next': None, 'parent': None,
             'inputs': inputs or {}, 'fields': fields or {},
             'shadow': shadow, 'topLevel': top}
        if top:
            b['x'], b['y'] = pos
        if mutation is not None:
            b['mutation'] = mutation
        self.blocks[bid] = b
        for v in b['inputs'].values():
            for ref in v[1:]:
                if isinstance(ref, str):
                    self.blocks[ref]['parent'] = bid
        return bid

    def channel_sprite(self, k, bid, costume, sounds):
        """Sound channel k: a hidden sprite whose only script, on the broadcast bid, reads
        its 4 items of the _snd list (sound number, volume, pitch, pan), sets its own
        volume and effects, and starts the sound if the number is above 0, then sets the
        number back to 0."""
        lst = [self.disp('_snd'), self.lst('_snd')]
        name = f'kizu sound {k}'
        b = {}

        def block(key, opcode, inputs=None, fields=None, parent=None, nxt=None, shadow=False):
            b[f'c{k}{key}'] = {'opcode': opcode, 'next': nxt and f'c{k}{nxt}',
                               'parent': parent and f'c{k}{parent}', 'inputs': inputs or {},
                               'fields': fields or {}, 'shadow': shadow, 'topLevel': False}

        def item(key, parent, i):
            block(key, 'data_itemoflist', {'INDEX': [1, [7, str(k * 4 + i)]]}, {'LIST': lst}, parent)

        block('h', 'event_whenbroadcastreceived', fields={'BROADCAST_OPTION': [name, bid]}, nxt='v')
        b[f'c{k}h'].update(topLevel=True, x=0, y=0)
        block('v', 'sound_setvolumeto', {'VOLUME': [3, f'c{k}vi', [4, '100']]}, parent='h', nxt='p')
        item('vi', 'v', 2)
        block('p', 'sound_seteffectto', {'VALUE': [3, f'c{k}pi', [4, '0']]},
              {'EFFECT': ['PITCH', None]}, parent='v', nxt='n')
        item('pi', 'p', 3)
        block('n', 'sound_seteffectto', {'VALUE': [3, f'c{k}ni', [4, '0']]},
              {'EFFECT': ['PAN', None]}, parent='p', nxt='if')
        item('ni', 'n', 4)
        block('if', 'control_if', {'CONDITION': [2, f'c{k}gt'], 'SUBSTACK': [2, f'c{k}play']}, parent='n')
        block('gt', 'operator_gt', {'OPERAND1': [3, f'c{k}si', [10, '']], 'OPERAND2': [1, [10, '0']]},
              parent='if')
        item('si', 'gt', 1)
        # a number must reach the sound menu as a number, so it goes through an add
        block('play', 'sound_play', {'SOUND_MENU': [3, f'c{k}add', f'c{k}menu']}, parent='if', nxt='clr')
        # done with this sound: later setting changes must not start it again
        block('clr', 'data_replaceitemoflist', {'INDEX': [1, [7, str(k * 4 + 1)]], 'ITEM': [1, [10, '0']]},
              {'LIST': lst}, parent='play')
        block('add', 'operator_add', {'NUM1': [3, f'c{k}sj', [4, '']], 'NUM2': [1, [4, '0']]},
              parent='play')
        item('sj', 'add', 1)
        block('menu', 'sound_sounds_menu', fields={'SOUND_MENU': [sounds[0]['name'] if sounds else '', None]},
              parent='play', shadow=True)
        return {'isStage': False, 'name': f'Kizu sound {k}', 'variables': {}, 'lists': {},
                'broadcasts': {}, 'blocks': b, 'comments': {}, 'currentCostume': 0,
                'costumes': [costume], 'sounds': sounds, 'volume': 100, 'layerOrder': 2 + k,
                'visible': False, 'x': 0, 'y': 0, 'size': 100, 'direction': 90,
                'draggable': False, 'rotationStyle': 'all around'}

    def chain(self, ids):
        for a, b in zip(ids, ids[1:]):
            self.blocks[a]['next'] = b
            self.blocks[b]['parent'] = a
        return ids[0] if ids else None

    def drop(self, bid):
        """Delete a detached reporter and its inputs."""
        b = self.blocks.pop(bid, None)
        if not b:
            return
        self.boolean.discard(bid)
        for v in b['inputs'].values():
            for ref in v[1:]:
                if isinstance(ref, str):
                    self.drop(ref)

    def symbols(self):
        """Scratch name of a variable or list."""
        return dict(self.names)

    def project_json(self):
        stage_costume, stage_file = _costume('backdrop1', SVG_STAGE, 240, 180)
        sprite_costume, sprite_file = _costume('costume1', SVG_SPRITE, SPRITE_HALF, SPRITE_HALF)
        costumes = [sprite_costume]
        files = {stage_file[0]: stage_file[1], sprite_file[0]: sprite_file[1]}
        bitmaps = [('sizer',) + SIZER] + self.bitmaps
        # shares the pen costume asset
        glyphs = [dict(sprite_costume, name=chr(c)) for c in range(33, 127)] if self.glyph_costumes else []
        for k, entry in enumerate(bitmaps):
            name, data, w, h, cx, cy = entry[:6]
            ext = entry[6] if len(entry) > 6 else 'png'
            if k == 1:            # glyphs sit right after the sizer
                costumes += glyphs
                glyphs = []
            md5 = hashlib.md5(data).hexdigest()
            files[md5 + '.' + ext] = data
            costumes.append({'name': name, 'bitmapResolution': 1, 'dataFormat': ext,
                             'assetId': md5, 'md5ext': md5 + '.' + ext,
                             'rotationCenterX': cx, 'rotationCenterY': cy})
        sounds = []
        for snd in self.sounds:
            md5 = hashlib.md5(snd['data']).hexdigest()
            files[md5 + '.' + snd['format']] = snd['data']
            sounds.append({'name': snd['name'], 'assetId': md5, 'dataFormat': snd['format'],
                           'format': '', 'rate': snd['rate'], 'sampleCount': snd['samples'],
                           'md5ext': md5 + '.' + snd['format']})
        costumes += glyphs
        stage = {
            'isStage': True, 'name': 'Stage',
            'variables': {vid: [self.disp(n), 0] for n, vid in self.vars.items()},
            'lists': {lid: [self.disp(n), list(self.list_init.get(n, []))]
                      for n, lid in self.lists.items()},
            'broadcasts': {}, 'blocks': {}, 'comments': self.tw_comment(),
            'currentCostume': 0, 'costumes': [stage_costume], 'sounds': [],
            'volume': 100, 'layerOrder': 0, 'tempo': 60,
            'videoTransparency': 50, 'videoState': 'on',
            'textToSpeechLanguage': None,
        }
        sprite = {
            'isStage': False, 'name': 'Kizu', 'variables': {}, 'lists': {},
            'broadcasts': {}, 'blocks': self.blocks, 'comments': {},
            'currentCostume': 0, 'costumes': costumes, 'sounds': sounds,
            'volume': 100, 'layerOrder': 1, 'visible': False, 'x': 0, 'y': 0,
            'size': 100, 'direction': 90, 'draggable': False,
            'rotationStyle': 'all around',
        }
        targets = [stage, sprite]
        for k in range(self.channels):
            bid = f'kizu_sound_{k}'
            stage['broadcasts'][bid] = f'kizu sound {k}'
            targets.append(self.channel_sprite(k, bid, sprite_costume, sounds))
        stage['comments'].update(self.build_note(targets, len(files)))
        proj = {
            'targets': targets, 'monitors': [], 'extensions': ['pen'],
            'meta': {'semver': '3.0.0', 'vm': '0.2.0', 'agent': f'kizu {VERSION}'},
        }
        return proj, list(files.items())

    def first_bitmap_costume(self):
        """Costume number of the first bitmap: after the pen, the sizer and the ord() glyphs."""
        return 3 + (94 if self.glyph_costumes else 0)

    def tw_comment(self):
        """The stage comment where TurboWarp reads its project settings."""
        if not self.tw_options:
            return {}
        text = ('Configuration for https://turbowarp.org/\nYou can move, resize, and minimize this '
                'comment, but don\'t edit it by hand. This comment can be deleted to remove the '
                'stored settings.\n' + json.dumps(self.tw_options, separators=(',', ':'))
                + ' // _twconfig_')
        return {'twconfig': {'blockId': None, 'x': 50, 'y': 50, 'width': 350, 'height': 170,
                             'minimized': False, 'text': text}}

    def build_note(self, targets, files):
        """Stage comment with the Kizu version, build time and project stats."""
        if not self.note:
            return {}
        n = self.note
        blocks = sum(len(t['blocks']) for t in targets)
        costumes = sum(len(t['costumes']) for t in targets)
        bank = 'bank' if n['banks'] == 1 else 'banks'
        lines = [f'Built with Kizu {VERSION}', n['time'], f'source: {n["source"]}',
                 f'{blocks} blocks, {len(self.vars)} variables, {len(self.lists)} lists',
                 f'{costumes} costumes, {len(self.sounds)} sounds, {files} asset files',
                 f'static data: {n["rom"]} words, heap: {n["banks"]} {bank} of {LIST_LIMIT} words']
        if self.stats:
            lines.append(f'cleanup removed {self.stats["blocks"]} blocks, '
                         f'{self.stats["declarations"]} variables and lists')
        lines.append('https://github.com/Escartem/Kizu')
        return {'kizu_build': {'blockId': None, 'x': 420, 'y': 50, 'width': 350, 'height': 200,
                               'minimized': False, 'text': '\n'.join(lines)}}

    def write_sb3(self, path):
        proj, assets = self.project_json()
        with zipfile.ZipFile(path, 'w', zipfile.ZIP_DEFLATED) as z:
            z.writestr('project.json', json.dumps(proj, separators=(',', ':')))
            for name, data in assets:
                z.writestr(name, data)


def _costume(name, svg, cx, cy):
    md5 = hashlib.md5(svg.encode()).hexdigest()
    c = {'name': name, 'bitmapResolution': 1, 'dataFormat': 'svg',
         'assetId': md5, 'md5ext': md5 + '.svg',
         'rotationCenterX': cx, 'rotationCenterY': cy}
    return c, (md5 + '.svg', svg)
