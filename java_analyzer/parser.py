from .tokens import Token, TokenType as TT
from .nodes import Node
from .spelling import suggest
from .javalib import KNOWN_TYPES

PRIMITIVES = frozenset({'byte', 'short', 'int', 'long', 'float', 'double', 'char', 'boolean'})
MODIFIERS = frozenset({'public', 'private', 'protected', 'static', 'final', 'abstract', 'native',
                       'synchronized', 'transient', 'volatile', 'strictfp', 'default'})
ACCESS = frozenset({'public', 'private', 'protected'})
ASSIGN_OPS = frozenset({'=', '+=', '-=', '*=', '/=', '%=', '&=', '|=', '^=', '<<=', '>>=', '>>>='})
LITERALS = {TT.INT: 'int', TT.LONG: 'long', TT.FLOAT: 'float', TT.DOUBLE: 'double', TT.CHAR: 'char',
            TT.STRING: 'String', TT.BOOLEAN: 'boolean', TT.NULL: 'null'}
PRECEDENCE = (('||',), ('&&',), ('|',), ('^',), ('&',), ('==', '!='),
              ('<', '>', '<=', '>=', 'instanceof'), ('<<', '>>', '>>>'), ('+', '-'), ('*', '/', '%'))
RELATIONAL = 6
STATEMENT_KEYWORDS = frozenset({'if', 'while', 'for', 'do', 'switch', 'return', 'break', 'continue',
                                'throw', 'try', 'synchronized', 'else', 'finally', 'final'})
DECL_KEYWORDS = MODIFIERS | PRIMITIVES | {'class', 'interface', 'enum', 'void'}
SYNC_KEYWORDS = frozenset({'if', 'while', 'for', 'do', 'switch', 'return', 'break', 'continue',
                           'throw', 'try', 'final'}) | PRIMITIVES
SYMBOL_TYPES = (TT.KEYWORD, TT.OPERATOR, TT.SEPARATOR)
CAST_FOLLOW = frozenset({'(', '!', '~', 'this', 'super', 'new'})
STATEMENT_EXPRS = frozenset({'Assign', 'MethodCall', 'New', 'CtorCall'})


class ParseError(Exception):
    pass


