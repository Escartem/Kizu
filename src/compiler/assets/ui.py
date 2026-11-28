"""UI layout files (.ui) to static data for the gui library.

One element per line, children indented under their parent:

    theme button radius=6 color=#2B3245
    panel menu w=260 layout=column gap=10 padding=16
      label title text="KIZU" size=22 color=#FFC94A
      button play text="Play"
      slider volume min=0 max=100 value=80

A line is a type, an optional id, then key=value pairs. `theme <type> key=value` sets
defaults for the elements after it. See API.md for the types and keys.
"""
import shlex

KINDS = {'panel': 1, 'label': 2, 'button': 3, 'bar': 4, 'slider': 5, 'toggle': 6}
# word order of an element; must match the UiEl struct in src/lib/gui/widgets.py
FIELDS = ['kind', 'parent', 'anchor', 'x', 'y', 'w', 'h', 'visible', 'text', 'size',
          'color', 'color2', 'color3', 'tcolor', 'radius', 'border', 'value', 'vmin', 'vmax',
          'hover', 'pressed', 'clicked', 'changed', 'ax', 'ay', 'shown']
ANCHORS = {'center': (0, 0), 'top': (0, 1), 'bottom': (0, -1), 'left': (-1, 0), 'right': (1, 0),
           'top_left': (-1, 1), 'top_right': (1, 1), 'bottom_left': (-1, -1), 'bottom_right': (1, -1)}
DEFAULTS = {
    'panel': {'w': 240, 'h': 160, 'color': 0x151922, 'radius': 10, 'border': 0, 'color3': 0x3A4256},
    'label': {'size': 12, 'color': 0xFFFFFF},
    'button': {'w': 180, 'h': 32, 'size': 12, 'color': 0x2B3245, 'color2': 0x3B4562,
               'color3': 0x1E2433, 'tcolor': 0xFFFFFF, 'radius': 8},
    'bar': {'w': 180, 'h': 12, 'color': 0x4FC3F7, 'color2': 0x2A3040, 'radius': 6, 'value': 1,
            'vmax': 1},
    'slider': {'w': 180, 'h': 6, 'size': 12, 'color': 0x4FC3F7, 'color2': 0x2A3040,
               'color3': 0xFFFFFF, 'radius': 3, 'value': 0, 'vmax': 1},
    'toggle': {'h': 16, 'size': 12, 'color': 0x4FC3F7, 'color2': 0x2A3040, 'tcolor': 0xFFFFFF,
               'radius': 4},
}
# file keys that are stored under another field name
ALIASES = {'hover': 'color2', 'back': 'color2', 'press': 'color3', 'knob': 'color3',
           'border_color': 'color3', 'text_color': 'tcolor', 'min': 'vmin', 'max': 'vmax'}
COLORS = {'color', 'color2', 'color3', 'tcolor'}
LAYOUT_KEYS = {'layout', 'gap', 'padding'}


class UIError(ValueError):
    pass


def parse_value(key, v, line):
    if key in COLORS:
        v = v.strip()
        if v.startswith('#'):
            return int(v[1:], 16)
        return int(v, 0)
    if key == 'anchor':
        if v not in ANCHORS:
            raise UIError(f'line {line}: anchor must be one of {", ".join(ANCHORS)}')
        return v
    if key in ('text', 'layout'):
        return v
    if v.lower() in ('yes', 'true', 'on'):
        return 1
    if v.lower() in ('no', 'false', 'off'):
        return 0
    try:
        return float(v) if '.' in v else int(v)
    except ValueError:
        raise UIError(f'line {line}: {key}={v!r} is not a number') from None


