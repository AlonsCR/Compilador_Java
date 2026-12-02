"""Optimización del código intermedio (código de tres direcciones).

Quinta fase del compilador. Recibe el IntermediateCode que genera intermediate.py y devuelve
uno nuevo, equivalente, con menos instrucciones. Trabaja función por función y repite las
pasadas hasta que ya no hay cambios:

Optimizaciones locales (dentro de cada bloque básico):
    - plegado de constantes            t1 = 2 * 3            ->  t1 = 6
    - propagación de constantes        x = 5 ; t1 = x + 1    ->  t1 = 5 + 1  ->  t1 = 6
    - propagación de copias            y = x ; t1 = y * 2    ->  t1 = x * 2
    - subexpresiones comunes           t5 = a[i] ; t7 = a[i] ->  t7 = t5
    - simplificación algebraica        x + 0, x * 1, x - x, x * 0 ...
    - reducción de fuerza              x * 8                 ->  x << 3
    - saltos con condición constante   if 3 > 1 goto L1      ->  goto L1

Optimizaciones globales (en toda la función):
    - propagación global de constantes  variables con una sola asignación constante
    - eliminación de código muerto     temporales y variables que nunca se leen
    - eliminación de código inalcanzable (bloques a los que ningún salto llega)
    - optimización de saltos           saltos a saltos, saltos a la siguiente instrucción,
                                       etiquetas sin uso

La optimización de mirilla (peephole) sobre el ensamblador está en assembler.py.
Ver OPTIMIZACION.md.
"""
import copy
import math
import re
from collections import Counter

from .intermediate import (IntermediateCode, Quad, BINARY, RELOPS, NEGATED, COND_JUMPS, JUMPS,
                           TERMINATORS, VALUE_OPS)

INT_LIT = re.compile(r'^-?(0[xX][0-9a-fA-F_]+|0[bB][01_]+|\d[\d_]*)([lL]?)$')
FLOAT_LIT = re.compile(r'^-?(\d[\d_]*\.[\d_]*([eE][+-]?\d+)?|\.\d+([eE][+-]?\d+)?|\d[\d_]*[eE][+-]?\d+)([dD]?)$')
CHAR_LIT = re.compile(r"^'(\\u[0-9a-fA-F]{4}|\\.|[^\\'])'$")
STR_LIT = re.compile(r'^"(?:[^"\\]|\\.)*"$')
SIMPLE_VAR = re.compile(r'^[A-Za-z_$][\w$]*$')
WORD = re.compile(r'[A-Za-z_$][\w$]*')
LABEL_WORD = re.compile(r'\bL\d+\b')
NOT_VARS = {'this', 'super', 'true', 'false', 'null'}
INT_TYPES = {'int', 'short', 'byte', 'char'}
COMMUTATIVE = {'+', '*', '&', '|', '^', '==', '!='}
CHAR_ESC = {'n': '\n', 't': '\t', 'r': '\r', 'b': '\b', 'f': '\f', 's': ' ', '0': '\0',
            '"': '"', "'": "'", '\\': '\\'}

# Qué campos de cada cuádruplo son lecturas de operandos.
READS = {op: ('arg1', 'arg2') for op in BINARY}
READS.update({op: ('arg1', 'arg2') for op in COND_JUMPS if op not in ('if', 'ifFalse')})
READS.update({'minus': ('arg1',), '!': ('arg1',), '~': ('arg1',), 'cast': ('arg1',),
              '=': ('arg1',), '=[]': ('arg1', 'arg2'), '[]=': ('arg1', 'arg2', 'result'),
              '.': ('arg1',), '.=': ('arg1', 'result'), 'param': ('arg1',), 'return': ('arg1',),
              'if': ('arg1',), 'ifFalse': ('arg1',), 'throw': ('arg1',), 'lock': ('arg1',),
              'unlock': ('arg1',), 'instanceof': ('arg1',)})
WRITES_RESULT = VALUE_OPS | {'catch'}
PRIMITIVES = {'int', 'long', 'short', 'byte', 'char', 'float', 'double', 'boolean'}

