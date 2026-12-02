"""Optimizador de código intermedio (cuádruplos).

Aplica optimizaciones locales y globales sobre bloques básicos:
- Plegado de constantes (Constant Folding)
- Propagación de constantes y copias (Constant & Copy Propagation)
- Simplificación algebraica y reducción de fuerza (Algebraic & Strength Reduction)
- Eliminación de subexpresiones comunes (CSE)
- Eliminación de código inalcanzable y limpieza de saltos
- Eliminación de código muerto mediante análisis de variables vivas (DCE)
"""
from copy import copy
from dataclasses import dataclass, field
import math
import re
from typing import Any, Dict, List, Optional, Set, Tuple

from .intermediate import IntermediateCode, Quad

_INT_RE = re.compile(r'^-?(0[xX][0-9a-fA-F_]+|0[bB][01_]+|\d[\d_]*)[lL]?$')
_FLOAT_RE = re.compile(r'^-?(\d[\d_]*\.?[\d_]*([eE][+-]?\d+)?|\.\d+([eE][+-]?\d+)?)[fFdD]?$')
_RELOPS = {'==', '!=', '<', '>', '<=', '>='}
_ARITH_BIT_OPS = {'+', '-', '*', '/', '%', '&', '|', '^', '<<', '>>', '>>>'}
_COMMUTATIVE_OPS = {'*', '==', '!=', '&', '|', '^'}
_SPECIAL_VARS = {'this', '%cls', '%exc'}


@dataclass
class OptimizationStats:
    quads_before: int = 0
    quads_after: int = 0
    constant_folding: int = 0
    constant_propagation: int = 0
    copy_propagation: int = 0
    algebraic_simplification: int = 0
    strength_reduction: int = 0
    cse: int = 0
    dead_code: int = 0
    unreachable_code: int = 0

    @property
    def removed(self) -> int:
        return max(0, self.quads_before - self.quads_after)

    @property
    def reduction_pct(self) -> float:
        if self.quads_before == 0:
            return 0.0
        return round((self.removed / self.quads_before) * 100, 2)

    def to_dict(self) -> dict:
        return {
            'quads_before': self.quads_before,
            'quads_after': self.quads_after,
            'removed': self.removed,
            'reduction_pct': self.reduction_pct,
            'techniques': {
                'constant_folding': self.constant_folding,
                'constant_propagation': self.constant_propagation,
                'copy_propagation': self.copy_propagation,
                'algebraic_simplification': self.algebraic_simplification,
                'strength_reduction': self.strength_reduction,
                'common_subexpression_elimination': self.cse,
                'dead_code_elimination': self.dead_code,
                'unreachable_code_elimination': self.unreachable_code,
            },
        }


@dataclass
class OptimizationResult:
    original: IntermediateCode
    optimized: IntermediateCode
    stats: OptimizationStats = field(default_factory=OptimizationStats)

    def summary_text(self) -> str:
        s = self.stats
        t = s.to_dict()['techniques']
        lines = [
            f"Cuádruplos originales : {s.quads_before}",
            f"Cuádruplos optimizados: {s.quads_after}",
            f"Instrucciones eliminadas: {s.removed} ({s.reduction_pct}%)",
            "Detalle por técnica:",
        ]
        for k, v in t.items():
            if v > 0:
                lines.append(f"  - {k}: {v}")
        return "\n".join(lines)

    def to_dict(self) -> dict:
        return {
            'stats': self.stats.to_dict(),
            'optimized': self.optimized.to_dict(),
        }


def _clone_ic(ci: IntermediateCode) -> IntermediateCode:
    """Crea una copia independiente de IntermediateCode para no alterar el original."""
    return IntermediateCode(
        quads=[copy(q) for q in ci.quads],
        temporaries=list(ci.temporaries),
        labels=list(ci.labels),
        classes={k: dict(v) for k, v in ci.classes.items()},
        temp_prefix=ci.temp_prefix,
    )