def parse_line(text, line):
    try:
        toks = shlex.split(text)
    except ValueError as e:
        raise UIError(f'line {line}: {e}') from None
    kind, ident, keys = toks[0], None, {}
    rest = toks[1:]
    if kind == 'theme':
        if not rest or rest[0] not in KINDS:
            raise UIError(f'line {line}: theme needs an element type ({", ".join(KINDS)})')
        kind = 'theme:' + rest[0]
        rest = rest[1:]
    elif kind not in KINDS:
        raise UIError(f'line {line}: unknown element {kind!r} ({", ".join(KINDS)})')
    if rest and '=' not in rest[0]:
        ident, rest = rest[0], rest[1:]
    for tok in rest:
        if '=' not in tok:
            raise UIError(f'line {line}: expected key=value, got {tok!r}')
        k, v = tok.split('=', 1)
        k = ALIASES.get(k, k)
        if k not in FIELDS and k not in LAYOUT_KEYS and k != 'anchor':
            raise UIError(f'line {line}: unknown key {k!r}')
        keys[k] = parse_value(k, v, line)
    return kind, ident, keys


def height_of(n):
    """Height a column layout gives an element."""
    if n['kind'] == 'label':
        return n['size'] * 1.6
    if n['kind'] == 'toggle':
        return max(n['h'], n['size'] * 1.6)
    if n['kind'] == 'slider':
        return n['h'] + 12
    return n['h']


def parse_ui(path):
    """(element records, texts, {id: element index}) for a .ui file."""
    theme = {k: dict(v) for k, v in DEFAULTS.items()}
    nodes, stack = [], []          # stack of (indent, node)
    with open(path, encoding='utf-8') as fh:
        for line, raw in enumerate(fh, 1):
            body = raw.rstrip()
            if not body.strip() or body.lstrip().startswith('#'):
                continue
            indent = len(body) - len(body.lstrip())
            kind, ident, keys = parse_line(body.strip(), line)
            if kind.startswith('theme:'):
                theme[kind[6:]].update(keys)
                continue
            while stack and stack[-1][0] >= indent:
                stack.pop()
            parent = stack[-1][1] if stack else None
            if parent and parent['kind'] != 'panel':
                raise UIError(f'line {line}: only panels can hold other elements')
            n = dict(theme[kind], kind=kind, id=ident, keys=keys, parent=parent, children=[],
                     line=line, index=len(nodes))
            n.update(keys)
            nodes.append(n)
            if parent:
                parent['children'].append(n)
            stack.append((indent, n))
    ids = {}
    for n in nodes:
        if n['id']:
            if n['id'] in ids:
                raise UIError(f'line {n["line"]}: id {n["id"]!r} is used twice')
            ids[n['id']] = n['index']
    for n in reversed(nodes):      # children first, so panels know their content height
        if n['kind'] == 'panel' and n.get('layout') == 'column':
            _column(n)
    records, texts = [], []
    for n in nodes:
        hx, hy = ANCHORS[n.get('anchor', 'center')]
        vals = {f: 0 for f in FIELDS}
        vals.update({k: v for k, v in n.items() if k in FIELDS})
        vals['kind'] = KINDS[n['kind']]
        vals['parent'] = -1 if n['parent'] is None else n['parent']['index']
        vals['anchor'] = (hx + 1) + (hy + 1) * 3
        vals['visible'] = n.get('visible', 1)
        vals['text'] = len(texts)
        texts.append(str(n.get('text', '')))
        if n['kind'] == 'label':
            vals['h'] = vals['size']
        if n['kind'] == 'slider':
            vals['value'] = min(max(vals['value'], vals['vmin']), vals['vmax'])
        records.append([vals[f] for f in FIELDS])
    return records, texts, ids


def _column(panel):
    """Stack the children of a panel from its top, gap apart, inside its padding."""
    gap = panel.get('gap', 8)
    pad = panel.get('padding', 12)
    y = -pad
    for c in panel['children']:
        hx, _ = ANCHORS[c.get('anchor', 'center')]
        slot = height_of(c)
        box = c['size'] if c['kind'] == 'label' else c['h']
        c['anchor'] = {-1: 'top_left', 0: 'top', 1: 'top_right'}[hx]
        c['x'] = c.get('x', 0) - hx * pad
        c['y'] = c.get('y', 0) + y - (slot - box) / 2       # centered in its slot
        c['h'] = box
        y -= slot + gap
    if 'h' not in panel['keys']:
        panel['h'] = -y - gap + pad if panel['children'] else pad * 2