NAMES = {
    'plegado': 'plegado de constantes',
    'constantes': 'propagación de constantes',
    'copias': 'propagación de copias',
    'cse': 'subexpresiones comunes',
    'algebraica': 'simplificación algebraica',
    'fuerza': 'reducción de fuerza',
    'saltos_constantes': 'saltos con condición constante',
    'muerto': 'código muerto',
    'inalcanzable': 'código inalcanzable',
    'saltos': 'optimización de saltos',
}


# Constantes

def _int_value(s):
    m = INT_LIT.match(s)
    if not m:
        return None
    t = s.rstrip('lL').replace('_', '')
    neg = t.startswith('-')
    t = t[1:] if neg else t
    if t.lower().startswith('0x'):
        v = int(t[2:], 16)
    elif t.lower().startswith('0b'):
        v = int(t[2:], 2)
    elif len(t) > 1 and t.startswith('0'):
        try:
            v = int(t, 8)
        except ValueError:
            return None
    else:
        v = int(t)
    return -v if neg else v


def _char_value(s):
    m = CHAR_LIT.match(s)
    if not m:
        return None
    body = m.group(1)
    if body.startswith('\\u'):
        return int(body[2:], 16)
    if body.startswith('\\'):
        return ord(CHAR_ESC.get(body[1], body[1]))
    return ord(body)


def constant(s):
    """Literal -> (clase, valor) o None. Clases: int, long, double, bool, char, str, null."""
    if not isinstance(s, str):
        return None
    if s in ('true', 'false'):
        return ('bool', s == 'true')
    if s == 'null':
        return ('null', None)
    if STR_LIT.match(s):
        return ('str', s[1:-1])
    c = _char_value(s)
    if c is not None:
        return ('char', c)
    if INT_LIT.match(s):
        v = _int_value(s)
        if v is None:
            return None
        return ('long', v) if s[-1] in 'lL' else ('int', v)
    if FLOAT_LIT.match(s) and not s[-1] in 'fF':
        try:
            return ('double', float(s.rstrip('dD').replace('_', '')))
        except ValueError:
            return None
    return None


def is_constant(s):
    return constant(s) is not None


def _wrap(v, bits):
    m = 1 << bits
    v &= m - 1
    return v - m if v >= m >> 1 else v


def literal(kind, v):
    """(clase, valor) -> texto del literal, o None si no se puede escribir como literal Java."""
    if kind == 'int':
        return str(_wrap(v, 32))
    if kind == 'long':
        return str(_wrap(v, 64)) + 'L'
    if kind == 'bool':
        return 'true' if v else 'false'
    if kind == 'double':
        if math.isnan(v) or math.isinf(v):
            return None
        r = repr(float(v))
        return r if ('.' in r or 'e' in r) else r + '.0'
    if kind == 'char':
        return None
    if kind == 'str':
        return '"' + v + '"'
    return None


def _num(c):
    """Valor numérico de una constante (char cuenta como int)."""
    if c is None:
        return None
    kind, v = c
    if kind in ('int', 'long', 'double'):
        return v
    if kind == 'char':
        return v
    return None


def _kind_for(typ, *consts):
    if typ in INT_TYPES:
        return 'int'
    if typ in ('long', 'double'):
        return typ
    if typ == 'boolean':
        return 'bool'
    kinds = {c[0] for c in consts if c}
    if 'double' in kinds:
        return 'double'
    if 'long' in kinds:
        return 'long'
    return 'int'


def _java_div(a, b):
    q = abs(a) // abs(b)
    return q if (a >= 0) == (b >= 0) else -q


def _java_rem(a, b):
    return a - _java_div(a, b) * b


def _string_piece(c):
    """Texto (cuerpo de literal de cadena, ya escapado) de una constante que se concatena."""
    kind, v = c
    if kind == 'str':
        return v
    if kind in ('int', 'long'):
        return str(v)
    if kind == 'bool':
        return 'true' if v else 'false'
    if kind == 'null':
        return 'null'
    if kind == 'char':
        ch = chr(v)
        if ch == '"':
            return '\\"'
        if ch == '\\':
            return '\\\\'
        if 32 <= v < 127:
            return ch
        return '\\u%04x' % v
    return None


