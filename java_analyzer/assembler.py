"""Generación de código ensamblador x86 de 32 bits (NASM, Windows / Win32) a partir del
código intermedio optimizado.

Sexta fase del compilador. Cada cuádruplo se traduce a instrucciones x86 usando los tipos
que registró el generador de código intermedio:

    int, char, boolean, ...  registros de 32 bits (eax, ecx, edx)
    double, float            SSE2 (xmm0, xmm1)
    String                   cadenas de C; la concatenación y las conversiones usan el runtime
    arreglos y objetos       memoria dinámica (calloc); los métodos de instancia se llaman
                             por medio de una tabla de métodos virtuales por clase

Convención de llamada propia (todas las funciones generadas):
    - el llamador mete los argumentos en la pila de derecha a izquierda, 8 bytes cada uno;
      en métodos de instancia el primer argumento es this
    - el llamador saca los argumentos (como cdecl)
    - el resultado regresa en eax (enteros, booleanos, referencias) o en xmm0 (double)
    - marco: ebp; parámetro i en [ebp + 8 + 8*i]; variable local k en [ebp - 8*(k+1)]

Al final se aplica una optimización de mirilla (peephole) sobre las instrucciones.
Ver ENSAMBLADOR.md.
"""
import re
import struct
from collections import Counter
from dataclasses import dataclass, field
from typing import Dict, List, Optional

from .intermediate import IntermediateCode, RELOPS, BINARY
from .optimizer import constant, STR_LIT, SIMPLE_VAR
from . import runtime_asm

IDENT_SAFE = re.compile(r'[^A-Za-z0-9_]')
INT_CAT = {'int', 'short', 'byte', 'char', 'boolean',
           'Integer', 'Short', 'Byte', 'Character', 'Boolean'}
LONG_CAT = {'long', 'Long'}
FLOAT_T = {'float', 'Float'}
DBL_CAT = {'double', 'float', 'Double', 'Float'}
SPECIAL_CONSTS = {
    'Integer.MAX_VALUE': ('int', 2147483647), 'Integer.MIN_VALUE': ('int', -2147483648),
    'Short.MAX_VALUE': ('int', 32767), 'Short.MIN_VALUE': ('int', -32768),
    'Byte.MAX_VALUE': ('int', 127), 'Byte.MIN_VALUE': ('int', -128),
    'Character.MAX_VALUE': ('int', 65535), 'Character.MIN_VALUE': ('int', 0),
    'Long.MAX_VALUE': ('long', 9223372036854775807), 'Long.MIN_VALUE': ('long', -9223372036854775808),
    'Math.PI': ('double', 3.141592653589793), 'Math.E': ('double', 2.718281828459045),
    'Double.MAX_VALUE': ('double', 1.7976931348623157e308),
    'Double.MIN_VALUE': ('double', 5e-324),
}
JCC = {'==': 'e', '!=': 'ne', '<': 'l', '<=': 'le', '>': 'g', '>=': 'ge'}
JCC_DBL = {'==': 'e', '!=': 'ne', '<': 'b', '<=': 'be', '>': 'a', '>=': 'ae'}
NEGATE = {'==': '!=', '!=': '==', '<': '>=', '>=': '<', '>': '<=', '<=': '>'}
PRINTS = ('System.out.println', 'System.out.print', 'System.err.println', 'System.err.print')


def sanitize(name):
    name = name.replace('<init>', 'init').replace('<clinit>', 'clinit').replace('$', '_')
    return IDENT_SAFE.sub('_', name)


def category(t):
    """'I' entero de 32 bits, 'L' long, 'D' double, 'R' referencia, None si no se sabe."""
    if t is None or t in ('?', 'void'):
        return None
    if t in INT_CAT:
        return 'I'
    if t in LONG_CAT:
        return 'L'
    if t in DBL_CAT:
        return 'D'
    return 'R'


def base_type(t):
    return re.sub(r'<.*>$', '', t) if isinstance(t, str) else t


@dataclass
class AssemblyResult:
    asm: str
    arch: str = 'x86-nasm-win32'
    functions: List[str] = field(default_factory=list)
    strings: Dict[str, str] = field(default_factory=dict)
    statics: List[str] = field(default_factory=list)
    errors: List[str] = field(default_factory=list)
    peephole: int = 0
    instructions: int = 0
    entry: Optional[str] = None

    @property
    def ok(self):
        return not self.errors and self.entry is not None

    def to_dict(self):
        return {
            'arch': self.arch,
            'ok': self.ok,
            'entry': self.entry,
            'functions': self.functions,
            'strings': self.strings,
            'statics': self.statics,
            'errors': self.errors,
            'peephole': self.peephole,
            'instructions': self.instructions,
            'asm': self.asm,
        }


class Unsupported(Exception):
    pass


