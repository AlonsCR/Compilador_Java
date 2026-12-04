"""Generación de código intermedio: código de tres direcciones (cuádruplos y triplos).

Recorre el AST que produce el parser (después de que el análisis semántico no reportó errores)
y genera una lista de cuádruplos (op, arg1, arg2, resultado). Ver CODIGO_INTERMEDIO.md.
"""
import re
from collections import Counter
from dataclasses import dataclass
from typing import Optional

from . import javalib
from .nodes import Node

NUMERIC = {'byte': 1, 'short': 2, 'char': 2, 'int': 3, 'long': 4, 'float': 5, 'double': 6}
UNBOX = {'Byte': 'byte', 'Short': 'short', 'Character': 'char', 'Integer': 'int', 'Long': 'long',
         'Float': 'float', 'Double': 'double', 'Boolean': 'boolean'}
RELOPS = ('==', '!=', '<', '>', '<=', '>=')
NEGATED = {'==': '!=', '!=': '==', '<': '>=', '>=': '<', '>': '<=', '<=': '>'}
SHIFTS = ('<<', '>>', '>>>')
BINARY = frozenset(('+', '-', '*', '/', '%', '&', '|', '^') + SHIFTS + RELOPS)
VALUE_OPS = BINARY | {'=', 'minus', '!', '~', 'cast', '=[]', '.', 'new', 'newarray', 'instanceof',
                      'call', 'lambda', 'methodref'}
COND_JUMPS = frozenset({'if', 'ifFalse'} | {'if' + r for r in RELOPS})
JUMPS = COND_JUMPS | {'goto'}
TERMINATORS = frozenset({'goto', 'return', 'throw'})
MAP_TYPES = frozenset({'Map', 'HashMap', 'TreeMap', 'LinkedHashMap'})
LOOPS = ('While', 'DoWhile', 'For', 'ForEach', 'Switch')

TEMP_RE = re.compile(r'%t\d+')
LABEL_RE = re.compile(r'%L\d+')
INT_LITERAL = re.compile(r'^-?(0|[1-9][\d_]*)[lL]?$')
WORD_RE = re.compile(r'[A-Za-z_$][\w$]*')


# --------------------------------------------------------------------------- cuádruplo

@dataclass
class Quad:
    op: str
    arg1: Optional[str] = None
    arg2: Optional[str] = None
    result: Optional[str] = None
    line: int = 0
    type: Optional[str] = None

    def to_dict(self):
        return {'op': self.op, 'arg1': self.arg1, 'arg2': self.arg2, 'result': self.result,
                'type': self.type, 'line': self.line}

    def __str__(self):
        op, a, b, r = self.op, self.arg1, self.arg2, self.result
        if op == 'label':
            return f'{r}:'
        if op == 'func':
            return f'func {a}({b or ""})'
        if op == 'endfunc':
            return f'endfunc {a}'
        if op == '=':
            return f'{r} = {a}'
        if op in BINARY:
            return f'{r} = {a} {op} {b}'
        if op == 'minus':
            return f'{r} = - {a}'
        if op in ('!', '~'):
            return f'{r} = {op} {a}'
        if op == 'cast':
            return f'{r} = ({b}) {a}'
        if op == 'goto':
            return f'goto {r}'
        if op == 'if':
            return f'if {a} goto {r}'
        if op == 'ifFalse':
            return f'ifFalse {a} goto {r}'
        if op in COND_JUMPS:
            return f'if {a} {op[2:]} {b} goto {r}'
        if op == 'param':
            return f'param {a}'
        if op == 'call':
            return (f'{r} = ' if r else '') + f'call {a}, {b}'
        if op == 'return':
            return 'return' if a is None else f'return {a}'
        if op == '=[]':
            return f'{r} = {a}[{b}]'
        if op == '[]=':
            return f'{r}[{b}] = {a}'
        if op == '.':
            return f'{r} = {a}.{b}'
        if op == '.=':
            return f'{r}.{b} = {a}'
        if op == 'new':
            return f'{r} = new {a}'
        if op == 'newarray':
            base = a.replace('[]', '')
            sizes = b.split(', ') if b else []
            empty = max(a.count('[]') - len(sizes), 0)
            return f'{r} = new {base}' + ''.join(f'[{s}]' for s in sizes) + '[]' * empty
        if op == 'instanceof':
            return f'{r} = {a} instanceof {b}'
        if op == 'throw':
            return f'throw {a}'
        if op == 'try_begin':
            return f'try_begin {a}'
        if op == 'try_end':
            return 'try_end'
        if op == 'catch':
            return f'{r} = catch {a}'
        if op == 'lambda':
            return f'{r} = lambda {a}' + (f', {b}' if b else '')
        if op == 'methodref':
            return f'{r} = ref {a}::{b}'
        if op in ('lock', 'unlock'):
            return f'{op} {a}'
        return ' '.join(str(x) for x in (op, a, b, r) if x is not None)


# --------------------------------------------------------------------------- resultado

class IntermediateCode:
    def __init__(self, quads, classes=None, functions=None):
        self.quads = quads
        self.classes = classes or {}
        # Por función (en el orden de los cuádruplos func): nombre, parámetros con tipo,
        # tipos de variables locales y temporales, tipo de retorno y si es static.
        self.functions = functions or []

    def var_types(self, index):
        """Tipos (nombre -> tipo Java) de la función número index."""
        info = self.functions[index] if index < len(self.functions) else {}
        types = dict(info.get('vars', {}))
        types.update(dict(info.get('params', [])))
        return types

    def __len__(self):
        return len(self.quads)

    def __iter__(self):
        return iter(self.quads)

    @property
    def temporaries(self):
        return sorted({t for q in self.quads for t in _temp_names(q, self.temp_prefix)},
                      key=lambda s: int(s[len(self.temp_prefix):]))

    @property
    def labels(self):
        return [q.result for q in self.quads if q.op == 'label']

    @property
    def temp_prefix(self):
        return getattr(self, '_prefix', 't')

    def lines(self):
        out = []
        for q in self.quads:
            if q.op in ('func', 'label'):
                out.append(str(q))
            elif q.op == 'endfunc':
                out.append(str(q))
                out.append('')
            else:
                out.append('    ' + str(q))
        while out and out[-1] == '':
            out.pop()
        return out

    def text(self):
        return '\n'.join(self.lines())

    def quadruples(self):
        return [dict(index=i, **q.to_dict()) for i, q in enumerate(self.quads)]

    def triples(self):
        return _to_triples(self.quads, self.temp_prefix)

    def to_dict(self):
        return {
            'text': self.lines(),
            'quadruples': self.quadruples(),
            'triples': self.triples(),
            'temporaries': self.temporaries,
            'labels': self.labels,
            'classes': self.classes,
            'functions': self.functions,
        }

    def table(self, kind='cuadruplos'):
        if kind == 'triplos':
            rows = [(str(t['index']), t['op'], _s(t['arg1']), _s(t['arg2'])) for t in self.triples()]
            header = ('#', 'op', 'arg1', 'arg2')
        else:
            rows = [(str(q['index']), q['op'], _s(q['arg1']), _s(q['arg2']), _s(q['result']))
                    for q in self.quadruples()]
            header = ('#', 'op', 'arg1', 'arg2', 'resultado')
        widths = [max(len(header[i]), *(len(r[i]) for r in rows)) if rows else len(header[i])
                  for i in range(len(header))]
        fmt = ' | '.join('{:<%d}' % w for w in widths)
        sep = '-+-'.join('-' * w for w in widths)
        return '\n'.join([fmt.format(*header), sep] + [fmt.format(*r) for r in rows])


