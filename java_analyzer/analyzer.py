import sys
from dataclasses import dataclass, field
from typing import List, Optional

from .diagnostics import Diagnostics, Diagnostic, PHASES
from .lexer import Lexer
from .parser import Parser
from .semantic import SemanticAnalyzer, Symbol
from .nodes import Node
from .tokens import Token, TokenType
from .intermediate import IntermediateCode, generate_intermediate
from .assembler import AssemblyResult, generate_assembly

sys.setrecursionlimit(max(sys.getrecursionlimit(), 10000))


@dataclass
class AnalysisResult:
    tokens: List[Token]
    ast: Optional[Node]
    symbols: List[Symbol]
    diagnostics: List[Diagnostic] = field(default_factory=list)
    intermediate: Optional[IntermediateCode] = None
    assembly: Optional[AssemblyResult] = None

    @property
    def errors(self):
        return [d for d in self.diagnostics if d.severity == 'error']

    @property
    def warnings(self):
        return [d for d in self.diagnostics if d.severity == 'advertencia']

    @property
    def ok(self):
        return not self.errors

    def by_phase(self, phase):
        return [d for d in self.diagnostics if d.phase == phase]

    def summary(self):
        return {p: {'errores': sum(1 for d in self.by_phase(p) if d.severity == 'error'),
                    'advertencias': sum(1 for d in self.by_phase(p) if d.severity == 'advertencia')}
                for p in PHASES}

    def to_dict(self):
        return {
            'ok': self.ok,
            'summary': self.summary(),
            'diagnostics': [d.to_dict() for d in self.diagnostics],
            'tokens': [t.to_dict() for t in self.tokens if t.type != TokenType.EOF],
            'symbols': [s.to_dict() for s in self.symbols],
            'ast': self.ast.to_dict() if self.ast is not None else None,
            'intermediate': self.intermediate.to_dict() if self.intermediate is not None else None,
            'assembly': self.assembly.to_dict() if self.assembly is not None else None,
        }


def tokenize(source):
    diagnostics = Diagnostics()
    tokens = Lexer(source, diagnostics).tokenize()
    return tokens, diagnostics.sorted()


def analyze(source):
    diagnostics = Diagnostics()
    tokens = Lexer(source, diagnostics).tokenize()
    ast = Parser(tokens, diagnostics).parse()
    symbols = SemanticAnalyzer(diagnostics).analyze(ast)
    result = AnalysisResult(tokens, ast, symbols, diagnostics.sorted())
    if result.ok:
        result.intermediate = generate_intermediate(ast)
        result.assembly = generate_assembly(result.intermediate)
    return result