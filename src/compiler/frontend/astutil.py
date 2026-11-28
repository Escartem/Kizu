"""Pure helpers over Python AST nodes."""
import ast
import copy


def const_value(node):
    try:
        v = ast.literal_eval(node)
    except (ValueError, TypeError, SyntaxError, MemoryError, RecursionError):
        return None
    if isinstance(v, (bool, int, float)):
        return v
    return None


def contains_return(stmts):
    return any(isinstance(n, ast.Return) for s in stmts for n in ast.walk(s))


def ends_with_return(stmts):
    if not stmts:
        return False
    last = stmts[-1]
    if isinstance(last, ast.Return):
        return True
    if isinstance(last, ast.If):
        return ends_with_return(last.body) and ends_with_return(last.orelse)
    return False


def tailify(stmts):
    """Rewrite so every return ends its branch: `if c: return a` followed by `rest`
    becomes `if c: return a else: rest`."""
    out = []
    for i, s in enumerate(stmts):
        if isinstance(s, ast.Return):
            out.append(s)
            return out
        if isinstance(s, ast.If) and contains_return([s]):
            rest = stmts[i + 1:]
            body, orelse = s.body, s.orelse
            if rest:
                if not ends_with_return(body):
                    body = body + copy.deepcopy(rest)
                if not ends_with_return(orelse):
                    orelse = orelse + copy.deepcopy(rest)
            s.body, s.orelse = tailify(body), tailify(orelse)
            out.append(s)
            return out
        out.append(s)
    return out


def _single_name_assign(node):
    return (isinstance(node, ast.Assign) and len(node.targets) == 1
            and isinstance(node.targets[0], ast.Name))


def is_array_decl(node):
    return (_single_name_assign(node)
            and isinstance(node.value, ast.Call)
            and isinstance(node.value.func, ast.Name)
            and node.value.func.id == 'array')


def is_dict_decl(node):
    if not _single_name_assign(node):
        return False
    v = node.value
    return isinstance(v, ast.Dict) or (
        isinstance(v, ast.Call) and isinstance(v.func, ast.Name)
        and v.func.id == 'dict' and not v.args and not v.keywords)


def is_last_index(node):
    """True for the index -1, which becomes Scratch's "last"."""
    return (isinstance(node, ast.UnaryOp) and isinstance(node.op, ast.USub)
            and isinstance(node.operand, ast.Constant) and node.operand.value == 1)