def _s(x):
    return '' if x is None else str(x)


def _temp_names(q, prefix):
    pat = re.compile(r'\b%s\d+\b' % re.escape(prefix))
    for f in (q.arg1, q.arg2, q.result):
        if isinstance(f, str):
            yield from pat.findall(f)


def _to_triples(quads, prefix):
    temp_re = re.compile(r'^%s\d+$' % re.escape(prefix))
    defs = Counter(q.result for q in quads if q.op in VALUE_OPS and q.result and temp_re.match(q.result))
    out, ref, label_pos, jumps = [], {}, {}, []

    def operand(x):
        return ref.get(x, x) if isinstance(x, str) else x

    def add(op, a=None, b=None):
        out.append([op, a, b])
        return len(out) - 1

    for q in quads:
        op = q.op
        if op == 'label':
            label_pos[q.result] = len(out)
            continue
        a, b = operand(q.arg1), operand(q.arg2)
        if op == 'call' and isinstance(q.arg1, str):
            recv, _, meth = q.arg1.partition('.')
            a = operand(recv) + ('.' + meth if meth else '')
        if op == '=':
            add('=', q.result, a)
        elif op in VALUE_OPS:
            i = add(op, a, b)
            r = q.result
            if r is not None:
                if temp_re.match(r) and defs[r] == 1:
                    ref[r] = f'({i})'
                else:
                    add('=', r, f'({i})')
        elif op == '[]=':
            i = add('[]=', operand(q.result), b)
            add('=', f'({i})', a)
        elif op == '.=':
            i = add('.=', operand(q.result), q.arg2)
            add('=', f'({i})', a)
        elif op == 'goto':
            jumps.append((add('goto', q.result), 1, q.result))
        elif op in ('if', 'ifFalse'):
            jumps.append((add(op, a, q.result), 2, q.result))
        elif op in COND_JUMPS:
            i = add(op[2:], a, b)
            jumps.append((add('if', f'({i})', q.result), 2, q.result))
        elif op == 'catch':
            add('catch', a, q.result)
        else:
            add(op, a, b)
    for i, field, lbl in jumps:
        out[i][field] = f'({label_pos.get(lbl, len(out))})'
    for t in out:
        if t[0] == 'try_begin' and t[1]:
            t[1] = re.sub(r'\bL\d+\b', lambda m: f'({label_pos.get(m.group(0), len(out))})', t[1])
    return [{'index': i, 'op': t[0], 'arg1': t[1], 'arg2': t[2]} for i, t in enumerate(out)]


# --------------------------------------------------------------------------- utilidades de tipos

def type_str(t):
    if t is None:
        return '?'
    name = getattr(t, 'name', '?') or '?'
    args = getattr(t, 'args', None) or []
    if args:
        name += '<' + ', '.join(type_str(a) for a in args) + '>'
    return name + '[]' * (getattr(t, 'dims', 0) or 0)


def split_generic(t):
    if not t:
        return '?', []
    if '<' not in t or t.endswith('[]'):
        return t, []
    base, rest = t.split('<', 1)
    rest = rest[:rest.rfind('>')]
    args, depth, cur = [], 0, ''
    for ch in rest:
        if ch == '<':
            depth += 1
        elif ch == '>':
            depth -= 1
        if ch == ',' and depth == 0:
            args.append(cur.strip())
            cur = ''
        else:
            cur += ch
    if cur.strip():
        args.append(cur.strip())
    return base, args


def unbox(t):
    return UNBOX.get(t, t)


def promote(*types):
    ts = [unbox(t) for t in types]
    if not ts or any(t not in NUMERIC for t in ts):
        return '?'
    best = max(ts, key=lambda t: NUMERIC[t])
    return best if NUMERIC[best] >= 3 else 'int'


def text_block_to_string(v):
    body = v[3:-3] if v.endswith('"""') and len(v) >= 6 else v[3:]
    lines = body.split('\n')[1:]
    indents = [len(ln) - len(ln.lstrip()) for ln in lines if ln.strip()]
    if lines and not lines[-1].strip():
        indents.append(len(lines[-1]))
    k = min(indents) if indents else 0
    text = ''
    for i, ln in enumerate(lines):
        ln = ln[k:].rstrip()
        last = i == len(lines) - 1
        if not last and (len(ln) - len(ln.rstrip('\\'))) % 2 == 1:
            text += ln[:-1]
        else:
            text += ln + ('' if last else '\\n')
    text = re.sub(r'(?<!\\)"', r'\\"', text)
    return '"' + text + '"'


class ClassInfo:
    def __init__(self, name, kind, outer, superclass, type_params):
        self.name = name
        self.kind = kind
        self.outer = outer
        self.superclass = superclass
        self.type_params = list(type_params or [])
        self.fields = {}
        self.methods = {}
        self.ctors = []
        self.captured = {}
        self.capture_names = []


def free_names(node):
    """Nombres simples (nodos Name) que aparecen dentro de un subárbol."""
    found, stack = set(), [node]
    while stack:
        n = stack.pop()
        if isinstance(n, list):
            stack.extend(n)
        elif isinstance(n, Node):
            if n.kind == 'Name':
                found.add(n.name)
            stack.extend(n.children())
    return found


# --------------------------------------------------------------------------- generador