def fold_binary(op, a, b, typ):
    """Evalúa a op b si ambos son constantes. Devuelve el literal resultado o None."""
    ca, cb = constant(a), constant(b)
    if ca is None or cb is None:
        return None
    if op == '+' and typ == 'String':
        pa, pb = _string_piece(ca), _string_piece(cb)
        if pa is None or pb is None:
            return None
        return '"' + pa + pb + '"'
    if op in ('==', '!=') and (ca[0] in ('bool', 'null') or cb[0] in ('bool', 'null')):
        if ca[0] != cb[0]:
            return None
        eq = ca[1] == cb[1]
        return literal('bool', eq if op == '==' else not eq)
    if op in ('&', '|', '^') and ca[0] == 'bool' and cb[0] == 'bool':
        x, y = ca[1], cb[1]
        return literal('bool', {'&': x and y, '|': x or y, '^': x != y}[op])
    x, y = _num(ca), _num(cb)
    if x is None or y is None:
        return None
    if op in RELOPS:
        res = {'==': x == y, '!=': x != y, '<': x < y, '>': x > y, '<=': x <= y, '>=': x >= y}[op]
        return literal('bool', res)
    kind = _kind_for(typ, ca, cb)
    if kind == 'double':
        x, y = float(x), float(y)
        try:
            if op == '+':
                r = x + y
            elif op == '-':
                r = x - y
            elif op == '*':
                r = x * y
            elif op == '/':
                if y == 0:
                    return None
                r = x / y
            elif op == '%':
                if y == 0:
                    return None
                r = math.fmod(x, y)
            else:
                return None
        except OverflowError:
            return None
        return literal('double', r)
    if kind not in ('int', 'long'):
        return None
    bits = 32 if kind == 'int' else 64
    if isinstance(x, float) or isinstance(y, float):
        return None
    x, y = _wrap(int(x), bits), _wrap(int(y), bits)
    if op == '+':
        r = x + y
    elif op == '-':
        r = x - y
    elif op == '*':
        r = x * y
    elif op == '/':
        if y == 0:
            return None
        r = _java_div(x, y)
    elif op == '%':
        if y == 0:
            return None
        r = _java_rem(x, y)
    elif op == '&':
        r = x & y
    elif op == '|':
        r = x | y
    elif op == '^':
        r = x ^ y
    elif op == '<<':
        r = x << (y & (bits - 1))
    elif op == '>>':
        r = x >> (y & (bits - 1))
    elif op == '>>>':
        r = (x & ((1 << bits) - 1)) >> (y & (bits - 1))
    else:
        return None
    return literal(kind, r)


def fold_unary(op, a, typ, cast_to=None):
    c = constant(a)
    if c is None:
        return None
    kind, v = c
    if op == '!':
        return literal('bool', not v) if kind == 'bool' else None
    if op == '~':
        return literal(kind, ~v) if kind in ('int', 'long') else (literal('int', ~v) if kind == 'char' else None)
    if op == 'minus':
        if kind == 'char':
            return literal('int', -v)
        if kind in ('int', 'long', 'double'):
            return literal(kind, -v)
        return None
    if op == 'cast':
        t = cast_to
        if kind not in ('int', 'long', 'double', 'char'):
            return None
        if t == 'double':
            return literal('double', float(v))
        if t in ('int', 'long'):
            if kind == 'double':
                if math.isnan(v):
                    return literal(t, 0)
                bits = 32 if t == 'int' else 64
                lo, hi = -(1 << (bits - 1)), (1 << (bits - 1)) - 1
                return literal(t, max(lo, min(hi, int(v))))
            return literal(t, v)
        if t == 'short' and kind != 'double':
            return str(_wrap(v, 16))
        if t == 'byte' and kind != 'double':
            return str(_wrap(v, 8))
    return None


def _power_of_two(c):
    if c is None or c[0] not in ('int', 'long'):
        return None
    v = c[1]
    if v > 1 and v & (v - 1) == 0:
        return v.bit_length() - 1
    return None


def _is_static(s):
    return isinstance(s, str) and '.' in s and constant(s) is None