def _split_functions(quads: List[Quad]) -> List[Tuple[Optional[Quad], List[Quad], Optional[Quad]]]:
    """Divide la lista de cuádruplos en bloques (func_header, cuerpo, endfunc)."""
    sections = []
    i = 0
    n = len(quads)
    while i < n:
        q = quads[i]
        if q.op == 'func':
            header = q
            body = []
            i += 1
            while i < n and quads[i].op != 'endfunc':
                body.append(quads[i])
                i += 1
            footer = quads[i] if i < n else None
            if i < n:
                i += 1
            sections.append((header, body, footer))
        else:
            sections.append((None, [q], None))
            i += 1
    return sections


def _split_basic_blocks(body: List[Quad]) -> List[List[Quad]]:
    """Divide el cuerpo de una función en bloques básicos seguros."""
    if not body:
        return []

    leaders = {0}
    for idx, q in enumerate(body):
        if q.op in ('label', 'try_begin', 'try_end', 'catch'):
            leaders.add(idx)
        if q.op in ('goto', 'if', 'ifFalse', 'return', 'throw') or q.op.startswith('if'):
            if idx + 1 < len(body):
                leaders.add(idx + 1)

    sorted_leaders = sorted(leaders)
    blocks = []
    for k, start in enumerate(sorted_leaders):
        end = sorted_leaders[k + 1] if k + 1 < len(sorted_leaders) else len(body)
        blocks.append(body[start:end])
    return blocks


def _parse_literal(token: Optional[str]) -> Tuple[bool, Any, str]:
    """Intenta interpretar un operando como literal de Java.

    Devuelve (es_literal, valor_python, tipo_inferido).
    """
    if token is None:
        return False, None, ''
    if token == 'true':
        return True, True, 'boolean'
    if token == 'false':
        return True, False, 'boolean'
    if token == 'null':
        return True, None, 'null'
    if len(token) >= 2 and token.startswith('"') and token.endswith('"'):
        return True, token[1:-1], 'String'
    if _INT_RE.match(token):
        is_long = token[-1] in ('l', 'L')
        t = token.rstrip('lL').replace('_', '')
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
        return True, (-v if neg else v), ('long' if is_long else 'int')
    if _FLOAT_RE.match(token):
        is_float = token[-1] in ('f', 'F')
        v = float(token.rstrip('fFdD').replace('_', ''))
        if math.isnan(v) or math.isinf(v):
            return False, None, ''
        return True, v, ('float' if is_float else 'double')
    return False, None, ''


def _is_local_var(token: Optional[str]) -> bool:
    """Devuelve True si el operando es una variable local o temporal (no literal ni campo estático)."""
    if not token or token in _SPECIAL_VARS or '.' in token:
        return False
    if token.startswith("'") and token.endswith("'"):
        return False
    is_lit, _, _ = _parse_literal(token)
    return not is_lit


def _format_literal(val: Any, typ: Optional[str] = None) -> str:
    """Convierte un valor evaluado de vuelta al formato de operando de cuádruplo."""
    if isinstance(val, bool):
        return 'true' if val else 'false'
    if isinstance(val, str):
        return f'"{val}"'
    if isinstance(val, int):
        if typ == 'long':
            bits = 64
            v = val & ((1 << bits) - 1)
            v = v - (1 << bits) if v >= (1 << (bits - 1)) else v
            return f'{v}L'
        bits = 32
        v = val & ((1 << bits) - 1)
        v = v - (1 << bits) if v >= (1 << (bits - 1)) else v
        return str(v)
    if isinstance(val, float):
        if math.isnan(val) or math.isinf(val):
            return str(val)
        return repr(val)
    return str(val)


def _trunc_div(a: int, b: int) -> int:
    q = abs(a) // abs(b)
    return q if (a >= 0) == (b >= 0) else -q