class IntermediateGenerator:
    def __init__(self):
        self.code = []
        self.temps = 0
        self.labels = 0
        self.lambdas = 0
        self.anons = 0
        self.classes = {}
        self.cls = None
        self.scopes = []
        self.loops = []
        self.finally_stack = []
        self.deferred = []
        self.static_ctx = False
        self.ret_type = 'void'
        self.func_name = None
        self.pending_label = None
        self.in_function = False
        self.line = 0
        self.functions = []
        self.cur_func = None

    # ---- infraestructura

    def generate(self, unit):
        if unit is not None:
            types = [t for t in (getattr(unit, 'types', None) or [])
                     if isinstance(t, Node) and t.kind == 'ClassDecl']
            for t in types:
                self.collect(t, None)
            for t in types:
                self.gen_class(t)
            self.flush()
        code, prefix, temps = optimize(self.code)
        for info in self.functions:
            info['vars'] = {TEMP_RE.sub(lambda m: temps.get(m.group(0), m.group(0)), k): v
                            for k, v in info['vars'].items()
                            if not TEMP_RE.fullmatch(k) or k in temps}
        result = IntermediateCode(code, self.class_table(), self.functions)
        result._prefix = prefix
        return result

    def class_table(self):
        table = {}
        for name, info in self.classes.items():
            table[name] = {
                'kind': info.kind,
                'superclass': split_generic(info.superclass)[0] if info.superclass else None,
                'fields': [f for f, (_, static) in info.fields.items() if not static] + info.capture_names,
                'static_fields': [f for f, (_, static) in info.fields.items() if static],
                'field_types': {**{f: t for f, (t, _) in info.fields.items()},
                                **{c: info.captured.get(c, '?') for c in info.capture_names}},
            }
        return table

    def emit(self, op, a=None, b=None, r=None, typ=None):
        if typ is None and op == 'cast':
            typ = b
        if typ in ('?', 'void'):
            typ = None
        if typ is not None and isinstance(r, str):
            self.note_type(r, typ)
        self.code.append(Quad(op, a, b, r, self.line, typ))

    def temp(self):
        self.temps += 1
        return f'%t{self.temps}'

    def new_label(self):
        self.labels += 1
        return f'%L{self.labels}'

    def label(self, lbl):
        self.emit('label', r=lbl)

    def terminated(self):
        return bool(self.code) and self.code[-1].op in TERMINATORS

    def declare(self, name, typ):
        if self.scopes:
            self.scopes[-1][name] = typ
        self.note_type(name, typ)

    def note_type(self, name, typ):
        """Registra el tipo de una variable local o temporal de la función actual."""
        if self.cur_func is None or not isinstance(name, str) or typ in (None, '?', 'void'):
            return
        if '.' in name or name in ('this', 'super') or name in self.cur_func['param_names']:
            return
        self.cur_func['vars'].setdefault(name, typ)

    def snapshot(self):
        merged = {}
        for s in self.scopes:
            merged.update(s)
        return merged

    def flush(self):
        while self.deferred and not self.in_function:
            self.deferred.pop(0)()

    # ---- recolección de clases (primera pasada)

    def collect(self, decl, outer, name=None):
        name = name or decl.name
        kind = getattr(decl, 'decl_kind', 'class')
        ext = getattr(decl, 'extends', None)
        sup = type_str(ext) if isinstance(ext, Node) and kind == 'class' else None
        info = ClassInfo(name, kind, outer, sup, getattr(decl, 'type_params', None))
        if kind == 'enum':
            for c in getattr(decl, 'constants', None) or []:
                info.fields[c.name] = (name, True)
            info.methods['values'] = [(name + '[]', True, 0, False, ())]
            info.methods['valueOf'] = [(name, True, 1, False, ('String',))]
            info.methods['ordinal'] = [('int', False, 0, False, ())]
            info.methods['name'] = [('String', False, 0, False, ())]
        for m in getattr(decl, 'members', None) or []:
            if not isinstance(m, Node):
                continue
            if m.kind == 'FieldDecl':
                static = 'static' in (m.modifiers or []) or kind == 'interface'
                for v in m.vars or []:
                    info.fields[v.name] = (type_str(m.type) + '[]' * (v.dims or 0), static)
            elif m.kind == 'MethodDecl':
                params = m.params or []
                info.methods.setdefault(m.name, []).append(
                    (type_str(m.return_type), 'static' in (m.modifiers or []), len(params),
                     any(p.varargs for p in params), tuple(type_str(p.type) for p in params)))
            elif m.kind == 'ConstructorDecl':
                params = m.params or []
                info.ctors.append((len(params), any(p.varargs for p in params),
                                   tuple(type_str(p.type) for p in params)))
            elif m.kind == 'ClassDecl':
                self.collect(m, info)
        self.classes[name] = info
        return info

    def find_field(self, info, name):
        c = info
        while c is not None:
            if name in c.fields:
                typ, static = c.fields[name]
                return typ, static, c.name
            c = self.classes.get(split_generic(c.superclass)[0]) if c.superclass else None
        return None

    def field_type(self, t, name):
        if t.endswith('[]'):
            return 'int' if name == 'length' else '?'
        c = split_generic(t)[0]
        while c in self.classes:
            info = self.classes[c]
            if name in info.fields:
                return info.fields[name][0]
            c = split_generic(info.superclass)[0] if info.superclass else None
        if c:
            return javalib.field(c, name) or '?'
        return '?'

    @staticmethod
    def pick(cands, nargs):
        """Elige la sobrecarga por número de argumentos (la primera que coincide)."""
        exact = [m for m in cands if m[-3] == nargs and not m[-2]]
        if exact:
            return exact[0]
        varargs = [m for m in cands if m[-2] and nargs >= m[-3] - 1]
        if varargs:
            return varargs[0]
        return cands[0] if cands else None

    def lookup_method(self, rtype, name, argtypes):
        """Devuelve (tipo de retorno, tipos de los parámetros o None)."""
        if not rtype or rtype == '?':
            return '?', None
        if rtype.endswith('[]'):
            return (rtype if name == 'clone' else '?'), None
        base, gargs = split_generic(rtype)
        queue, seen = [base], set()
        while queue:
            b = queue.pop(0)
            if b in seen:
                continue
            seen.add(b)
            info = self.classes.get(b)
            if info is not None:
                pick = self.pick(info.methods.get(name, []), len(argtypes))
                if pick:
                    ret, ptypes = pick[0], (None if pick[3] else pick[4])
                    if ret in info.type_params:
                        idx = info.type_params.index(ret)
                        ret = gargs[idx] if idx < len(gargs) else '?'
                    return ret, ptypes
                queue.append(split_generic(info.superclass)[0] if info.superclass else 'Object')
                continue
            spec = javalib.method(b, name)
            if spec:
                ret = spec[0]
                if ret == 'SELF':
                    return rtype, None
                if ret == 'NUM':
                    p = promote(*argtypes) if argtypes else '?'
                    return (p if p != '?' else 'double'), None
                if ret in ('E', 'K', 'V'):
                    idx = 1 if ret == 'V' and (base in MAP_TYPES or b in MAP_TYPES) else 0
                    return (gargs[idx] if idx < len(gargs) else '?'), None
                return ret, None
            queue.extend(javalib.direct_supers(b))
        return '?', None

    def method_return(self, rtype, name, argtypes):
        return self.lookup_method(rtype, name, argtypes)[0]

    def unqualified_call(self, name, nargs):
        info = self.cls
        while info is not None:
            c, top = info, None
            while c is not None:
                pick = self.pick(c.methods.get(name, []), nargs)
                if pick:
                    ret, static, _, varargs, ptypes = pick
                    callee = f'{c.name}.{name}' if static else f'this.{name}'
                    return callee, ret, (None if varargs else ptypes)
                top = c.superclass
                c = self.classes.get(split_generic(c.superclass)[0]) if c.superclass else None
            if top:
                ret = self.method_return(top, name, ['?'] * nargs)
                if ret != '?':
                    return f'this.{name}', ret, None
            info = info.outer
        if self.static_ctx and self.cls is not None:
            return f'{self.cls.name}.{name}', '?', None
        return f'this.{name}', '?', None

    def ctor_params(self, cname, nargs):
        info = self.classes.get(cname)
        if info is None:
            return None
        pick = self.pick(info.ctors, nargs)
        return None if pick is None or pick[1] else pick[2]

    def convert_args(self, args, ptypes):
        if not ptypes or len(ptypes) != len(args):
            return args
        return [(self.convert(a, t, p, assign=True), p if p in NUMERIC else t)
                for (a, t), p in zip(args, ptypes)]

    def resolve_name(self, name):
        for s in reversed(self.scopes):
            if name in s:
                return ('local', name, s[name])
        info = self.cls
        while info is not None:
            f = self.find_field(info, name)
            if f:
                return ('field', name, f[0], f[1], f[2])
            if name in info.capture_names:
                return ('field', name, info.captured[name], False, info.name)
            info = info.outer
        if name in self.classes or name in javalib.KNOWN_TYPES:
            return ('class', name, name)
        return ('global', name, '?')

    def qualified(self, n):
        if n is None:
            return None
        if n.kind == 'Name':
            ref = self.resolve_name(n.name)
            if ref[0] in ('class', 'global'):
                return n.name, ref[2]
            if ref[0] == 'field' and ref[3]:
                return f'{ref[4]}.{n.name}', ref[2]
            return None
        if n.kind == 'FieldAccess' and n.target is not None:
            q = self.qualified(n.target)
            if q:
                return f'{q[0]}.{n.name}', self.field_type(q[1], n.name)
        return None

    # ---- clases y funciones

    def gen_class(self, decl, name=None):
        name = name or decl.name
        info = self.classes.get(name) or self.collect(decl, self.cls, name)
        prev, self.cls = self.cls, info
        kind = getattr(decl, 'decl_kind', 'class')
        members = [m for m in getattr(decl, 'members', None) or [] if isinstance(m, Node)]
        static_parts, inst_parts = [], []
        for m in members:
            if m.kind == 'FieldDecl':
                static = 'static' in (m.modifiers or []) or kind == 'interface'
                for v in m.vars or []:
                    if v.init is not None:
                        (static_parts if static else inst_parts).append(('field', m, v))
            elif m.kind == 'Initializer':
                (static_parts if m.static else inst_parts).append(('block', m, m.body))
        constants = getattr(decl, 'constants', None) or []
        if constants or static_parts:
            self.begin_function(f'{name}.<clinit>', [], True, 'void', decl)
            for c in constants:
                self.line = c.line or self.line
                cname = name
                if c.body:
                    cname = self.anon_class(Node('Type', None, name=name, args=[], dims=0), c.body)
                r = self.temp()
                self.emit('new', cname, None, r)
                args = self.convert_args(self.eval_args(c.args), self.ctor_params(name, len(c.args or [])))
                for a, _ in args:
                    self.emit('param', a)
                self.emit('call', f'{r}.<init>', str(len(args)))
                self.emit('=', r, None, f'{name}.{c.name}')
            for part in static_parts:
                self.init_part(part, True)
            self.end_function()
        ctors = [m for m in members if m.kind == 'ConstructorDecl']
        needs_super = bool(info.superclass) and split_generic(info.superclass)[0] in self.classes
        if not ctors and kind != 'interface' and (inst_parts or needs_super):
            self.begin_function(f'{name}.<init>', [], False, 'void', decl)
            if needs_super:
                self.emit('call', 'super.<init>', '0')
            for part in inst_parts:
                self.init_part(part, False)
            self.end_function()
        for m in members:
            if m.kind == 'ConstructorDecl':
                self.begin_function(f'{name}.<init>', m.params or [], False, 'void', m)
                stmts = list(m.body.statements) if m.body is not None else []
                first = stmts[0] if stmts else None
                explicit = (first is not None and first.kind == 'ExprStmt'
                            and getattr(first.expr, 'kind', None) == 'CtorCall')
                if explicit:
                    self.stmt(stmts.pop(0))
                elif needs_super:
                    self.emit('call', 'super.<init>', '0')
                if not (explicit and first.expr.which == 'this'):
                    for part in inst_parts:
                        self.init_part(part, False)
                self.scopes.append({})
                for s in stmts:
                    self.stmt(s)
                self.end_function()
            elif m.kind == 'MethodDecl' and m.body is not None:
                self.begin_function(f'{name}.{m.name}', m.params or [], 'static' in (m.modifiers or []),
                                    type_str(m.return_type), m)
                self.stmt(m.body)
                self.end_function()
        for m in members:
            if m.kind == 'ClassDecl':
                self.gen_class(m)
        self.cls = prev

    def begin_function(self, qname, params, static, ret, node, leading=()):
        if node is not None and node.line:
            self.line = node.line
        names = [v for v, _ in leading] + [p.name for p in params]
        self.emit('func', qname, ', '.join(names))
        self.in_function = True
        self.func_name = qname
        own = dict(leading)
        for p in params:
            t = type_str(p.type) if p.type is not None else '?'
            own[p.name] = t + '[]' if p.varargs else t
        self.scopes = [own]
        self.cur_func = {'name': qname, 'params': [(v, own.get(v, '?')) for v in names],
                         'param_names': set(names), 'vars': {}, 'ret': ret, 'static': static,
                         'class': self.cls.name if self.cls else None}
        self.static_ctx = static
        self.ret_type = ret
        self.loops = []
        self.finally_stack = []
        self.pending_label = None

    def end_function(self):
        if not self.terminated():
            self.emit('return')
        self.emit('endfunc', self.func_name)
        info = self.cur_func
        info.pop('param_names', None)
        self.functions.append(info)
        self.cur_func = None
        self.in_function = False
        self.scopes = []
        self.flush()

    def init_part(self, part, static):
        if part[0] == 'field':
            _, m, v = part
            self.line = v.line or self.line
            val = self.value_for(v.init, type_str(m.type) + '[]' * (v.dims or 0))
            if static:
                self.emit('=', val, None, f'{self.cls.name}.{v.name}')
            else:
                self.emit('.=', val, v.name, 'this')
        else:
            self.stmt(part[2])

    def anon_class(self, type_node, body):
        self.anons += 1
        owner = self.cls.name if self.cls else 'Anonima'
        name = f'{owner}${self.anons}'
        decl = Node('ClassDecl', None, name=name, decl_kind='class', modifiers=[], annotations=[],
                    type_params=[], extends=type_node, implements=[], members=body, constants=[])
        info = self.collect(decl, self.cls, name)
        self.set_captures(info, body)
        self.deferred.append(lambda: self.gen_class(decl, name))
        return name

    def set_captures(self, info, body):
        # Las variables locales del método que usa una clase anónima o local se copian
        # como atributos del objeto al crearlo (igual que hace javac).
        info.captured = self.snapshot()
        info.capture_names = sorted(free_names(body) & set(info.captured))

    def copy_captures(self, obj, cname):
        info = self.classes.get(cname)
        for v in info.capture_names if info else []:
            a, _ = self.e_Name(Node('Name', None, name=v))
            self.emit('.=', a, v, obj)

    # ---- sentencias

    def stmt(self, n):
        if not isinstance(n, Node):
            return
        if n.line:
            self.line = n.line
        handler = getattr(self, 's_' + n.kind, None)
        if handler is not None:
            handler(n)

    def take_label(self):
        lbl, self.pending_label = self.pending_label, None
        return lbl

    def s_Block(self, n):
        self.scopes.append({})
        for s in n.statements or []:
            self.stmt(s)
        self.scopes.pop()

    def s_Empty(self, n):
        pass

    def s_ExprStmt(self, n):
        self.expr_stmt(n.expr)

    def expr_stmt(self, e):
        while isinstance(e, Node) and e.kind == 'Paren':
            e = e.expr
        if not isinstance(e, Node):
            return
        if e.kind == 'MethodCall':
            self.call(e, want=False)
        elif e.kind == 'Unary' and e.op in ('++', '--'):
            self.incdec(e, discard=True)
        else:
            self.expr(e)

    def s_LocalVarDecl(self, n):
        base = type_str(n.type)
        is_var = n.type is not None and n.type.name == 'var'
        for v in n.vars or []:
            t = base + '[]' * (v.dims or 0)
            if v.init is not None:
                if is_var:
                    a, t = self.expr(v.init)
                else:
                    a = self.value_for(v.init, t)
                self.emit('=', a, None, v.name)
            self.declare(v.name, t)

    def s_LocalClass(self, n):
        decl = n.decl
        info = self.collect(decl, self.cls)
        self.set_captures(info, decl.members)
        self.deferred.append(lambda: self.gen_class(decl))

    def s_If(self, n):
        other = n.else_
        end = self.new_label()
        alt = self.new_label() if other is not None else end
        self.cond(n.cond, None, alt)
        self.stmt(n.then)
        if other is not None:
            if not self.terminated():
                self.emit('goto', r=end)
            self.label(alt)
            self.stmt(other)
        self.label(end)

    def loop_body(self, body, lbl, brk, cont, kind='loop'):
        self.loops.append({'label': lbl, 'brk': brk, 'cont': cont, 'kind': kind,
                           'fin': len(self.finally_stack)})
        self.stmt(body)
        self.loops.pop()

    def s_While(self, n):
        lbl = self.take_label()
        start, end = self.new_label(), self.new_label()
        self.label(start)
        self.cond(n.cond, None, end)
        self.loop_body(n.body, lbl, end, start)
        self.emit('goto', r=start)
        self.label(end)

    def s_DoWhile(self, n):
        lbl = self.take_label()
        start, cont, end = self.new_label(), self.new_label(), self.new_label()
        self.label(start)
        self.loop_body(n.body, lbl, end, cont)
        self.label(cont)
        self.cond(n.cond, start, None)
        self.label(end)

    def s_For(self, n):
        lbl = self.take_label()
        self.scopes.append({})
        for i in n.init or []:
            if i.kind == 'LocalVarDecl':
                self.stmt(i)
            else:
                self.expr_stmt(i)
        test, cont, end = self.new_label(), self.new_label(), self.new_label()
        self.label(test)
        if n.cond is not None:
            self.cond(n.cond, None, end)
        self.loop_body(n.body, lbl, end, cont)
        self.label(cont)
        for u in n.update or []:
            self.expr_stmt(u)
        self.emit('goto', r=test)
        self.label(end)
        self.scopes.pop()

    def s_ForEach(self, n):
        lbl = self.take_label()
        coll, ctype = self.expr(n.iterable)
        if ctype.endswith('[]'):
            elem = ctype[:-2]
        else:
            args = split_generic(ctype)[1]
            elem = args[0] if args else '?'
        vtype = elem if n.type is None or n.type.name == 'var' else type_str(n.type)
        self.scopes.append({n.name: vtype})
        self.note_type(n.name, vtype)
        test, cont, end = self.new_label(), self.new_label(), self.new_label()
        if ctype.endswith('[]'):
            i = self.temp()
            self.note_type(i, 'int')
            self.emit('=', '0', None, i)
            self.label(test)
            length = self.temp()
            self.note_type(length, 'int')
            self.emit('.', coll, 'length', length)
            self.emit('if>=', i, length, end)
            self.emit('=[]', coll, i, n.name)
            self.loop_body(n.body, lbl, end, cont)
            self.label(cont)
            self.emit('+', i, '1', i, 'int')
            self.emit('goto', r=test)
        else:
            it = self.temp()
            self.emit('call', f'{coll}.iterator', '0', it)
            self.label(test)
            has = self.temp()
            self.emit('call', f'{it}.hasNext', '0', has)
            self.emit('ifFalse', has, None, end)
            self.emit('call', f'{it}.next', '0', n.name)
            self.loop_body(n.body, lbl, end, test)
            self.emit('goto', r=test)
        self.label(end)
        self.scopes.pop()

    def s_Switch(self, n):
        lbl = self.take_label()
        sel, st = self.expr(n.selector)
        base = split_generic(st)[0]
        is_enum = base in self.classes and self.classes[base].kind == 'enum'
        is_string = st == 'String'
        end = self.new_label()
        targets, default = [], None
        for c in n.cases or []:
            target = self.new_label()
            targets.append(target)
            if c.default:
                default = target
            for lab in c.labels or []:
                if is_enum and lab.kind == 'Name':
                    v = f'{base}.{lab.name}'
                else:
                    v = self.expr(lab)[0]
                if is_string:
                    self.emit('param', v)
                    t = self.temp()
                    self.emit('call', f'{sel}.equals', '1', t)
                    self.emit('if', t, None, target)
                else:
                    self.emit('if==', sel, v, target)
        self.emit('goto', r=default or end)
        self.loops.append({'label': lbl, 'brk': end, 'cont': None, 'kind': 'switch',
                           'fin': len(self.finally_stack)})
        self.scopes.append({})
        for c, target in zip(n.cases or [], targets):
            self.label(target)
            for s in c.body or []:
                self.stmt(s)
            if c.arrow and not self.terminated():
                self.emit('goto', r=end)
        self.scopes.pop()
        self.loops.pop()
        self.label(end)

    def s_Labeled(self, n):
        if isinstance(n.body, Node) and n.body.kind in LOOPS:
            self.pending_label = n.label
            self.stmt(n.body)
        else:
            end = self.new_label()
            self.loops.append({'label': n.label, 'brk': end, 'cont': None, 'kind': 'block',
                               'fin': len(self.finally_stack)})
            self.stmt(n.body)
            self.loops.pop()
            self.label(end)

    def find_entry(self, label, is_continue):
        for e in reversed(self.loops):
            if label:
                if e['label'] == label:
                    return e
            elif e['kind'] == 'loop' or (not is_continue and e['kind'] == 'switch'):
                return e
        return None

    def run_finally(self, down_to):
        saved = self.finally_stack
        for i in range(len(saved) - 1, down_to - 1, -1):
            self.finally_stack = saved[:i]
            saved[i]()
        self.finally_stack = saved

    def s_Break(self, n):
        e = self.find_entry(n.label, False)
        if e is not None:
            self.run_finally(e['fin'])
            self.emit('goto', r=e['brk'])

    def s_Continue(self, n):
        e = self.find_entry(n.label, True)
        if e is not None and e['cont'] is not None:
            self.run_finally(e['fin'])
            self.emit('goto', r=e['cont'])

    def s_Return(self, n):
        if n.expr is not None:
            if n.expr.kind == 'ArrayInit':
                a = self.value_for(n.expr, self.ret_type)
            else:
                a, t = self.expr(n.expr)
                a = self.convert(a, t, self.ret_type, assign=True)
            self.run_finally(0)
            self.emit('return', a)
        else:
            self.run_finally(0)
            self.emit('return')

    def s_Throw(self, n):
        a, _ = self.expr(n.expr)
        self.emit('throw', a)

    def s_Try(self, n):
        self.scopes.append({})
        resources = []
        for r in n.resources or []:
            if r.kind == 'LocalVarDecl':
                self.s_LocalVarDecl(r)
                resources.extend(v.name for v in r.vars or [])
            else:
                resources.append(self.expr(r.expr)[0])
        fin = n.finally_

        def run_fin():
            for name in reversed(resources):
                self.emit('call', f'{name}.close', '0')
            if fin is not None:
                self.stmt(fin)

        has_fin = bool(resources) or fin is not None
        # Esquema (igual que javac):
        #   try_begin any -> Lx          (solo si hay finally o recursos)
        #   try_begin T -> Lc            (solo si hay catch)
        #   <cuerpo>
        #   try_end
        #   goto Ln
        #   Lc: e = catch T ; <catch> ; goto Ln
        #   try_end
        #   Lx: tk = catch any ; <finally> ; throw tk
        #   Ln: <finally>
        normal = self.new_label()
        any_label = self.new_label() if has_fin else None
        handlers = [(' | '.join(type_str(t) for t in c.types or []), self.new_label(), c)
                    for c in n.catches or []]
        if has_fin:
            self.emit('try_begin', f'any -> {any_label}')
            self.finally_stack.append(run_fin)
        if handlers:
            self.emit('try_begin', ', '.join(f'{t} -> {lbl}' for t, lbl, _ in handlers))
        self.stmt(n.body)
        ended = self.terminated()
        if handlers:
            self.emit('try_end')
        if not ended:
            self.emit('goto', r=normal)
        for types, lbl, c in handlers:
            self.line = c.line or self.line
            self.label(lbl)
            single = types if ' | ' not in types else 'Throwable'
            self.scopes.append({c.name: single})
            self.note_type(c.name, single)
            self.emit('catch', types, None, c.name)
            self.stmt(c.body)
            if not self.terminated():
                self.emit('goto', r=normal)
            self.scopes.pop()
        if has_fin:
            self.finally_stack.pop()
            self.emit('try_end')
            self.label(any_label)
            exc = self.temp()
            self.emit('catch', 'any', None, exc)
            run_fin()
            if not self.terminated():
                self.emit('throw', exc)
        self.label(normal)
        if has_fin:
            run_fin()
        self.scopes.pop()

    def s_Synchronized(self, n):
        lock, _ = self.expr(n.lock)
        self.emit('lock', lock)
        self.finally_stack.append(lambda: self.emit('unlock', lock))
        self.stmt(n.body)
        self.finally_stack.pop()
        if not self.terminated():
            self.emit('unlock', lock)

    def s_Assert(self, n):
        ok = self.new_label()
        self.cond(n.cond, ok, None)
        err = self.temp()
        self.emit('new', 'AssertionError', None, err)
        args = [self.expr(n.message)[0]] if n.message is not None else []
        for a in args:
            self.emit('param', a)
        self.emit('call', f'{err}.<init>', str(len(args)))
        self.emit('throw', err)
        self.label(ok)

    # ---- condiciones (código de saltos con corto circuito)

    def cond(self, n, t, f):
        while isinstance(n, Node) and n.kind == 'Paren':
            n = n.expr
        if not isinstance(n, Node):
            return
        if n.kind == 'Binary' and n.op == '||':
            lt = t or self.new_label()
            self.cond(n.left, lt, None)
            self.cond(n.right, t, f)
            if t is None:
                self.label(lt)
            return
        if n.kind == 'Binary' and n.op == '&&':
            lf = f or self.new_label()
            self.cond(n.left, None, lf)
            self.cond(n.right, t, f)
            if f is None:
                self.label(lf)
            return
        if n.kind == 'Unary' and n.op == '!':
            self.cond(n.operand, f, t)
            return
        if n.kind == 'Literal' and n.value in ('true', 'false'):
            if n.value == 'true' and t:
                self.emit('goto', r=t)
            elif n.value == 'false' and f:
                self.emit('goto', r=f)
            return
        if n.kind == 'Binary' and n.op in RELOPS:
            a, at = self.expr(n.left)
            b, bt = self.expr(n.right)
            common = promote(at, bt)
            if common != '?':
                a, b = self.convert(a, at, common), self.convert(b, bt, common)
            if t and f:
                self.emit('if' + n.op, a, b, t)
                self.emit('goto', r=f)
            elif t:
                self.emit('if' + n.op, a, b, t)
            elif f:
                self.emit('if' + NEGATED[n.op], a, b, f)
            return
        a, _ = self.expr(n)
        if t and f:
            self.emit('if', a, None, t)
            self.emit('goto', r=f)
        elif t:
            self.emit('if', a, None, t)
        elif f:
            self.emit('ifFalse', a, None, f)

    def bool_value(self, n):
        r, no, end = self.temp(), self.new_label(), self.new_label()
        self.cond(n, None, no)
        self.emit('=', 'true', None, r)
        self.emit('goto', r=end)
        self.label(no)
        self.emit('=', 'false', None, r)
        self.label(end)
        return r, 'boolean'

    # ---- expresiones: cada una devuelve (dirección, tipo)

    def expr(self, n):
        if not isinstance(n, Node):
            return '?', '?'
        handler = getattr(self, 'e_' + n.kind, None)
        if handler is None:
            return '?', '?'
        a, t = handler(n)
        if isinstance(a, str) and TEMP_RE.fullmatch(a):
            self.note_type(a, t)
        return a, t

    def convert(self, a, src, dst, assign=False):
        """Conversión numérica implícita de src a dst (ampliación, y en asignaciones también
        la conversión de constantes a char/byte/short y de char a int)."""
        s = unbox(src)
        dst = unbox(dst)
        if dst not in NUMERIC or s not in NUMERIC or s == dst:
            return a
        if assign and (dst in ('char', 'byte', 'short') or (s == 'char' and dst == 'int')):
            widening = NUMERIC[s] < NUMERIC[dst] and 'char' not in (s, dst)
            if widening or (dst != 'char' and isinstance(a, str) and INT_LITERAL.match(a)):
                return a
            if dst == 'int' and isinstance(a, str) and re.fullmatch(r"'[^\\']'", a):
                return str(ord(a[1]))
            r = self.temp()
            self.emit('cast', a, dst, r)
            return r
        if NUMERIC[dst] < 4 or NUMERIC[s] >= NUMERIC[dst]:
            return a
        if isinstance(a, str) and INT_LITERAL.match(a):
            digits = a.rstrip('lL').replace('_', '')
            return digits + 'L' if dst == 'long' else digits + '.0'
        r = self.temp()
        self.emit('cast', a, dst, r)
        return r

    def value_for(self, n, typ):
        if isinstance(n, Node) and n.kind == 'ArrayInit':
            return self.array_init(n, typ)
        a, t = self.expr(n)
        return self.convert(a, t, typ, assign=True)

    def array_init(self, n, typ):
        elem = typ[:-2] if typ.endswith('[]') else '?'
        elements = n.elements or []
        r = self.temp()
        self.note_type(r, typ if typ.endswith('[]') else None)
        self.emit('newarray', typ if typ.endswith('[]') else '?[]', str(len(elements)), r)
        for i, e in enumerate(elements):
            v = self.value_for(e, elem)
            self.emit('[]=', v, str(i), r)
        return r

    def eval_args(self, args):
        return [self.expr(a) for a in args or []]

    def e_Literal(self, n):
        v = n.value
        if n.lit_type == 'String' and v.startswith('"""'):
            v = text_block_to_string(v)
        return v, n.lit_type

    def e_Paren(self, n):
        return self.expr(n.expr)

    def e_Name(self, n):
        ref = self.resolve_name(n.name)
        if ref[0] == 'local':
            return n.name, ref[2]
        if ref[0] == 'field':
            if ref[3]:
                return f'{ref[4]}.{n.name}', ref[2]
            r = self.temp()
            self.emit('.', 'this', n.name, r)
            return r, ref[2]
        return n.name, ref[2]

    def e_This(self, n):
        return 'this', self.cls.name if self.cls else '?'

    def e_Super(self, n):
        return 'super', (self.cls.superclass if self.cls and self.cls.superclass else 'Object')

    def e_FieldAccess(self, n):
        q = self.qualified(n)
        if q:
            return q
        obj, ot = self.expr(n.target)
        t = self.field_type(ot, n.name)
        r = self.temp()
        self.emit('.', obj, n.name, r)
        return r, t

    def e_ArrayAccess(self, n):
        arr, at = self.expr(n.array)
        idx, _ = self.expr(n.index)
        r = self.temp()
        self.emit('=[]', arr, idx, r)
        return r, at[:-2] if at.endswith('[]') else '?'

    def e_MethodCall(self, n):
        a, t = self.call(n, want=True)
        return (a, t) if a is not None else ('?', 'void')

    def call(self, n, want=True):
        target = n.target
        if target is None:
            callee, ret, ptypes = self.unqualified_call(n.name, len(n.args or []))
            args = self.eval_args(n.args)
        elif target.kind == 'Super':
            sup = self.cls.superclass if self.cls and self.cls.superclass else 'Object'
            args = self.eval_args(n.args)
            callee = f'super.{n.name}'
            ret, ptypes = self.lookup_method(sup, n.name, [t for _, t in args])
        else:
            q = self.qualified(target)
            recv, rtype = q if q else self.expr(target)
            args = self.eval_args(n.args)
            callee = f'{recv}.{n.name}'
            ret, ptypes = self.lookup_method(rtype, n.name, [t for _, t in args])
        args = self.convert_args(args, ptypes)
        for a, _ in args:
            self.emit('param', a)
        if ret == 'void' or not want:
            self.emit('call', callee, str(len(args)))
            return None, 'void'
        r = self.temp()
        self.emit('call', callee, str(len(args)), r, ret)
        return r, ret

    def e_CtorCall(self, n):
        args = self.eval_args(n.args)
        owner = None
        if self.cls is not None:
            owner = self.cls.name if n.which == 'this' else split_generic(self.cls.superclass or '')[0]
        args = self.convert_args(args, self.ctor_params(owner, len(args)))
        for a, _ in args:
            self.emit('param', a)
        self.emit('call', f'{n.which}.<init>', str(len(args)))
        return '?', 'void'

    def e_New(self, n):
        tname = type_str(n.type)
        cname = split_generic(tname)[0]
        if n.body is not None:
            cname = self.anon_class(n.type, n.body)
        r = self.temp()
        self.emit('new', cname, None, r)
        self.copy_captures(r, cname)
        args = self.eval_args(n.args)
        args = self.convert_args(args, self.ctor_params(cname, len(args)))
        for a, _ in args:
            self.emit('param', a)
        self.emit('call', f'{r}.<init>', str(len(args)))
        return r, tname if n.body is None else cname

    def e_NewArray(self, n):
        full = type_str(n.type) + '[]' * (n.dims or 0)
        if n.init is not None:
            return self.array_init(n.init, full), full
        sizes = [self.expr(s)[0] for s in n.sizes or []]
        r = self.temp()
        self.emit('newarray', full, ', '.join(sizes), r)
        return r, full

    def e_ArrayInit(self, n):
        return self.array_init(n, '?[]'), '?[]'

    def e_Cast(self, n):
        a, t = self.expr(n.expr)
        ct = type_str(n.type)
        if ct == t:
            return a, t
        r = self.temp()
        self.emit('cast', a, ct, r)
        return r, ct

    def e_InstanceOf(self, n):
        a, _ = self.expr(n.expr)
        tt = type_str(n.type)
        r = self.temp()
        self.emit('instanceof', a, tt, r)
        if n.binding:
            skip = self.new_label()
            self.emit('ifFalse', r, None, skip)
            self.emit('cast', a, tt, n.binding)
            self.label(skip)
            self.declare(n.binding, tt)
        return r, 'boolean'

    def e_Conditional(self, n):
        r, no, end = self.temp(), self.new_label(), self.new_label()
        self.cond(n.cond, None, no)
        a, at = self.expr(n.then)
        then_copy = len(self.code)
        self.emit('=', a, None, r)
        self.emit('goto', r=end)
        self.label(no)
        b, bt = self.expr(n.else_)
        p = promote(at, bt) if at != bt else '?'
        if p != '?':
            b = self.convert(b, bt, p)
        self.emit('=', b, None, r)
        self.label(end)
        if at == bt:
            return r, at
        if p != '?':
            # La rama "then" ya se generó: se le inserta la conversión al tipo común.
            mark = len(self.code)
            conv = self.convert(a, at, p)
            extra = self.code[mark:]
            del self.code[mark:]
            self.code[then_copy:then_copy] = extra
            self.code[then_copy + len(extra)].arg1 = conv
            return r, p
        return r, at if at not in ('null', '?') else bt

    def e_Binary(self, n):
        op = n.op
        if op in ('&&', '||'):
            return self.bool_value(n)
        a, at = self.expr(n.left)
        b, bt = self.expr(n.right)
        if op == '+' and 'String' in (at, bt):
            rt = 'String'
        elif op in RELOPS:
            rt = 'boolean'
            common = promote(at, bt)
            if common != '?':
                a, b = self.convert(a, at, common), self.convert(b, bt, common)
        elif op in ('&', '|', '^') and unbox(at) == 'boolean':
            rt = 'boolean'
        elif op in SHIFTS:
            rt = promote(at)
        else:
            rt = promote(at, bt)
            if rt != '?':
                a, b = self.convert(a, at, rt), self.convert(b, bt, rt)
        r = self.temp()
        self.emit(op, a, b, r, rt)
        return r, rt

    def e_Unary(self, n):
        op = n.op
        if op in ('++', '--'):
            return self.incdec(n, discard=False)
        operand = n.operand
        while isinstance(operand, Node) and operand.kind == 'Paren':
            operand = operand.expr
        if op == '-' and isinstance(operand, Node) and operand.kind == 'Literal' \
                and operand.lit_type in NUMERIC and not operand.value.startswith('-'):
            return '-' + operand.value, operand.lit_type
        a, t = self.expr(n.operand)
        if op == '+':
            return a, promote(t) if promote(t) != '?' else t
        r = self.temp()
        p = 'boolean' if op == '!' else promote(t)
        self.emit('minus' if op == '-' else op, a, None, r, p)
        return r, p if p != '?' else t

    # ---- asignaciones

    def lvalue(self, n):
        while isinstance(n, Node) and n.kind == 'Paren':
            n = n.expr
        if isinstance(n, Node) and n.kind == 'Name':
            ref = self.resolve_name(n.name)
            if ref[0] == 'local':
                return ('var', n.name, ref[2])
            if ref[0] == 'field':
                if ref[3]:
                    return ('var', f'{ref[4]}.{n.name}', ref[2])
                return ('field', 'this', n.name, ref[2])
            return ('var', n.name, ref[2])
        if isinstance(n, Node) and n.kind == 'FieldAccess':
            q = self.qualified(n)
            if q:
                return ('var', q[0], q[1])
            obj, ot = self.expr(n.target)
            return ('field', obj, n.name, self.field_type(ot, n.name))
        if isinstance(n, Node) and n.kind == 'ArrayAccess':
            arr, at = self.expr(n.array)
            idx, _ = self.expr(n.index)
            return ('array', arr, idx, at[:-2] if at.endswith('[]') else '?')
        a, t = self.expr(n)
        return ('var', a, t)

    def load(self, lv):
        if lv[0] == 'var':
            return lv[1]
        r = self.temp()
        self.note_type(r, lv[-1])
        if lv[0] == 'field':
            self.emit('.', lv[1], lv[2], r)
        else:
            self.emit('=[]', lv[1], lv[2], r)
        return r

    def store(self, lv, v):
        if lv[0] == 'var':
            self.emit('=', v, None, lv[1])
        elif lv[0] == 'field':
            self.emit('.=', v, lv[2], lv[1])
        else:
            self.emit('[]=', v, lv[2], lv[1])

    def update(self, lv, bop, cur, rhs, rt):
        lt = lv[-1]
        if bop == '+' and lt == 'String':
            res = 'String'
        elif bop in SHIFTS:
            res = promote(lt)
        else:
            res = promote(lt, rt)
        if res not in ('?', 'String'):
            cur, rhs = self.convert(cur, lt, res), self.convert(rhs, rt, res)
        t = self.temp()
        self.emit(bop, cur, rhs, t, res)
        target = unbox(lt)
        if target in NUMERIC and res in NUMERIC and res != target:
            c = self.temp()
            self.emit('cast', t, target, c)
            t = c
        self.store(lv, t)
        return lv[1] if lv[0] == 'var' else t

    def e_Assign(self, n):
        lv = self.lvalue(n.target)
        if n.op == '=':
            v = self.value_for(n.value, lv[-1])
            self.store(lv, v)
            return (lv[1] if lv[0] == 'var' else v), lv[-1]
        cur = self.load(lv)
        rhs, rt = self.expr(n.value)
        return self.update(lv, n.op[:-1], cur, rhs, rt), lv[-1]

    def incdec(self, n, discard):
        lv = self.lvalue(n.operand)
        bop = '+' if n.op == '++' else '-'
        old = None
        if not discard and not n.prefix and lv[0] == 'var':
            old = self.temp()
            self.note_type(old, lv[-1])
            self.emit('=', lv[1], None, old)
        cur = self.load(lv)
        new = self.update(lv, bop, cur, '1', 'int')
        if discard:
            return new, lv[-1]
        if n.prefix:
            return new, lv[-1]
        return (old if old is not None else cur), lv[-1]

    # ---- lambdas y referencias a método

    def e_Lambda(self, n):
        self.lambdas += 1
        owner = self.cls.name if self.cls else 'Lambda'
        name = f'{owner}.lambda${self.lambdas}'
        captured, cls, static = self.snapshot(), self.cls, self.static_ctx
        own = {p.name for p in n.params or []}
        # Conversión de clausura: las variables locales capturadas se pasan como
        # primeros parámetros de la función de la lambda.
        used = sorted((free_names(n.body) & set(captured)) - own)
        leading = [(v, captured[v]) for v in used]

        def run():
            saved, self.cls = self.cls, cls
            self.begin_function(name, n.params or [], static, '?', n, leading)
            body = n.body
            if isinstance(body, Node) and body.kind == 'Block':
                self.stmt(body)
            elif isinstance(body, Node):
                self.line = body.line or self.line
                if body.kind == 'MethodCall':
                    a, _ = self.call(body, want=True)
                    if a is not None:
                        self.emit('return', a)
                elif body.kind == 'Unary' and body.op in ('++', '--'):
                    self.incdec(body, discard=True)
                else:
                    a, _ = self.expr(body)
                    self.emit('return', a)
            self.end_function()
            self.cls = saved

        self.deferred.append(run)
        for v in used:
            self.emit('param', self.e_Name(Node('Name', None, name=v))[0])
        r = self.temp()
        self.emit('lambda', name, str(len(used)) if used else None, r)
        return r, 'lambda'

    def e_MethodRef(self, n):
        target = n.target
        q = self.qualified(target) if isinstance(target, Node) else None
        tgt = q[0] if q else self.expr(target)[0]
        r = self.temp()
        self.emit('methodref', tgt, n.name, r)
        return r, 'methodref'

    def e_ClassLit(self, n):
        q = self.qualified(n.target) if isinstance(n.target, Node) else None
        return f'{q[0] if q else "?"}.class', 'Class'