class X86Generator:
    def __init__(self, ci: IntermediateCode):
        self.ci = ci
        self.classes = ci.classes or {}
        self.funcs = list(ci.functions or [])
        self.out: List[str] = []
        self.errors: List[str] = []
        self.strings: Dict[str, str] = {}
        self.doubles: Dict[str, str] = {}
        self.statics: Dict[str, str] = {}
        self.uid = 0
        self._label_names()
        self._layout_classes()

    # Tablas

    def _label_names(self):
        counts = Counter(f['name'] for f in self.funcs)
        seen = Counter()
        for f in self.funcs:
            base = 'J_' + sanitize(f['name'])
            if counts[f['name']] > 1:
                seen[f['name']] += 1
                base += f'_{seen[f["name"]]}'
            f['label'] = base
            f['cls'], _, f['meth'] = f['name'].rpartition('.')

    def superclass(self, c):
        info = self.classes.get(c)
        sup = info.get('superclass') if info else None
        return sup if sup in self.classes else None

    def chain(self, c):
        out = []
        while c in self.classes and c not in out:
            out.append(c)
            c = self.superclass(c)
        return out

    def _layout_classes(self):
        self.fields = {}       # clase -> {campo: (desplazamiento, tipo)}
        self.sizes = {}
        for c in self.classes:
            layout, n = {}, 0
            for k in reversed(self.chain(c)):
                info = self.classes[k]
                for f in info.get('fields', []):
                    layout[f] = (8 + 8 * n, info.get('field_types', {}).get(f, '?'))
                    n += 1
            self.fields[c] = layout
            self.sizes[c] = 8 + 8 * n
        keys = sorted({(f['meth'], len(f['params'])) for f in self.funcs
                       if not f['static'] and f['meth'] not in ('<init>', '<clinit>')
                       and not f['meth'].startswith('lambda$') and f['cls'] in self.classes})
        self.slots = {k: i for i, k in enumerate(keys)}

    def find_impl(self, c, meth, nargs):
        for k in self.chain(c):
            for f in self.funcs:
                if f['cls'] == k and f['meth'] == meth and len(f['params']) == nargs:
                    return f
        return None

    def pick(self, cands, argtypes):
        if not cands:
            return None
        if len(cands) == 1:
            return cands[0]

        def score(f):
            s = 0
            for (_, pt), at in zip(f['params'], argtypes):
                if pt == at:
                    s += 2
                elif category(pt) == category(at):
                    s += 1
            return s
        return max(cands, key=score)

    def ctor(self, c, argtypes):
        cands = [f for f in self.funcs if f['cls'] == c and f['meth'] == '<init>'
                 and len(f['params']) == len(argtypes)]
        return self.pick(cands, argtypes)

    def static_method(self, c, meth, argtypes):
        for k in self.chain(c):
            cands = [f for f in self.funcs if f['cls'] == k and f['meth'] == meth
                     and len(f['params']) == len(argtypes)]
            if cands:
                return self.pick(cands, argtypes)
        return None

    # Utilidades

    def emit(self, line):
        self.out.append(line)

    def ins(self, text):
        self.out.append('    ' + text)

    def fail(self, msg):
        raise Unsupported(msg)

    def new_label(self, hint):
        self.uid += 1
        return f'{self.fn_label}_{hint}{self.uid}'

    def string_label(self, body):
        if body not in self.strings:
            self.strings[body] = f'_s{len(self.strings) + 1}'
        return self.strings[body]

    def double_label(self, value):
        bits = struct.unpack('<Q', struct.pack('<d', value))[0]
        key = f'{bits:016X}'
        if key not in self.doubles:
            self.doubles[key] = f'_d{len(self.doubles) + 1}'
        return self.doubles[key]

    def static_label(self, name):
        if name not in self.statics:
            self.statics[name] = '_st_' + sanitize(name)
        return self.statics[name]

    def is_static_field(self, x):
        if not isinstance(x, str) or '.' not in x:
            return False
        c, _, f = x.rpartition('.')
        return c in self.classes and f in self.classes[c].get('static_fields', [])

    def static_type(self, x):
        c, _, f = x.rpartition('.')
        for k in self.chain(c):
            t = self.classes[k].get('field_types', {}).get(f)
            if t:
                return t
        return '?'

    # Tipos de operandos

    def type_of(self, x):
        if x is None:
            return None
        if x in SPECIAL_CONSTS:
            return SPECIAL_CONSTS[x][0]
        c = constant(x)
        if c is not None:
            return {'int': 'int', 'long': 'long', 'double': 'double', 'bool': 'boolean',
                    'char': 'char', 'str': 'String', 'null': 'null'}[c[0]]
        if x.endswith(('f', 'F')) and re.match(r'^-?[\d.]+([eE][+-]?\d+)?[fF]$', x):
            return 'float'
        if x == 'this':
            return self.cur['cls']
        if x in self.types:
            return self.types[x]
        if self.is_static_field(x):
            return self.static_type(x)
        return '?'

    def cat_of(self, x):
        return category(self.type_of(x))

    def slot(self, x):
        """Operando de memoria de una variable (sin tamaño)."""
        if x == 'this':
            return '[ebp + 8]'
        if x in self.params:
            return f'[ebp + {8 + 8 * self.params[x]}]'
        if x in self.locals:
            return f'[ebp - {8 * (self.locals[x] + 1)}]'
        if self.is_static_field(x):
            return f'[{self.static_label(x)}]'
        return None

    def int_operand(self, x):
        """Operando de 32 bits utilizable directamente: inmediato, etiqueta o memoria."""
        if x in SPECIAL_CONSTS:
            kind, v = SPECIAL_CONSTS[x]
            if kind in ('int', 'long'):
                v &= 0xFFFFFFFF
                return str(v - (1 << 32) if v >= 1 << 31 else v)
            self.fail(f'constante {x} usada como entero')
        c = constant(x)
        if c is not None:
            kind, v = c
            if kind in ('int', 'long', 'char'):
                v &= 0xFFFFFFFF
                return str(v - (1 << 32) if v >= 1 << 31 else v)
            if kind == 'bool':
                return '1' if v else '0'
            if kind == 'null':
                return '0'
            if kind == 'str':
                return self.string_label(v)
            if kind == 'double':
                return str(int(v))
        m = self.slot(x)
        if m is not None:
            if self.cat_of(x) == 'D':
                self.fail(f'{x} es double y se usó como entero')
            return 'dword ' + m
        self.fail(f'operando no soportado: {x}')

    def load_int(self, reg, x):
        op = self.int_operand(x)
        if op == '0':
            self.ins(f'xor {reg}, {reg}')
        else:
            self.ins(f'mov {reg}, {op}')

    def dbl_operand(self, x):
        """Operando de 64 bits para instrucciones SSE (memoria)."""
        if x in SPECIAL_CONSTS:
            return f'qword [{self.double_label(float(SPECIAL_CONSTS[x][1]))}]'
        c = constant(x)
        if c is None and isinstance(x, str) and re.match(r'^-?[\d.]+([eE][+-]?\d+)?[fF]$', x):
            c = ('double', float(x[:-1]))
        if c is not None:
            if c[0] in ('int', 'long', 'char', 'double'):
                return f'qword [{self.double_label(float(c[1]))}]'
            self.fail(f'literal {x} usado como double')
        m = self.slot(x)
        if m is not None and self.cat_of(x) == 'D':
            return 'qword ' + m
        return None

    def load_dbl(self, xreg, x):
        op = self.dbl_operand(x)
        if op is not None:
            self.ins(f'movsd {xreg}, {op}')
            return
        if self.cat_of(x) == 'I':
            self.ins(f'cvtsi2sd {xreg}, {self.int_operand(x)}')
            return
        if self.cat_of(x) == 'L' and xreg == 'xmm0':
            self.load_long(x)
            self.convert('L', 'D')
            return
        self.fail(f'operando no soportado como double: {x}')

    def high(self, mem):
        """[x] -> [x + 4] (mitad alta de un long)."""
        return mem[:-1] + ' + 4]'

    def load_long(self, x):
        """edx:eax = x como long."""
        if x in SPECIAL_CONSTS or constant(x) is not None:
            c = SPECIAL_CONSTS.get(x) or constant(x)
            if c[0] not in ('int', 'long', 'char'):
                self.fail(f'{x} usado como long')
            v = c[1] & 0xFFFFFFFFFFFFFFFF
            lo, hi = v & 0xFFFFFFFF, v >> 32
            self.ins(f'mov eax, {lo}' if lo else 'xor eax, eax')
            self.ins(f'mov edx, {hi}' if hi else 'xor edx, edx')
            return
        cat = self.cat_of(x)
        m = self.slot(x)
        if cat == 'L' and m is not None:
            self.ins(f'mov eax, dword {m}')
            self.ins(f'mov edx, dword {self.high(m)}')
            return
        self.load_value(x, 'L')

    def convert(self, src, dst):
        """Convierte el valor de los registros de la categoría src a la categoría dst."""
        if src == dst or {src, dst} <= {'I', 'R'}:
            return
        if dst == 'L' and src in ('I', 'R'):
            self.ins('cdq')
        elif dst == 'D' and src in ('I', 'R'):
            self.ins('cvtsi2sd xmm0, eax')
        elif dst in ('I', 'R') and src == 'D':
            self.ins('cvttsd2si eax, xmm0')
        elif dst == 'D' and src == 'L':
            self.ins('push edx')
            self.ins('push eax')
            self.ins('fild qword [esp]')
            self.ins('fstp qword [esp]')
            self.ins('movsd xmm0, qword [esp]')
            self.ins('add esp, 8')
        elif dst == 'L' and src == 'D':
            self.ins('sub esp, 8')
            self.ins('movsd qword [esp], xmm0')
            self.ins('call ___fixdfdi')
            self.ins('add esp, 8')
        # L -> I/R: la mitad baja ya está en eax

    def store(self, target, cat):
        """Guarda el valor de los registros (eax, edx:eax o xmm0 según cat) en target."""
        if not target:
            return
        m = self.slot(target)
        if m is None:
            self.fail(f'destino no soportado: {target}')
        tt = self.type_of(target)
        tcat = category(tt) or cat
        self.convert(cat, tcat)
        if tcat == 'D':
            if tt in FLOAT_T:
                self.ins('cvtsd2ss xmm0, xmm0')
                self.ins('cvtss2sd xmm0, xmm0')
            self.ins(f'movsd qword {m}, xmm0')
        elif tcat == 'L':
            self.ins(f'mov dword {m}, eax')
            self.ins(f'mov dword {self.high(m)}, edx')
        else:
            self.ins(f'mov dword {m}, eax')

    def load_value(self, x, want=None):
        """Carga x en eax / edx:eax / xmm0 (convertido a la categoría want si se da)."""
        src = self.cat_of(x) or 'I'
        want = want or src
        if src == 'D' or (want == 'D' and (constant(x) is not None or x in SPECIAL_CONSTS)):
            self.load_dbl('xmm0', x)
            src = 'D'
        elif src == 'L' or (want == 'L' and (constant(x) is not None or x in SPECIAL_CONSTS)):
            self.load_long(x)
            src = 'L'
        else:
            self.load_int('eax', x)
        self.convert(src, want)
        return want

    def push_arg(self, x, as_type=None):
        """Mete x en la pila como argumento de 8 bytes. Devuelve los bytes usados."""
        cat = (category(as_type) if as_type else None) or self.cat_of(x) or 'I'
        if cat in ('I', 'R') and self.cat_of(x) in ('I', 'R', None):
            op = self.int_operand(x)
            self.ins('sub esp, 8')
            if op.startswith('dword'):
                self.ins(f'mov eax, {op}')
                self.ins('mov dword [esp], eax')
            else:
                self.ins(f'mov dword [esp], {op}')
            return 8
        self.load_value(x, cat)
        self.ins('sub esp, 8')
        if cat == 'D':
            self.ins('movsd qword [esp], xmm0')
        else:
            self.ins('mov dword [esp], eax')
            if cat == 'L':
                self.ins('mov dword [esp + 4], edx')
        return 8

    def null_check(self, reg):
        self.ins(f'test {reg}, {reg}')
        self.ins('jz _rt_null')

    # Conversión a cadena

    def to_string(self, x):
        """Deja en eax un char* con la representación de x como en Java."""
        t = self.type_of(x)
        c = constant(x)
        if c is not None and c[0] == 'str':
            self.ins(f'mov eax, {self.string_label(c[1])}')
            return
        if t == 'String' or t == 'null':
            self.load_int('eax', x)
            return
        cat = category(t)
        if cat in ('D', 'L'):
            self.push_arg(x, t)
            fn = {'D': '_rt_str_dbl', 'L': '_rt_str_long'}[cat]
            if t in FLOAT_T:
                fn = '_rt_str_flt'
            self.ins(f'call {fn}')
            self.ins('add esp, 8')
            return
        if cat == 'I':
            self.ins(f'push {self.int_operand(x)}')
            fn = {'char': '_rt_str_char', 'Character': '_rt_str_char',
                  'boolean': '_rt_str_bool', 'Boolean': '_rt_str_bool'}.get(t, '_rt_str_int')
            self.ins(f'call {fn}')
            self.ins('add esp, 4')
            return
        if base_type(t) in self.classes or (t and t.endswith('[]')) or t == 'Object':
            self.ins(f'push {self.int_operand(x)}')
            self.ins('call _rt_str_obj')
            self.ins('add esp, 4')
            return
        self.fail(f'no se puede convertir a cadena un valor de tipo {t}')

    # Funciones

    def collect_locals(self, body):
        """Variables locales y temporales de la función (cada una ocupa 8 bytes del marco)."""
        names = []
        for q in body:
            op = q.op
            if op in ('label', 'goto'):
                continue
            if op == 'call':
                cands = [q.arg1.rpartition('.')[0] if q.arg1 else None, q.result]
            elif op == 'newarray':
                cands = [x.strip() for x in (q.arg2 or '').split(',')] + [q.result]
            elif op in ('new', 'lambda', 'methodref'):
                cands = [q.result]
            elif op in ('cast', 'instanceof', '.'):
                cands = [q.arg1, q.result]
            elif op == '.=':
                cands = [q.arg1, q.result]
            elif op.startswith('if'):
                cands = [q.arg1, q.arg2]
            else:
                cands = [q.arg1, q.arg2, q.result]
            for v in cands:
                if (isinstance(v, str) and SIMPLE_VAR.match(v) and constant(v) is None
                        and v not in ('this', 'super') and v not in SPECIAL_CONSTS):
                    names.append(v)
        out = {}
        for n in names:
            if n not in self.params and n not in out:
                out[n] = len(out)
        return out

    def gen_function(self, info, body):
        self.cur = info
        self.fn_label = info['label']
        self.types = {**info.get('vars', {}), **dict(info['params'])}
        offset = 0 if info['static'] else 1
        self.params = {p: i + offset for i, (p, _) in enumerate(info['params'])}
        self.locals = self.collect_locals(body)
        self.pending = []
        self.emit('')
        sig = ', '.join(f'{t} {p}' for p, t in info['params'])
        self.emit(f'; {info["ret"]} {info["name"]}({sig})')
        self.emit(f'{self.fn_label}:')
        self.ins('push ebp')
        self.ins('mov ebp, esp')
        if self.locals:
            self.ins(f'sub esp, {8 * len(self.locals)}')
        start = len(self.out)
        q = None
        try:
            if self.classes.get(info['cls'], {}).get('kind') == 'enum':
                self.fail('enum')
            for q in body:
                self.emit(f'    ; {q}')
                self.gen_quad(q)
        except Unsupported as e:
            linea = f' (línea {q.line})' if q is not None else ''
            self.errors.append(f'{info["name"]}: {e}{linea}')
            del self.out[start:]
            self.emit(f'    ; NO SOPORTADO: {e}')
            self.ins('call _rt_unsupported')
        self.emit(f'{self.fn_label}_fin:')
        self.ins('leave')
        self.ins('ret')

    def local_label(self, lbl):
        return f'{self.fn_label}_{lbl}'

    # Cuádruplos

    def gen_quad(self, q):
        op = q.op
        if op == 'label':
            self.emit(f'{self.local_label(q.result)}:')
        elif op == 'goto':
            self.ins(f'jmp {self.local_label(q.result)}')
        elif op in ('if', 'ifFalse'):
            self.load_int('eax', q.arg1)
            self.ins('test eax, eax')
            self.ins(f'{"jnz" if op == "if" else "jz"} {self.local_label(q.result)}')
        elif op.startswith('if') and op[2:] in RELOPS:
            self.gen_cond_jump(op[2:], q.arg1, q.arg2, self.local_label(q.result))
        elif op == 'param':
            self.pending.append(q.arg1)
        elif op == 'call':
            self.gen_call(q)
        elif op == 'return':
            if q.arg1 is not None:
                self.load_value(q.arg1, category(self.cur['ret']))
            self.ins(f'jmp {self.fn_label}_fin')
        elif op == '=':
            cat = self.load_value(q.arg1, self.cat_of(q.result))
            self.store(q.result, cat)
        elif op in BINARY:
            self.gen_binary(q)
        elif op in ('minus', '~'):
            cat = self.cat_of(q.result) or self.cat_of(q.arg1) or 'I'
            if cat == 'R':
                cat = 'I'
            self.load_value(q.arg1, cat)
            if cat == 'D':
                self.ins('movsd xmm1, [_rt_d_signmask]')
                self.ins('xorpd xmm0, xmm1')
            elif cat == 'L' and op == 'minus':
                self.ins('neg eax')
                self.ins('adc edx, 0')
                self.ins('neg edx')
            elif cat == 'L':
                self.ins('not eax')
                self.ins('not edx')
            else:
                self.ins('neg eax' if op == 'minus' else 'not eax')
            self.store(q.result, cat)
        elif op == '!':
            self.load_int('eax', q.arg1)
            self.ins('xor eax, 1')
            self.store(q.result, 'I')
        elif op == 'cast':
            self.gen_cast(q)
        elif op == 'newarray':
            self.gen_newarray(q)
        elif op == '=[]':
            self.array_address(q.arg1, q.arg2)
            cat = self.elem_cat(q.arg1, q.result)
            self.load_mem(cat, '[edx + ecx * 8 + 8]')
            self.store(q.result, cat)
        elif op == '[]=':
            cat = self.elem_cat(q.result, q.arg1)
            self.load_value(q.arg1, cat)
            if cat == 'L':
                self.ins('push edx')
                self.ins('push eax')
            self.array_address(q.result, q.arg2)
            self.store_mem(cat, '[edx + ecx * 8 + 8]')
        elif op == '.':
            self.gen_field_load(q)
        elif op == '.=':
            self.gen_field_store(q)
        elif op == 'new':
            c = q.arg1
            if c not in self.classes:
                if c == 'Scanner':
                    self.ins('xor eax, eax')
                    self.store(q.result, 'I')
                    return
                self.fail(f'objetos de la clase {c} (solo se compilan clases propias)')
            self.ins(f'push {self.sizes[c]}')
            self.ins(f'push _cls_{sanitize(c)}')
            self.ins('call _rt_new_obj')
            self.ins('add esp, 8')
            self.store(q.result, 'R')
        elif op == 'instanceof':
            t = q.arg2
            if t not in self.classes or self.classes[t].get('kind') == 'interface':
                self.fail(f'instanceof {t}')
            self.ins(f'push _cls_{sanitize(t)}')
            self.ins(f'push {self.int_operand(q.arg1)}')
            self.ins('call _rt_instanceof')
            self.ins('add esp, 8')
            self.store(q.result, 'I')
        elif op in ('throw', 'try_begin', 'try_end', 'catch'):
            self.fail('excepciones (try/catch/throw)')
        elif op in ('lambda', 'methodref'):
            self.fail('lambdas y referencias a métodos')
        elif op in ('lock', 'unlock'):
            self.fail('synchronized')
        else:
            self.fail(f'instrucción {op}')

    def load_mem(self, cat, mem):
        """Carga una casilla de 8 bytes (dirección con edx como base) en los registros."""
        if cat == 'D':
            self.ins(f'movsd xmm0, qword {mem}')
        elif cat == 'L':
            self.ins(f'mov eax, dword {mem}')
            self.ins(f'mov edx, dword {self.high(mem)}')
        else:
            self.ins(f'mov eax, dword {mem}')

    def store_mem(self, cat, mem):
        """Guarda en una casilla; para long el valor debe estar en la pila (push edx, push eax)."""
        if cat == 'D':
            self.ins(f'movsd qword {mem}, xmm0')
        elif cat == 'L':
            self.ins('pop eax')
            self.ins(f'mov dword {mem}, eax')
            self.ins('pop eax')
            self.ins(f'mov dword {self.high(mem)}, eax')
        else:
            self.ins(f'mov dword {mem}, eax')

    # Comparaciones

    def compare(self, a, b):
        """Compara a con b y deja en self.cc el sufijo de condición para el operador que siga."""
        ca, cb = self.cat_of(a), self.cat_of(b)
        if 'D' in (ca, cb):
            self.load_dbl('xmm0', a)
            op = self.dbl_operand(b)
            if op is None:
                self.load_dbl('xmm1', b)
                op = 'xmm1'
            self.ins(f'comisd xmm0, {op}')
            self.dbl = True
        elif 'L' in (ca, cb):
            # __cmpdi2 (libgcc) devuelve 0 si a < b, 1 si a == b, 2 si a > b
            self.push_arg(b, 'long')
            self.push_arg(a, 'long')
            self.ins('call ___cmpdi2')
            self.ins('add esp, 16')
            self.ins('cmp eax, 1')
            self.dbl = False
        else:
            self.load_int('eax', a)
            self.ins(f'cmp eax, {self.int_operand(b)}')
            self.dbl = False
        self.cc_map = JCC_DBL if self.dbl else JCC

    def gen_cond_jump(self, relop, a, b, target):
        self.compare(a, b)
        self.ins(f'j{self.cc_map[relop]} {target}')

    # Aritmética

    def gen_binary(self, q):
        op, a, b, r = q.op, q.arg1, q.arg2, q.result
        if op in RELOPS:
            if self.type_of(a) == 'String' and self.type_of(b) == 'String' or 'R' in (self.cat_of(a), self.cat_of(b)):
                self.load_int('eax', a)
                self.ins(f'cmp eax, {self.int_operand(b)}')
                cc = JCC[op]
            else:
                self.compare(a, b)
                cc = self.cc_map[op]
            self.ins(f'set{cc} al')
            self.ins('movzx eax, al')
            self.store(r, 'I')
            return
        rtype = q.type or self.type_of(r)
        if op == '+' and (rtype == 'String' or 'String' in (self.type_of(a), self.type_of(b))):
            self.to_string(b)
            self.ins('push eax')
            self.to_string(a)
            self.ins('push eax')
            self.ins('call _rt_concat')
            self.ins('add esp, 8')
            self.store(r, 'R')
            return
        if category(rtype) == 'D' or 'D' in (self.cat_of(a), self.cat_of(b)):
            if op == '%':
                for x in (b, a):
                    self.push_arg(x, 'double')
                self.ins('call _rt_fmod')
                self.ins('add esp, 16')
                self.store(r, 'D')
                return
            instr = {'+': 'addsd', '-': 'subsd', '*': 'mulsd', '/': 'divsd'}.get(op)
            if instr is None:
                self.fail(f'operador {op} con double')
            self.load_dbl('xmm0', a)
            bop = self.dbl_operand(b)
            if bop is None:
                self.load_dbl('xmm1', b)
                bop = 'xmm1'
            self.ins(f'{instr} xmm0, {bop}')
            self.store(r, 'D')
            return
        if category(rtype) == 'L' or (op not in ('<<', '>>', '>>>') and 'L' in (self.cat_of(a), self.cat_of(b))) \
                or (op in ('<<', '>>', '>>>') and self.cat_of(a) == 'L'):
            self.gen_long_binary(op, a, b, r)
            return
        self.load_int('eax', a)
        bop = self.int_operand(b)
        if op in ('+', '-', '&', '|', '^'):
            instr = {'+': 'add', '-': 'sub', '&': 'and', '|': 'or', '^': 'xor'}[op]
            self.ins(f'{instr} eax, {bop}')
        elif op == '*':
            self.ins(f'imul eax, {bop}')
        elif op in ('/', '%'):
            self.ins(f'mov ecx, {bop}')
            c = constant(b)
            if c is None or c[1] == 0:
                self.ins('test ecx, ecx')
                self.ins('jz _rt_div_zero')
            if c is None or c[1] == -1:
                ok = self.new_label('div')
                self.ins('cmp ecx, -1')
                self.ins(f'jne {ok}')
                self.ins('neg eax' if op == '/' else 'xor eax, eax')
                done = self.new_label('divfin')
                self.ins(f'jmp {done}')
                self.emit(f'{ok}:')
                self.ins('cdq')
                self.ins('idiv ecx')
                if op == '%':
                    self.ins('mov eax, edx')
                self.emit(f'{done}:')
            else:
                self.ins('cdq')
                self.ins('idiv ecx')
                if op == '%':
                    self.ins('mov eax, edx')
        elif op in ('<<', '>>', '>>>'):
            instr = {'<<': 'shl', '>>': 'sar', '>>>': 'shr'}[op]
            if bop.lstrip('-').isdigit():
                self.ins(f'{instr} eax, {int(bop) & 31}')
            else:
                self.ins(f'mov ecx, {bop}')
                self.ins(f'{instr} eax, cl')
        else:
            self.fail(f'operador {op}')
        self.store(r, 'I')

    def gen_long_binary(self, op, a, b, r):
        if op in ('+', '-', '&', '|', '^'):
            lo, hi = {'+': ('add', 'adc'), '-': ('sub', 'sbb'), '&': ('and', 'and'),
                      '|': ('or', 'or'), '^': ('xor', 'xor')}[op]
            self.load_value(b, 'L')
            self.ins('push edx')
            self.ins('push eax')
            self.load_value(a, 'L')
            self.ins(f'{lo} eax, dword [esp]')
            self.ins(f'{hi} edx, dword [esp + 4]')
            self.ins('add esp, 8')
        elif op in ('*', '/', '%'):
            # multiplicación y división de 64 bits con las rutinas de libgcc
            self.push_arg(b, 'long')
            self.push_arg(a, 'long')
            if op != '*':
                self.ins('mov ecx, dword [esp + 8]')
                self.ins('or ecx, dword [esp + 12]')
                self.ins('jz _rt_div_zero')
            fn = {'*': '___muldi3', '/': '___divdi3', '%': '___moddi3'}[op]
            self.ins(f'call {fn}')
            self.ins('add esp, 16')
        elif op in ('<<', '>>', '>>>'):
            self.load_value(b, 'I')
            self.ins('and eax, 63')
            self.ins('push eax')
            self.push_arg(a, 'long')
            fn = {'<<': '___ashldi3', '>>': '___ashrdi3', '>>>': '___lshrdi3'}[op]
            self.ins(f'call {fn}')
            self.ins('add esp, 12')
        else:
            self.fail(f'operador {op} con long')
        self.store(r, 'L')

    def gen_cast(self, q):
        t = q.arg2
        cat = category(t) or 'R'
        if cat == 'R':
            self.load_int('eax', q.arg1)
            self.store(q.result, 'R')
            return
        self.load_value(q.arg1, cat)
        if t in ('char', 'Character'):
            self.ins('movzx eax, ax')
        elif t in ('short', 'Short'):
            self.ins('movsx eax, ax')
        elif t in ('byte', 'Byte'):
            self.ins('movsx eax, al')
        self.store(q.result, cat)

    # Arreglos

    def elem_type(self, arr):
        t = self.type_of(arr)
        return t[:-2] if isinstance(t, str) and t.endswith('[]') else None

    def elem_cat(self, arr, other):
        et = self.elem_type(arr)
        return category(et) or self.cat_of(other) or 'I'

    def array_address(self, arr, idx):
        """edx = arreglo, ecx = índice (verificado)."""
        self.load_int('edx', arr)
        self.null_check('edx')
        self.load_int('ecx', idx)
        self.ins('cmp ecx, dword [edx]')
        self.ins('jae _rt_aioobe')

    def gen_newarray(self, q):
        sizes = [s.strip() for s in (q.arg2 or '').split(',') if s.strip()]
        if len(sizes) == 1:
            self.ins(f'push {self.int_operand(sizes[0])}')
            self.ins('call _rt_newarray')
            self.ins('add esp, 4')
        elif len(sizes) == 2:
            self.ins(f'push {self.int_operand(sizes[1])}')
            self.ins(f'push {self.int_operand(sizes[0])}')
            self.ins('call _rt_newarray2')
            self.ins('add esp, 8')
        else:
            self.fail('arreglos de más de dos dimensiones')
        self.store(q.result, 'R')

    # Campos

    def field_info(self, obj, name):
        t = base_type(self.type_of(obj))
        if t in self.fields and name in self.fields[t]:
            return self.fields[t][name]
        if t in self.classes:
            self.fail(f'campo {name} de {t}')
        return None

    def gen_field_load(self, q):
        obj, name = q.arg1, q.arg2
        t = self.type_of(obj)
        if name == 'length' and isinstance(t, str) and t.endswith('[]'):
            self.load_int('edx', obj)
            self.null_check('edx')
            self.ins('mov eax, dword [edx]')
            self.store(q.result, 'I')
            return
        info = self.field_info(obj, name)
        if info is None:
            self.fail(f'acceso a {obj}.{name} (tipo {t})')
        off, ft = info
        self.load_int('edx', obj)
        self.null_check('edx')
        cat = category(ft) or 'I'
        self.load_mem(cat, f'[edx + {off}]')
        self.store(q.result, cat)

    def gen_field_store(self, q):
        obj, name, val = q.result, q.arg2, q.arg1
        info = self.field_info(obj, name)
        if info is None:
            self.fail(f'asignación a {obj}.{name}')
        off, ft = info
        cat = category(ft) or 'I'
        self.load_value(val, cat)
        if cat == 'L':
            self.ins('push edx')
            self.ins('push eax')
        self.load_int('edx', obj)
        self.null_check('edx')
        self.store_mem(cat, f'[edx + {off}]')

    # Llamadas

    def take_args(self, n):
        if n == 0:
            return []
        args = self.pending[-n:]
        del self.pending[-n:]
        return args

    def call_function(self, f, args, this=None):
        """Llama a una función generada (directa)."""
        total = 0
        for (p, pt), a in reversed(list(zip(f['params'], args))):
            total += self.push_arg(a, pt)
        if this is not None:
            total += self.push_arg(this, 'Object')
        self.ins(f'call {f["label"]}')
        if total:
            self.ins(f'add esp, {total}')
        self.last_ret = f['ret']
        return category(f['ret'])

    def call_virtual(self, recv, meth, args, rtype):
        key = (meth, len(args))
        if key not in self.slots:
            self.fail(f'método {meth} con {len(args)} argumento(s) en {rtype}')
        # tipos de parámetros: los de cualquier implementación
        impl = next((f for f in self.funcs if f['meth'] == meth and len(f['params']) == len(args)
                     and not f['static']), None)
        total = 0
        for (p, pt), a in reversed(list(zip(impl['params'], args))):
            total += self.push_arg(a, pt)
        self.load_int('eax', recv)
        self.null_check('eax')
        self.ins('sub esp, 8')
        self.ins('mov dword [esp], eax')
        total += 8
        self.ins('mov eax, dword [eax]')
        self.ins(f'mov eax, dword [eax + {8 + 4 * self.slots[key]}]')
        self.ins('test eax, eax')
        self.ins('jz _rt_abstract')
        self.ins('call eax')
        self.ins(f'add esp, {total}')
        return category(impl['ret'])

    def store_call(self, q, cat):
        if q.result:
            # Con sobrecarga, el código intermedio anota el tipo de la primera versión del
            # método; aquí ya se eligió la versión por los tipos de los argumentos.
            ret = getattr(self, 'last_ret', None)
            if (ret and category(ret) and category(ret) != self.cat_of(q.result)
                    and re.fullmatch(r'[a-z_]*t\d+', q.result)):
                self.types[q.result] = ret
            self.store(q.result, cat or self.cat_of(q.result) or 'I')
        self.last_ret = None

    def gen_call(self, q):
        callee = q.arg1 or ''
        n = int(q.arg2 or 0)
        args = self.take_args(n)
        argtypes = [self.type_of(a) for a in args]
        recv, _, meth = callee.rpartition('.')

        if callee in PRINTS:
            if args:
                self.print_value(args[0])
            if callee.endswith('println'):
                self.ins('call _rt_print_nl')
            return
        if callee == 'System.out.flush':
            return
        if recv in ('Math', 'Integer', 'Double', 'String', 'Character', 'Boolean', 'Long') \
                and recv not in self.classes:
            return self.store_call(q, self.gen_builtin_static(recv, meth, args, q))

        # constructores
        if meth == '<init>':
            if recv == 'super':
                c = self.superclass(self.cur['cls'])
            elif recv == 'this':
                c = self.cur['cls']
            else:
                c = base_type(self.type_of(recv))
                if c == 'Scanner':
                    return
            if c is None or c not in self.classes:
                if recv == 'super':
                    return
                self.fail(f'constructor de {c}')
            f = self.ctor(c, argtypes)
            if f is None:
                if args:
                    self.fail(f'constructor de {c} con {n} argumento(s)')
                return
            self.call_function(f, args, 'this' if recv in ('super', 'this') else recv)
            return

        if recv == 'super':
            sup = self.superclass(self.cur['cls'])
            f = self.find_impl(sup, meth, n) if sup else None
            if f is None:
                self.fail(f'super.{meth}')
            return self.store_call(q, self.call_function(f, args, 'this'))

        if recv in self.classes:
            f = self.static_method(recv, meth, argtypes)
            if f is None:
                self.fail(f'método {callee}')
            if f['static']:
                return self.store_call(q, self.call_function(f, args))
            return self.store_call(q, self.call_virtual('this', meth, args, recv))

        rtype = base_type(self.type_of(recv))
        if recv == 'this' or rtype in self.classes:
            if (meth, n) not in self.slots and rtype in self.classes:
                f = self.static_method(rtype, meth, argtypes)
                if f is not None and f['static']:
                    return self.store_call(q, self.call_function(f, args))
            return self.store_call(q, self.call_virtual(recv, meth, args, rtype))
        if rtype == 'String':
            return self.store_call(q, self.gen_string_method(recv, meth, args))
        if rtype == 'Scanner':
            return self.store_call(q, self.gen_scanner(meth))
        self.fail(f'llamada a {callee} (tipo {rtype})')

    def print_value(self, x):
        t = self.type_of(x)
        if t in ('int', 'short', 'byte', 'Integer', 'Short', 'Byte'):
            self.ins(f'push {self.int_operand(x)}')
            self.ins('push _rt_fmt_int')
            self.ins('call _printf')
            self.ins('add esp, 8')
            return
        self.to_string(x)
        self.ins('push eax')
        self.ins('call _rt_print_str')
        self.ins('add esp, 4')

    def gen_builtin_static(self, cls, meth, args, q):
        types = [self.type_of(a) for a in args]
        dbl = any(category(t) == 'D' for t in types) or category(q.type) == 'D'
        key = f'{cls}.{meth}'
        if key in ('Math.max', 'Math.min') and len(args) == 2:
            if dbl:
                self.load_dbl('xmm0', args[0])
                op = self.dbl_operand(args[1])
                if op is None:
                    self.load_dbl('xmm1', args[1])
                    op = 'xmm1'
                self.ins(f'{"maxsd" if meth == "max" else "minsd"} xmm0, {op}')
                return 'D'
            self.load_int('eax', args[0])
            self.load_int('ecx', args[1])
            self.ins('cmp eax, ecx')
            self.ins(f'{"cmovl" if meth == "max" else "cmovg"} eax, ecx')
            return 'I'
        if key == 'Math.abs' and len(args) == 1:
            if dbl:
                self.load_dbl('xmm0', args[0])
                self.ins('movsd xmm1, [_rt_d_absmask]')
                self.ins('andpd xmm0, xmm1')
                return 'D'
            self.load_int('eax', args[0])
            self.ins('cdq')
            self.ins('xor eax, edx')
            self.ins('sub eax, edx')
            return 'I'
        if key in ('Math.sqrt', 'Math.floor', 'Math.ceil') and len(args) == 1:
            self.push_arg(args[0], 'double')
            self.ins(f'push _{meth}')
            self.ins('call _rt_math1')
            self.ins('add esp, 12')
            return 'D'
        if key == 'Math.pow' and len(args) == 2:
            self.push_arg(args[1], 'double')
            self.push_arg(args[0], 'double')
            self.ins('call _rt_pow')
            self.ins('add esp, 16')
            return 'D'
        if key == 'Math.round' and len(args) == 1:
            self.load_dbl('xmm0', args[0])
            self.ins('addsd xmm0, [_rt_d_half]')
            self.ins('sub esp, 8')
            self.ins('movsd qword [esp], xmm0')
            self.ins('push _floor')
            self.ins('call _rt_math1')
            self.ins('add esp, 12')
            self.ins('cvttsd2si eax, xmm0')
            return 'I'
        if key == 'Math.random' and not args:
            self.ins('call _rt_random')
            return 'D'
        if key == 'Integer.parseInt' and len(args) == 1:
            self.ins(f'push {self.int_operand(args[0])}')
            self.ins('call _atoi')
            self.ins('add esp, 4')
            return 'I'
        if key == 'Double.parseDouble' and len(args) == 1:
            self.ins(f'push {self.int_operand(args[0])}')
            self.ins('call _rt_parse_double')
            self.ins('add esp, 4')
            return 'D'
        if meth in ('valueOf', 'toString') and len(args) == 1 and (
                cls == 'String' or meth == 'toString'):
            self.to_string(args[0])
            return 'R'
        if key in ('Integer.valueOf', 'Double.valueOf') and len(args) == 1 \
                and self.type_of(args[0]) != 'String':
            return self.load_value(args[0])
        self.fail(f'{key}')

    def gen_string_method(self, s, meth, args):
        n = len(args)
        if meth == 'length' and n == 0:
            self.ins(f'push {self.int_operand(s)}')
            self.ins('call _rt_strlen')
            self.ins('add esp, 4')
            return 'I'
        if meth == 'isEmpty' and n == 0:
            self.ins(f'push {self.int_operand(s)}')
            self.ins('call _rt_strlen')
            self.ins('add esp, 4')
            self.ins('test eax, eax')
            self.ins('sete al')
            self.ins('movzx eax, al')
            return 'I'
        if meth == 'charAt' and n == 1:
            self.ins(f'push {self.int_operand(args[0])}')
            self.ins(f'push {self.int_operand(s)}')
            self.ins('call _rt_charat')
            self.ins('add esp, 8')
            return 'I'
        if meth in ('equals', 'compareTo', 'indexOf', 'contains') and n == 1:
            if meth == 'indexOf' and self.type_of(args[0]) != 'String':
                self.fail('indexOf con un char')
            self.ins(f'push {self.int_operand(args[0])}')
            self.ins(f'push {self.int_operand(s)}')
            fn = {'equals': '_rt_streq', 'compareTo': '_rt_strcmp', 'indexOf': '_rt_indexof',
                  'contains': '_rt_indexof'}[meth]
            self.ins(f'call {fn}')
            self.ins('add esp, 8')
            if meth == 'contains':
                self.ins('not eax')
                self.ins('shr eax, 31')
            return 'I'
        if meth == 'substring' and n in (1, 2):
            self.ins(f'push {self.int_operand(args[1]) if n == 2 else "-1"}')
            self.ins(f'push {self.int_operand(args[0])}')
            self.ins(f'push {self.int_operand(s)}')
            self.ins('call _rt_substring')
            self.ins('add esp, 12')
            return 'R'
        if meth in ('toUpperCase', 'toLowerCase') and n == 0:
            self.ins(f'push {1 if meth == "toUpperCase" else 0}')
            self.ins(f'push {self.int_operand(s)}')
            self.ins('call _rt_case')
            self.ins('add esp, 8')
            return 'R'
        if meth == 'toString' and n == 0:
            self.load_int('eax', s)
            return 'R'
        self.fail(f'String.{meth}')

    def gen_scanner(self, meth):
        fn = {'nextInt': ('_rt_read_int', 'I'), 'nextDouble': ('_rt_read_double', 'D'),
              'next': ('_rt_read_word', 'R'), 'nextLine': ('_rt_read_line', 'R')}.get(meth)
        if meth == 'close':
            return None
        if fn is None:
            self.fail(f'Scanner.{meth}')
        self.ins('push dword 0')
        self.ins('call _fflush')
        self.ins('add esp, 4')
        self.ins(f'call {fn[0]}')
        return fn[1]

    # Programa completo

    def generate(self):
        fidx = -1
        body, info = [], None
        for q in self.ci.quads:
            if q.op == 'func':
                fidx += 1
                info = self.funcs[fidx]
                body = []
            elif q.op == 'endfunc':
                self.gen_function(info, body)
                info = None
            elif info is not None:
                body.append(q)

        mains = [f for f in self.funcs if f['meth'] == 'main' and f['static'] and len(f['params']) == 1]
        entry = mains[0] if mains else None
        text, rewrites = peephole(self.out)
        self.peephole_count = len(self.out) - len(text) + rewrites
        return self.assemble(text, entry)

    def assemble(self, text, entry):
        tostring = self.slots.get(('toString', 0), -1)
        lines = [
            '; Ensamblador x86 de 32 bits (NASM, Win32) generado por java_analyzer',
            '; Ensamblar y enlazar:',
            ';     nasm -f win32 programa.asm -o programa.obj',
            ';     gcc -m32 programa.obj -o programa.exe      (MinGW de 32 bits)',
            'bits 32',
            'cpu P4',
            f'_RT_TOSTRING_SLOT equ {tostring}',
            '',
            'global _main',
        ]
        lines += [f'extern _{e}' for e in runtime_asm.EXTERNS]
        lines += ['extern _SetConsoleOutputCP@4', '', 'section .data']
        lines += [l for l in runtime_asm.DATA.strip('\n').split('\n')]
        lines.append('    ; Cadenas del programa')
        for body, lbl in self.strings.items():
            lines.append(f'    {lbl}: db {nasm_string(body)}')
        lines.append('    align 8')
        lines.append('    ; Constantes double')
        for bits, lbl in self.doubles.items():
            lines.append(f'    {lbl}: dq 0x{bits}    ; {struct.unpack("<d", bytes.fromhex(bits)[::-1])[0]!r}')
        lines.append('    ; Campos static')
        for c, info in self.classes.items():
            for f in info.get('static_fields', []):
                self.static_label(f'{c}.{f}')
        for name, lbl in sorted(self.statics.items()):
            lines.append(f'    {lbl}: dq 0    ; {name}')
        lines.append('    ; Descriptores de clase: nombre, superclase, tabla de métodos virtuales')
        keys = sorted(self.slots, key=self.slots.get)
        for c in self.classes:
            lines.append(f'    _cname_{sanitize(c)}: db {nasm_string(c)}')
        lines.append('    align 4')
        for c in self.classes:
            sup = self.superclass(c)
            entries = []
            for k in keys:
                f = self.find_impl(c, *k)
                entries.append(f['label'] if f else '0')
            lines.append(f'_cls_{sanitize(c)}:')
            lines.append(f'    dd _cname_{sanitize(c)}, {"_cls_" + sanitize(sup) if sup else "0"}')
            for k, e in zip(keys, entries):
                lines.append(f'    dd {e}    ; {k[0]}/{k[1]}')
        lines += ['', 'section .bss'] + runtime_asm.BSS.strip('\n').split('\n')
        lines += ['', 'section .text', '']
        if entry is not None:
            lines += [
                '; punto de entrada: inicializa las clases y llama a main',
                '_main:',
                '    push ebp',
                '    mov ebp, esp',
                '    push 65001',
                '    call _SetConsoleOutputCP@4',
                '    push 0',
                '    call _time',
                '    add esp, 4',
                '    push eax',
                '    call _srand',
                '    add esp, 4',
            ]
            for f in self.funcs:
                if f['meth'] == '<clinit>':
                    lines.append(f'    call {f["label"]}')
            lines += [
                '    push 0',
                '    call _rt_newarray',
                '    add esp, 4',
                '    sub esp, 8',
                '    mov [esp], eax',
                f'    call {entry["label"]}',
                '    add esp, 8',
                '    push 0',
                '    call _fflush',
                '    add esp, 4',
                '    xor eax, eax',
                '    leave',
                '    ret',
            ]
        else:
            self.errors.append('no hay un método public static void main(String[] args)')
        lines += text
        lines += runtime_asm.TEXT.strip('\n').split('\n')
        asm = '\n'.join(lines) + '\n'
        n_ins = sum(1 for l in text if l.startswith('    ') and not l.strip().startswith(';'))
        return AssemblyResult(asm=asm, functions=[f['name'] for f in self.funcs],
                              strings={v: k for k, v in self.strings.items()},
                              statics=sorted(self.statics), errors=self.errors,
                              peephole=self.peephole_count, instructions=n_ins,
                              entry=entry['name'] if entry else None)


