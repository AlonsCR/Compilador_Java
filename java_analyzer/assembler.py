"""Generación de código ensamblador x86 (sintaxis NASM para Windows / Win32)
a partir del código intermedio (IntermediateCode).
"""

import math
import re
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Set, Tuple

from .intermediate import IntermediateCode, Quad, RELOPS

_INT_RE = re.compile(r'^-?(0[xX][0-9a-fA-F_]+|0[bB][01_]+|\d[\d_]*)[lL]?$')
_FLOAT_RE = re.compile(r'^-?(\d[\d_]*\.?[\d_]*([eE][+-]?\d+)?|\.\d+([eE][+-]?\d+)?)[fFdD]?$')
_IDENT_SAFE = re.compile(r'[^A-Za-z0-9_]')


def _sanitize_label(name: str) -> str:
    return _IDENT_SAFE.sub('_', name)


def _parse_int_literal(s: str) -> Optional[int]:
    if not _INT_RE.match(s):
        return None
    t = s.rstrip('lL').replace('_', '')
    neg = t.startswith('-')
    mag = t[1:] if neg else t
    if mag.lower().startswith('0x'):
        val = int(mag[2:], 16)
    elif mag.lower().startswith('0b'):
        val = int(mag[2:], 2)
    elif len(mag) > 1 and mag.startswith('0'):
        try:
            val = int(mag, 8)
        except ValueError:
            return None
    else:
        val = int(mag, 10)
    return -val if neg else val


def _parse_float_int_bits(s: str) -> Optional[int]:
    """Convierte literales flotantes o Math.PI/E a su representación entera/truncada de 32 bits."""
    specials = {
        'Math.PI': int(math.pi),
        'Math.E': int(math.e),
    }
    if s in specials:
        return specials[s]
    if '.' in s or s.lower().endswith(('f', 'd')) or 'e' in s.lower():
        if _FLOAT_RE.match(s):
            try:
                return int(float(s.rstrip('fFdD').replace('_', '')))
            except ValueError:
                return 0
    return None


def _unescape_java_str(raw: str) -> str:
    escapes = {
        'n': '\n', 't': '\t', 'r': '\r', 'b': '\b',
        'f': '\f', 's': ' ', '0': '\0', '"': '"', "'": "'", '\\': '\\',
    }
    out: List[str] = []
    i = 0
    while i < len(raw):
        ch = raw[i]
        if ch == '\\' and i + 1 < len(raw):
            nxt = raw[i + 1]
            if nxt in escapes:
                out.append(escapes[nxt])
                i += 2
                continue
            if nxt == 'u' and i + 5 < len(raw):
                hex_part = raw[i + 2:i + 6]
                try:
                    out.append(chr(int(hex_part, 16)))
                    i += 6
                    continue
                except ValueError:
                    pass
        out.append(ch)
        i += 1
    return ''.join(out)


def _format_nasm_bytes(text: str) -> str:
    data = text.encode('utf-8')
    if not data:
        return '0'
    parts: List[str] = []
    run: List[int] = []

    def flush_run():
        if run:
            parts.append('"' + ''.join(chr(b) for b in run) + '"')
            run.clear()

    for b in data:
        if 32 <= b <= 126 and chr(b) not in ('"', '\\'):
            run.append(b)
        else:
            flush_run()
            parts.append(str(b))
    flush_run()
    parts.append('0')
    return ', '.join(parts)


@dataclass
class AssemblyResult:
    asm: str
    arch: str = 'x86-nasm-win32'
    functions: List[str] = field(default_factory=list)
    strings: Dict[str, str] = field(default_factory=dict)
    statics: List[str] = field(default_factory=list)

    def to_dict(self):
        return {
            'arch': self.arch,
            'functions': self.functions,
            'strings': self.strings,
            'statics': self.statics,
            'asm': self.asm,
        }


class _FunctionContext:
    def __init__(self, func_name: str, params: List[str], locals_set: Set[str], is_static: bool):
        self.func_name = func_name
        self.class_name = func_name.split('.', 1)[0] if '.' in func_name else ''
        self.label_prefix = f"fn_{_sanitize_label(func_name)}"
        self.params = params
        self.is_static = is_static
        self.offsets: Dict[str, int] = {}

        # En métodos/constructores de instancia, 'this' es el primer argumento [ebp + 8]
        arg_index = 0
        if not is_static and not func_name.endswith('.<clinit>'):
            self.offsets['this'] = 8
            arg_index = 1

        for idx, p in enumerate(params):
            if p != 'this':
                self.offsets[p] = 8 + (arg_index + idx) * 4

        cur = -4
        for var in sorted(locals_set):
            if var not in self.offsets:
                self.offsets[var] = cur
                cur -= 4
        self.frame_size = ((abs(cur) - 4) + 15) & ~15 if cur < -4 else 0

    def lbl(self, name: str) -> str:
        return f"{self.label_prefix}_{_sanitize_label(name)}"