class Parser:
    def __init__(self, tokens, diagnostics):
        self.toks = list(tokens)
        self.pos = 0
        self.diag = diagnostics
        self.silent = 0
        self.declared_types = {
            b.value for a, b in zip(self.toks, self.toks[1:])
            if a.type == TT.KEYWORD and a.value in ('class', 'interface', 'enum') and b.type == TT.IDENTIFIER
        }

    @property
    def cur(self):
        return self.toks[self.pos]

    def peek(self, k=1):
        return self.toks[min(self.pos + k, len(self.toks) - 1)]

    def prev(self):
        return self.toks[self.pos - 1] if self.pos > 0 else self.toks[0]

    @staticmethod
    def is_sym(tok, value):
        return tok.type in SYMBOL_TYPES and tok.value == value

    def at(self, *values):
        return self.cur.type in SYMBOL_TYPES and self.cur.value in values

    def at_eof(self):
        return self.cur.type == TT.EOF

    def advance(self):
        tok = self.cur
        if self.pos < len(self.toks) - 1:
            self.pos += 1
        return tok

    def accept(self, value):
        return self.advance() if self.at(value) else None

    @staticmethod
    def describe(tok):
        if tok.type == TT.EOF:
            return 'el fin del archivo'
        return f"'{tok.value}'"

    def report(self, message, line=None, column=None, suggestion=None, severity='error'):
        if self.silent:
            return
        if line is None:
            line, column = self.cur.line, self.cur.column
        self.diag.add('sintáctico', severity, message, line, column, suggestion)

    def warn(self, message, node):
        self.report(message, node.line, node.column, severity='advertencia')

    def fail(self, message, line=None, column=None, suggestion=None):
        self.report(message, line, column, suggestion)
        raise ParseError()

    def expect(self, value, context=''):
        if self.at(value):
            return self.advance()
        tok = self.cur
        msg = f"Se esperaba '{value}'{' ' + context if context else ''} pero se encontró {self.describe(tok)}"
        prev = self.prev()
        if not self.silent and value in (';', ')') and self.pos > 0 and prev.line < tok.line:
            self.report(msg, prev.line, prev.column + len(prev.value), value)
            if value == ';':
                return None
            raise ParseError()
        self.fail(msg, tok.line, tok.column, value)

    def ident(self, context):
        tok = self.cur
        if tok.type == TT.IDENTIFIER:
            return self.advance()
        if tok.type == TT.KEYWORD:
            self.fail(f"'{tok.value}' es una palabra reservada y no puede usarse como {context}")
        self.fail(f"Se esperaba {context} pero se encontró {self.describe(tok)}")

    def speculate(self, fn):
        pos, toks = self.pos, self.toks
        self.silent += 1
        try:
            return fn()
        except ParseError:
            self.pos, self.toks = pos, toks
            return None
        finally:
            self.silent -= 1

    def match_paren(self, i):
        depth = 0
        for j in range(i, len(self.toks)):
            tok = self.toks[j]
            if self.is_sym(tok, '('):
                depth += 1
            elif self.is_sym(tok, ')'):
                depth -= 1
                if depth == 0:
                    return j
            elif tok.type == TT.EOF:
                return None
        return None

    def keyword_typo(self, candidates, tok=None):
        tok = tok or self.cur
        if self.silent or tok.type != TT.IDENTIFIER:
            return None
        if tok.value in self.declared_types or tok.value in KNOWN_TYPES or len(tok.value) < 2:
            return None
        return suggest(tok.value, candidates)

    def misspelled(self, keyword):
        tok = self.cur
        if tok.value.lower() == keyword:
            msg = f"Las palabras reservadas van en minúsculas: '{tok.value}' debe escribirse '{keyword}'"
        else:
            msg = f"Palabra reservada mal escrita: '{tok.value}'. ¿Quisiste decir '{keyword}'?"
        self.report(msg, tok.line, tok.column, keyword)
        self.toks[self.pos] = Token(TT.KEYWORD, keyword, tok.line, tok.column)

    def sync_statement(self, start, force=True):
        if force and self.pos == start and not self.at_eof():
            self.advance()
        line = self.prev().line
        while not self.at_eof():
            tok = self.cur
            if self.at(';'):
                self.advance()
                return
            if self.at('}', '{'):
                return
            if tok.line > line and self.prev().line < tok.line:
                if (tok.type == TT.KEYWORD and tok.value in SYNC_KEYWORDS) or tok.type == TT.IDENTIFIER:
                    return
            self.advance()

    def sync_member(self, start):
        if self.pos == start and not self.at_eof():
            self.advance()
        depth = 0
        while not self.at_eof():
            tok = self.cur
            if self.at('{'):
                depth += 1
            elif self.at('}'):
                if depth == 0:
                    return
                depth -= 1
                if depth == 0:
                    self.advance()
                    return
            elif depth == 0 and self.at(';'):
                self.advance()
                return
            elif depth == 0 and tok.type == TT.KEYWORD and tok.value in MODIFIERS | {'class', 'interface', 'enum'}:
                return
            self.advance()

    def parse(self):
        unit = Node('CompilationUnit', self.cur, package=None, imports=[], types=[])
        self.top_typo()
        if self.at('package'):
            start = self.pos
            try:
                tok = self.advance()
                unit.package = Node('Package', tok, name=self.qualified_name())
                self.expect(';')
            except ParseError:
                self.sync_statement(start)
        while True:
            self.top_typo()
            if not self.at('import'):
                break
            start = self.pos
            try:
                unit.imports.append(self.import_decl())
            except ParseError:
                self.sync_statement(start)
        while not self.at_eof():
            start = self.pos
            try:
                self.top_typo()
                if self.accept(';'):
                    continue
                if self.at('import', 'package'):
                    self.fail(f"'{self.cur.value}' debe ir al inicio del archivo, antes de las clases")
                unit.types.append(self.type_decl())
            except ParseError:
                self.sync_member(start)
                if self.pos == start:
                    self.advance()
        return unit

    def top_typo(self):
        if self.cur.type == TT.IDENTIFIER and self.peek().type == TT.IDENTIFIER:
            kw = self.keyword_typo({'import', 'package'})
            if kw:
                self.misspelled(kw)

    def qualified_name(self):
        parts = [self.ident('un nombre').value]
        while self.at('.') and self.peek().type == TT.IDENTIFIER:
            self.advance()
            parts.append(self.advance().value)
        return '.'.join(parts)

    def import_decl(self):
        tok = self.expect('import')
        static = bool(self.accept('static'))
        parts = [self.ident('el nombre del paquete').value]
        wildcard = False
        while self.accept('.'):
            if self.accept('*'):
                wildcard = True
                break
            parts.append(self.ident('el nombre del paquete o clase').value)
        self.expect(';')
        return Node('Import', tok, name='.'.join(parts), static=static, wildcard=wildcard)

    def annotations(self):
        names = []
        while self.at('@') and not self.is_sym(self.peek(), 'interface'):
            self.advance()
            names.append(self.qualified_name().split('.')[-1])
            if self.at('('):
                end = self.match_paren(self.pos)
                if end is None:
                    self.fail("Paréntesis sin cerrar en la anotación")
                self.pos = end + 1
        return names

    def modifiers(self):
        mods, annots = [], []
        while True:
            annots += self.annotations()
            tok = self.cur
            if tok.type == TT.KEYWORD and tok.value in MODIFIERS:
                if tok.value in mods:
                    self.report(f"Modificador repetido: '{tok.value}'", tok.line, tok.column)
                mods.append(tok.value)
                self.advance()
                continue
            if tok.type == TT.IDENTIFIER and self.decl_typo():
                continue
            break
        access = [m for m in mods if m in ACCESS]
        if len(access) > 1:
            self.report(f"Modificadores de acceso incompatibles: {', '.join(access)}")
        if 'abstract' in mods and ('final' in mods or 'private' in mods):
            other = 'final' if 'final' in mods else 'private'
            self.report(f"Combinación de modificadores inválida: 'abstract' y '{other}'")
        return mods, annots

    def decl_typo(self):
        kw = self.keyword_typo(DECL_KEYWORDS)
        if not kw:
            return False
        n1, n2 = self.peek(1), self.peek(2)
        if kw in ('class', 'interface', 'enum'):
            ok = n1.type == TT.IDENTIFIER and (self.is_sym(n2, '{') or self.is_sym(n2, '<')
                                               or (n2.type == TT.KEYWORD and n2.value in ('extends', 'implements'))
                                               or (n2.type == TT.IDENTIFIER and suggest(n2.value, ('extends', 'implements'))))
        elif kw in MODIFIERS:
            ok = n1.type == TT.KEYWORD or (n1.type == TT.IDENTIFIER and (
                n2.type == TT.IDENTIFIER or any(self.is_sym(n2, s) for s in ('(', '<', '['))))
        else:
            ok = n1.type == TT.IDENTIFIER and any(self.is_sym(n2, s) for s in ('(', '=', ';', ',', '['))
        if ok:
            self.misspelled(kw)
        return ok

    def type_decl(self):
        mods, annots = self.modifiers()
        if self.at('class'):
            return self.class_decl(mods, annots)
        if self.at('interface'):
            return self.interface_decl(mods, annots)
        if self.at('enum'):
            return self.enum_decl(mods, annots)
        if self.at('}'):
            self.fail("Llave '}' sobrante: no corresponde a ninguna llave abierta")
        self.fail(f"Se esperaba 'class', 'interface' o 'enum' pero se encontró {self.describe(self.cur)}")

    def clause_typo(self):
        if self.cur.type == TT.IDENTIFIER and self.peek().type == TT.IDENTIFIER:
            kw = self.keyword_typo({'extends', 'implements'})
            if kw:
                self.misspelled(kw)

    def class_decl(self, mods, annots):
        tok = self.expect('class')
        name = self.ident('nombre de la clase')
        tparams = self.type_params()
        ext, impl = None, []
        self.clause_typo()
        if self.accept('extends'):
            ext = self.parse_type()
            if self.at(','):
                self.fail("Una clase solo puede extender una clase; para interfaces usa 'implements'")
        self.clause_typo()
        if self.accept('implements'):
            impl = self.type_list()
        if self.at('extends'):
            self.fail("'extends' debe ir antes de 'implements'")
        members = self.class_body(name.value)
        return Node('ClassDecl', name, name=name.value, decl_kind='class', modifiers=mods,
                    annotations=annots, type_params=tparams, extends=ext, implements=impl,
                    members=members, constants=[])

    def interface_decl(self, mods, annots):
        self.expect('interface')
        name = self.ident('nombre de la interfaz')
        tparams = self.type_params()
        self.clause_typo()
        parents = self.type_list() if self.accept('extends') else []
        if self.at('implements'):
            self.fail("Una interfaz no puede usar 'implements'; usa 'extends'")
        members = self.class_body(name.value)
        return Node('ClassDecl', name, name=name.value, decl_kind='interface', modifiers=mods,
                    annotations=annots, type_params=tparams, extends=None, implements=parents,
                    members=members, constants=[])

    def enum_decl(self, mods, annots):
        self.expect('enum')
        name = self.ident('nombre del enum')
        self.clause_typo()
        impl = self.type_list() if self.accept('implements') else []
        open_ = self.expect('{')
        constants = []
        while self.cur.type == TT.IDENTIFIER:
            ctok = self.advance()
            args = self.arguments() if self.at('(') else []
            body = self.class_body(ctok.value) if self.at('{') else None
            constants.append(Node('EnumConstant', ctok, name=ctok.value, args=args, body=body))
            if not self.accept(','):
                break
        members = []
        if self.accept(';'):
            while not self.at('}') and not self.at_eof():
                start = self.pos
                try:
                    m = self.member(name.value)
                    if m is not None:
                        members.append(m)
                except ParseError:
                    self.sync_member(start)
        elif not self.at('}'):
            self.fail(f"Se esperaba ',', ';' o '}}' en el enum pero se encontró {self.describe(self.cur)}")
        if not self.accept('}'):
            self.report(f"Falta '}}' para cerrar el enum '{name.value}' abierto en la línea {open_.line}")
        return Node('ClassDecl', name, name=name.value, decl_kind='enum', modifiers=mods,
                    annotations=annots, type_params=[], extends=None, implements=impl,
                    members=members, constants=constants)

    def type_list(self):
        types = [self.parse_type()]
        while self.accept(','):
            types.append(self.parse_type())
        return types

    def type_params(self):
        if not self.at('<'):
            return []
        self.advance()
        names = []
        while True:
            names.append(self.ident('parámetro de tipo').value)
            if self.accept('extends'):
                self.parse_type()
                while self.accept('&'):
                    self.parse_type()
            if not self.accept(','):
                break
        if not self.close_angle():
            self.fail("Se esperaba '>' para cerrar los parámetros de tipo")
        return names

    def class_body(self, class_name):
        open_ = self.expect('{', 'para abrir el cuerpo de la clase')
        members = []
        while not self.at('}') and not self.at_eof():
            start = self.pos
            try:
                m = self.member(class_name)
                if m is not None:
                    members.append(m)
            except ParseError:
                self.sync_member(start)
        if not self.accept('}'):
            self.report(f"Falta '}}' para cerrar '{class_name}' (abierta en la línea {open_.line})")
        return members

    def member(self, class_name):
        if self.accept(';'):
            return None
        if self.at('{'):
            tok = self.cur
            return Node('Initializer', tok, static=False, body=self.block())
        if self.at('static') and self.is_sym(self.peek(), '{'):
            tok = self.advance()
            return Node('Initializer', tok, static=True, body=self.block())
        start_tok = self.cur
        mods, annots = self.modifiers()
        if self.at('class'):
            return self.class_decl(mods, annots)
        if self.at('interface'):
            return self.interface_decl(mods, annots)
        if self.at('enum'):
            return self.enum_decl(mods, annots)
        tparams = self.type_params()
        tok = self.cur
        if tok.type == TT.IDENTIFIER and self.is_sym(self.peek(), '('):
            self.advance()
            return self.method_rest(mods, annots, tparams, None, tok)
        if self.at('}'):
            self.fail("Declaración incompleta antes de '}'")
        typ = self.parse_type(allow_void=True)
        name = self.ident('nombre del atributo o método')
        if self.at('('):
            return self.method_rest(mods, annots, tparams, typ, name)
        if typ.name == 'void':
            self.report("Un atributo no puede ser de tipo 'void'", typ.line, typ.column)
        variables = self.declarators(typ, name)
        self.expect(';')
        return Node('FieldDecl', start_tok, modifiers=mods, annotations=annots, type=typ, vars=variables)

    def method_rest(self, mods, annots, tparams, ret, name):
        params = self.params()
        while self.at('[') and ret is not None:
            self.advance()
            self.expect(']')
            ret.dims += 1
        if self.cur.type == TT.IDENTIFIER and self.peek().type == TT.IDENTIFIER and self.keyword_typo({'throws'}):
            self.misspelled('throws')
        if self.at('throw'):
            self.report("En la declaración de un método se escribe 'throws', no 'throw'", suggestion='throws')
            self.advance()
            self.type_list()
        throws = self.type_list() if self.accept('throws') else []
        body = None
        if self.at('{'):
            body = self.block()
        elif not self.accept(';'):
            self.fail(f"Se esperaba '{{' o ';' después de la declaración de '{name.value}' "
                      f"pero se encontró {self.describe(self.cur)}")
        kind = 'ConstructorDecl' if ret is None else 'MethodDecl'
        return Node(kind, name, name=name.value, modifiers=mods, annotations=annots, type_params=tparams,
                    return_type=ret, params=params, throws=throws, body=body)

    def params(self):
        self.expect('(')
        params = []
        if not self.at(')'):
            while True:
                self.annotations()
                final = bool(self.accept('final'))
                typ = self.parse_type()
                varargs = bool(self.accept('...'))
                name = self.ident('nombre del parámetro')
                while self.at('['):
                    self.advance()
                    self.expect(']')
                    typ.dims += 1
                params.append(Node('Param', name, name=name.value, type=typ, final=final, varargs=varargs))
                if not self.accept(','):
                    break
        self.expect(')', 'para cerrar los parámetros')
        return params

    def declarators(self, typ, first):
        variables = []
        name = first
        while True:
            dims = 0
            while self.at('['):
                self.advance()
                self.expect(']')
                dims += 1
            init = None
            if self.accept('='):
                init = self.var_init()
            elif self.at('=='):
                self.report("Para inicializar se usa '=', no '=='", suggestion='=')
                self.advance()
                init = self.var_init()
            variables.append(Node('VarDeclarator', name, name=name.value, dims=dims, init=init, recovered=False))
            if not self.accept(','):
                break
            name = self.ident('nombre de variable')
        return variables

    def var_init(self):
        return self.array_init() if self.at('{') else self.expression()

    def array_init(self):
        tok = self.expect('{')
        elements = []
        while not self.at('}'):
            elements.append(self.var_init())
            if not self.accept(','):
                break
        self.expect('}', 'para cerrar el inicializador del arreglo')
        return Node('ArrayInit', tok, elements=elements)

    def parse_type(self, allow_void=False):
        tok = self.cur
        args = []
        if tok.type == TT.KEYWORD and (tok.value in PRIMITIVES or (allow_void and tok.value == 'void')):
            self.advance()
            name = tok.value
        elif tok.type == TT.KEYWORD and tok.value == 'void':
            self.fail("'void' solo puede usarse como tipo de retorno de un método")
        elif tok.type == TT.IDENTIFIER:
            self.advance()
            parts = [tok.value]
            if self.at('<'):
                args = self.type_args()
            while self.at('.') and self.peek().type == TT.IDENTIFIER:
                self.advance()
                parts.append(self.advance().value)
                if self.at('<'):
                    args = self.type_args()
            name = '.'.join(parts)
        else:
            self.fail(f"Se esperaba un tipo pero se encontró {self.describe(tok)}")
        typ = Node('Type', tok, name=name, args=args, dims=0)
        while self.at('[') and self.is_sym(self.peek(), ']'):
            self.advance()
            self.advance()
            typ.dims += 1
        return typ

    def type_args(self):
        self.expect('<')
        args = []
        if self.close_angle():
            return args
        while True:
            if self.at('?'):
                q = self.advance()
                if self.accept('extends') or self.accept('super'):
                    self.parse_type()
                args.append(Node('Type', q, name='?', args=[], dims=0))
            else:
                args.append(self.parse_type())
            if not self.accept(','):
                break
        if not self.close_angle():
            self.fail(f"Se esperaba '>' para cerrar el tipo genérico pero se encontró {self.describe(self.cur)}")
        return args

    def close_angle(self):
        tok = self.cur
        if tok.type == TT.OPERATOR and tok.value.startswith('>'):
            if tok.value == '>':
                self.advance()
            else:
                rest = Token(TT.OPERATOR, tok.value[1:], tok.line, tok.column + 1)
                self.toks = self.toks[:self.pos] + [rest] + self.toks[self.pos + 1:]
            return True
        return False

    def block(self):
        open_ = self.expect('{')
        statements = []
        while not self.at('}') and not self.at_eof():
            tok = self.cur
            if tok.type == TT.KEYWORD and tok.value in ACCESS:
                break
            start = self.pos
            try:
                statements.append(self.statement())
            except ParseError:
                self.sync_statement(start)
        if not self.accept('}'):
            self.report(f"Falta '}}' para cerrar el bloque abierto en la línea {open_.line}")
        return Node('Block', open_, statements=statements)

    def statement(self):
        if self.cur.type == TT.IDENTIFIER:
            self.statement_typo()
        tok = self.cur
        if self.at('{'):
            return self.block()
        if self.at(';'):
            self.advance()
            return Node('Empty', tok)
        if tok.type == TT.KEYWORD:
            handler = getattr(self, 'stmt_' + tok.value, None)
            if handler and not (tok.value == 'synchronized' and not self.is_sym(self.peek(), '(')):
                return handler()
            v = tok.value
            if v == 'else':
                self.fail("'else' sin un 'if' correspondiente")
            if v in ('case', 'default'):
                self.fail(f"'{v}' solo puede usarse dentro de un switch")
            if v in ('catch', 'finally'):
                self.fail(f"'{v}' sin un 'try' correspondiente")
            if v in ('class', 'interface', 'enum') or (v in ('abstract', 'final') and self.is_sym(self.peek(), 'class')):
                mods = []
                while self.at('abstract', 'final'):
                    mods.append(self.advance().value)
                decl = self.interface_decl(mods, []) if self.at('interface') else (
                    self.enum_decl(mods, []) if self.at('enum') else self.class_decl(mods, []))
                return Node('LocalClass', tok, decl=decl)
            if v in ('public', 'private', 'protected', 'static'):
                self.fail(f"El modificador '{v}' no se permite en variables locales")
            if v in ('goto', 'const'):
                self.fail(f"'{v}' es una palabra reservada de Java que no tiene uso")
            if v in ('extends', 'implements', 'throws', 'import', 'package'):
                self.fail(f"'{v}' no puede aparecer dentro de un método")
        if tok.type == TT.IDENTIFIER and self.is_sym(self.peek(), ':'):
            self.advance()
            self.advance()
            return Node('Labeled', tok, label=tok.value, body=self.statement())
        decl = self.local_var_decl()
        if decl is not None:
            return decl
        expr = self.expression()
        if expr.kind not in STATEMENT_EXPRS and not (expr.kind == 'Unary' and expr.op in ('++', '--')):
            self.report("Esta expresión no es una sentencia válida: su resultado no se usa", expr.line, expr.column)
        self.expect(';')
        return Node('ExprStmt', tok, expr=expr)

    def statement_typo(self):
        tok, n1 = self.cur, self.peek()
        if (n1.type == TT.OPERATOR and n1.value in ASSIGN_OPS | {'++', '--'}) or self.is_sym(n1, '.') or self.is_sym(n1, '['):
            return
        kw = self.keyword_typo(STATEMENT_KEYWORDS)
        if not kw:
            return
        ok = False
        if kw in ('if', 'while', 'for', 'switch', 'synchronized'):
            end = self.match_paren(self.pos + 1) if self.is_sym(n1, '(') else None
            if end is not None:
                after = self.toks[end + 1] if end + 1 < len(self.toks) else self.toks[-1]
                ok = not (self.is_sym(after, ';') or self.is_sym(after, '.') or after.type == TT.EOF)
        elif kw in ('else', 'try', 'do', 'finally'):
            ok = self.is_sym(n1, '{') or (kw == 'else' and self.is_sym(n1, 'if'))
        elif kw in ('return', 'throw'):
            ok = tok.value[:1].islower() and (
                n1.type in LITERALS or n1.type == TT.IDENTIFIER
                or (n1.type == TT.KEYWORD and n1.value in ('new', 'this', 'super'))
                or any(self.is_sym(n1, s) for s in (';', '-', '!', '~')))
        elif kw in ('break', 'continue'):
            ok = self.is_sym(n1, ';') or (n1.type == TT.IDENTIFIER and self.is_sym(self.peek(2), ';'))
        elif kw == 'final':
            ok = (n1.type == TT.KEYWORD and n1.value in PRIMITIVES) or (
                n1.type == TT.IDENTIFIER and self.peek(2).type == TT.IDENTIFIER)
        if ok:
            self.misspelled(kw)

    def var_header(self):
        tok = self.cur
        mods = []
        if self.at('final') or self.at('@'):
            while True:
                self.annotations()
                if self.accept('final'):
                    mods.append('final')
                    continue
                break
            typ = self.parse_type()
        elif tok.type == TT.KEYWORD and tok.value in PRIMITIVES:
            if self.is_sym(self.peek(), '.'):
                return None
            typ = self.parse_type()
        elif tok.type == TT.IDENTIFIER:
            pos, toks = self.pos, self.toks
            typ = self.speculate(self.parse_type)
            if typ is None or self.cur.type != TT.IDENTIFIER:
                self.pos, self.toks = pos, toks
                return None
        else:
            return None
        name = self.ident('nombre de variable')
        return mods, typ, name, tok

    def local_var_decl(self):
        header = self.var_header()
        if header is None:
            return None
        mods, typ, name, tok = header
        try:
            variables = self.declarators(typ, name)
            self.expect(';')
        except ParseError:
            self.sync_statement(self.pos, force=False)
            variables = [Node('VarDeclarator', name, name=name.value, dims=0, init=None, recovered=True)]
        return Node('LocalVarDecl', tok, modifiers=mods, type=typ, vars=variables)

    def paren_condition(self, context):
        opened = self.accept('(')
        if not opened:
            self.report(f"Se esperaba '(' después de '{context}' pero se encontró {self.describe(self.cur)}",
                        suggestion='(')
        expr = self.expression()
        if self.accept(')'):
            return expr
        if self.at('{') or (context == 'while' and self.at(';')):
            if opened:
                self.report(f"Falta ')' para cerrar la condición del '{context}'", suggestion=')')
            return expr
        self.expect(')', f"para cerrar la condición del '{context}'")
        return expr

    def stmt_if(self):
        tok = self.advance()
        cond = self.paren_condition('if')
        then = self.statement()
        if then.kind == 'Empty':
            self.warn("';' justo después del 'if': el cuerpo queda vacío", then)
        if self.cur.type == TT.IDENTIFIER and (self.is_sym(self.peek(), '{') or self.is_sym(self.peek(), 'if')):
            kw = self.keyword_typo({'else'})
            if kw:
                self.misspelled(kw)
        other = self.statement() if self.accept('else') else None
        return Node('If', tok, cond=cond, then=then, else_=other)

    def stmt_while(self):
        tok = self.advance()
        cond = self.paren_condition('while')
        body = self.statement()
        if body.kind == 'Empty':
            self.warn("';' justo después del 'while': el ciclo no tiene cuerpo", body)
        return Node('While', tok, cond=cond, body=body)

    def stmt_do(self):
        tok = self.advance()
        body = self.statement()
        if self.cur.type == TT.IDENTIFIER and self.is_sym(self.peek(), '(') and self.keyword_typo({'while'}):
            self.misspelled('while')
        self.expect('while', "después del cuerpo del 'do'")
        cond = self.paren_condition('while')
        self.expect(';')
        return Node('DoWhile', tok, cond=cond, body=body)

    def stmt_for(self):
        tok = self.advance()
        end = self.match_paren(self.pos) if self.at('(') else None
        if end is not None:
            depth, semis, commas, colon = 0, 0, 0, False
            for t in self.toks[self.pos + 1:end]:
                if t.type in SYMBOL_TYPES and t.value in ('(', '[', '{'):
                    depth += 1
                elif t.type in SYMBOL_TYPES and t.value in (')', ']', '}'):
                    depth -= 1
                elif depth == 0 and self.is_sym(t, ';'):
                    semis += 1
                elif depth == 0 and self.is_sym(t, ','):
                    commas += 1
                elif depth == 0 and self.is_sym(t, ':'):
                    colon = True
            if semis == 0 and commas >= 2 and not colon:
                self.fail("En la cabecera del for las partes se separan con ';', no con ','",
                          tok.line, tok.column, ';')
        self.expect('(', "después de 'for'")
        init = []
        if not self.at(';'):
            header = self.var_header()
            if header is not None:
                mods, typ, name, htok = header
                if self.accept(':'):
                    iterable = self.expression()
                    self.expect(')', "para cerrar la cabecera del for")
                    body = self.statement()
                    return Node('ForEach', name, modifiers=mods, type=typ, name=name.value,
                                iterable=iterable, body=body)
                variables = self.declarators(typ, name)
                init = [Node('LocalVarDecl', htok, modifiers=mods, type=typ, vars=variables)]
            else:
                init = self.expr_list()
        if self.at(','):
            self.fail("En la cabecera del for se separan las partes con ';', no con ','", suggestion=';')
        self.expect(';', "en la cabecera del for")
        cond = None if self.at(';') else self.expression()
        self.expect(';', "en la cabecera del for")
        update = [] if self.at(')') else self.expr_list()
        self.expect(')', "para cerrar la cabecera del for")
        body = self.statement()
        if body.kind == 'Empty':
            self.warn("';' justo después del 'for': el ciclo no tiene cuerpo", body)
        return Node('For', tok, init=init, cond=cond, update=update, body=body)

    def expr_list(self):
        items = [self.expression()]
        while self.accept(','):
            items.append(self.expression())
        return items

    def stmt_switch(self):
        tok = self.advance()
        selector = self.paren_condition('switch')
        open_ = self.expect('{', 'para abrir el switch')
        cases = []
        while not self.at('}') and not self.at_eof():
            start = self.pos
            try:
                cases.append(self.switch_case())
            except ParseError:
                self.sync_statement(start)
        if not self.accept('}'):
            self.report(f"Falta '}}' para cerrar el switch abierto en la línea {open_.line}")
        return Node('Switch', tok, selector=selector, cases=cases)

    def case_typo(self):
        if self.cur.type != TT.IDENTIFIER:
            return False
        kw = self.keyword_typo({'case', 'default'})
        n1, n2 = self.peek(1), self.peek(2)
        ok = False
        if kw == 'case':
            ok = (n1.type in LITERALS or n1.type == TT.IDENTIFIER or self.is_sym(n1, '-')) and any(
                self.is_sym(n2, s) for s in (':', '->', ',')) or self.is_sym(n1, '-')
        elif kw == 'default':
            ok = self.is_sym(n1, ':') or self.is_sym(n1, '->')
        if ok:
            self.misspelled(kw)
        return ok

    def switch_case(self):
        self.case_typo()
        tok = self.cur
        if self.accept('case'):
            labels = [self.ternary()]
            while self.accept(','):
                labels.append(self.ternary())
            default = False
        elif self.accept('default'):
            labels, default = [], True
        else:
            self.fail(f"Se esperaba 'case' o 'default' dentro del switch pero se encontró {self.describe(tok)}")
        if self.accept('->'):
            if self.at('{'):
                body = [self.block()]
            elif self.at('throw'):
                body = [self.statement()]
            else:
                etok = self.cur
                expr = self.expression()
                self.expect(';')
                body = [Node('ExprStmt', etok, expr=expr)]
            return Node('Case', tok, labels=labels, default=default, body=body, arrow=True)
        self.expect(':', f"después de '{tok.value}'")
        body = []
        while not self.at('case', 'default', '}') and not self.at_eof():
            if self.case_typo():
                break
            start = self.pos
            try:
                body.append(self.statement())
            except ParseError:
                self.sync_statement(start)
        return Node('Case', tok, labels=labels, default=default, body=body, arrow=False)

    def stmt_return(self):
        tok = self.advance()
        expr = None if self.at(';') else self.expression()
        self.expect(';')
        return Node('Return', tok, expr=expr)

    def stmt_break(self):
        tok = self.advance()
        label = self.advance().value if self.cur.type == TT.IDENTIFIER else None
        self.expect(';')
        return Node('Break', tok, label=label)

    def stmt_continue(self):
        tok = self.advance()
        label = self.advance().value if self.cur.type == TT.IDENTIFIER else None
        self.expect(';')
        return Node('Continue', tok, label=label)

    def stmt_throw(self):
        tok = self.advance()
        expr = self.expression()
        self.expect(';')
        return Node('Throw', tok, expr=expr)

    def stmt_assert(self):
        tok = self.advance()
        cond = self.expression()
        message = self.expression() if self.accept(':') else None
        self.expect(';')
        return Node('Assert', tok, cond=cond, message=message)

    def stmt_synchronized(self):
        tok = self.advance()
        lock = self.paren_condition('synchronized')
        return Node('Synchronized', tok, lock=lock, body=self.block())

    def stmt_try(self):
        tok = self.advance()
        resources = []
        if self.accept('('):
            while not self.at(')'):
                header = self.var_header()
                if header is not None:
                    mods, typ, name, htok = header
                    self.expect('=')
                    init = self.expression()
                    var = Node('VarDeclarator', name, name=name.value, dims=0, init=init, recovered=False)
                    resources.append(Node('LocalVarDecl', htok, modifiers=mods, type=typ, vars=[var]))
                else:
                    etok = self.cur
                    resources.append(Node('ExprStmt', etok, expr=self.expression()))
                if not self.accept(';'):
                    break
            self.expect(')', 'para cerrar los recursos del try')
        body = self.block()
        catches = []
        while True:
            if self.cur.type == TT.IDENTIFIER:
                kw = self.keyword_typo({'catch', 'finally'})
                if (kw == 'catch' and self.is_sym(self.peek(), '(')) or (kw == 'finally' and self.is_sym(self.peek(), '{')):
                    self.misspelled(kw)
            if not self.at('catch'):
                break
            ctok = self.advance()
            self.expect('(', "después de 'catch'")
            self.accept('final')
            types = [self.parse_type()]
            while self.accept('|'):
                types.append(self.parse_type())
            name = self.ident('nombre de la excepción')
            self.expect(')')
            catches.append(Node('Catch', name, types=types, name=name.value, body=self.block(), catch_line=ctok.line))
        final = self.block() if self.accept('finally') else None
        if not catches and final is None and not resources:
            self.report("'try' debe ir acompañado de al menos un 'catch' o un 'finally'", tok.line, tok.column)
        return Node('Try', tok, resources=resources, body=body, catches=catches, finally_=final)

    def expression(self):
        lam = self.try_lambda()
        if lam is not None:
            return lam
        left = self.ternary()
        tok = self.cur
        if tok.type == TT.OPERATOR and tok.value in ASSIGN_OPS:
            self.advance()
            if left.kind not in ('Name', 'FieldAccess', 'ArrayAccess'):
                self.report("El lado izquierdo de una asignación debe ser una variable", left.line, left.column)
            value = self.array_init() if self.at('{') else self.expression()
            return Node('Assign', tok, op=tok.value, target=left, value=value)
        return left

    def ternary(self):
        cond = self.binary(0)
        if self.at('?'):
            tok = self.advance()
            then = self.expression()
            self.expect(':', 'en el operador ternario')
            other = self.try_lambda() or self.ternary()
            return Node('Conditional', tok, cond=cond, then=then, else_=other)
        return cond

    def binary(self, level):
        if level == len(PRECEDENCE):
            return self.unary()
        left = self.binary(level + 1)
        ops = PRECEDENCE[level]
        while True:
            tok = self.cur
            if level == RELATIONAL and tok.type == TT.IDENTIFIER and self.peek().type == TT.IDENTIFIER \
                    and self.keyword_typo({'instanceof'}):
                self.misspelled('instanceof')
                tok = self.cur
            if tok.type in (TT.OPERATOR, TT.KEYWORD) and tok.value in ops:
                self.advance()
                if tok.value == 'instanceof':
                    typ = self.parse_type()
                    binding = self.advance().value if self.cur.type == TT.IDENTIFIER else None
                    left = Node('InstanceOf', tok, expr=left, type=typ, binding=binding)
                    continue
                right = self.binary(level + 1)
                left = Node('Binary', tok, op=tok.value, left=left, right=right)
                continue
            return left

    def unary(self):
        tok = self.cur
        if tok.type == TT.OPERATOR and tok.value in ('+', '-', '!', '~', '++', '--'):
            self.advance()
            return Node('Unary', tok, op=tok.value, operand=self.unary(), prefix=True)
        if self.at('('):
            cast = self.try_cast()
            if cast is not None:
                return cast
        return self.postfix(self.primary())

    def try_cast(self):
        start = self.cur
        n1 = self.peek()
        if n1.type == TT.KEYWORD and n1.value in PRIMITIVES:
            pos, toks = self.pos, self.toks
            self.advance()
            typ = self.parse_type()
            if not self.at(')'):
                self.pos, self.toks = pos, toks
                return None
            self.advance()
            return Node('Cast', start, type=typ, expr=self.unary())
        if n1.type != TT.IDENTIFIER:
            return None

        def attempt():
            self.advance()
            typ = self.parse_type()
            self.expect(')')
            nxt = self.cur
            if nxt.type in LITERALS or nxt.type == TT.IDENTIFIER or (nxt.type in SYMBOL_TYPES and nxt.value in CAST_FOLLOW):
                return typ
            raise ParseError()

        typ = self.speculate(attempt)
        if typ is None:
            return None
        return Node('Cast', start, type=typ, expr=self.unary())

    def postfix(self, expr):
        while True:
            if self.at('.'):
                self.advance()
                if self.at('class'):
                    tok = self.advance()
                    expr = Node('ClassLit', tok, target=expr)
                    continue
                if self.at('this'):
                    tok = self.advance()
                    expr = Node('This', tok, qualifier=expr)
                    continue
                if self.at('<'):
                    self.type_args()
                name = self.ident('nombre de atributo o método')
                if self.at('('):
                    expr = Node('MethodCall', name, target=expr, name=name.value, args=self.arguments())
                else:
                    expr = Node('FieldAccess', name, target=expr, name=name.value)
            elif self.at('['):
                tok = self.advance()
                index = self.expression()
                self.expect(']', 'para cerrar el índice')
                expr = Node('ArrayAccess', tok, array=expr, index=index)
            elif self.at('++', '--'):
                tok = self.advance()
                expr = Node('Unary', tok, op=tok.value, operand=expr, prefix=False)
            elif self.at('::'):
                tok = self.advance()
                name = self.advance().value if self.cur.type == TT.IDENTIFIER or self.at('new') else None
                if name is None:
                    self.fail("Se esperaba un nombre de método después de '::'")
                expr = Node('MethodRef', tok, target=expr, name=name)
            else:
                return expr

    def primary(self):
        tok = self.cur
        if tok.type in LITERALS:
            self.advance()
            return Node('Literal', tok, lit_type=LITERALS[tok.type], value=tok.value)
        if self.at('('):
            self.advance()
            expr = self.expression()
            self.expect(')', 'para cerrar el paréntesis')
            return Node('Paren', tok, expr=expr)
        if self.at('this'):
            self.advance()
            if self.at('('):
                return Node('CtorCall', tok, which='this', args=self.arguments())
            return Node('This', tok, qualifier=None)
        if self.at('super'):
            self.advance()
            if self.at('('):
                return Node('CtorCall', tok, which='super', args=self.arguments())
            return Node('Super', tok)
        if self.at('new'):
            return self.creator()
        if tok.type == TT.KEYWORD and (tok.value in PRIMITIVES or tok.value == 'void'):
            self.advance()
            if self.at('.') and self.is_sym(self.peek(), 'class'):
                self.advance()
                self.advance()
                return Node('ClassLit', tok, target=None)
            self.fail(f"No se esperaba el tipo '{tok.value}' en una expresión")
        if tok.type == TT.IDENTIFIER:
            n2 = self.peek(2)
            if self.peek().type == TT.IDENTIFIER and any(self.is_sym(n2, s) for s in ('(', '[', '<')) \
                    and self.keyword_typo({'new'}):
                self.misspelled('new')
                return self.creator()
            self.advance()
            if self.at('('):
                return Node('MethodCall', tok, target=None, name=tok.value, args=self.arguments())
            return Node('Name', tok, name=tok.value)
        if tok.type == TT.EOF:
            self.fail("Expresión incompleta: se llegó al fin del archivo")
        self.fail(f"Expresión inválida: no se esperaba {self.describe(tok)}")

    def creator(self):
        tok = self.expect('new')
        c = self.cur
        if c.type == TT.KEYWORD and c.value in PRIMITIVES:
            self.advance()
            typ = Node('Type', c, name=c.value, args=[], dims=0)
            if not self.at('['):
                self.fail(f"No se puede usar 'new' con el tipo primitivo '{c.value}'; los primitivos no son clases")
        elif c.type == TT.IDENTIFIER:
            self.advance()
            parts, args = [c.value], []
            if self.at('<'):
                args = self.type_args()
            while self.at('.') and self.peek().type == TT.IDENTIFIER:
                self.advance()
                parts.append(self.advance().value)
                if self.at('<'):
                    args = self.type_args()
            typ = Node('Type', c, name='.'.join(parts), args=args, dims=0)
        else:
            self.fail(f"Se esperaba un tipo después de 'new' pero se encontró {self.describe(c)}")
        if self.at('['):
            sizes, dims = [], 0
            while self.at('['):
                self.advance()
                if self.accept(']'):
                    dims += 1
                    continue
                if dims > len(sizes):
                    self.fail("Las dimensiones con tamaño deben ir antes de las dimensiones vacías")
                sizes.append(self.expression())
                self.expect(']')
                dims += 1
            init = self.array_init() if self.at('{') else None
            if not sizes and init is None:
                self.report("Falta el tamaño del arreglo o un inicializador {...}", tok.line, tok.column)
            if sizes and init is not None:
                self.report("Un arreglo no puede tener tamaño e inicializador a la vez", tok.line, tok.column)
            return Node('NewArray', tok, type=typ, sizes=sizes, dims=dims, init=init)
        if self.at('('):
            args = self.arguments()
            body = self.class_body(typ.name) if self.at('{') else None
            return Node('New', tok, type=typ, args=args, body=body)
        self.fail(f"Se esperaba '(' o '[' después de 'new {typ.name}'")

    def arguments(self):
        self.expect('(')
        args = []
        if not self.at(')'):
            while True:
                args.append(self.expression())
                if not self.accept(','):
                    break
        self.expect(')', 'para cerrar la lista de argumentos')
        return args

    def try_lambda(self):
        tok = self.cur
        if tok.type == TT.IDENTIFIER and self.is_sym(self.peek(), '->'):
            self.advance()
            self.advance()
            param = Node('Param', tok, name=tok.value, type=None, final=False, varargs=False)
            return Node('Lambda', tok, params=[param], body=self.lambda_body())
        if not self.at('('):
            return None
        end = self.match_paren(self.pos)
        if end is None or end + 1 >= len(self.toks) or not self.is_sym(self.toks[end + 1], '->'):
            return None
        self.advance()
        params = []
        if not self.at(')'):
            while True:
                if self.cur.type == TT.IDENTIFIER and (self.is_sym(self.peek(), ',') or self.is_sym(self.peek(), ')')):
                    n = self.advance()
                    params.append(Node('Param', n, name=n.value, type=None, final=False, varargs=False))
                else:
                    self.accept('final')
                    typ = self.parse_type()
                    n = self.ident('nombre del parámetro')
                    params.append(Node('Param', n, name=n.value, type=typ, final=False, varargs=False))
                if not self.accept(','):
                    break
        self.expect(')')
        self.expect('->')
        return Node('Lambda', tok, params=params, body=self.lambda_body())

    def lambda_body(self):
        return self.block() if self.at('{') else self.expression()
