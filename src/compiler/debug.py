"""Debug views of a compilation, written by the CLI to <name>.debug.<view>.

    py      the source after lowering: rewritten returns, folded constants, struct layouts
    pseudo  the final blocks as readable code, with the original names
    assets  what each loaded file became, and the project totals
"""
import ast
import json


BIN = {'operator_add': '+', 'operator_subtract': '-', 'operator_multiply': '*',
       'operator_divide': '/', 'operator_mod': '%', 'operator_lt': '<', 'operator_gt': '>',
       'operator_equals': '==', 'operator_and': 'and', 'operator_or': 'or'}
SIMPLE = {'sensing_timer': 'timer()', 'sensing_dayssince2000': 'days_since_2000()',
          'motion_xposition': 'x_position()', 'motion_yposition': 'y_position()',
          'sensing_mousex': 'mouse_x()', 'sensing_mousey': 'mouse_y()',
          'sensing_mousedown': 'mouse_down()', 'sensing_answer': 'answer()',
          'sound_volume': 'volume()'}
STMT0 = {'pen_penDown': 'pen_down()', 'pen_penUp': 'pen_up()', 'pen_clear': 'pen_clear()',
         'pen_stamp': 'stamp()', 'sound_stopallsounds': 'stop_sounds()',
         'control_forever': None}


def dump(compiler, project, what):
    out = []
    for w in what:
        out.append(f'# ===================== {w} =====================')
        out.append(VIEWS[w](compiler, project))
    return '\n'.join(out) + '\n'


# py view
def dump_py(c, p):
    lines = []
    if c.consts:
        lines.append('# compile-time constants (folded into the code)')
        for k, v in sorted(c.consts.items()):
            lines.append(f'{k} = {v!r}')
        lines.append('')
    if c.paths:
        lines.append('# paths')
        for k, v in sorted(c.paths.items()):
            lines.append(f'{k} = Path({v!r})')
        lines.append('')
    for S in c.structs.values():
        lines.append(f'class {S.name}:          # {S.size} words')
        for i, f in enumerate(S.fields):
            t = S.types.get(f)
            lines.append(f'    {f}: {_tname(t)}   # +{i}')
        lines.append('')
    lines.append('# ---- main (green flag) ----')
    for s, _ in c.main:
        lines.append(ast.unparse(s))
    for f in c.funcs.values():
        if not f.queued:
            continue
        lines.append('')
        flags = [x for x, on in (('@recursive', f.recursive), ('@nowarp', not f.warp)) if on]
        params = ', '.join(x + (f': {_tname(f.vtypes[x])}' if f.vtypes.get(x) else '') for x in f.params)
        ret = f' -> {_tname(f.rtype)}' if f.rtype else ''
        lines.extend(flags)
        lines.append(f'def {f.name}({params}){ret}:')
        typed = {k: v for k, v in f.vtypes.items() if k not in f.params}
        if typed:
            lines.append('    # locals: ' + ', '.join(f'{k}: {_tname(v)}' for k, v in sorted(typed.items())))
        body = ast.unparse(ast.Module(body=f.body, type_ignores=[])) or 'pass'
        lines.extend('    ' + ln for ln in body.split('\n'))
    skipped = sorted(f.name for f in c.funcs.values() if not f.queued)
    if skipped:
        lines.append('')
        lines.append(f'# not compiled (never called): {", ".join(skipped)}')
    return '\n'.join(lines)


def _tname(t):
    if t is None:
        return 'num'
    if isinstance(t, tuple):
        return f'list[{t[1]}]'
    return t