def is_var(s):
    return isinstance(s, str) and SIMPLE_VAR.match(s) is not None and s not in NOT_VARS \
        and constant(s) is None


# Utilidades

def _reads(q):
    return [getattr(q, f) for f in READS.get(q.op, ())]


def _used_words(q):
    """Todos los nombres que el cuádruplo lee (incluye receptores de llamadas y tamaños)."""
    words = set()
    for f in ('arg1', 'arg2'):
        v = getattr(q, f)
        if isinstance(v, str):
            if q.op == 'cast' and f == 'arg2':
                continue
            if q.op in ('.', '.=') and f == 'arg2':
                continue
            words.update(WORD.findall(v) if not STR_LIT.match(v) else ())
    if q.op in ('[]=', '.=') and isinstance(q.result, str):
        words.update(WORD.findall(q.result))
    return words


def _writes(q):
    if q.op in WRITES_RESULT and isinstance(q.result, str):
        return q.result
    return None


def _pure(q, types):
    """El cuádruplo solo calcula un valor: quitarlo no cambia el comportamiento del programa."""
    op = q.op
    if op in ('=', 'minus', '!', '~', 'instanceof') or op in RELOPS:
        return True
    if op == 'cast':
        return q.arg2 in PRIMITIVES
    if op in ('/', '%'):
        if q.type in ('double', 'float'):
            return True
        c = constant(q.arg2)
        return c is not None and _num(c) not in (None, 0)
    if op in BINARY:
        return True
    return False


def _split_functions(quads):
    """[(func, cuerpo, endfunc)] y lo que haya fuera de funciones se conserva tal cual."""
    out, i = [], 0
    while i < len(quads):
        q = quads[i]
        if q.op == 'func':
            j = i + 1
            while j < len(quads) and quads[j].op != 'endfunc':
                j += 1
            end = quads[j] if j < len(quads) else None
            out.append((q, quads[i + 1:j], end))
            i = j + 1
        else:
            out.append((None, [q], None))
            i += 1
    return out


def _block_leader(q):
    return q.op in ('label', 'try_begin', 'try_end', 'catch')


def _ends_block(q):
    return q.op in JUMPS or q.op in TERMINATORS


# Optimizador

