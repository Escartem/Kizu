"""Lookup tables shared by the compiler passes."""
import ast
import math
import os
import re


LIB_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'lib')
PRELUDE = os.path.join(LIB_DIR, 'prelude.py')
LIST_LIMIT = 200000      # items a Scratch list can grow to with add/insert


# Python name: operator_mathop OPERATOR field
MATHOPS = {
    'abs': 'abs', 'floor': 'floor', 'ceil': 'ceiling', 'sqrt': 'sqrt',
    'sin': 'sin', 'cos': 'cos', 'tan': 'tan', 'asin': 'asin', 'acos': 'acos',
    'atan': 'atan', 'ln': 'ln', 'log': 'log', 'exp': 'e ^',
}


# only the ones whose result is identical in Scratch
FOLD1 = {'abs': abs, 'floor': math.floor, 'ceiling': math.ceil, 'sqrt': math.sqrt}


ARITH = {
    'add': 'operator_add', 'sub': 'operator_subtract', 'mul': 'operator_multiply',
    'div': 'operator_divide', 'mod': 'operator_mod',
}


FOLD2 = {
    'add': lambda a, b: a + b, 'sub': lambda a, b: a - b, 'mul': lambda a, b: a * b,
    'div': lambda a, b: a / b, 'mod': lambda a, b: a % b,
    'floordiv': lambda a, b: math.floor(a / b),
}


BINOPS = {
    ast.Add: 'add', ast.Sub: 'sub', ast.Mult: 'mul', ast.Div: 'div',
    ast.Mod: 'mod', ast.FloorDiv: 'floordiv',
}


CMPOPS = {
    ast.Eq: 'eq', ast.NotEq: 'ne', ast.Lt: 'lt', ast.LtE: 'le',
    ast.Gt: 'gt', ast.GtE: 'ge', ast.Is: 'eq', ast.IsNot: 'ne',
}


CONSTS = {'pi': math.pi, 'inf': math.inf, 'e': math.e}
CMP_FOLD = {
    ast.Eq: lambda a, b: a == b, ast.NotEq: lambda a, b: a != b, ast.Lt: lambda a, b: a < b,
    ast.LtE: lambda a, b: a <= b, ast.Gt: lambda a, b: a > b, ast.GtE: lambda a, b: a >= b,
}


NUMBER_TYPES = {'int', 'float', 'num', 'number', 'bool', 'ptr'}
STR = 'str'                                          # the string type
STATIC_CALLS = ('static', 'load', 'load_obj', 'load_font', 'load_texture', 'synth')   # evaluated at compile time
PRINTABLE = ''.join(chr(c) for c in range(32, 127))


CONST_NAME = re.compile(r'^_*[A-Z][A-Z0-9_]*$')