# pseudo view
class _Decompiler:
    def __init__(self, c, p):
        self.B = p.blocks
        self.vname = {i: n for n, i in p.vars.items()}
        self.lname = {i: n for n, i in p.lists.items()}
        self.procs = {f.proccode: f for f in c.funcs.values() if f.proccode}
        self.fn = None

    def name_of(self, ref):
        return (self.vname if ref[0] == 12 else self.lname).get(ref[2], ref[1])

    def inp(self, b, key):
        v = b['inputs'].get(key)
        if not v:
            return '?'
        ref = v[1]
        if isinstance(ref, list):
            if ref[0] in (12, 13):
                return self.name_of(ref)
            val = ref[1]
            try:
                float(val)
                return str(val)
            except (TypeError, ValueError):
                return repr(val)
        if ref is None:
            return '?'
        return self.expr(ref)

    def field(self, b, key):
        f = b['fields'][key]
        if key == 'VARIABLE':
            return self.vname.get(f[1], f[0])
        if key == 'LIST':
            return self.lname.get(f[1], f[0])
        return f[0]

    def expr(self, bid):
        b = self.B[bid]
        op = b['opcode']
        if op in BIN:
            k = ('NUM1', 'NUM2') if 'NUM1' in b['inputs'] else ('OPERAND1', 'OPERAND2')
            return f'({self.inp(b, k[0])} {BIN[op]} {self.inp(b, k[1])})'
        if op in SIMPLE:
            return SIMPLE[op]
        if op == 'operator_not':
            return f'not {self.inp(b, "OPERAND")}'
        if op == 'operator_mathop':
            return f'{self.field(b, "OPERATOR")}({self.inp(b, "NUM")})'
        if op == 'operator_random':
            return f'random({self.inp(b, "FROM")}, {self.inp(b, "TO")})'
        if op == 'operator_round':
            return f'round({self.inp(b, "NUM")})'
        if op == 'operator_join':
            return f'join({self.inp(b, "STRING1")}, {self.inp(b, "STRING2")})'
        if op == 'operator_letter_of':
            return f'letter({self.inp(b, "LETTER")}, {self.inp(b, "STRING")})'
        if op == 'operator_length':
            return f'length({self.inp(b, "STRING")})'
        if op == 'data_itemoflist':
            return f'{self.field(b, "LIST")}[{self.inp(b, "INDEX")}]'
        if op == 'data_lengthoflist':
            return f'len({self.field(b, "LIST")})'
        if op == 'data_itemnumoflist':
            return f'{self.field(b, "LIST")}.index_of({self.inp(b, "ITEM")})'
        if op == 'data_listcontainsitem':
            return f'({self.inp(b, "ITEM")} in {self.field(b, "LIST")})'
        if op == 'argument_reporter_string_number':
            v = self.field(b, 'VALUE')
            if self.fn:
                back = {d: n for n, d in self.fn.argmap.items()}
                return back.get(v, v)
            return v
        if op == 'looks_costumenumbername':
            return 'costume_number()'
        if op == 'sensing_keypressed':
            return f'key_pressed({self.inp(b, "KEY_OPTION")})'
        if op in ('sensing_keyoptions', 'looks_costume', 'sound_sounds_menu'):
            return repr(next(iter(b['fields'].values()))[0])
        return f'<{op}>'

    def stmts(self, bid, ind):
        out = []
        while bid:
            b = self.B[bid]
            op = b['opcode']
            pad = '    ' * ind

            def sub(k):
                v = b['inputs'].get(k)
                return self.stmts(v[1], ind + 1) if v and v[1] else [pad + '    pass']
            if op == 'data_setvariableto':
                out.append(f'{pad}{self.field(b, "VARIABLE")} = {self.inp(b, "VALUE")}')
            elif op == 'data_changevariableby':
                out.append(f'{pad}{self.field(b, "VARIABLE")} += {self.inp(b, "VALUE")}')
            elif op == 'data_replaceitemoflist':
                out.append(f'{pad}{self.field(b, "LIST")}[{self.inp(b, "INDEX")}] = {self.inp(b, "ITEM")}')
            elif op == 'data_addtolist':
                out.append(f'{pad}{self.field(b, "LIST")}.append({self.inp(b, "ITEM")})')
            elif op == 'data_insertatlist':
                out.append(f'{pad}{self.field(b, "LIST")}.insert({self.inp(b, "INDEX")}, {self.inp(b, "ITEM")})')
            elif op == 'data_deletealloflist':
                out.append(f'{pad}{self.field(b, "LIST")}.clear()')
            elif op == 'data_deleteoflist':
                out.append(f'{pad}del {self.field(b, "LIST")}[{self.inp(b, "INDEX")}]')
            elif op == 'control_if':
                out.append(f'{pad}if {self.inp(b, "CONDITION")}:')
                out += sub('SUBSTACK')
            elif op == 'control_if_else':
                out.append(f'{pad}if {self.inp(b, "CONDITION")}:')
                out += sub('SUBSTACK')
                out.append(f'{pad}else:')
                out += sub('SUBSTACK2')
            elif op == 'control_repeat':
                out.append(f'{pad}repeat {self.inp(b, "TIMES")}:')
                out += sub('SUBSTACK')
            elif op == 'control_repeat_until':
                out.append(f'{pad}repeat until {self.inp(b, "CONDITION")}:')
                out += sub('SUBSTACK')
            elif op == 'control_forever':
                out.append(f'{pad}forever:')
                out += sub('SUBSTACK')
            elif op == 'control_wait':
                out.append(f'{pad}wait({self.inp(b, "DURATION")})')
            elif op == 'procedures_call':
                f = self.procs.get(b['mutation']['proccode'])
                ids = json.loads(b['mutation']['argumentids'])
                args = ', '.join(self.inp(b, i) for i in ids)
                out.append(f'{pad}{f.name if f else b["mutation"]["proccode"]}({args})')
            elif op == 'procedures_definition':
                proto = self.B[b['inputs']['custom_block'][1]]['mutation']
                f = self.procs.get(proto['proccode'])
                self.fn = f
                name = f.name if f else proto['proccode']
                params = ', '.join(f.params) if f else ''
                warp = '' if proto.get('warp') == 'true' else '   # no warp'
                out.append(f'{pad}def {name}({params}):{warp}')
                ind += 1
                pad = '    ' * ind
            elif op == 'event_whenflagclicked':
                self.fn = None
                out.append(f'{pad}when flag clicked:')
                ind += 1
                pad = '    ' * ind
            elif op in STMT0 and STMT0[op]:
                out.append(pad + STMT0[op])
            elif op == 'pen_setPenColorToColor':
                out.append(f'{pad}pen_color({self.inp(b, "COLOR")})')
            elif op == 'pen_setPenSizeTo':
                out.append(f'{pad}pen_size({self.inp(b, "SIZE")})')
            elif op == 'motion_gotoxy':
                out.append(f'{pad}goto({self.inp(b, "X")}, {self.inp(b, "Y")})')
            elif op == 'motion_pointindirection':
                out.append(f'{pad}point({self.inp(b, "DIRECTION")})')
            elif op == 'looks_switchcostumeto':
                out.append(f'{pad}costume({self.inp(b, "COSTUME")})')
            elif op == 'looks_setsizeto':
                out.append(f'{pad}set_size({self.inp(b, "SIZE")})')
            elif op == 'looks_seteffectto':
                out.append(f'{pad}set_effect({self.field(b, "EFFECT")!r}, {self.inp(b, "VALUE")})')
            elif op in ('sound_play', 'sound_playuntildone'):
                w = '_wait' if op == 'sound_playuntildone' else ''
                out.append(f'{pad}play_sound{w}(sound #{self.inp(b, "SOUND_MENU")})')
            elif op == 'sound_setvolumeto':
                out.append(f'{pad}set_volume({self.inp(b, "VOLUME")})')
            elif op == 'sound_seteffectto':
                out.append(f'{pad}set_sound_effect({self.field(b, "EFFECT")!r}, {self.inp(b, "VALUE")})')
            elif op == 'data_showvariable':
                out.append(f'{pad}show_variable({self.field(b, "VARIABLE")})')
            elif op == 'control_stop':
                out.append(f'{pad}stop({self.field(b, "STOP_OPTION")!r})')
            elif op == 'sensing_askandwait':
                out.append(f'{pad}ask({self.inp(b, "QUESTION")})')
            else:
                out.append(f'{pad}<{op}>')
            bid = b['next']
        return out


