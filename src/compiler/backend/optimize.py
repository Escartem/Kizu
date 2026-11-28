"""Cleanup of the finished blocks, repeated until nothing changes.

Removes variables and lists that are written but never read, with all their writes,
and repeat or if blocks left empty.
"""


VAR_WRITES = {'data_setvariableto', 'data_changevariableby'}
LIST_WRITES = {'data_addtolist', 'data_deleteoflist', 'data_deletealloflist',
               'data_insertatlist', 'data_replaceitemoflist'}
LIST_READS = {'data_itemoflist', 'data_lengthoflist', 'data_itemnumoflist',
              'data_listcontainsitem', 'data_listcontents'}
STACKS = ('SUBSTACK', 'SUBSTACK2')


def _is_stmt(blocks, bid):
    b = blocks[bid]
    if b['topLevel'] or b['parent'] is None:
        return True
    pb = blocks[b['parent']]
    if pb['next'] == bid:
        return True
    return any(k in STACKS and v[1] == bid for k, v in pb['inputs'].items())


def _target(b):
    if b['opcode'] in VAR_WRITES:
        return ('v', b['fields']['VARIABLE'][1])
    if b['opcode'] in LIST_WRITES:
        return ('l', b['fields']['LIST'][1])
    return None


def _reads(blocks, bid, out):
    """Variables and lists read by a block and its inputs, not its sub-stacks."""
    b = blocks[bid]
    if b['opcode'] in LIST_READS:
        out.add(('l', b['fields']['LIST'][1]))
    for k, v in b['inputs'].items():
        if k in STACKS:
            continue
        for ref in v[1:]:
            if isinstance(ref, str):
                _reads(blocks, ref, out)
            elif isinstance(ref, list) and ref and ref[0] in (12, 13):
                out.add(('v' if ref[0] == 12 else 'l', ref[2]))
    return out


def _unlink(p, bid):
    """Remove a statement from its stack, then delete it and its reporters."""
    blocks = p.blocks
    b = blocks[bid]
    nxt, par = b['next'], b['parent']
    if par is not None:
        pb = blocks[par]
        if pb['next'] == bid:
            pb['next'] = nxt
        else:
            for k in STACKS:
                v = pb['inputs'].get(k)
                if v and v[1] == bid:
                    if nxt:
                        v[1] = nxt
                    else:
                        del pb['inputs'][k]
    if nxt:
        blocks[nxt]['parent'] = par
    b['next'] = None
    p.drop(bid)


def _dead_stores(p, keep):
    blocks = p.blocks
    stmts = [bid for bid in blocks if _is_stmt(blocks, bid)]
    live = set(keep)
    writes = []
    for s in stmts:
        r = _reads(blocks, s, set())
        t = _target(blocks[s])
        if t:
            writes.append((t, r, s))
        else:
            live |= r
    changed = True
    while changed:
        changed = False
        for t, r, _ in writes:
            if t in live and not r <= live:
                live |= r
                changed = True
    dead = [s for t, _, s in writes if t not in live]
    for s in dead:
        _unlink(p, s)
    return len(dead)


def _empty_control(p):
    n = 0
    for bid in list(p.blocks):
        b = p.blocks.get(bid)
        if not b:
            continue
        op = b['opcode']
        empty = (op in ('control_repeat', 'control_if') and 'SUBSTACK' not in b['inputs']) or \
                (op == 'control_if_else' and not any(k in b['inputs'] for k in STACKS))
        if empty and _is_stmt(p.blocks, bid):
            _unlink(p, bid)
            n += 1
    return n


def _prune_declarations(p):
    used = set()
    for b in p.blocks.values():
        for k in ('VARIABLE', 'LIST'):
            if k in b['fields']:
                used.add(b['fields'][k][1])
        for v in b['inputs'].values():
            for ref in v[1:]:
                if isinstance(ref, list) and ref and ref[0] in (12, 13):
                    used.add(ref[2])
    gone = 0
    for table in (p.vars, p.lists):
        for name in [n for n, i in table.items() if i not in used]:
            del table[name]
            gone += 1
    return gone


def optimize(p, keep_names=()):
    """Clean up p in place. keep_names are variable and list names to never remove."""
    keep = {('v', p.vars[n]) for n in keep_names if n in p.vars}
    keep |= {('l', p.lists[n]) for n in keep_names if n in p.lists}
    before = len(p.blocks)
    while _dead_stores(p, keep) + _empty_control(p):
        pass
    gone = _prune_declarations(p)
    return {'blocks': before - len(p.blocks), 'declarations': gone}