def _eval_binary(op: str, a: Any, b: Any, typ: Optional[str]) -> Tuple[bool, Any]:
    """Evalúa de forma segura una operación binaria entre dos literales."""
    if op == '+' and (isinstance(a, str) or isinstance(b, str)):
        sa = ('true' if a else 'false') if isinstance(a, bool) else ('null' if a is None else str(a))
        sb = ('true' if b else 'false') if isinstance(b, bool) else ('null' if b is None else str(b))
        return True, sa + sb

    if isinstance(a, bool) and isinstance(b, bool):
        if op == '==':
            return True, a == b
        if op == '!=':
            return True, a != b
        if op == '&':
            return True, a and b
        if op == '|':
            return True, a or b
        if op == '^':
            return True, a != b
        return False, None

    if not isinstance(a, (int, float)) or not isinstance(b, (int, float)):
        return False, None
    if isinstance(a, bool) or isinstance(b, bool):
        return False, None

    if op in _RELOPS:
        res = {'==': a == b, '!=': a != b, '<': a < b, '>': a > b, '<=': a <= b, '>=': a >= b}[op]
        return True, res

    is_int = isinstance(a, int) and isinstance(b, int) and typ not in ('float', 'double')
    if op == '+':
        r = a + b
    elif op == '-':
        r = a - b
    elif op == '*':
        r = a * b
    elif op == '/':
        if b == 0 or b == 0.0:
            return False, None
        r = _trunc_div(a, b) if is_int else (a / b)
    elif op == '%':
        if b == 0 or b == 0.0:
            return False, None
        r = (a - b * _trunc_div(a, b)) if is_int else math.fmod(a, b)
    elif is_int and op in ('&', '|', '^', '<<', '>>', '>>>'):
        shift_mask = 63 if typ == 'long' else 31
        if op == '&':
            r = a & b
        elif op == '|':
            r = a | b
        elif op == '^':
            r = a ^ b
        elif op == '<<':
            r = a << (b & shift_mask)
        elif op == '>>':
            r = a >> (b & shift_mask)
        else:
            mask = 0xFFFFFFFFFFFFFFFF if typ == 'long' else 0xFFFFFFFF
            r = (a & mask) >> (b & shift_mask)
    else:
        return False, None

    if not is_int and isinstance(r, float) and (math.isnan(r) or math.isinf(r)):
        return False, None
    return True, r


def _is_power_of_two(n: int) -> Optional[int]:
    """Si n > 1 es potencia de 2, devuelve su exponente k (2^k == n)."""
    if n > 1 and (n & (n - 1)) == 0:
        return n.bit_length() - 1
    return None


