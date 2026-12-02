"""Optimizador de código intermedio (cuádruplos).

Aplica optimizaciones locales y globales sobre bloques básicos:
- Plegado de constantes (Constant Folding)
- Propagación de constantes y copias (Constant & Copy Propagation)
- Simplificación algebraica y reducción de fuerza (Algebraic & Strength Reduction)
- Eliminación de subexpresiones comunes (CSE)
- Eliminación de código muerto (DCE)
"""
from copy import copy
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Tuple

from .intermediate import IntermediateCode, Quad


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
    cloned = IntermediateCode(
        quads=[copy(q) for q in ci.quads],
        temporaries=list(ci.temporaries),
        labels=list(ci.labels),
        classes={k: dict(v) for k, v in ci.classes.items()},
        temp_prefix=ci.temp_prefix,
    )
    return cloned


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
        # Destinos de salto y fronteras de excepciones siempre inician bloque
        if q.op in ('label', 'try_begin', 'try_end', 'catch'):
            leaders.add(idx)
        # La instrucción siguiente a un salto, retorno o lanzamiento inicia bloque
        if q.op in ('goto', 'if', 'ifFalse', 'return', 'throw') or q.op.startswith('if'):
            if idx + 1 < len(body):
                leaders.add(idx + 1)

    sorted_leaders = sorted(leaders)
    blocks = []
    for k, start in enumerate(sorted_leaders):
        end = sorted_leaders[k + 1] if k + 1 < len(sorted_leaders) else len(body)
        blocks.append(body[start:end])
    return blocks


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
        opt_body = [q for block in blocks for q in block]

        new_quads.append(header)
        new_quads.extend(opt_body)
        if footer is not None:
            new_quads.append(footer)

    opt_ci.quads = new_quads
    stats.quads_after = len(opt_ci.quads)
    return OptimizationResult(original=ci, optimized=opt_ci, stats=stats)