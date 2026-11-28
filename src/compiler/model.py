"""Compiler data model: structs, functions, errors."""


class CompileError(Exception):
    pass


class Struct:
    """A record laid out in the heap: one word per field, in declaration order."""

    def __init__(self, node, path):
        self.node, self.path, self.name = node, path, node.name
        self.fields = []        # names, in order
        self.ann = {}           # field: annotation node
        self.defaults = {}      # field: default value
        self.types = {}         # field: resolved type
        self.methods = {}       # name: Func

    @property
    def size(self):
        return len(self.fields)

    def off(self, field):
        return self.fields.index(field)


class Func:
    def __init__(self, node, path, owner=None):
        self.node, self.path, self.owner = node, path, owner
        self.name = f'{owner.name}.{node.name}' if owner else node.name
        self.params = [a.arg for a in node.args.args]
        self.recursive = False
        self.warp = True          # run without screen refresh, unless @nowarp
        self.locals = []          # assigned names, including promoted params
        self.globals = set()      # names declared `global`
        self.promoted = set()     # params that are assigned, so copied to locals
        self.max_temps = 0
        self.queued = False
        self.saved = None         # variable names to push/pop around recursive calls
        self.body = None
        self.ret = f'{self.name}.ret'
        self.proccode = None
        self.argids = []
        self.argmap = {}          # param: argument name shown in Scratch
        self.vtypes = {}          # local or param: type
        self.rtype = None