# --------------------------------------------------------------------------- limpieza y renombrado

def _temps_in(q):
    out = []
    for f in (q.arg1, q.arg2, q.result):
        if isinstance(f, str):
            out.extend(TEMP_RE.findall(f))
    return out


def _coalesce(code):
    """t = a op b ; x = t   ->   x = a op b   (si t no se usa en otro lado)."""
    counts = Counter(t for q in code for t in _temps_in(q))
    out, changed = [], False
    for q in code:
        if (q.op == '=' and out and isinstance(q.arg1, str) and TEMP_RE.fullmatch(q.arg1)
                and counts[q.arg1] == 2 and out[-1].result == q.arg1 and out[-1].op in VALUE_OPS):
            out[-1].result = q.result
            changed = True
            continue
        out.append(q)
    return out, changed


def _remove_dead(code):
    out, dead, changed = [], False, False
    for q in code:
        if q.op in ('label', 'func', 'endfunc', 'try_end'):
            dead = False
        elif dead:
            changed = True
            continue
        out.append(q)
        if q.op in TERMINATORS:
            dead = True
    return out, changed


def _thread_jumps(code):
    target = {}
    for i, q in enumerate(code):
        if q.op == 'label':
            j = i + 1
            while j < len(code) and code[j].op == 'label':
                j += 1
            if j < len(code) and code[j].op == 'goto':
                target[q.result] = code[j].result
    changed = False
    for q in code:
        if q.op in JUMPS and q.result in target:
            seen, dest = {q.result}, q.result
            while dest in target and target[dest] not in seen:
                dest = target[dest]
                seen.add(dest)
            if dest != q.result:
                q.result = dest
                changed = True
    return code, changed