def _propagate_block(block: List[Quad], stats: OptimizationStats) -> bool:
    """Propagación de constantes y copias dentro de un bloque básico."""
    changed = False
    const_map: Dict[str, str] = {}
    copy_map: Dict[str, str] = {}

    def resolve(tok: Optional[str]) -> Optional[str]:
        nonlocal changed
        if not tok or not _is_local_var(tok):
            return tok
        cur = tok
        visited: Set[str] = set()
        while cur in copy_map and cur not in visited:
            visited.add(cur)
            cur = copy_map[cur]
        if cur in const_map:
            if const_map[cur] != tok:
                stats.constant_propagation += 1
                changed = True
            return const_map[cur]
        if cur != tok:
            stats.copy_propagation += 1
            changed = True
        return cur

    def invalidate(var: Optional[str]) -> None:
        if not var:
            return
        const_map.pop(var, None)
        copy_map.pop(var, None)
        for k in [k for k, v in copy_map.items() if v == var]:
            copy_map.pop(k, None)

    for q in block:
        op = q.op

        if op in ('=', 'minus', '!', '~', 'param', 'return', 'if', 'ifFalse', 'throw', 'lock', 'unlock'):
            if q.arg1 is not None:
                q.arg1 = resolve(q.arg1)
        elif op in ('cast', 'instanceof', '.'):
            if q.arg1 is not None:
                q.arg1 = resolve(q.arg1)
        elif op in _ARITH_BIT_OPS or op in _RELOPS or op == '=[]' or (op.startswith('if') and op[2:] in _RELOPS):
            if q.arg1 is not None:
                q.arg1 = resolve(q.arg1)
            if q.arg2 is not None:
                q.arg2 = resolve(q.arg2)
        elif op == '[]=':
            if q.arg1 is not None:
                q.arg1 = resolve(q.arg1)
            if q.arg2 is not None:
                q.arg2 = resolve(q.arg2)
            if q.result is not None:
                q.result = resolve(q.result)
        elif op == '.=':
            if q.arg1 is not None:
                q.arg1 = resolve(q.arg1)
            if q.result is not None:
                q.result = resolve(q.result)

        if op == '=' and _is_local_var(q.result):
            dst = q.result
            invalidate(dst)
            is_lit, _, _ = _parse_literal(q.arg1)
            if is_lit:
                const_map[dst] = q.arg1
            elif _is_local_var(q.arg1) and q.arg1 != dst:
                copy_map[dst] = q.arg1
        elif op in (
            'minus', '!', '~', 'cast', '=[]', '.', 'new', 'newarray',
            'instanceof', 'catch', 'lambda', 'methodref', 'call'
        ) or op in _ARITH_BIT_OPS or op in _RELOPS:
            if q.result:
                invalidate(q.result)

    return changed


def _cse_block(block: List[Quad], stats: OptimizationStats) -> bool:
    """Eliminación de subexpresiones comunes dentro de un bloque básico."""
    changed = False
    expr_map: Dict[Tuple[str, Optional[str], Optional[str], Optional[str]], str] = {}
    deps: Dict[str, Set[Tuple[str, Optional[str], Optional[str], Optional[str]]]] = {}

    def kill_var(var: Optional[str]) -> None:
        if not var or var not in deps:
            return
        for key in list(deps[var]):
            expr_map.pop(key, None)
        deps[var].clear()

    def make_key(q: Quad) -> Optional[Tuple[str, Optional[str], Optional[str], Optional[str]]]:
        op = q.op
        if op in ('minus', '!', '~') and q.arg1 and q.arg2 is None:
            return (op, q.arg1, None, q.type)
        if op in _ARITH_BIT_OPS or op in _RELOPS:
            if op in ('/', '%'):
                is_lit, v2, _ = _parse_literal(q.arg2)
                if not is_lit or v2 == 0 or v2 == 0.0:
                    return None
            a1, a2 = q.arg1, q.arg2
            is_comm = op in _COMMUTATIVE_OPS or (op == '+' and q.type != 'String')
            if is_comm and a1 is not None and a2 is not None and a1 > a2:
                a1, a2 = a2, a1
            return (op, a1, a2, q.type)
        return None

    for q in block:
        key = make_key(q)
        if key is not None and q.result and _is_local_var(q.result):
            if key in expr_map:
                existing = expr_map[key]
                if existing != q.result:
                    q.op, q.arg1, q.arg2 = '=', existing, None
                    stats.cse += 1
                    changed = True
                kill_var(q.result)
                continue

        if q.op in (
            '=', 'minus', '!', '~', 'cast', '=[]', '.', 'new', 'newarray',
            'instanceof', 'catch', 'lambda', 'methodref', 'call'
        ) or q.op in _ARITH_BIT_OPS or q.op in _RELOPS:
            if q.result:
                kill_var(q.result)

        if key is not None and q.result and _is_local_var(q.result):
            expr_map[key] = q.result
            for operand in (key[1], key[2], q.result):
                if operand and _is_local_var(operand):
                    deps.setdefault(operand, set()).add(key)

    return changed


