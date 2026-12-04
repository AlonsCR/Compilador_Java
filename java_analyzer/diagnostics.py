from dataclasses import dataclass, asdict
from typing import Optional

PHASES = ('léxico', 'sintáctico', 'semántico')


@dataclass
class Diagnostic:
    phase: str
    severity: str
    message: str
    line: int
    column: int
    suggestion: Optional[str] = None

    def to_dict(self):
        return asdict(self)

    def __str__(self):
        return f"[{self.phase}] {self.severity} {self.line}:{self.column} {self.message}"


class Diagnostics:
    def __init__(self):
        self.items = []
        self._seen = set()

    def add(self, phase, severity, message, line, column, suggestion=None):
        key = (phase, severity, message, line, column)
        if key in self._seen:
            return
        self._seen.add(key)
        self.items.append(Diagnostic(phase, severity, message, line, column, suggestion))

    def sorted(self):
        return sorted(self.items, key=lambda d: (d.line, d.column, PHASES.index(d.phase)))