def nasm_string(body):
    """Cuerpo de un literal de cadena de Java -> operandos de db (UTF-8, terminado en 0)."""
    from .optimizer import CHAR_ESC
    out, i = [], 0
    while i < len(body):
        c = body[i]
        if c == '\\' and i + 1 < len(body):
            n = body[i + 1]
            if n == 'u' and i + 5 < len(body) + 0 and re.match(r'[0-9a-fA-F]{4}', body[i + 2:i + 6]):
                out.append(chr(int(body[i + 2:i + 6], 16)))
                i += 6
                continue
            if n in '01234567' and n != '0' or (n == '0' and i + 2 < len(body) and body[i + 2] in '01234567'):
                m = re.match(r'[0-7]{1,3}', body[i + 1:])
                out.append(chr(int(m.group(0), 8)))
                i += 1 + len(m.group(0))
                continue
            out.append(CHAR_ESC.get(n, n))
            i += 2
            continue
        out.append(c)
        i += 1
    data = ''.join(out).encode('utf-8')
    parts, run = [], []
    for b in data:
        if 32 <= b < 127 and b not in (ord("'"), ord('\\')):
            run.append(chr(b))
        else:
            if run:
                parts.append("'" + ''.join(run) + "'")
                run = []
            parts.append(str(b))
    if run:
        parts.append("'" + ''.join(run) + "'")
    parts.append('0')
    return ', '.join(parts)