def _fold_and_simplify_block(block: List[Quad], stats: OptimizationStats) -> Tuple[List[Quad], bool]:
    """Aplica plegado de constantes, simplificación algebraica y reducción de fuerza."""
    out: List[Quad] = []
    changed = False

    for q in block:
        op = q.op

        # 1. Operaciones unarias sobre constantes
        if op in ('minus', '!', '~') and q.arg2 is None:
            is_lit, val, lit_t = _parse_literal(q.arg1)
            if is_lit:
                if op == 'minus' and isinstance(val, (int, float)) and not isinstance(val, bool):
                    q.op, q.arg1, q.arg2 = '=', _format_literal(-val, q.type or lit_t), None
                    stats.constant_folding += 1
                    changed = True
                elif op == '!' and isinstance(val, bool):
                    q.op, q.arg1, q.arg2 = '=', _format_literal(not val, 'boolean'), None
                    stats.constant_folding += 1
                    changed = True
                elif op == '~' and isinstance(val, int) and not isinstance(val, bool):
                    q.op, q.arg1, q.arg2 = '=', _format_literal(~val, q.type or lit_t), None
                    stats.constant_folding += 1
                    changed = True
            out.append(q)
            continue

        # 2. Saltos condicionales con constantes
        if op in ('if', 'ifFalse'):
            is_lit, val, _ = _parse_literal(q.arg1)
            if is_lit and isinstance(val, bool):
                cond = val if op == 'if' else (not val)
                stats.constant_folding += 1
                changed = True
                if cond:
                    q.op, q.arg1, q.arg2 = 'goto', None, None
                    out.append(q)
                continue

        if op.startswith('if') and op[2:] in _RELOPS:
            rel = op[2:]
            lit1, v1, _ = _parse_literal(q.arg1)
            lit2, v2, _ = _parse_literal(q.arg2)
            if lit1 and lit2:
                ok, cond = _eval_binary(rel, v1, v2, 'boolean')
                if ok and isinstance(cond, bool):
                    stats.constant_folding += 1
                    changed = True
                    if cond:
                        q.op, q.arg1, q.arg2 = 'goto', None, None
                        out.append(q)
                    continue

        # 3. Operaciones binarias (Plegado + Algebraica + Reducción de fuerza)
        if op in _ARITH_BIT_OPS or op in _RELOPS:
            lit1, v1, t1 = _parse_literal(q.arg1)
            lit2, v2, t2 = _parse_literal(q.arg2)
            eff_type = q.type or t1 or t2

            # 3a. Plegado si ambos son literales
            if lit1 and lit2:
                ok, res = _eval_binary(op, v1, v2, eff_type)
                if ok:
                    res_type = 'boolean' if op in _RELOPS else ('String' if isinstance(res, str) else eff_type)
                    q.op, q.arg1, q.arg2 = '=', _format_literal(res, res_type), None
                    stats.constant_folding += 1
                    changed = True
                    out.append(q)
                    continue

            # 3b. Simplificación algebraica y reducción de fuerza
            is_int_op = eff_type in ('int', 'long', 'short', 'byte', 'char')
            if op == '+':
                if lit2 and v2 == 0 and not isinstance(v2, bool) and eff_type != 'String':
                    q.op, q.arg2 = '=', None
                    stats.algebraic_simplification += 1
                    changed = True
                elif lit1 and v1 == 0 and not isinstance(v1, bool) and eff_type != 'String':
                    q.op, q.arg1, q.arg2 = '=', q.arg2, None
                    stats.algebraic_simplification += 1
                    changed = True
            elif op == '-':
                if lit2 and v2 == 0 and not isinstance(v2, bool):
                    q.op, q.arg2 = '=', None
                    stats.algebraic_simplification += 1
                    changed = True
                elif q.arg1 == q.arg2 and is_int_op:
                    q.op, q.arg1, q.arg2 = '=', _format_literal(0, eff_type), None
                    stats.algebraic_simplification += 1
                    changed = True
            elif op == '*':
                if lit2 and v2 == 1 and not isinstance(v2, bool):
                    q.op, q.arg2 = '=', None
                    stats.algebraic_simplification += 1
                    changed = True
                elif lit1 and v1 == 1 and not isinstance(v1, bool):
                    q.op, q.arg1, q.arg2 = '=', q.arg2, None
                    stats.algebraic_simplification += 1
                    changed = True
                elif is_int_op and ((lit2 and v2 == 0) or (lit1 and v1 == 0)):
                    q.op, q.arg1, q.arg2 = '=', _format_literal(0, eff_type), None
                    stats.algebraic_simplification += 1
                    changed = True
                elif lit2 and v2 == 2 and not isinstance(v2, bool):
                    q.op, q.arg2 = '+', q.arg1
                    stats.strength_reduction += 1
                    changed = True
                elif lit1 and v1 == 2 and not isinstance(v1, bool):
                    q.op, q.arg1 = '+', q.arg2
                    stats.strength_reduction += 1
                    changed = True
                elif is_int_op and lit2 and isinstance(v2, int) and not isinstance(v2, bool):
                    shift = _is_power_of_two(v2)
                    if shift is not None:
                        q.op, q.arg2 = '<<', str(shift)
                        stats.strength_reduction += 1
                        changed = True
                elif is_int_op and lit1 and isinstance(v1, int) and not isinstance(v1, bool):
                    shift = _is_power_of_two(v1)
                    if shift is not None:
                        q.op, q.arg1, q.arg2 = '<<', q.arg2, str(shift)
                        stats.strength_reduction += 1
                        changed = True
            elif op == '/':
                if lit2 and v2 == 1 and not isinstance(v2, bool):
                    q.op, q.arg2 = '=', None
                    stats.algebraic_simplification += 1
                    changed = True

        out.append(q)
    return out, changed