class Optimizer:
    def __init__(self, ci):
        self.ci = ci
        self.stats = Counter()
        self.types = {}

    # Pasadas locales (bloque básico)

    def local(self, body, types):
        out = []
        env = {}          # variable -> constante o variable (copia)
        avail = {}        # (op, a, b) -> variable que ya tiene ese valor
        changed = False

        def kill(v):
            env.pop(v, None)
            for k in [k for k, src in env.items() if src == v]:
                del env[k]
            for key in [key for key, h in avail.items() if h == v or v in key[1:]]:
                del avail[key]

        def kill_memory():
            # lecturas de arreglos, atributos y campos static (Clase.x) pueden cambiar
            for key in [key for key in avail
                        if key[0] in ('=[]', '.') or any(_is_static(k) for k in key[1:])]:
                del avail[key]

        def reset():
            env.clear()
            avail.clear()

        for q in body:
            if _block_leader(q):
                reset()
                out.append(q)
                continue
            q = copy.copy(q)

            # 1) propagación de constantes y copias
            for f in READS.get(q.op, ()):
                v = getattr(q, f)
                if is_var(v) and v in env:
                    new = env[v]
                    if f == 'result' and not is_var(new):
                        continue  # no se escribe a[...] o x.f sobre una constante
                    setattr(q, f, new)
                    self.stats['constantes' if constant(new) else 'copias'] += 1
                    changed = True

            # 2) plegado, simplificación y saltos constantes
            nq = self.simplify(q, types)
            if nq is not q:
                changed = True
                q = nq
                if q is None:
                    continue

            # 3) subexpresiones comunes
            key = self.cse_key(q)
            if key is not None and key in avail and avail[key] != q.result:
                h = avail[key]
                q = Quad('=', h, None, q.result, q.line, q.type)
                self.stats['cse'] += 1
                changed = True
                key = None

            # 4) efectos sobre el entorno
            w = _writes(q)
            if q.op == 'call' or q.op in ('[]=', '.=', 'new', 'lambda', 'lock', 'unlock'):
                kill_memory()
            if w is not None and SIMPLE_VAR.match(w):
                kill(w)
                if q.op == '=' and w != q.arg1 and (constant(q.arg1) or is_var(q.arg1)):
                    env[w] = q.arg1
                elif key is not None and w not in key[1:]:
                    avail[key] = w
            elif w is not None:
                kill_memory()
            # lo que se acaba de guardar en a[i] o en x.f se puede reutilizar al leerlo
            if q.op == '[]=' and (is_var(q.arg1) or constant(q.arg1)) and q.result != q.arg1:
                avail[('=[]', q.result, q.arg2)] = q.arg1
            elif q.op == '.=' and (is_var(q.arg1) or constant(q.arg1)) and q.result != q.arg1:
                avail[('.', q.result, q.arg2)] = q.arg1

            out.append(q)
            # Tras un salto condicional la siguiente instrucción (si no es etiqueta) solo se
            # alcanza desde aquí, así que el bloque sigue (bloque básico extendido).
            if q.op in TERMINATORS or q.op == 'goto':
                reset()
        return out, changed

    def cse_key(self, q):
        op = q.op
        if op not in BINARY and op not in ('minus', '!', '~', 'cast', '=[]', '.'):
            return None
        if not isinstance(q.result, str) or not SIMPLE_VAR.match(q.result):
            return None
        a, b = q.arg1, q.arg2
        if op in COMMUTATIVE and q.type not in ('String', None) and str(a) > str(b):
            a, b = b, a
        return (op, a, b)

    def simplify(self, q, types):
        """Devuelve el mismo cuádruplo, uno nuevo, o None si se elimina."""
        op, a, b, typ = q.op, q.arg1, q.arg2, q.type

        if op == '=' and a == q.result:
            self.stats['algebraica'] += 1
            return None

        if op in BINARY:
            if typ is None and op not in RELOPS:
                typ = types.get(q.result)
            val = fold_binary(op, a, b, typ)
            if val is not None:
                self.stats['plegado'] += 1
                return Quad('=', val, None, q.result, q.line, q.type)
            alg = self.algebraic(q, typ)
            if alg is not None:
                return alg

        elif op in ('minus', '!', '~', 'cast'):
            val = fold_unary(op, a, typ, b if op == 'cast' else None)
            if val is not None:
                self.stats['plegado'] += 1
                return Quad('=', val, None, q.result, q.line, q.type)

        elif op in COND_JUMPS:
            if op in ('if', 'ifFalse'):
                c = constant(a)
                taken = None if c is None or c[0] != 'bool' else (c[1] if op == 'if' else not c[1])
            else:
                res = fold_binary(op[2:], a, b, None)
                taken = None if res is None else res == 'true'
            if taken is not None:
                self.stats['saltos_constantes'] += 1
                return Quad('goto', None, None, q.result, q.line) if taken else None
        return q

    def algebraic(self, q, typ):
        op, a, b, r = q.op, q.arg1, q.arg2, q.result
        ca, cb = constant(a), constant(b)
        na, nb = _num(ca), _num(cb)
        integer = typ in INT_TYPES or typ == 'long'
        zero = '0L' if typ == 'long' else '0'

        def copy_of(x, kind='algebraica'):
            self.stats[kind] += 1
            return Quad('=', x, None, r, q.line, q.type)

        if integer:
            if op in ('+', '|', '^') and nb == 0 and cb[0] != 'bool':
                return copy_of(a)
            if op in ('+', '|', '^') and na == 0 and ca[0] != 'bool':
                return copy_of(b)
            if op in ('-', '<<', '>>', '>>>') and nb == 0:
                return copy_of(a)
            if op in ('*', '/') and nb == 1:
                return copy_of(a)
            if op == '*' and na == 1:
                return copy_of(b)
            if op in ('*', '&') and (na == 0 or nb == 0):
                return copy_of(zero)
            if op in ('-', '^') and a == b and is_var(a):
                return copy_of(zero)
            if op == '%' and nb == 1:
                return copy_of(zero)
            if op == '*':
                k = _power_of_two(cb)
                if k is not None and not is_constant(a):
                    self.stats['fuerza'] += 1
                    return Quad('<<', a, str(k), r, q.line, q.type)
                k = _power_of_two(ca)
                if k is not None and not is_constant(b):
                    self.stats['fuerza'] += 1
                    return Quad('<<', b, str(k), r, q.line, q.type)
        elif typ == 'double':
            if op in ('*', '/') and nb == 1:
                return copy_of(a)
            if op == '*' and na == 1:
                return copy_of(b)
            if op == '*' and nb == 2:
                self.stats['fuerza'] += 1
                return Quad('+', a, a, r, q.line, q.type)
        elif typ == 'String' and op == '+':
            if cb is not None and cb[0] == 'str' and cb[1] == '' and self.is_string(a):
                return copy_of(a)
        return None

    def is_string(self, name):
        return isinstance(name, str) and (STR_LIT.match(name) is not None
                                           or self.types.get(name) == 'String')

    # Pasadas globales (función completa)

    def dead_code(self, body, types, params):
        used = Counter()
        for q in body:
            for w in _used_words(q):
                used[w] += 1
        out, changed = [], False
        for q in body:
            w = _writes(q)
            if (w is not None and is_var(w) and used[w] == 0 and w not in params
                    and _pure(q, types)):
                self.stats['muerto'] += 1
                changed = True
                continue
            if q.op == '=' and q.arg1 == q.result:
                changed = True
                continue
            out.append(q)
        # t = a op b ; x = t   ->   x = a op b   (t no se usa en otro lugar)
        merged = []
        for q in out:
            prev = merged[-1] if merged else None
            if (q.op == '=' and prev is not None and prev.result == q.arg1 and is_var(q.arg1)
                    and prev.op in VALUE_OPS and prev.op not in ('call',) and used[q.arg1] == 1
                    and q.arg1 not in params and is_var(q.result)
                    and (self.types.get(q.result) == self.types.get(q.arg1) or prev.op == '=')):
                merged[-1] = Quad(prev.op, prev.arg1, prev.arg2, q.result, prev.line, prev.type)
                self.stats['copias'] += 1
                changed = True
                continue
            merged.append(q)
        return merged, changed

    def global_constants(self, body, params):
        """Una variable local con una sola asignación, y esa asignación es una constante, vale
        esa constante en todo el método: Java exige que toda variable local esté asignada antes
        de leerse (asignación definitiva), así que no hay lectura que vea otro valor."""
        writes = Counter(_writes(q) for q in body if _writes(q))
        consts = {}
        for q in body:
            w = _writes(q)
            if (q.op == '=' and is_var(w) and writes[w] == 1 and w not in params
                    and constant(q.arg1) is not None):
                consts[w] = q.arg1
        if not consts:
            return body, False
        out, changed = [], False
        for q in body:
            new = None
            for f in READS.get(q.op, ()):
                v = getattr(q, f)
                if f != 'result' and is_var(v) and v in consts:
                    if new is None:
                        new = copy.copy(q)
                    setattr(new, f, consts[v])
                    self.stats['constantes'] += 1
            if new is not None:
                changed = True
                q = new
            out.append(q)
        return out, changed

    def unreachable(self, body):
        if not body:
            return body, False
        labels = {q.result: i for i, q in enumerate(body) if q.op == 'label'}
        reach = [False] * len(body)
        work = [0]
        while work:
            i = work.pop()
            while i < len(body) and not reach[i]:
                reach[i] = True
                q = body[i]
                if q.op in JUMPS and q.result in labels:
                    work.append(labels[q.result])
                if q.op == 'try_begin' and q.arg1:
                    work.extend(labels[l] for l in LABEL_WORD.findall(q.arg1) if l in labels)
                if q.op in TERMINATORS:
                    break
                i += 1
        out, changed = [], False
        for q, ok in zip(body, reach):
            if ok or q.op in ('try_begin', 'try_end', 'catch'):
                out.append(q)
            elif q.op != 'label':
                self.stats['inalcanzable'] += 1
                changed = True
            else:
                changed = True
        return out, changed

    def jumps(self, body):
        changed_any = False
        changed = True
        while changed:
            changed = False
            for step in (self._thread, self._jump_to_next, self._invert, self._merge_labels,
                         self._prune_labels):
                body, c = step(body)
                changed = changed or c
                changed_any = changed_any or c
        return body, changed_any

    def _thread(self, code):
        target = {}
        for i, q in enumerate(code):
            if q.op == 'label':
                j = i + 1
                while j < len(code) and code[j].op == 'label':
                    j += 1
                if j < len(code) and code[j].op == 'goto':
                    target[q.result] = code[j].result
        changed = False
        out = []
        for q in code:
            if q.op in JUMPS and q.result in target:
                seen, dest = {q.result}, q.result
                while dest in target and target[dest] not in seen:
                    dest = target[dest]
                    seen.add(dest)
                if dest != q.result:
                    q = copy.copy(q)
                    q.result = dest
                    self.stats['saltos'] += 1
                    changed = True
            out.append(q)
        return out, changed

    def _jump_to_next(self, code):
        out, changed = [], False
        for i, q in enumerate(code):
            if q.op in JUMPS:
                following, j = set(), i + 1
                while j < len(code) and code[j].op == 'label':
                    following.add(code[j].result)
                    j += 1
                if q.result in following:
                    self.stats['saltos'] += 1
                    changed = True
                    continue
            out.append(q)
        return out, changed

    def _invert(self, code):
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
                self.stats['saltos'] += 1
                changed = True
                i += 2
                continue
            out.append(q)
            i += 1
        return out, changed

    def _merge_labels(self, code):
        alias = {}
        for i in range(1, len(code)):
            if code[i].op == 'label' and code[i - 1].op == 'label':
                first = code[i - 1].result
                alias[code[i].result] = alias.get(first, first)
        if not alias:
            return code, False
        out = []
        for q in code:
            if q.op == 'label' and q.result in alias:
                continue
            if q.op in JUMPS and q.result in alias:
                q = copy.copy(q)
                q.result = alias[q.result]
            elif q.op == 'try_begin' and q.arg1:
                q = copy.copy(q)
                q.arg1 = LABEL_WORD.sub(lambda m: alias.get(m.group(0), m.group(0)), q.arg1)
            out.append(q)
        return out, True

    def _prune_labels(self, code):
        refs = {q.result for q in code if q.op in JUMPS}
        for q in code:
            if q.op == 'try_begin' and q.arg1:
                refs.update(LABEL_WORD.findall(q.arg1))
        out = [q for q in code if q.op != 'label' or q.result in refs]
        return out, len(out) != len(code)

    # Conducción

    def function(self, body, types, params):
        for _ in range(50):
            changed = False
            body, c = self.local(body, types)
            changed |= c
            body, c = self.global_constants(body, params)
            changed |= c
            body, c = self.dead_code(body, types, params)
            changed |= c
            body, c = self.unreachable(body)
            changed |= c
            body, c = self.jumps(body)
            changed |= c
            if not changed:
                break
        return body

    def run(self):
        out = []
        fidx = 0
        for func, body, end in _split_functions([copy.copy(q) for q in self.ci.quads]):
            if func is None:
                out.extend(body)
                continue
            types = self.ci.var_types(fidx)
            params = {p for p, _ in (self.ci.functions[fidx]['params']
                                     if fidx < len(self.ci.functions) else [])}
            self.types = types
            fidx += 1
            out.append(func)
            out.extend(self.function(body, types, params))
            if end is not None:
                out.append(end)
        result = IntermediateCode(out, copy.deepcopy(self.ci.classes), copy.deepcopy(self.ci.functions))
        result._prefix = self.ci.temp_prefix
        result.report = {NAMES[k]: v for k, v in self.stats.items() if v}
        result.original_size = len(self.ci.quads)
        return result


def optimize_intermediate(ci):
    """Devuelve una copia optimizada del código intermedio. Atributos extra del resultado:
    report (dict optimización -> veces aplicada) y original_size (cuádruplos antes)."""
    if ci is None:
        return None
    return Optimizer(ci).run()