class X86NasmGenerator:
    def __init__(self, ci: IntermediateCode):
        self.ci = ci
        self.quads: List[Quad] = list(ci.quads)
        self.classes = ci.classes or {}
        self.strings: Dict[str, str] = {}
        self._str_counter = 0
        self.statics: Set[str] = set()
        self.functions: List[str] = []
        self._param_queue: List[str] = []
        self._text_lines: List[str] = []
        self._ctx: Optional[_FunctionContext] = None

    def _intern_string(self, content: str) -> str:
        if content not in self.strings:
            self._str_counter += 1
            self.strings[content] = f"_str_{self._str_counter}"
        return self.strings[content]

    def _superclass_of(self, class_name: str) -> str:
        info = self.classes.get(class_name) or {}
        return info.get('superclass') or 'Object'

    def _collect_globals(self):
        for cname, cinfo in self.classes.items():
            for sf in cinfo.get('static_fields', []):
                self.statics.add(f"{cname}.{sf}")

        for q in self.quads:
            for field_name in ('arg1', 'arg2', 'result'):
                val = getattr(q, field_name)
                if not isinstance(val, str) or not val:
                    continue
                if val.startswith('"') and val.endswith('"') and len(val) >= 2:
                    self._intern_string(_unescape_java_str(val[1:-1]))
                elif _parse_int_literal(val) is not None or _parse_float_int_bits(val) is not None:
                    continue
                elif '.' in val and not val.startswith(('this.', 'super.')):
                    if q.op == 'call' and field_name == 'arg1':
                        continue
                    if val.endswith(('.<init>', '.<clinit>')):
                        continue
                    # Evitar nombres de métodos o expresiones
                    if '.' in val:
                        left, right = val.rsplit('.', 1)
                        if left in self.classes:
                            self.statics.add(val)

    def _collect_func_locals(self, start_idx: int, params: List[str]) -> Set[str]:
        locals_set: Set[str] = set()
        ignored = {'true', 'false', 'null', 'this', 'super'}
        for i in range(start_idx + 1, len(self.quads)):
            q = self.quads[i]
            if q.op == 'endfunc':
                break
            for field_name in ('arg1', 'arg2', 'result'):
                val = getattr(q, field_name)
                if not isinstance(val, str) or not val:
                    continue
                if val in ignored or val in self.statics:
                    continue
                if val.startswith(('"', "'")):
                    continue
                if _parse_int_literal(val) is not None or _parse_float_int_bits(val) is not None:
                    continue
                if '.' in val:
                    continue
                if val not in params:
                    locals_set.add(val)
        return locals_set

    def _emit(self, line: str):
        self._text_lines.append(line)

    def _load_operand_to_eax(self, operand: Optional[str]):
        if operand is None or operand == 'null' or operand == 'false':
            self._emit("    xor eax, eax")
            return
        if operand == 'true':
            self._emit("    mov eax, 1")
            return
        int_val = _parse_int_literal(operand)
        if int_val is not None:
            self._emit(f"    mov eax, {int_val}")
            return
        flt_val = _parse_float_int_bits(operand)
        if flt_val is not None:
            self._emit(f"    mov eax, {flt_val}")
            return
        if operand.startswith("'") and operand.endswith("'") and len(operand) >= 3:
            decoded = _unescape_java_str(operand[1:-1])
            code = ord(decoded[0]) if decoded else 0
            self._emit(f"    mov eax, {code}")
            return
        if operand.startswith('"') and operand.endswith('"') and len(operand) >= 2:
            s_lbl = self._intern_string(_unescape_java_str(operand[1:-1]))
            self._emit(f"    mov eax, {s_lbl}")
            return
        if operand in self.statics:
            self._emit(f"    mov eax, [_stat_{_sanitize_label(operand)}]")
            return
        assert self._ctx is not None
        if operand in self._ctx.offsets:
            off = self._ctx.offsets[operand]
            sign = '+' if off >= 0 else '-'
            self._emit(f"    mov eax, [ebp {sign} {abs(off)}]")
            return
        constants = {
            'Integer.MAX_VALUE': 2147483647,
            'Integer.MIN_VALUE': -2147483648,
        }
        if operand in constants:
            self._emit(f"    mov eax, {constants[operand]}")
            return
        self._emit(f"    xor eax, eax ; operando no resuelto: {operand}")

    def _store_eax_to_target(self, target: Optional[str]):
        if not target:
            return
        if target in self.statics:
            self._emit(f"    mov [_stat_{_sanitize_label(target)}], eax")
            return
        assert self._ctx is not None
        if target in self._ctx.offsets:
            off = self._ctx.offsets[target]
            sign = '+' if off >= 0 else '-'
            self._emit(f"    mov [ebp {sign} {abs(off)}], eax")
            return
        self._emit(f"    ; destino no mapeado: {target}")

    def _emit_func_prologue(self, func_name: str, params_str: str, start_idx: int):
        params = [p.strip() for p in (params_str or '').split(',') if p.strip()]
        is_static = func_name.endswith('.<clinit>') or ('.main' in func_name)
        locals_set = self._collect_func_locals(start_idx, params)
        self._ctx = _FunctionContext(func_name, params, locals_set, is_static=is_static)
        self.functions.append(func_name)
        asm_name = f"fn_{_sanitize_label(func_name)}"
        self._emit(f"; --- función: {func_name}({', '.join(params)}) ---")
        self._emit(f"{asm_name}:")
        self._emit("    push ebp")
        self._emit("    mov ebp, esp")
        if self._ctx.frame_size > 0:
            self._emit(f"    sub esp, {self._ctx.frame_size}")

    def _emit_func_epilogue(self):
        assert self._ctx is not None
        end_lbl = self._ctx.lbl("epilogue")
        self._emit(f"{end_lbl}:")
        self._emit("    mov esp, ebp")
        self._emit("    pop ebp")
        self._emit("    ret")
        self._emit("")
        self._ctx = None

    def _emit_relop_jump(self, relop: str, target_label: str):
        assert self._ctx is not None
        dst = self._ctx.lbl(target_label)
        jump_map = {
            '==': 'je',
            '!=': 'jne',
            '<': 'jl',
            '<=': 'jle',
            '>': 'jg',
            '>=': 'jge',
        }
        self._emit("    cmp eax, ecx")
        self._emit(f"    {jump_map[relop]} {dst}")

    def _emit_relop_bool(self, relop: str, result: Optional[str]):
        assert self._ctx is not None
        uid = f"{_sanitize_label(str(result))}_{len(self._text_lines)}"
        t_lbl = self._ctx.lbl(f"cmp_true_{uid}")
        done_lbl = self._ctx.lbl(f"cmp_done_{uid}")
        jump_map = {
            '==': 'je',
            '!=': 'jne',
            '<': 'jl',
            '<=': 'jle',
            '>': 'jg',
            '>=': 'jge',
        }
        self._emit("    cmp eax, ecx")
        self._emit(f"    {jump_map[relop]} {t_lbl}")
        self._emit("    xor eax, eax")
        self._emit(f"    jmp {done_lbl}")
        self._emit(f"{t_lbl}:")
        self._emit("    mov eax, 1")
        self._emit(f"{done_lbl}:")
        self._store_eax_to_target(result)

    def _emit_call(self, q: Quad):
        assert self._ctx is not None
        callee = q.arg1 or ''
        nargs = int(q.arg2 or 0)
        popped = self._param_queue[-nargs:] if nargs > 0 else []
        if nargs > 0:
            self._param_queue = self._param_queue[:-nargs]

        if callee in ('System.out.println', 'System.out.print'):
            is_ln = callee.endswith('println')
            if popped:
                arg_expr = popped[0]
                if arg_expr.startswith('"') and arg_expr.endswith('"') and len(arg_expr) >= 2:
                    s_lbl = self._intern_string(_unescape_java_str(arg_expr[1:-1]))
                    self._emit(f"    push {s_lbl}")
                    self._emit("    call _rt_print_str")
                    self._emit("    add esp, 4")
                else:
                    self._load_operand_to_eax(arg_expr)
                    self._emit("    push eax")
                    self._emit("    call _rt_print_int")
                    self._emit("    add esp, 4")
            if is_ln:
                self._emit("    call _rt_print_nl")
            self._emit("    xor eax, eax")
            self._store_eax_to_target(q.result)
            return

        if callee == 'Math.max' and len(popped) >= 2:
            self._load_operand_to_eax(popped[1])
            self._emit("    push eax")
            self._load_operand_to_eax(popped[0])
            self._emit("    push eax")
            self._emit("    call _rt_max")
            self._emit("    add esp, 8")
            self._store_eax_to_target(q.result)
            return

        if callee == 'Math.min' and len(popped) >= 2:
            self._load_operand_to_eax(popped[1])
            self._emit("    push eax")
            self._load_operand_to_eax(popped[0])
            self._emit("    push eax")
            self._emit("    call _rt_min")
            self._emit("    add esp, 8")
            self._store_eax_to_target(q.result)
            return

        if callee == 'Integer.parseInt' and len(popped) >= 1:
            self._load_operand_to_eax(popped[0])
            self._emit("    push eax")
            self._emit("    call _rt_atoi")
            self._emit("    add esp, 4")
            self._store_eax_to_target(q.result)
            return

        # Resolver super.<init> hacia la superclase declarada en el contexto actual
        resolved_callee = callee
        if callee.startswith('super.') and self._ctx.class_name:
            sup = self._superclass_of(self._ctx.class_name)
            resolved_callee = f"{sup}.{callee.split('.', 1)[1]}"

        # Si el receptor es un temporal/variable (ej. t1.compareTo, sb.append), evitar llamar a fn_t1_...
        recv_part, _, meth_part = resolved_callee.rpartition('.')
        if recv_part and recv_part not in self.classes and not recv_part.startswith(('this', 'super')):
            if recv_part in self._ctx.offsets or recv_part.startswith('t'):
                self._emit(f"    ; llamada dinámica/biblioteca omitida en x86: {callee}({', '.join(popped)})")
                self._emit("    xor eax, eax")
                self._store_eax_to_target(q.result)
                return

        for arg_expr in reversed(popped):
            self._load_operand_to_eax(arg_expr)
            self._emit("    push eax")

        target_sym = f"fn_{_sanitize_label(resolved_callee)}"
        self._emit(f"    call {target_sym}")
        if nargs > 0:
            self._emit(f"    add esp, {nargs * 4}")
        if q.result:
            self._store_eax_to_target(q.result)

    def _emit_quad(self, idx: int, q: Quad):
        op = q.op
        if op == 'func':
            self._emit_func_prologue(q.arg1 or 'anon', q.arg2 or '', idx)
            return
        if op == 'endfunc':
            self._emit_func_epilogue()
            return
        if self._ctx is None:
            return

        if op == 'label':
            self._emit(f"{self._ctx.lbl(q.result or 'L0')}:")
            return
        if op == 'goto':
            self._emit(f"    jmp {self._ctx.lbl(q.result or 'L0')}")
            return
        if op == 'if':
            self._load_operand_to_eax(q.arg1)
            self._emit("    cmp eax, 0")
            self._emit(f"    jne {self._ctx.lbl(q.result or 'L0')}")
            return
        if op == 'ifFalse':
            self._load_operand_to_eax(q.arg1)
            self._emit("    cmp eax, 0")
            self._emit(f"    je {self._ctx.lbl(q.result or 'L0')}")
            return
        if op.startswith('if') and op[2:] in RELOPS:
            self._load_operand_to_eax(q.arg2)
            self._emit("    mov ecx, eax")
            self._load_operand_to_eax(q.arg1)
            self._emit_relop_jump(op[2:], q.result or 'L0')
            return
        if op == 'param':
            if q.arg1 is not None:
                self._param_queue.append(q.arg1)
            return
        if op == 'call':
            self._emit_call(q)
            return
        if op == 'return':
            if q.arg1 is not None:
                self._load_operand_to_eax(q.arg1)
            else:
                self._emit("    xor eax, eax")
            self._emit(f"    jmp {self._ctx.lbl('epilogue')}")
            return
        if op == '=':
            self._load_operand_to_eax(q.arg1)
            self._store_eax_to_target(q.result)
            return
        if op == 'minus':
            self._load_operand_to_eax(q.arg1)
            self._emit("    neg eax")
            self._store_eax_to_target(q.result)
            return
        if op == '~':
            self._load_operand_to_eax(q.arg1)
            self._emit("    not eax")
            self._store_eax_to_target(q.result)
            return
        if op == '!':
            self._load_operand_to_eax(q.arg1)
            self._emit("    cmp eax, 0")
            self._emit("    sete al")
            self._emit("    movzx eax, al")
            self._store_eax_to_target(q.result)
            return
        if op == 'cast':
            self._load_operand_to_eax(q.arg1)
            if q.arg2 == 'byte':
                self._emit("    movsx eax, al")
            elif q.arg2 == 'short':
                self._emit("    movsx eax, ax")
            elif q.arg2 == 'char':
                self._emit("    movzx eax, ax")
            self._store_eax_to_target(q.result)
            return
        if op in RELOPS:
            self._load_operand_to_eax(q.arg2)
            self._emit("    mov ecx, eax")
            self._load_operand_to_eax(q.arg1)
            self._emit_relop_bool(op, q.result)
            return
        if op in ('+', '-', '*', '/', '%', '&', '|', '^', '<<', '>>', '>>>'):
            self._load_operand_to_eax(q.arg2)
            self._emit("    mov ecx, eax")
            self._load_operand_to_eax(q.arg1)
            if op == '+':
                self._emit("    add eax, ecx")
            elif op == '-':
                self._emit("    sub eax, ecx")
            elif op == '*':
                self._emit("    imul eax, ecx")
            elif op == '/':
                self._emit("    cdq")
                self._emit("    idiv ecx")
            elif op == '%':
                self._emit("    cdq")
                self._emit("    idiv ecx")
                self._emit("    mov eax, edx")
            elif op == '&':
                self._emit("    and eax, ecx")
            elif op == '|':
                self._emit("    or eax, ecx")
            elif op == '^':
                self._emit("    xor eax, ecx")
            elif op == '<<':
                self._emit("    and cl, 31")
                self._emit("    shl eax, cl")
            elif op == '>>':
                self._emit("    and cl, 31")
                self._emit("    sar eax, cl")
            elif op == '>>>':
                self._emit("    and cl, 31")
                self._emit("    shr eax, cl")
            self._store_eax_to_target(q.result)
            return
        if op == 'newarray':
            first_size = (q.arg2 or '0').split(',')[0].strip()
            self._load_operand_to_eax(first_size)
            self._emit("    push eax")
            self._emit("    call _rt_new_array")
            self._emit("    add esp, 4")
            self._store_eax_to_target(q.result)
            return
        if op == '=[]':
            self._load_operand_to_eax(q.arg2)
            self._emit("    mov ecx, eax")
            self._load_operand_to_eax(q.arg1)
            self._emit("    mov eax, [eax + ecx*4]")
            self._store_eax_to_target(q.result)
            return
        if op == '[]=':
            self._load_operand_to_eax(q.arg2)
            self._emit("    mov ecx, eax")
            self._load_operand_to_eax(q.arg1)
            self._emit("    mov edx, eax")
            self._load_operand_to_eax(q.result)
            self._emit("    mov [eax + ecx*4], edx")
            return
        if op == 'new':
            self._emit("    push 64")
            self._emit("    call _rt_alloc")
            self._emit("    add esp, 4")
            self._store_eax_to_target(q.result)
            return
        if op == '.':
            self._load_operand_to_eax(q.arg1)
            if q.arg2 == 'length':
                self._emit("    mov eax, [eax - 4]")
            else:
                self._emit("    mov eax, [eax]")
            self._store_eax_to_target(q.result)
            return
        if op == '.=':
            self._load_operand_to_eax(q.arg1)
            self._emit("    mov ecx, eax")
            self._load_operand_to_eax(q.result)
            self._emit("    mov [eax], ecx")
            return
        if op == 'instanceof':
            self._emit("    xor eax, eax")
            self._store_eax_to_target(q.result)
            return
        if op == 'lambda':
            n_cap = int(q.arg2 or 0)
            if n_cap > 0:
                self._param_queue = self._param_queue[:-n_cap]
            self._emit("    xor eax, eax")
            self._store_eax_to_target(q.result)
            return
        if op == 'throw':
            self._load_operand_to_eax(q.arg1)
            self._emit(f"    jmp {self._ctx.lbl('epilogue')}")
            return
        self._emit(f"    ; cuádruplo no soportado directamente en x86: {q}")

    def generate(self) -> AssemblyResult:
        self._collect_globals()
        for idx, q in enumerate(self.quads):
            self._emit_quad(idx, q)

        main_fn = next((fn for fn in self.functions if fn.endswith('.main')), None)
        clinit_fns = [fn for fn in self.functions if fn.endswith('.<clinit>')]

        out: List[str] = [
            "; Ensamblador x86 (NASM / Win32) generado por java_analyzer",
            "bits 32",
            "",
            "section .data",
        ]
        self._intern_string("%d")
        self._intern_string("%s")
        self._intern_string("\n")

        for content, lbl in self.strings.items():
            out.append(f"    {lbl}: db {_format_nasm_bytes(content)}")

        for st in sorted(self.statics):
            out.append(f"    _stat_{_sanitize_label(st)}: dd 0")

        out.extend([
            "    _rt_heap_ptr: dd _rt_heap_buf",
            "",
            "section .bss",
            "    resb 65536",
            "_rt_heap_buf:",
            "",
            "section .text",
            "global _main",
        ])

        if main_fn:
            out.append("extern _printf")
            out.append("extern _atoi")
            out.append("")
            out.append("_main:")
            out.append("    push ebp")
            out.append("    mov ebp, esp")
            for cl in clinit_fns:
                out.append(f"    call fn_{_sanitize_label(cl)}")
            out.append("    push 0")
            out.append(f"    call fn_{_sanitize_label(main_fn)}")
            out.append("    add esp, 4")
            out.append("    xor eax, eax")
            out.append("    mov esp, ebp")
            out.append("    pop ebp")
            out.append("    ret")
            out.append("")

        out.extend([
            "; --- helpers de runtime (cdecl Win32) ---",
            "_rt_alloc:",
            "    push ebp",
            "    mov ebp, esp",
            "    mov eax, [_rt_heap_ptr]",
            "    mov ecx, [ebp + 8]",
            "    add ecx, 15",
            "    and ecx, -16",
            "    mov edx, eax",
            "    add edx, ecx",
            "    mov [_rt_heap_ptr], edx",
            "    mov esp, ebp",
            "    pop ebp",
            "    ret",
            "",
            "_rt_new_array:",
            "    push ebp",
            "    mov ebp, esp",
            "    mov ecx, [ebp + 8]",
            "    cmp ecx, 0",
            "    jge .ok_len",
            "    xor ecx, ecx",
            ".ok_len:",
            "    mov eax, ecx",
            "    shl eax, 2",
            "    add eax, 8",
            "    push ecx",
            "    push eax",
            "    call _rt_alloc",
            "    add esp, 4",
            "    pop ecx",
            "    mov [eax], ecx",
            "    add eax, 4",
            "    mov esp, ebp",
            "    pop ebp",
            "    ret",
            "",
            "_rt_max:",
            "    push ebp",
            "    mov ebp, esp",
            "    mov eax, [ebp + 8]",
            "    mov ecx, [ebp + 12]",
            "    cmp eax, ecx",
            "    jge .done_max",
            "    mov eax, ecx",
            ".done_max:",
            "    mov esp, ebp",
            "    pop ebp",
            "    ret",
            "",
            "_rt_min:",
            "    push ebp",
            "    mov ebp, esp",
            "    mov eax, [ebp + 8]",
            "    mov ecx, [ebp + 12]",
            "    cmp eax, ecx",
            "    jle .done_min",
            "    mov eax, ecx",
            ".done_min:",
            "    mov esp, ebp",
            "    pop ebp",
            "    ret",
            "",
            "_rt_atoi:",
            "    push ebp",
            "    mov ebp, esp",
            "    push dword [ebp + 8]",
            "    call _atoi",
            "    add esp, 4",
            "    mov esp, ebp",
            "    pop ebp",
            "    ret",
            "",
            "_rt_print_int:",
            "    push ebp",
            "    mov ebp, esp",
            "    push dword [ebp + 8]",
            f"    push dword {self.strings['%d']}",
            "    call _printf",
            "    add esp, 8",
            "    mov esp, ebp",
            "    pop ebp",
            "    ret",
            "",
            "_rt_print_str:",
            "    push ebp",
            "    mov ebp, esp",
            "    push dword [ebp + 8]",
            f"    push dword {self.strings['%s']}",
            "    call _printf",
            "    add esp, 8",
            "    mov esp, ebp",
            "    pop ebp",
            "    ret",
            "",
            "_rt_print_nl:",
            "    push ebp",
            "    mov ebp, esp",
            f"    push dword {self.strings['\n']}",
            "    call _printf",
            "    add esp, 4",
            "    mov esp, ebp",
            "    pop ebp",
            "    ret",
            "",
        ])

        out.extend(self._text_lines)

        return AssemblyResult(
            asm='\n'.join(out),
            functions=self.functions,
            strings=self.strings,
            statics=sorted(self.statics),
        )


def generate_assembly(ci: Optional[IntermediateCode]) -> Optional[AssemblyResult]:
    if ci is None:
        return None
    return X86NasmGenerator(ci).generate()