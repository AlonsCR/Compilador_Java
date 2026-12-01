"""Intérprete de código de tres direcciones.

Ejecuta los cuádruplos que produce java_analyzer.intermediate para comprobar que el código
intermedio se comporta igual que el programa Java original. Solo modela la parte de la
biblioteca de Java que usan las pruebas (System.out, String, Math, ArrayList, StringBuilder,
excepciones). No es parte del compilador.
"""
import math
import re

INT_RE = re.compile(r'^-?(0[xX][0-9a-fA-F_]+|0[bB][01_]+|\d[\d_]*)[lL]?$')
FLOAT_RE = re.compile(r'^-?(\d[\d_]*\.?[\d_]*([eE][+-]?\d+)?|\.\d+([eE][+-]?\d+)?)[fFdD]?$')
ESCAPES = {'n': '\n', 't': '\t', 'r': '\r', 'b': '\b', 'f': '\f', 's': ' ', '0': '\0',
           '"': '"', "'": "'", '\\': '\\'}
BUILTIN_PARENT = {
    'Throwable': 'Object', 'Exception': 'Throwable', 'Error': 'Throwable',
    'RuntimeException': 'Exception', 'ArithmeticException': 'RuntimeException',
    'IllegalArgumentException': 'RuntimeException', 'IllegalStateException': 'RuntimeException',
    'NullPointerException': 'RuntimeException', 'IndexOutOfBoundsException': 'RuntimeException',
    'ArrayIndexOutOfBoundsException': 'IndexOutOfBoundsException',
    'NumberFormatException': 'IllegalArgumentException', 'AssertionError': 'Error',
}
RELOPS = {'==', '!=', '<', '>', '<=', '>='}


class JChar(int):
    pass


class JObject:
    def __init__(self, cls):
        self.cls = cls
        self.fields = {}


class JLambda:
    def __init__(self, func, captured, this):
        self.func, self.captured, self.this = func, captured, this


class JStringBuilder:
    def __init__(self):
        self.parts = []


class JIterator:
    def __init__(self, items):
        self.items, self.i = list(items), 0


class JavaThrow(Exception):
    def __init__(self, obj):
        super().__init__(getattr(obj, 'cls', obj))
        self.obj = obj


def unescape(body):
    out, i = [], 0
    while i < len(body):
        c = body[i]
        if c == '\\' and i + 1 < len(body):
            out.append(ESCAPES.get(body[i + 1], body[i + 1]))
            i += 2
        else:
            out.append(c)
            i += 1
    return ''.join(out)


def java_double(x):
    if math.isnan(x):
        return 'NaN'
    if math.isinf(x):
        return 'Infinity' if x > 0 else '-Infinity'
    if x == int(x) and abs(x) < 1e7:
        return f'{x:.1f}'
    if 1e-3 <= abs(x) < 1e7:
        return repr(x)
    m, e = f'{x:e}'.split('e')
    m = repr(float(m)) if '.' in m else m + '.0'
    return f'{m}E{int(e)}'


def trunc_div(a, b):
    q = abs(a) // abs(b)
    return q if (a >= 0) == (b >= 0) else -q