# Mirilla (peephole)

_STORE = re.compile(r'^    mov (dword \[[^\]]+\]), (e[a-d]x)$')
_LOAD = re.compile(r'^    mov (e[a-d]x), (dword \[[^\]]+\])$')
_STORE_D = re.compile(r'^    movsd (qword \[[^\]]+\]), (xmm\d)$')
_LOAD_D = re.compile(r'^    movsd (xmm\d), (qword \[[^\]]+\])$')
_JMP = re.compile(r'^    jmp (\S+)$')


def peephole(lines):
    """Optimización de mirilla. Reglas (ventana de dos instrucciones; los comentarios
    del código intermedio no cuentan como instrucciones):
        mov [x], eax / mov eax, [x]   ->  mov [x], eax
        mov [x], eax / mov ecx, [x]   ->  mov [x], eax / mov ecx, eax
        movsd [x], xmm0 / movsd xmm0, [x]  ->  movsd [x], xmm0
        jmp L / L:                    ->  L:
        mov eax, eax / add esp, 0     ->  (nada)
    """
    out = []
    rewrites = 0

    def prev_ins():
        for j in range(len(out) - 1, -1, -1):
            if out[j].startswith('    ;'):
                continue
            return j
        return None

    for line in lines:
        j = prev_ins()
        prev = out[j] if j is not None else ''
        if line in ('    mov eax, eax', '    add esp, 0'):
            continue
        m1, m2 = _STORE.match(prev), _LOAD.match(line)
        if m1 and m2 and m1.group(1) == m2.group(2) and 'esp' not in m1.group(1):
            if m1.group(2) == m2.group(1):
                continue
            line = f'    mov {m2.group(1)}, {m1.group(2)}'
            rewrites += 1
        d1, d2 = _STORE_D.match(prev), _LOAD_D.match(line)
        if d1 and d2 and d1.group(1) == d2.group(2) and d1.group(2) == d2.group(1):
            continue
        if line.endswith(':') and not line.startswith(' '):
            # quitar "jmp L" justo antes de "L:" (saltando comentarios)
            if j is not None:
                mj = _JMP.match(out[j])
                if mj and mj.group(1) == line[:-1]:
                    del out[j]
        out.append(line)
    return out, rewrites


def generate_assembly(ci: Optional[IntermediateCode]) -> Optional[AssemblyResult]:
    if ci is None:
        return None
    return X86Generator(ci).generate()