def dump_pseudo(c, p):
    d = _Decompiler(c, p)
    scripts = [bid for bid, b in p.blocks.items() if b['topLevel'] and b['opcode'] != 'procedures_prototype']
    scripts.sort(key=lambda bid: p.blocks[bid]['opcode'] != 'event_whenflagclicked')
    return '\n\n'.join('\n'.join(d.stmts(bid, 0)) for bid in scripts)


# assets view
def dump_assets(c, p):
    lines = [f'{"asset":44s} {"kind":12s} {"ptr":>7s} {"words":>7s} {"costumes":>8s} {"sounds":>6s} {"file":>9s}']
    for a in c.assets:
        lines.append(f'{a["path"]:44s} {a["kind"]:12s} {a["ptr"]:7d} {a["words"]:7d} '
                     f'{a["costumes"]:8d} {a["sounds"]:6d} {a["bytes"] / 1024:8.1f}K')
    if not c.assets:
        lines.append('(no assets loaded)')
    proj, files = p.project_json()
    sprite = next(t for t in proj['targets'] if not t['isStage'])
    js = len(json.dumps(proj, separators=(',', ':')))
    lines.append('')
    lines.append(f'static data segment: {len(c.rom)} words   costumes: {len(sprite["costumes"])}   '
                 f'sounds: {len(sprite["sounds"])}   project.json: {js / 1024:.1f}K   '
                 f'asset files: {sum(len(d) for _, d in files) / 1024:.1f}K')
    unused = sorted(c.lazy)
    if unused:
        lines.append(f'never used (not included): {", ".join(unused)}')
    return '\n'.join(lines)


VIEWS = {'py': dump_py, 'pseudo': dump_pseudo, 'assets': dump_assets}