class Interpreter:
    def __init__(self, ci):
        self.q = ci.quads
        self.classes = {k: v.get('superclass') for k, v in ci.classes.items()}
        self.funcs, self.labels, self.tries = {}, {}, []
        stack = []
        for i, q in enumerate(self.q):
            if q.op == 'func':
                params = [p for p in (q.arg2 or '').split(', ') if p]
                self.funcs.setdefault(q.arg1, []).append((params, i))
            elif q.op == 'label':
                self.labels[q.result] = i
            elif q.op == 'try_begin':
                stack.append(i)
            elif q.op == 'try_end':
                start = stack.pop()
                handlers = []
                for part in self.q[start].arg1.split(', '):
                    types, lbl = part.split(' -> ')
                    handlers.append(([t.strip() for t in types.split('|')], lbl.strip()))
                self.tries.append((start, i, handlers))
        self.statics = {}
        self.out = []

    # ---- ejecución

    def run(self):
        for name in list(self.funcs):
            if name.endswith('.<clinit>'):
                self.invoke(name, [], None)
        main = next(n for n in self.funcs if n.endswith('.main'))
        try:
            self.invoke(main, [[]], None)
        except JavaThrow as e:
            self.out.append(f'Exception in thread "main" {self.jstr(e.obj)}\n')
        return ''.join(self.out)

    def find_func(self, name, nargs):
        for params, start in self.funcs.get(name, []):
            if len(params) == nargs:
                return params, start
        return None

    def invoke(self, name, args, this):
        params, start = self.find_func(name, len(args))
        frame = dict(zip(params, args))
        frame['this'] = this
        frame['%cls'] = name.rsplit('.', 1)[0]
        pending = []
        pc = start + 1
        while True:
            idx, q = pc, self.q[pc]
            pc += 1
            try:
                op = q.op
                if op == 'endfunc':
                    return None
                if op in ('label', 'try_begin', 'try_end', 'lock', 'unlock'):
                    continue
                if op == 'return':
                    return None if q.arg1 is None else self.val(frame, q.arg1)
                if op == 'goto':
                    pc = self.labels[q.result]
                elif op == 'if':
                    if self.val(frame, q.arg1):
                        pc = self.labels[q.result]
                elif op == 'ifFalse':
                    if not self.val(frame, q.arg1):
                        pc = self.labels[q.result]
                elif op.startswith('if') and op[2:] in RELOPS:
                    if self.binop(op[2:], self.val(frame, q.arg1), self.val(frame, q.arg2)):
                        pc = self.labels[q.result]
                elif op == 'param':
                    pending.append(self.val(frame, q.arg1))
                elif op == 'call':
                    n = int(q.arg2)
                    args_, pending = (pending[len(pending) - n:], pending[:len(pending) - n]) if n else ([], pending)
                    res = self.call(frame, q.arg1, args_)
                    if q.result:
                        self.set(frame, q.result, res)
                elif op == 'lambda':
                    n = int(q.arg2 or 0)
                    captured, pending = (pending[len(pending) - n:], pending[:len(pending) - n]) if n else ([], pending)
                    self.set(frame, q.result, JLambda(q.arg1, captured, frame['this']))
                elif op == '=':
                    self.set(frame, q.result, self.val(frame, q.arg1))
                elif op == 'minus':
                    self.set(frame, q.result, -self.val(frame, q.arg1))
                elif op == '!':
                    self.set(frame, q.result, not self.val(frame, q.arg1))
                elif op == '~':
                    self.set(frame, q.result, ~self.val(frame, q.arg1))
                elif op == 'cast':
                    self.set(frame, q.result, self.cast(self.val(frame, q.arg1), q.arg2))
                elif op == '=[]':
                    arr, i = self.val(frame, q.arg1), self.val(frame, q.arg2)
                    self.check_index(arr, i)
                    self.set(frame, q.result, arr[i])
                elif op == '[]=':
                    arr, i = self.val(frame, q.result), self.val(frame, q.arg2)
                    self.check_index(arr, i)
                    arr[i] = self.val(frame, q.arg1)
                elif op == '.':
                    obj = self.val(frame, q.arg1)
                    self.set(frame, q.result, len(obj) if q.arg2 == 'length' and isinstance(obj, list)
                             else obj.fields.get(q.arg2))
                elif op == '.=':
                    self.val(frame, q.result).fields[q.arg2] = self.val(frame, q.arg1)
                elif op == 'new':
                    self.set(frame, q.result, self.new(q.arg1))
                elif op == 'newarray':
                    sizes = [self.val(frame, s) for s in q.arg2.split(', ')] if q.arg2 else []
                    self.set(frame, q.result, self.new_array(q.arg1.replace('[]', ''), sizes))
                elif op == 'instanceof':
                    self.set(frame, q.result, self.is_a(self.val(frame, q.arg1), q.arg2))
                elif op == 'throw':
                    raise JavaThrow(self.val(frame, q.arg1))
                elif op == 'catch':
                    self.set(frame, q.result, frame.pop('%exc'))
                elif op in ('methodref',):
                    raise NotImplementedError(op)
                else:
                    self.set(frame, q.result,
                             self.binop(op, self.val(frame, q.arg1), self.val(frame, q.arg2), q.type))
            except JavaThrow as e:
                target = self.handler(idx, e.obj)
                if target is None:
                    raise
                frame['%exc'] = e.obj
                pending = []
                pc = self.labels[target]

    def handler(self, idx, exc):
        best = None
        for start, end, handlers in self.tries:
            if start < idx < end and (best is None or start > best[0]):
                best = (start, handlers)
        while best is not None:
            for types, lbl in best[1]:
                if any(self.is_a(exc, t) for t in types):
                    return lbl
            outer = [(s, h) for s, e, h in self.tries if s < best[0] < e]
            best = max(outer, key=lambda x: x[0]) if outer else None
        return None

    # ---- valores

    def val(self, frame, s):
        if s is None:
            return None
        if s in frame:
            return frame[s]
        if s == 'true':
            return True
        if s == 'false':
            return False
        if s == 'null':
            return None
        if s.startswith('"'):
            return unescape(s[1:-1])
        if s.startswith("'"):
            return JChar(ord(unescape(s[1:-1])))
        if INT_RE.match(s):
            t = s.rstrip('lL').replace('_', '')
            neg = t.startswith('-')
            t = t.lstrip('-')
            if t[:2] in ('0x', '0X'):
                v = int(t[2:], 16)
            elif t[:2] in ('0b', '0B'):
                v = int(t[2:], 2)
            elif len(t) > 1 and t[0] == '0':
                v = int(t, 8)
            else:
                v = int(t)
            return -v if neg else v
        if FLOAT_RE.match(s):
            return float(s.rstrip('fFdD').replace('_', ''))
        if s in self.statics:
            return self.statics[s]
        builtin = {'Math.PI': math.pi, 'Math.E': math.e, 'Integer.MAX_VALUE': 2 ** 31 - 1,
                   'Integer.MIN_VALUE': -2 ** 31}
        if s in builtin:
            return builtin[s]
        return None

    def set(self, frame, name, v):
        if '.' in name:
            self.statics[name] = v
        else:
            frame[name] = v

    def new(self, cls):
        if cls in ('ArrayList', 'LinkedList', 'List'):
            return []
        if cls in ('StringBuilder', 'StringBuffer'):
            return JStringBuilder()
        return JObject(cls)

    def new_array(self, base, sizes):
        if not sizes:
            return None
        default = {'int': 0, 'long': 0, 'short': 0, 'byte': 0, 'double': 0.0, 'float': 0.0,
                   'boolean': False, 'char': JChar(0)}.get(base) if len(sizes) == 1 else None
        if len(sizes) == 1:
            return [default] * sizes[0]
        return [self.new_array(base, sizes[1:]) for _ in range(sizes[0])]

    def check_index(self, arr, i):
        if arr is None:
            raise JavaThrow(self.exception('NullPointerException', None))
        if not 0 <= i < len(arr):
            raise JavaThrow(self.exception('ArrayIndexOutOfBoundsException',
                                           f'Index {i} out of bounds for length {len(arr)}'))

    def exception(self, cls, msg):
        e = JObject(cls)
        e.fields['message'] = msg
        return e

    def superclass(self, cls):
        if cls in self.classes:
            return self.classes[cls] or ('Object' if cls != 'Object' else None)
        return BUILTIN_PARENT.get(cls, 'Object' if cls != 'Object' else None)

    def is_a(self, v, t):
        t = t.split('<')[0]
        if t == 'any':
            return True
        if v is None:
            return False
        if t == 'Object':
            return True
        if isinstance(v, str):
            return t in ('String', 'CharSequence', 'Comparable')
        if isinstance(v, JObject):
            c = v.cls
            while c:
                if c == t:
                    return True
                c = self.superclass(c)
        return False

    def cast(self, v, t):
        if t in ('int', 'long', 'short', 'byte'):
            v = int(v) if not isinstance(v, float) else int(math.trunc(v))
            bits = {'int': 32, 'long': 64, 'short': 16, 'byte': 8}[t]
            v &= (1 << bits) - 1
            return v - (1 << bits) if v >= 1 << (bits - 1) else v
        if t == 'char':
            return JChar(int(v) & 0xFFFF)
        if t in ('double', 'float'):
            return float(v)
        return v

    def binop(self, op, a, b, typ=None):
        if op == '+' and (isinstance(a, str) or isinstance(b, str)):
            return self.jstr(a) + self.jstr(b)
        if op in ('==', '!='):
            if isinstance(a, (JObject, list, JLambda)) or isinstance(b, (JObject, list, JLambda)):
                eq = a is b
            else:
                eq = a == b
            return eq if op == '==' else not eq
        if op in ('<', '>', '<=', '>='):
            return {'<': a < b, '>': a > b, '<=': a <= b, '>=': a >= b}[op]
        if isinstance(a, bool) and op in ('&', '|', '^'):
            return {'&': a and b, '|': a or b, '^': a != b}[op]
        is_int = not isinstance(a, float) and not isinstance(b, float)
        if op == '+':
            r = a + b
        elif op == '-':
            r = a - b
        elif op == '*':
            r = a * b
        elif op == '/':
            if is_int:
                if b == 0:
                    raise JavaThrow(self.exception('ArithmeticException', '/ by zero'))
                r = trunc_div(a, b)
            else:
                r = a / b if b != 0 else (math.copysign(math.inf, a) if a != 0 else math.nan)
        elif op == '%':
            if is_int:
                if b == 0:
                    raise JavaThrow(self.exception('ArithmeticException', '/ by zero'))
                r = a - b * trunc_div(a, b)
            else:
                r = math.fmod(a, b)
        elif op == '&':
            r = a & b
        elif op == '|':
            r = a | b
        elif op == '^':
            r = a ^ b
        elif op == '<<':
            r = a << (b & (63 if typ == 'long' else 31))
        elif op == '>>':
            r = a >> (b & (63 if typ == 'long' else 31))
        elif op == '>>>':
            r = (a & 0xFFFFFFFFFFFFFFFF) >> (b & 63) if typ == 'long' else (a & 0xFFFFFFFF) >> (b & 31)
        else:
            raise NotImplementedError(op)
        if is_int and not isinstance(r, float) and typ in ('int', 'long'):
            r = self.cast(int(r), typ)
        elif typ in ('double', 'float'):
            r = float(r)
        return r

    def jstr(self, v):
        if v is None:
            return 'null'
        if isinstance(v, bool):
            return 'true' if v else 'false'
        if isinstance(v, JChar):
            return chr(v)
        if isinstance(v, float):
            return java_double(v)
        if isinstance(v, str):
            return v
        if isinstance(v, int):
            return str(v)
        if isinstance(v, list):
            return '[' + ', '.join(self.jstr(x) for x in v) + ']'
        if isinstance(v, JStringBuilder):
            return ''.join(v.parts)
        if isinstance(v, JObject):
            return self.jstr(self.dispatch(v, 'toString', []))
        return str(v)

    # ---- llamadas

    def call(self, frame, callee, args):
        recv_s, _, meth = callee.rpartition('.')
        if self.find_func(callee, len(args)):
            return self.invoke(callee, args, None)
        this = frame.get('this')
        if recv_s == 'this':
            if meth == '<init>':
                return self.construct(this, frame['%cls'], args)
            return self.dispatch(this, meth, args)
        if recv_s == 'super':
            sup = self.superclass(frame['%cls'])
            if meth == '<init>':
                return self.construct(this, sup, args)
            return self.dispatch(this, meth, args, start=sup)
        if recv_s in ('System.out', 'System.err'):
            return self.print(meth, args)
        if recv_s in ('Math', 'Integer', 'String', 'Double', 'Character'):
            return self.static_builtin(recv_s, meth, args)
        recv = self.val(frame, recv_s)
        if meth == '<init>':
            if isinstance(recv, JObject):
                return self.construct(recv, recv.cls, args)
            return None
        return self.method(recv, meth, args)

    def construct(self, obj, cls, args):
        f = f'{cls}.<init>'
        if self.find_func(f, len(args)):
            return self.invoke(f, args, obj)
        if args and cls not in self.classes:
            obj.fields['message'] = args[0]
        return None

    def dispatch(self, obj, meth, args, start=None):
        c = start or obj.cls
        while c:
            f = f'{c}.{meth}'
            if self.find_func(f, len(args)):
                return self.invoke(f, args, obj)
            c = self.superclass(c)
        if meth == 'getMessage':
            return obj.fields.get('message')
        if meth == 'toString':
            msg = obj.fields.get('message')
            if obj.cls in BUILTIN_PARENT or self.is_a(obj, 'Throwable'):
                return obj.cls if msg is None else f'{obj.cls}: {msg}'
            return f'{obj.cls}@1b6d3586'
        if meth == 'equals':
            return obj is args[0]
        raise NotImplementedError(f'{obj.cls}.{meth}')

    def method(self, recv, meth, args):
        if isinstance(recv, JLambda):
            return self.invoke(recv.func, recv.captured + args, recv.this)
        if isinstance(recv, JObject):
            return self.dispatch(recv, meth, args)
        if isinstance(recv, str):
            return self.string_method(recv, meth, args)
        if isinstance(recv, JStringBuilder):
            if meth == 'append':
                recv.parts.append(self.jstr(args[0]))
                return recv
            if meth == 'toString':
                return ''.join(recv.parts)
            if meth == 'length':
                return len(''.join(recv.parts))
        if isinstance(recv, JIterator):
            if meth == 'hasNext':
                return recv.i < len(recv.items)
            if meth == 'next':
                recv.i += 1
                return recv.items[recv.i - 1]
        if isinstance(recv, list):
            if meth == 'add':
                if len(args) == 2:
                    recv.insert(args[0], args[1])
                else:
                    recv.append(args[0])
                return True
            if meth == 'get':
                self.check_index(recv, args[0])
                return recv[args[0]]
            if meth == 'set':
                old, recv[args[0]] = recv[args[0]], args[1]
                return old
            if meth == 'size':
                return len(recv)
            if meth == 'isEmpty':
                return not recv
            if meth == 'remove':
                return recv.pop(args[0])
            if meth == 'contains':
                return args[0] in recv
            if meth == 'iterator':
                return JIterator(recv)
        if recv is None:
            raise JavaThrow(self.exception('NullPointerException', None))
        raise NotImplementedError(f'{type(recv).__name__}.{meth}')

    def string_method(self, s, meth, args):
        if meth == 'length':
            return len(s)
        if meth == 'charAt':
            return JChar(ord(s[args[0]]))
        if meth == 'equals':
            return s == args[0]
        if meth == 'isEmpty':
            return s == ''
        if meth == 'substring':
            return s[args[0]:args[1]] if len(args) == 2 else s[args[0]:]
        if meth == 'toUpperCase':
            return s.upper()
        if meth == 'toLowerCase':
            return s.lower()
        if meth == 'indexOf':
            return s.find(self.jstr(args[0]))
        if meth == 'contains':
            return self.jstr(args[0]) in s
        if meth == 'compareTo':
            o = args[0]
            for x, y in zip(s, o):
                if x != y:
                    return ord(x) - ord(y)
            return len(s) - len(o)
        if meth == 'trim':
            return s.strip()
        if meth == 'toString':
            return s
        raise NotImplementedError(f'String.{meth}')

    def static_builtin(self, cls, meth, args):
        if cls == 'Math':
            if meth == 'max':
                return max(args)
            if meth == 'min':
                return min(args)
            if meth == 'abs':
                return abs(args[0])
            if meth == 'sqrt':
                return math.sqrt(args[0])
            if meth == 'pow':
                return float(args[0]) ** float(args[1])
        if cls == 'Integer' and meth == 'parseInt':
            return int(args[0])
        if cls == 'String' and meth == 'valueOf':
            return self.jstr(args[0])
        raise NotImplementedError(f'{cls}.{meth}')

    def print(self, meth, args):
        if meth == 'println':
            self.out.append((self.jstr(args[0]) if args else '') + '\n')
        elif meth == 'print':
            self.out.append(self.jstr(args[0]))
        elif meth == 'printf':
            fmt = args[0].replace('%n', '\n')
            vals = tuple(self.jstr(a) if isinstance(a, (str, JChar)) else a for a in args[1:])
            self.out.append(fmt % vals)
        return None


def ejecutar(ci):
    """Ejecuta un IntermediateCode y devuelve lo que el programa imprimió."""
    return Interpreter(ci).run()
