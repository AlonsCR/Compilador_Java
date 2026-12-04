from .tokens import Token, TokenType as TT, KEYWORDS, SEPARATORS, SYMBOLS

EOF_CHAR = '\0'
DIGITS = '0123456789'
HEX = DIGITS + 'abcdefABCDEF'
SIMPLE_ESCAPES = 'btnfrs"\'\\'
SMART_QUOTES = {'“': '"', '”': '"', '‘': "'", '’': "'"}


class Lexer:
    def __init__(self, source, diagnostics):
        self.src = source.replace('\r\n', '\n').replace('\r', '\n')
        self.n = len(self.src)
        self.i = 0
        self.line = 1
        self.col = 1
        self.diag = diagnostics
        self.tokens = []

    def error(self, message, line, col, suggestion=None):
        self.diag.add('léxico', 'error', message, line, col, suggestion)

    def peek(self, k=0):
        j = self.i + k
        return self.src[j] if j < self.n else EOF_CHAR

    def advance(self, k=1):
        for _ in range(k):
            if self.i >= self.n:
                return
            if self.src[self.i] == '\n':
                self.line += 1
                self.col = 1
            else:
                self.col += 1
            self.i += 1

    def take(self, valid):
        start = self.i
        while self.i < self.n and self.peek() in valid:
            self.advance()
        return self.src[start:self.i]

    def add(self, type_, value, line, col):
        self.tokens.append(Token(type_, value, line, col))

    def tokenize(self):
        while self.i < self.n:
            c = self.peek()
            if c in ' \t\n\f\v':
                self.advance()
                continue
            if c == '/' and self.peek(1) == '/':
                while self.i < self.n and self.peek() != '\n':
                    self.advance()
                continue
            if c == '/' and self.peek(1) == '*':
                self.block_comment()
                continue
            line, col = self.line, self.col
            if c.isalpha() or c in '_$':
                self.identifier(line, col)
            elif c.isdigit() or (c == '.' and self.peek(1).isdigit()):
                self.number(line, col)
            elif c == '"':
                self.string(line, col)
            elif c == "'":
                self.char(line, col)
            else:
                self.symbol(line, col)
        self.add(TT.EOF, '', self.line, self.col)
        return self.tokens

    def block_comment(self):
        line, col = self.line, self.col
        self.advance(2)
        while self.i < self.n and not (self.peek() == '*' and self.peek(1) == '/'):
            self.advance()
        if self.i >= self.n:
            self.error("Comentario de bloque sin cerrar: falta '*/'", line, col, '*/')
        else:
            self.advance(2)

    def identifier(self, line, col):
        start = self.i
        while self.i < self.n and (self.peek().isalnum() or self.peek() in '_$'):
            self.advance()
        word = self.src[start:self.i]
        if word in KEYWORDS:
            self.add(TT.KEYWORD, word, line, col)
        elif word in ('true', 'false'):
            self.add(TT.BOOLEAN, word, line, col)
        elif word == 'null':
            self.add(TT.NULL, word, line, col)
        else:
            self.add(TT.IDENTIFIER, word, line, col)

    def number(self, line, col):
        start = self.i
        kind = TT.INT
        radix = 10
        c = self.peek()
        if c == '0' and self.peek(1) in 'xX':
            self.advance(2)
            radix = 16
            if not self.take(HEX + '_').replace('_', ''):
                self.error("Literal hexadecimal sin dígitos", line, col)
        elif c == '0' and self.peek(1) in 'bB':
            self.advance(2)
            radix = 2
            if not self.take('01_').replace('_', ''):
                self.error("Literal binario sin dígitos", line, col)
        else:
            self.take(DIGITS + '_')
            nxt = self.peek(1)
            if self.peek() == '.' and nxt != '.' and not (nxt.isalpha() or nxt in '_$'):
                kind = TT.DOUBLE
                self.advance()
                self.take(DIGITS + '_')
            elif self.peek() == '.' and nxt in 'eEfFdD' and not self.peek(2).isalpha():
                kind = TT.DOUBLE
                self.advance()
            if self.peek() in 'eE':
                kind = TT.DOUBLE
                self.advance()
                if self.peek() in '+-':
                    self.advance()
                if not self.take(DIGITS + '_'):
                    self.error("Exponente sin dígitos en literal numérico", line, col)
        suffix = self.peek()
        if suffix in 'lL':
            if kind == TT.INT:
                kind = TT.LONG
            else:
                self.error("El sufijo 'L' no es válido en un número con decimales", line, col)
            self.advance()
        elif suffix in 'fF' and radix == 10:
            kind = TT.FLOAT
            self.advance()
        elif suffix in 'dD' and radix == 10:
            kind = TT.DOUBLE
            self.advance()
        if self.peek().isalnum() or self.peek() in '_$':
            while self.i < self.n and (self.peek().isalnum() or self.peek() in '_$'):
                self.advance()
            text = self.src[start:self.i]
            self.error(f"Número mal formado: '{text}'. Un identificador no puede empezar con dígito", line, col)
            self.add(kind, text, line, col)
            return
        text = self.src[start:self.i]
        core = text.rstrip('lLfFdD') if radix == 10 else text.rstrip('lL')
        if core.endswith('_') or '_.' in core or '._' in core or '_e' in core.lower() or 'e_' in core.lower():
            self.error(f"Guion bajo mal ubicado en el número '{text}'", line, col)
        if kind in (TT.INT, TT.LONG):
            self.check_range(text, kind, radix, line, col)
        self.add(kind, text, line, col)

    def check_range(self, text, kind, radix, line, col):
        digits = text.rstrip('lL').replace('_', '')
        value = None
        if radix == 16:
            value = int(digits[2:] or '0', 16)
        elif radix == 2:
            value = int(digits[2:] or '0', 2)
        elif len(digits) > 1 and digits[0] == '0':
            if any(d in '89' for d in digits):
                self.error(f"Dígito inválido en literal octal: '{text}'", line, col)
                return
            value = int(digits, 8)
        else:
            value = int(digits)
        limit = 2 ** 31 if kind == TT.INT else 2 ** 63
        too_big = value > limit if radix == 10 else value >= 2 * limit
        if too_big:
            type_name = 'int' if kind == TT.INT else 'long'
            hint = text + 'L' if kind == TT.INT else None
            msg = f"Literal entero fuera de rango para {type_name}: {text}"
            if hint:
                msg += ". Agrega el sufijo L si es un long"
            self.error(msg, line, col, hint)

    def escape(self):
        line, col = self.line, self.col
        self.advance()
        e = self.peek()
        if e in SIMPLE_ESCAPES and e != EOF_CHAR:
            self.advance()
            return
        if e in '01234567' and e != EOF_CHAR:
            limit = 3 if e in '0123' else 2
            count = 0
            while count < limit and self.peek() in '01234567' and self.peek() != EOF_CHAR:
                self.advance()
                count += 1
            return
        if e == 'u':
            while self.peek() == 'u':
                self.advance()
            hex_digits = ''
            while len(hex_digits) < 4 and self.peek() in HEX and self.peek() != EOF_CHAR:
                hex_digits += self.peek()
                self.advance()
            if len(hex_digits) < 4:
                self.error("Secuencia de escape Unicode inválida: se requieren 4 dígitos hexadecimales tras '\\u'", line, col)
            return
        if e in ('\n', EOF_CHAR):
            self.error("Secuencia de escape incompleta", line, col)
            return
        self.error(f"Secuencia de escape inválida: '\\{e}'", line, col)
        self.advance()

    def string(self, line, col):
        start = self.i
        if self.src.startswith('"""', self.i):
            self.text_block(line, col)
            return
        self.advance()
        closed = False
        while self.i < self.n:
            c = self.peek()
            if c == '\n':
                break
            if c == '"':
                self.advance()
                closed = True
                break
            if c == '\\':
                self.escape()
                continue
            self.advance()
        if not closed:
            self.error("Cadena sin cerrar: falta '\"' antes del fin de línea", line, col, '"')
        self.add(TT.STRING, self.src[start:self.i], line, col)

    def text_block(self, line, col):
        start = self.i
        self.advance(3)
        while self.peek() in ' \t' and self.peek() != EOF_CHAR:
            self.advance()
        if self.peek() != '\n':
            self.error("Un bloque de texto debe comenzar con salto de línea después de '\"\"\"'", line, col)
        while self.i < self.n and not self.src.startswith('"""', self.i):
            if self.peek() == '\\':
                self.escape()
            else:
                self.advance()
        if self.i >= self.n:
            self.error("Bloque de texto sin cerrar: falta '\"\"\"'", line, col, '"""')
        else:
            self.advance(3)
        self.add(TT.STRING, self.src[start:self.i], line, col)

    def char(self, line, col):
        start = self.i
        self.advance()
        c = self.peek()
        if c == "'":
            self.advance()
            self.error("Literal de carácter vacío: ''", line, col)
            self.add(TT.CHAR, self.src[start:self.i], line, col)
            return
        if c in ('\n', EOF_CHAR):
            self.error("Literal de carácter sin cerrar: falta \"'\"", line, col, "'")
            self.add(TT.CHAR, self.src[start:self.i], line, col)
            return
        if c == '\\':
            self.escape()
        else:
            self.advance()
        if self.peek() == "'":
            self.advance()
            self.add(TT.CHAR, self.src[start:self.i], line, col)
            return
        j = self.i
        while j < self.n and self.src[j] not in "'\n":
            j += 1
        if j < self.n and self.src[j] == "'":
            while self.i <= j:
                self.advance()
            text = self.src[start:self.i]
            self.error(f"Literal de carácter con más de un carácter: {text}. Para texto usa comillas dobles",
                       line, col, '"' + text[1:-1] + '"')
            self.add(TT.CHAR, text, line, col)
        else:
            self.error("Literal de carácter sin cerrar: falta \"'\"", line, col, "'")
            self.add(TT.CHAR, self.src[start:self.i], line, col)

    def symbol(self, line, col):
        for sym in SYMBOLS:
            if self.src.startswith(sym, self.i):
                if sym == '=' and self.peek(1) in '<>' and self.peek(1) != EOF_CHAR:
                    fixed = self.peek(1) + '='
                    self.error(f"Operador inválido '={self.peek(1)}'. ¿Quisiste decir '{fixed}'?", line, col, fixed)
                    self.advance(2)
                    self.add(TT.OPERATOR, fixed, line, col)
                    return
                self.advance(len(sym))
                self.add(TT.SEPARATOR if sym in SEPARATORS else TT.OPERATOR, sym, line, col)
                return
        c = self.peek()
        fix = SMART_QUOTES.get(c)
        msg = f"Carácter no válido en Java: '{c}'"
        if fix:
            msg += f". Usa la comilla recta {fix}"
        self.error(msg, line, col, fix)
        self.advance()