def _invert_jumps(code):
    """if c goto L1 ; goto L2 ; L1:   ->   if not c goto L2 ; L1:"""
    out, changed, i = [], False, 0
    while i < len(code):
        q = code[i]
        if (q.op in COND_JUMPS and i + 2 < len(code) and code[i + 1].op == 'goto'
                and code[i + 2].op == 'label' and code[i + 2].result == q.result):
            if q.op == 'if':
                op = 'ifFalse'
            elif q.op == 'ifFalse':
                op = 'if'
            else:
                op = 'if' + NEGATED[q.op[2:]]
            out.append(Quad(op, q.arg1, q.arg2, code[i + 1].result, q.line, q.type))
            changed = True
            i += 2
            continue
        out.append(q)
        i += 1
    return out, changed


def _remove_jump_to_next(code):
    out, changed = [], False
    for i, q in enumerate(code):
        if q.op in JUMPS:
            following, j = set(), i + 1
            while j < len(code) and code[j].op == 'label':
                following.add(code[j].result)
                j += 1
            if q.result in following:
                changed = True
                continue
        out.append(q)
    return out, changed


def _merge_labels(code):
    """L1: L2:  ->  L1:   (y los saltos a L2 se redirigen a L1)."""
    alias = {}
    for i in range(1, len(code)):
        if code[i].op == 'label' and code[i - 1].op == 'label':
            first = code[i - 1].result
            alias[code[i].result] = alias.get(first, first)
    if not alias:
        return code, False
    for q in code:
        if q.op in JUMPS and q.result in alias:
            q.result = alias[q.result]
        elif q.op == 'try_begin' and q.arg1:
            q.arg1 = LABEL_RE.sub(lambda m: alias.get(m.group(0), m.group(0)), q.arg1)
    return [q for q in code if not (q.op == 'label' and q.result in alias)], True