def _optimize_block(block: List[Quad], stats: OptimizationStats) -> List[Quad]:
    """Ejecuta pasadas iterativas sobre un bloque básico hasta converger."""
    cur = block
    for _ in range(8):
        c1 = _propagate_block(cur, stats)
        c2 = _cse_block(cur, stats)
        cur, c3 = _fold_and_simplify_block(cur, stats)
        if not (c1 or c2 or c3):
            break
    return cur


def _quad_reads_and_def(q: Quad) -> Tuple[Set[str], Optional[str]]:
    """Devuelve (variables_leidas, variable_local_definida) de un cuádruplo."""
    op = q.op
    reads: Set[str] = set()
    defined: Optional[str] = None

    def add_read(tok: Optional[str]) -> None:
        if tok and _is_local_var(tok):
            reads.add(tok)

    if op in ('=', 'minus', '!', '~', 'param', 'return', 'if', 'ifFalse', 'throw', 'lock', 'unlock'):
        add_read(q.arg1)
    elif op in ('cast', 'instanceof', '.'):
        add_read(q.arg1)
    elif op in _ARITH_BIT_OPS or op in _RELOPS or op == '=[]' or (op.startswith('if') and op[2:] in _RELOPS):
        add_read(q.arg1)
        add_read(q.arg2)
    elif op == '[]=':
        add_read(q.arg1)
        add_read(q.arg2)
        add_read(q.result)
    elif op == '.=':
        add_read(q.arg1)
        add_read(q.result)
    elif op == 'newarray':
        if q.arg2:
            for sz in q.arg2.split(', '):
                add_read(sz)
    elif op == 'call':
        # Receptor de llamada de instancia: obj.metodo
        if q.arg1 and '.' in q.arg1:
            recv = q.arg1.rpartition('.')[0]
            add_read(recv)
    elif op == 'methodref':
        add_read(q.arg1)

    if op in (
        '=', 'minus', '!', '~', 'cast', '=[]', '.', 'new', 'newarray',
        'instanceof', 'catch', 'lambda', 'methodref', 'call'
    ) or op in _ARITH_BIT_OPS or op in _RELOPS:
        if q.result and _is_local_var(q.result):
            defined = q.result

    return reads, defined


