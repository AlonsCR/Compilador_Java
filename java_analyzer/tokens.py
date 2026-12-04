from dataclasses import dataclass
from enum import Enum


class TokenType(str, Enum):
    KEYWORD = 'PALABRA_RESERVADA'
    IDENTIFIER = 'IDENTIFICADOR'
    INT = 'LITERAL_ENTERO'
    LONG = 'LITERAL_LONG'
    FLOAT = 'LITERAL_FLOAT'
    DOUBLE = 'LITERAL_DOUBLE'
    CHAR = 'LITERAL_CARACTER'
    STRING = 'LITERAL_CADENA'
    BOOLEAN = 'LITERAL_BOOLEANO'
    NULL = 'LITERAL_NULO'
    OPERATOR = 'OPERADOR'
    SEPARATOR = 'SEPARADOR'
    EOF = 'FIN_DE_ARCHIVO'


@dataclass
class Token:
    type: TokenType
    value: str
    line: int
    column: int

    def to_dict(self):
        return {'type': self.type.value, 'value': self.value, 'line': self.line, 'column': self.column}


KEYWORDS = frozenset({
    'abstract', 'assert', 'boolean', 'break', 'byte', 'case', 'catch', 'char', 'class', 'const',
    'continue', 'default', 'do', 'double', 'else', 'enum', 'extends', 'final', 'finally', 'float',
    'for', 'goto', 'if', 'implements', 'import', 'instanceof', 'int', 'interface', 'long', 'native',
    'new', 'package', 'private', 'protected', 'public', 'return', 'short', 'static', 'strictfp',
    'super', 'switch', 'synchronized', 'this', 'throw', 'throws', 'transient', 'try', 'void',
    'volatile', 'while',
})

SEPARATORS = frozenset({'(', ')', '{', '}', '[', ']', ';', ',', '.', '...', '@', '::'})

OPERATORS = frozenset({
    '=', '>', '<', '!', '~', '?', ':', '->', '==', '>=', '<=', '!=', '&&', '||', '++', '--',
    '+', '-', '*', '/', '&', '|', '^', '%', '<<', '>>', '>>>', '+=', '-=', '*=', '/=', '&=',
    '|=', '^=', '%=', '<<=', '>>=', '>>>=',
})

SYMBOLS = sorted(SEPARATORS | OPERATORS, key=len, reverse=True)