def _prune_labels(code):
    refs = {q.result for q in code if q.op in JUMPS}
    for q in code:
        if q.op == 'try_begin' and q.arg1:
            refs.update(LABEL_RE.findall(q.arg1))
    out = [q for q in code if q.op != 'label' or q.result in refs]
    return out, len(out) != len(code)


def _rename(code):
    words = set()
    for q in code:
        for f in (q.arg1, q.arg2, q.result):
            if isinstance(f, str):
                words.update(WORD_RE.findall(LABEL_RE.sub('', TEMP_RE.sub('', f))))
    prefix = next(p for p in ('t', 'tmp', 'temp', '_t', '_tmp')
                  if not any(re.fullmatch(re.escape(p) + r'\d+', w) for w in words))
    temps, labels = {}, {}

    def t_sub(m):
        return temps.setdefault(m.group(0), f'{prefix}{len(temps) + 1}')

    def l_sub(m):
        return labels.setdefault(m.group(0), f'L{len(labels) + 1}')

    for q in code:
        for attr in ('arg1', 'arg2', 'result'):
            v = getattr(q, attr)
            if isinstance(v, str):
                setattr(q, attr, LABEL_RE.sub(l_sub, TEMP_RE.sub(t_sub, v)))
    return prefix, temps


def optimize(code):
    changed = True
    while changed:
        changed = False
        for step in (_coalesce, _remove_dead, _thread_jumps, _invert_jumps, _remove_jump_to_next,
                     _merge_labels, _prune_labels):
            code, c = step(code)
            changed = changed or c
    prefix, temps = _rename(code)
    return code, prefix, temps


def generate_intermediate(ast):
    return IntermediateGenerator().generate(ast)