def _is_pure_removable(q: Quad) -> bool:
    """Indica si el cuádruplo puede eliminarse de forma segura si su resultado no se lee."""
    op = q.op
    if not (q.result and _is_local_var(q.result)):
        return False
    if op in ('=', 'minus', '!', '~', 'cast', 'instanceof'):
        return True
    if op in _ARITH_BIT_OPS or op in _RELOPS:
        # Conservar / y % con divisor variable o cero para no alterar ArithmeticException
        if op in ('/', '%'):
            is_lit, v2, _ = _parse_literal(q.arg2)
            return is_lit and v2 != 0 and v2 != 0.0
        return True
    return False


def _dead_code_elimination(body: List[Quad], stats: OptimizationStats) -> List[Quad]:
    """Elimina asignaciones muertas mediante análisis global de variables vivas."""
    cur = list(body)
    for _ in range(6):
        blocks = _split_basic_blocks(cur)
        if not blocks:
            break

        label_to_block: Dict[str, int] = {}
        for idx, b in enumerate(blocks):
            if b and b[0].op == 'label' and b[0].result:
                label_to_block[b[0].result] = idx

        # Rastrear manejadores try activos por bloque para no eliminar variables leídas en catch/finally
        active_handlers: List[Set[str]] = []
        try_stack: List[List[str]] = []
        for b in blocks:
            for q in b:
                if q.op == 'try_begin' and q.arg1:
                    lbls = [part.split(' -> ')[1].strip() for part in q.arg1.split(', ') if ' -> ' in part]
                    try_stack.append(lbls)
                elif q.op == 'try_end' and try_stack:
                    try_stack.pop()
            active_handlers.append({lbl for frame in try_stack for lbl in frame})

        # Construir sucesores de cada bloque básico
        succs: List[List[int]] = [[] for _ in blocks]
        for idx, b in enumerate(blocks):
            last = b[-1]
            if last.op == 'goto':
                if last.result in label_to_block:
                    succs[idx].append(label_to_block[last.result])
            elif last.op in ('if', 'ifFalse') or last.op.startswith('if'):
                if last.result in label_to_block:
                    succs[idx].append(label_to_block[last.result])
                if idx + 1 < len(blocks):
                    succs[idx].append(idx + 1)
            elif last.op not in ('return', 'throw'):
                if idx + 1 < len(blocks):
                    succs[idx].append(idx + 1)

            for h_lbl in active_handlers[idx]:
                if h_lbl in label_to_block and label_to_block[h_lbl] not in succs[idx]:
                    succs[idx].append(label_to_block[h_lbl])

        # Calcular use[b] y def[b] por bloque básico
        block_use: List[Set[str]] = []
        block_def: List[Set[str]] = []
        for b in blocks:
            u: Set[str] = set()
            d: Set[str] = set()
            for q in b:
                reads, defined = _quad_reads_and_def(q)
                for r in reads:
                    if r not in d:
                        u.add(r)
                if defined:
                    d.add(defined)
            block_use.append(u)
            block_def.append(d)

        # Iterar ecuaciones de liveness hasta punto fijo
        live_in: List[Set[str]] = [set() for _ in blocks]
        live_out: List[Set[str]] = [set() for _ in blocks]
        changed_liveness = True
        while changed_liveness:
            changed_liveness = False
            for idx in range(len(blocks) - 1, -1, -1):
                new_out: Set[str] = set()
                for s in succs[idx]:
                    new_out |= live_in[s]
                new_in = block_use[idx] | (new_out - block_def[idx])
                if new_out != live_out[idx] or new_in != live_in[idx]:
                    live_out[idx] = new_out
                    live_in[idx] = new_in
                    changed_liveness = True

        # Barrido hacia atrás dentro de cada bloque para eliminar definiciones muertas
        new_body: List[Quad] = []
        removed_any = False
        for idx, b in enumerate(blocks):
            live = set(live_out[idx])
            kept_rev: List[Quad] = []
            for q in reversed(b):
                reads, defined = _quad_reads_and_def(q)
                if defined and defined not in live and _is_pure_removable(q):
                    stats.dead_code += 1
                    removed_any = True
                    continue
                if defined:
                    live.discard(defined)
                live |= reads
                kept_rev.append(q)
            new_body.extend(reversed(kept_rev))

        cur = new_body
        if not removed_any:
            break

    return cur


def _cleanup_control_flow(body: List[Quad], stats: OptimizationStats) -> List[Quad]:
    """Elimina código inalcanzable tras saltos incondicionales y limpia saltos/etiquetas redundantes."""
    # 1. Eliminar código inalcanzable después de goto, return o throw
    reachable: List[Quad] = []
    dead = False
    for q in body:
        if q.op in ('label', 'try_begin', 'try_end', 'catch'):
            dead = False
        if dead:
            stats.unreachable_code += 1
            continue
        reachable.append(q)
        if q.op in ('goto', 'return', 'throw'):
            dead = True

    # 2. Quitar saltos a la etiqueta inmediatamente siguiente
    no_fallthrough_jumps: List[Quad] = []
    for idx, q in enumerate(reachable):
        if q.op == 'goto' and idx + 1 < len(reachable):
            nxt = reachable[idx + 1]
            if nxt.op == 'label' and nxt.result == q.result:
                stats.unreachable_code += 1
                continue
        no_fallthrough_jumps.append(q)

    # 3. Eliminar etiquetas no referenciadas por ningún salto ni try_begin
    used_labels: Set[str] = set()
    for q in no_fallthrough_jumps:
        if q.op in ('goto', 'if', 'ifFalse') or q.op.startswith('if'):
            if q.result:
                used_labels.add(q.result)
        elif q.op == 'try_begin' and q.arg1:
            for part in q.arg1.split(', '):
                if ' -> ' in part:
                    used_labels.add(part.split(' -> ')[1].strip())

    cleaned: List[Quad] = []
    for q in no_fallthrough_jumps:
        if q.op == 'label' and q.result not in used_labels:
            stats.unreachable_code += 1
            continue
        cleaned.append(q)

    return cleaned


def optimize_intermediate(ci: IntermediateCode) -> OptimizationResult:
    """Punto de entrada principal de la fase de optimización."""
    stats = OptimizationStats(quads_before=len(ci.quads))
    opt_ci = _clone_ic(ci)

    new_quads: List[Quad] = []
    for header, body, footer in _split_functions(opt_ci.quads):
        if header is None:
            new_quads.extend(body)
            continue

        blocks = _split_basic_blocks(body)
        opt_body = []
        for block in blocks:
            opt_body.extend(_optimize_block(block, stats))

        opt_body = _cleanup_control_flow(opt_body, stats)
        opt_body = _dead_code_elimination(opt_body, stats)
        opt_body = _cleanup_control_flow(opt_body, stats)

        new_quads.append(header)
        new_quads.extend(opt_body)
        if footer is not None:
            new_quads.append(footer)

    opt_ci.quads = new_quads

    # Actualizar listas de temporales y etiquetas vigentes
    used_labels = [q.result for q in opt_ci.quads if q.op == 'label' and q.result]
    used_tokens = set()
    for q in opt_ci.quads:
        for tok in (q.arg1, q.arg2, q.result):
            if tok:
                used_tokens.add(tok)
    opt_ci.labels = used_labels
    opt_ci.temporaries = [t for t in opt_ci.temporaries if t in used_tokens]

    stats.quads_after = len(opt_ci.quads)
    return OptimizationResult(original=ci, optimized=opt_ci, stats=stats)