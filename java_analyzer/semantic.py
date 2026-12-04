from .nodes import Node
from .spelling import suggest
from . import javalib as J

PRIMS = frozenset({'byte', 'short', 'int', 'long', 'float', 'double', 'char', 'boolean'})
NUMERIC = frozenset({'byte', 'short', 'char', 'int', 'long', 'float', 'double'})
INTEGRAL = frozenset({'byte', 'short', 'char', 'int', 'long'})
WIDEN = {
    'byte': {'short', 'int', 'long', 'float', 'double'},
    'short': {'int', 'long', 'float', 'double'},
    'char': {'int', 'long', 'float', 'double'},
    'int': {'long', 'float', 'double'},
    'long': {'float', 'double'},
    'float': {'double'},
}
BOX = {'int': 'Integer', 'double': 'Double', 'float': 'Float', 'long': 'Long', 'short': 'Short',
       'byte': 'Byte', 'char': 'Character', 'boolean': 'Boolean'}
UNBOX = {v: k for k, v in BOX.items()}
RANK = {'byte': 1, 'short': 2, 'char': 2, 'int': 3, 'long': 4, 'float': 5, 'double': 6}
INT_RANGE = {'byte': (-128, 127), 'short': (-32768, 32767), 'char': (0, 65535), 'int': (-2 ** 31, 2 ** 31 - 1)}
PARSERS = {'int': 'Integer.parseInt', 'double': 'Double.parseDouble', 'long': 'Long.parseLong',
           'float': 'Float.parseFloat', 'boolean': 'Boolean.parseBoolean'}
ITERABLES = frozenset({'Iterable', 'Collection', 'List', 'ArrayList', 'LinkedList', 'Set', 'HashSet',
                       'TreeSet', 'LinkedHashSet', 'Queue', 'Deque', 'ArrayDeque', 'PriorityQueue',
                       'Stack', 'Vector'})
MAPS = frozenset({'Map', 'HashMap', 'TreeMap', 'LinkedHashMap'})
ENUM_METHODS = {'ordinal': 'int', 'name': 'String', 'toString': 'String', 'compareTo': 'int',
                'equals': 'boolean', 'hashCode': 'int'}
CONTROL_WORDS = frozenset({'if', 'while', 'for', 'switch', 'return', 'do', 'try', 'catch', 'throw',
                           'new', 'else', 'break', 'continue', 'synchronized'})
VALUE_WORDS = frozenset({'true', 'false', 'null', 'this', 'super'})
CATEGORY = {'class': 'clase', 'interface': 'interfaz', 'enum': 'enum'}
ESCAPES = {'b': 8, 't': 9, 'n': 10, 'f': 12, 'r': 13, 's': 32, '"': 34, "'": 39, '\\': 92}


def split_generic(t):
    if '<' not in t:
        return t, []
    base = t[:t.index('<')]
    inner = t[t.index('<') + 1:t.rindex('>')]
    args, depth, cur = [], 0, ''
    for ch in inner:
        if ch == '<':
            depth += 1
        elif ch == '>':
            depth -= 1
        if ch == ',' and depth == 0:
            args.append(cur)
            cur = ''
        else:
            cur += ch
    if cur:
        args.append(cur)
    return base, args


def is_array(t):
    return t.endswith('[]')


def base_of(t):
    return t if is_array(t) else split_generic(t)[0]


def int_literal(text):
    t = text.replace('_', '').rstrip('lL')
    try:
        if t[:2].lower() == '0x':
            return int(t[2:], 16)
        if t[:2].lower() == '0b':
            return int(t[2:], 2)
        if len(t) > 1 and t[0] == '0':
            return int(t, 8)
        return int(t)
    except ValueError:
        return None


def char_literal(text):
    inner = text[1:-1]
    if not inner:
        return None
    if inner[0] != '\\':
        return ord(inner[0])
    rest = inner[1:]
    if rest[:1] in ESCAPES:
        return ESCAPES[rest[0]]
    if rest.startswith('u'):
        try:
            return int(rest.lstrip('u')[:4], 16)
        except ValueError:
            return None
    try:
        return int(rest, 8)
    except ValueError:
        return None


class Symbol:
    def __init__(self, name, category, type_, node, scope, modifiers=(), static=False, final=False,
                 initialized=True):
        self.name = name
        self.category = category
        self.type = type_
        self.line = node.line
        self.column = node.column
        self.scope = scope
        self.modifiers = list(modifiers)
        self.static = static
        self.final = final
        self.initialized = initialized
        self.used = False

    def to_dict(self):
        return {'name': self.name, 'category': self.category, 'type': self.type, 'scope': self.scope,
                'line': self.line, 'column': self.column, 'modifiers': self.modifiers}


class MethodInfo:
    def __init__(self, name, ret, params, node, owner, static=False, abstract=False, varargs=False, ctor=False):
        self.name = name
        self.ret = ret
        self.params = params
        self.node = node
        self.owner = owner
        self.static = static
        self.abstract = abstract
        self.varargs = varargs
        self.ctor = ctor

    def signature(self):
        return f"{self.name}({', '.join(self.params)})"

    def accepts(self, n):
        k = len(self.params)
        return n == k or (self.varargs and n >= k - 1)

    def pairs(self, args):
        if not self.varargs:
            return list(zip(self.params, args))
        fixed, last = self.params[:-1], self.params[-1]
        out = list(zip(fixed, args))
        rest = args[len(fixed):]
        if len(rest) == 1 and (is_array(rest[0]) or rest[0] in ('null', '?')):
            out.append((last, rest[0]))
        else:
            out += [(last[:-2], a) for a in rest]
        return out


class ClassInfo:
    def __init__(self, name, node, kind, outer=None):
        self.name = name
        self.node = node
        self.kind = kind
        self.outer = outer
        self.superclass = None
        self.interfaces = []
        self.fields = {}
        self.methods = {}
        self.ctors = []
        mods = getattr(node, 'modifiers', [])
        self.abstract = 'abstract' in mods or kind == 'interface'
        self.final = 'final' in mods
        self.static = 'static' in mods
        self.outer_scopes = []
        self.type_params = set(getattr(node, 'type_params', []))


class SemanticAnalyzer:
    def __init__(self, diagnostics):
        self.diag = diagnostics
        self.classes = {}
        self.imports = {}
        self.wildcards = set()
        self.table = []
        self.method_info = {}
        self.scopes = []
        self.outer_scopes = []
        self.locals = []
        self.cls = None
        self.method = None
        self.static = False
        self.loops = 0
        self.switches = 0
        self.lambdas = 0
        self.type_vars = set()
        self.anon_count = 0
        self.saved = []

    def error(self, message, node, suggestion=None):
        self.diag.add('semántico', 'error', message, node.line, node.column, suggestion)

    def warn(self, message, node, suggestion=None):
        self.diag.add('semántico', 'advertencia', message, node.line, node.column, suggestion)

    def missing(self, message, name, candidates, node):
        sug = suggest(name, candidates)
        if sug:
            message += f". ¿Quisiste decir '{sug}'?"
        self.error(message, node, sug)

    def analyze(self, unit):
        for imp in unit.imports:
            self.check_import(imp)
        public = [d for d in unit.types if 'public' in d.modifiers]
        if len(public) > 1:
            self.error("Solo puede haber una clase pública por archivo", public[1])
        for decl in unit.types:
            self.declare_class(decl, None)
        infos = list(self.classes.values())
        for ci in infos:
            self.resolve_supers(ci)
        self.check_cycles(infos)
        for ci in infos:
            self.collect_members(ci)
        for ci in infos:
            self.check_class_rules(ci)
        for ci in infos:
            self.analyze_class(ci)
        return self.table

    def check_import(self, imp):
        name = imp.name
        if imp.static:
            return
        if imp.wildcard:
            if name in J.PACKAGES or name == 'java.lang':
                self.wildcards.add(name)
            elif name.startswith(('java.', 'javax.')):
                self.missing(f"El paquete '{name}' no existe", name, set(J.PACKAGES) | {'java.lang'}, imp)
            else:
                self.wildcards.add(name)
            return
        pkg, _, simple = name.rpartition('.')
        if pkg in J.PACKAGES or pkg == 'java.lang':
            pool = J.PACKAGES.get(pkg, J.JAVA_LANG)
            if simple not in pool:
                sug = suggest(simple, pool)
                msg = f"La clase '{simple}' no existe en el paquete '{pkg}'"
                if sug:
                    msg += f". ¿Quisiste decir '{sug}'?"
                    self.imports[sug] = f"{pkg}.{sug}"
                self.error(msg, imp, f"{pkg}.{sug}" if sug else None)
        elif pkg.startswith(('java.', 'javax.')):
            self.missing(f"El paquete '{pkg}' no existe", pkg, set(J.PACKAGES) | {'java.lang'}, imp)
        if simple in self.imports and self.imports[simple] != name:
            self.error(f"Conflicto de importación: '{simple}' ya fue importado desde '{self.imports[simple]}'", imp)
        self.imports[simple] = name

    def external_wildcards(self):
        return any(w not in J.PACKAGES and w != 'java.lang' for w in self.wildcards)

    def declare_class(self, decl, outer):
        name = decl.name
        if name in self.classes:
            self.error(f"La clase '{name}' ya está definida", decl)
            return self.classes[name]
        ci = ClassInfo(name, decl, decl.decl_kind, outer)
        self.classes[name] = ci
        scope = outer.name if outer else 'global'
        self.table.append(Symbol(name, CATEGORY[decl.decl_kind], name, decl, scope, decl.modifiers))
        if outer is not None and outer.kind == 'interface':
            ci.static = True
        for m in decl.members:
            if m.kind == 'ClassDecl':
                self.declare_class(m, ci)
        return ci

    def resolve_supers(self, ci):
        d = ci.node
        self.type_vars = set(ci.type_params)
        if d.extends is not None:
            t = self.resolve_type(d.extends)
            b = base_of(t)
            sc = self.classes.get(b)
            if sc is not None:
                if sc.kind == 'interface':
                    self.error(f"Una clase no puede extender la interfaz '{b}'; usa 'implements'", d.extends, 'implements')
                elif sc.kind == 'enum':
                    self.error(f"No se puede extender el enum '{b}'", d.extends)
                elif sc.final:
                    self.error(f"No se puede extender la clase final '{b}'", d.extends)
                else:
                    ci.superclass = b
            elif b in J.FINAL_CLASSES:
                self.error(f"No se puede extender la clase final '{b}'", d.extends)
            elif b in J.INTERFACES:
                self.error(f"Una clase no puede extender la interfaz '{b}'; usa 'implements'", d.extends, 'implements')
            elif b != '?':
                ci.superclass = b
        for itype in d.implements:
            t = self.resolve_type(itype)
            b = base_of(t)
            sc = self.classes.get(b)
            if sc is not None and sc.kind != 'interface':
                verb = 'extends' if ci.kind == 'class' else None
                msg = f"'{b}' no es una interfaz"
                if verb:
                    msg += "; para heredar de una clase usa 'extends'"
                self.error(msg, itype, verb)
            elif sc is None and b in J.KNOWN_TYPES and b not in J.INTERFACES:
                self.error(f"'{b}' no es una interfaz", itype)
            elif b != '?':
                ci.interfaces.append(b)

    def check_cycles(self, infos):
        for ci in infos:
            seen = {ci.name}
            cur = ci.superclass
            while cur in self.classes:
                if cur in seen:
                    self.error(f"Herencia cíclica detectada en la clase '{ci.name}'", ci.node)
                    ci.superclass = None
                    break
                seen.add(cur)
                cur = self.classes[cur].superclass

    def resolve_type(self, tn):
        if tn is None:
            return '?'
        name = tn.name
        if name in PRIMS or name == 'void':
            base = name
        elif name in self.type_vars or name == 'var':
            base = '?'
        elif '.' in name:
            last = name.rsplit('.', 1)[1]
            if name in J.FULL_NAMES or last in self.classes:
                base = last
            elif name.startswith(('java.', 'javax.')):
                self.error(f"El tipo '{name}' no existe", tn)
                base = '?'
            else:
                base = last
        else:
            base = self.check_type_name(name, tn)
        if tn.args and base not in ('?',) and base not in PRIMS:
            args = []
            for a in tn.args:
                if a.name in PRIMS and a.dims == 0:
                    self.error(f"Los genéricos no aceptan tipos primitivos: usa '{BOX[a.name]}' en lugar de '{a.name}'",
                               a, BOX[a.name])
                    args.append(BOX[a.name])
                elif a.name == '?':
                    args.append('?')
                else:
                    args.append(self.resolve_type(a))
            base = f"{base}<{','.join(args)}>"
        return base + '[]' * tn.dims

    def check_type_name(self, name, node):
        if name in self.classes or name in J.JAVA_LANG or name in self.imports:
            return name
        pkg = J.PKG_OF.get(name)
        if pkg:
            if pkg in self.wildcards:
                return name
            self.error(f"El tipo '{name}' no está importado: agrega 'import {pkg}.{name};'", node,
                       f"import {pkg}.{name};")
            self.imports[name] = f"{pkg}.{name}"
            return name
        candidates = set(self.classes) | J.KNOWN_TYPES | PRIMS | {'void'} | set(self.imports)
        sug = suggest(name, candidates)
        if sug:
            self.error(f"El tipo '{name}' no existe. ¿Quisiste decir '{sug}'?", node, sug)
            return '?'
        if self.external_wildcards():
            return name
        self.error(f"No se encontró el tipo '{name}'", node)
        return '?'

    def is_type_name(self, name):
        return name in self.classes or name in J.KNOWN_TYPES or name in self.imports

    def collect_members(self, ci):
        prev_cls, prev_tv = self.cls, self.type_vars
        self.cls = ci
        self.type_vars = set(ci.type_params)
        d = ci.node
        iface = ci.kind == 'interface'
        for c in d.constants:
            if c.name in ci.fields:
                self.error(f"La constante '{c.name}' ya está definida en el enum '{ci.name}'", c)
                continue
            sym = Symbol(c.name, 'constante enum', ci.name, c, ci.name, ['public', 'static', 'final'],
                         static=True, final=True)
            ci.fields[c.name] = sym
            self.table.append(sym)
        for m in d.members:
            if m.kind == 'FieldDecl':
                t = self.resolve_type(m.type)
                static = 'static' in m.modifiers or iface
                final = 'final' in m.modifiers or iface
                for v in m.vars:
                    if v.name in ci.fields:
                        self.error(f"El atributo '{v.name}' ya está definido en '{ci.name}'", v)
                        continue
                    sym = Symbol(v.name, 'atributo', t + '[]' * v.dims, v, ci.name, m.modifiers,
                                 static=static, final=final)
                    ci.fields[v.name] = sym
                    self.table.append(sym)
                    if iface and v.init is None:
                        self.error(f"El atributo '{v.name}' de la interfaz debe inicializarse", v)
            elif m.kind in ('MethodDecl', 'ConstructorDecl'):
                self.collect_method(ci, m)
        self.cls, self.type_vars = prev_cls, prev_tv

    def collect_method(self, ci, m):
        self.type_vars = set(ci.type_params) | set(m.type_params)
        params, seen = [], set()
        for p in m.params:
            pt = self.resolve_type(p.type) + ('[]' if p.varargs else '')
            if pt == 'void':
                self.error(f"El parámetro '{p.name}' no puede ser de tipo 'void'", p)
            params.append(pt)
            if p.name in seen:
                self.error(f"Parámetro '{p.name}' repetido en '{m.name}'", p)
            seen.add(p.name)
        varargs = bool(m.params) and m.params[-1].varargs
        static = 'static' in m.modifiers
        scope = ci.name
        if m.kind == 'ConstructorDecl':
            if m.name != ci.name:
                if suggest(m.name, {ci.name}):
                    self.error(f"El constructor '{m.name}' debe llamarse exactamente como la clase '{ci.name}'",
                               m, ci.name)
                else:
                    self.error(f"Al método '{m.name}' le falta el tipo de retorno (por ejemplo 'void')", m, 'void')
                mi = MethodInfo(m.name, '?', params, m, ci, static=static, varargs=varargs, ctor=True)
                self.method_info[id(m)] = mi
                ci.methods.setdefault(m.name, []).append(mi)
                return
            if ci.kind == 'interface':
                self.error("Una interfaz no puede tener constructores", m)
            mi = MethodInfo(ci.name, None, params, m, ci, varargs=varargs, ctor=True)
            if any(c.params == params for c in ci.ctors):
                self.error(f"Constructor duplicado: {mi.signature()}", m)
            ci.ctors.append(mi)
            self.method_info[id(m)] = mi
            self.table.append(Symbol(ci.name, 'constructor', mi.signature(), m, scope, m.modifiers))
            return
        ret = self.resolve_type(m.return_type)
        mods = m.modifiers
        abstract = m.body is None and (('abstract' in mods) or (ci.kind == 'interface' and not static and 'default' not in mods))
        if m.body is None:
            if ci.kind != 'interface' and 'abstract' not in mods and 'native' not in mods:
                self.error(f"El método '{m.name}' no tiene cuerpo: agrega '{{ }}' o decláralo 'abstract'", m)
        elif 'abstract' in mods:
            self.error(f"El método abstracto '{m.name}' no puede tener cuerpo", m)
        if 'abstract' in mods and ci.kind == 'class' and not ci.abstract:
            self.error(f"La clase '{ci.name}' debe declararse 'abstract' porque tiene el método abstracto '{m.name}'", m)
        mi = MethodInfo(m.name, ret, params, m, ci, static=static, abstract=abstract, varargs=varargs)
        for other in ci.methods.get(m.name, []):
            if other.params == params:
                self.error(f"El método '{mi.signature()}' ya está definido en '{ci.name}'", m)
        ci.methods.setdefault(m.name, []).append(mi)
        self.method_info[id(m)] = mi
        self.table.append(Symbol(m.name, 'método', f"{ret} {mi.signature()}", m, scope, mods, static=static))
        if static and ret == 'void' and params == ['String[]'] and m.name != 'main' and suggest(m.name, {'main'}):
            self.warn(f"¿Quisiste declarar el método 'main'? Se escribió '{m.name}'", m, 'main')

    def supertypes(self, name):
        out, stack = [], [name]
        while stack:
            n = stack.pop()
            for s in self.direct_supers(n):
                if s != name and s not in out:
                    out.append(s)
                    stack.append(s)
        return out

    def direct_supers(self, name):
        ci = self.classes.get(name)
        if ci is not None:
            out = [ci.superclass] if ci.superclass else []
            out += ci.interfaces
            out.append('Object')
            return out
        return J.direct_supers(name)

    def is_subtype(self, a, b):
        return a == b or b in self.supertypes(a)

    def is_known(self, name):
        return name in self.classes or name in J.KNOWN_TYPES

    def own_method_names(self, t):
        ci = self.classes.get(t)
        return set(ci.methods) if ci else set(J.METHODS.get(t, {}))

    def member_names(self, base, fields=True, methods=True):
        names = set()
        for t in [base] + self.supertypes(base):
            ci = self.classes.get(t)
            if ci is not None:
                if fields:
                    names |= set(ci.fields)
                if methods:
                    names |= set(ci.methods)
            else:
                if fields:
                    names |= set(J.FIELDS.get(t, {}))
                if methods:
                    names |= set(J.METHODS.get(t, {}))
        return names

    def overrides(self, ci, mi):
        n = len(mi.params)
        for t in self.supertypes(ci.name):
            sc = self.classes.get(t)
            if sc is not None:
                if any(len(m.params) == n for m in sc.methods.get(mi.name, [])):
                    return True
            elif t in J.METHODS:
                info = J.method(t, mi.name)
                if info and info[1] <= n and (info[2] is None or n <= info[2]) and not info[3]:
                    return True
            elif not self.is_known(t):
                return True
        return False

    def implemented(self, ci, name, n):
        for t in [ci.name] + self.supertypes(ci.name):
            sc = self.classes.get(t)
            if sc is not None:
                if any(not m.abstract and len(m.params) == n for m in sc.methods.get(name, [])):
                    return True
            elif t != 'Object' and t not in J.ABSTRACT and not self.is_known(t):
                return True
        return False

    def check_class_rules(self, ci):
        for name, methods in ci.methods.items():
            for mi in methods:
                if 'Override' in (mi.node.annotations or []) and not mi.ctor and not self.overrides(ci, mi):
                    candidates = set()
                    for t in self.supertypes(ci.name):
                        candidates |= self.own_method_names(t)
                    self.missing(f"El método '{name}' tiene @Override pero no sobrescribe ningún método "
                                 f"de sus superclases o interfaces", name, candidates, mi.node)
        if ci.kind == 'interface' or ci.abstract:
            return
        pending = []
        for t in self.supertypes(ci.name):
            sc = self.classes.get(t)
            if sc is not None:
                for name, methods in sc.methods.items():
                    for m in methods:
                        if m.abstract and not self.implemented(ci, name, len(m.params)):
                            pending.append((name, len(m.params), t))
            for name, n in J.ABSTRACT.get(t, ()):
                if not self.implemented(ci, name, n):
                    pending.append((name, n, t))
        reported = set()
        for name, n, owner in pending:
            if (name, n) in reported:
                continue
            reported.add((name, n))
            mine = set(ci.methods)
            sug = suggest(name, mine)
            msg = f"La clase '{ci.name}' debe implementar el método abstracto '{name}' de '{owner}'"
            if sug:
                msg += f". ¿El método '{sug}' está mal escrito?"
            self.error(msg, ci.node, name if sug else None)

    def begin_body(self, method, static, outer_scopes=()):
        self.saved.append((self.scopes, self.outer_scopes, self.locals, self.method, self.static,
                           self.loops, self.switches, self.lambdas))
        self.scopes = [{}]
        self.outer_scopes = list(outer_scopes)
        self.locals = []
        self.method = method
        self.static = static
        self.loops = self.switches = self.lambdas = 0

    def end_body(self):
        for s in self.locals:
            if not s.used:
                self.diag.add('semántico', 'advertencia', f"La variable '{s.name}' se declara pero nunca se usa",
                              s.line, s.column)
        (self.scopes, self.outer_scopes, self.locals, self.method, self.static,
         self.loops, self.switches, self.lambdas) = self.saved.pop()

    def analyze_class(self, ci):
        prev_cls, prev_tv = self.cls, self.type_vars
        self.cls = ci
        self.type_vars = set(ci.type_params)
        d = ci.node
        for c in d.constants:
            self.begin_body(None, True, ci.outer_scopes)
            args = [self.expr(a) for a in c.args]
            if ci.ctors:
                self.pick(ci.ctors, args, c, ci.name)
            elif args:
                self.error(f"El enum '{ci.name}' no tiene un constructor que reciba {len(args)} argumento(s)", c)
            self.end_body()
        if ci.kind == 'class' and not ci.ctors:
            self.check_implicit_super(ci, d)
        for m in d.members:
            if m.kind == 'FieldDecl':
                static = 'static' in m.modifiers or ci.kind == 'interface'
                for v in m.vars:
                    if v.init is None:
                        continue
                    sym = ci.fields.get(v.name)
                    vt = sym.type if sym else self.resolve_type(m.type)
                    self.begin_body(None, static, ci.outer_scopes)
                    self.check_init(vt, v.init, v)
                    self.end_body()
            elif m.kind in ('MethodDecl', 'ConstructorDecl') and m.body is not None:
                self.analyze_method(ci, m)
            elif m.kind == 'Initializer':
                self.begin_body(None, m.static, ci.outer_scopes)
                self.block(m.body)
                self.end_body()
            elif m.kind == 'ClassDecl':
                inner = self.classes.get(m.name)
                if inner is not None and inner.node is m:
                    self.analyze_class(inner)
        self.cls, self.type_vars = prev_cls, prev_tv

    def check_implicit_super(self, ci, node):
        sc = self.classes.get(ci.superclass) if ci.superclass else None
        if sc is not None and sc.ctors and not any(c.accepts(0) for c in sc.ctors):
            self.error(f"La superclase '{sc.name}' no tiene un constructor sin parámetros; "
                       f"declara un constructor que llame a super(...)", node)

    def analyze_method(self, ci, m):
        mi = self.method_info.get(id(m))
        if mi is None:
            return
        self.begin_body(mi, mi.static and not mi.ctor, ci.outer_scopes)
        self.type_vars = set(ci.type_params) | set(m.type_params)
        for p, pt in zip(m.params, mi.params):
            self.declare(p.name, pt, p, 'parámetro', final=p.final)
        stmts = m.body.statements
        for i, s in enumerate(stmts):
            if i > 0 and s.kind == 'ExprStmt' and s.expr.kind == 'CtorCall':
                self.error(f"La llamada a {s.expr.which}(...) debe ser la primera sentencia del constructor", s)
        if mi.ctor and mi.ret is None:
            first = stmts[0] if stmts else None
            explicit = first is not None and first.kind == 'ExprStmt' and first.expr.kind == 'CtorCall'
            if not explicit:
                self.check_implicit_super(ci, m)
        completes = self.block(m.body, new_scope=False)
        if not mi.ctor and mi.ret not in ('void', '?') and completes:
            self.error(f"Falta una sentencia 'return' en el método '{m.name}', que debe devolver '{mi.ret}'", m)
        self.end_body()

    def scope_label(self):
        if self.method is None:
            return self.cls.name if self.cls else 'global'
        return f"{self.cls.name}.{self.method.name}"

    def declare(self, name, type_, node, category, final=False, initialized=True):
        for scope in self.scopes:
            if name in scope:
                self.error(f"La variable '{name}' ya está definida en este método", node)
                return scope[name]
        sym = Symbol(name, category, type_, node, self.scope_label(), ['final'] if final else [],
                     final=final, initialized=initialized)
        self.scopes[-1][name] = sym
        self.table.append(sym)
        if category == 'variable local':
            self.locals.append(sym)
        return sym

    def find_field(self, ci, name, outer=True):
        c, own = ci, True
        while c is not None:
            for t in [c.name] + [s for s in self.supertypes(c.name) if s in self.classes]:
                f = self.classes[t].fields.get(name)
                if f is not None:
                    return f, own
            if not outer:
                break
            c, own = c.outer, False
        return None

    def lookup(self, name):
        for scope in reversed(self.scopes):
            if name in scope:
                return scope[name], 'local'
        for scope in reversed(self.outer_scopes):
            if name in scope:
                return scope[name], 'outer'
        if self.cls is not None:
            found = self.find_field(self.cls, name)
            if found:
                return found[0], 'field' if found[1] else 'outerfield'
        return None

    def visible_names(self):
        names = set()
        for scope in self.scopes + self.outer_scopes:
            names |= set(scope)
        c = self.cls
        while c is not None:
            names |= self.member_names(c.name, methods=False)
            c = c.outer
        return names

    def collect_methods(self, ci, name, outer):
        out, seen, c = [], set(), ci
        while c is not None:
            for t in [c.name] + [s for s in self.supertypes(c.name) if s in self.classes]:
                if t not in seen:
                    seen.add(t)
                    out += self.classes[t].methods.get(name, [])
            if not outer or out:
                break
            c = c.outer
        return [m for m in out if not m.ctor or m.ret == '?']

    def block(self, node, new_scope=True):
        if new_scope:
            self.scopes.append({})
        completes, flagged = True, False
        for s in node.statements:
            if not completes and not flagged:
                self.error("Código inalcanzable: esta sentencia nunca se ejecuta", s)
                flagged = True
            c = self.stmt(s)
            completes = completes and c
        if new_scope:
            self.scopes.pop()
        return completes

    def stmt(self, node):
        handler = getattr(self, 's_' + node.kind, None)
        return handler(node) if handler else True

    def branch(self, node):
        if node.kind == 'LocalVarDecl':
            self.error("Aquí no se permite declarar variables; encierra la sentencia en un bloque { }", node)
        self.scopes.append({})
        c = self.stmt(node)
        self.scopes.pop()
        return c

    def s_Block(self, n):
        return self.block(n)

    def s_Empty(self, n):
        return True

    def s_LocalVarDecl(self, n):
        is_var = n.type.name == 'var' and n.type.dims == 0 and 'var' not in self.classes
        t = None if is_var else self.resolve_type(n.type)
        if t == 'void':
            self.error("Una variable no puede ser de tipo 'void'", n.type)
            t = '?'
        final = 'final' in n.modifiers
        for v in n.vars:
            if is_var:
                if v.init is None:
                    self.error("'var' requiere un valor inicial", v)
                    vt = '?'
                elif v.init.kind == 'ArrayInit':
                    self.error("'var' no puede inicializarse con un inicializador de arreglo {...}", v)
                    vt = '?'
                else:
                    vt = self.expr(v.init)
                    if vt == 'null':
                        self.error("'var' no puede inicializarse con null", v)
                        vt = '?'
                    elif vt.startswith(('class:', 'pkg:')) or vt == 'void':
                        vt = '?'
                self.declare(v.name, vt, v, 'variable local', final=final)
                continue
            vt = t + '[]' * v.dims
            if v.init is not None:
                self.check_init(vt, v.init, v)
            sym = self.declare(v.name, vt, v, 'variable local', final=final,
                               initialized=v.init is not None or v.recovered)
            if v.recovered:
                sym.used = True
        return True

    def s_ExprStmt(self, n):
        self.expr(n.expr)
        return True

    def s_If(self, n):
        self.condition(n.cond, 'if')
        a = self.branch(n.then)
        if n.else_ is None:
            return True
        b = self.branch(n.else_)
        return a or b

    def s_While(self, n):
        self.condition(n.cond, 'while')
        self.loops += 1
        self.branch(n.body)
        self.loops -= 1
        return not self.const_true(n.cond) or self.has_break(n.body)

    def s_DoWhile(self, n):
        self.loops += 1
        self.branch(n.body)
        self.loops -= 1
        self.condition(n.cond, 'do-while')
        return not self.const_true(n.cond) or self.has_break(n.body)

    def s_For(self, n):
        self.scopes.append({})
        for i in n.init:
            if i.kind == 'LocalVarDecl':
                self.stmt(i)
            else:
                self.expr(i)
        if n.cond is not None:
            self.condition(n.cond, 'for')
        for u in n.update:
            self.expr(u)
        self.loops += 1
        self.branch(n.body)
        self.loops -= 1
        self.scopes.pop()
        return (n.cond is not None and not self.const_true(n.cond)) or self.has_break(n.body)

    def s_ForEach(self, n):
        it = self.expr(n.iterable)
        elem = self.element_type(it, n.iterable)
        is_var = n.type.name == 'var' and n.type.dims == 0
        vt = elem if is_var else self.resolve_type(n.type)
        if not is_var:
            self.check_assign(vt, elem, n)
        self.scopes.append({})
        sym = self.declare(n.name, vt, n, 'variable local', final='final' in n.modifiers)
        self.loops += 1
        self.branch(n.body)
        self.loops -= 1
        if not sym.used:
            self.locals.remove(sym)
            sym.used = True
            self.warn(f"La variable '{n.name}' del for-each nunca se usa", n)
        self.scopes.pop()
        return True

    def element_type(self, t, node):
        if t == '?':
            return '?'
        if is_array(t):
            return t[:-2]
        if t.startswith('class:'):
            self.error(f"'{t[6:]}' es un tipo; el for-each necesita un arreglo o una colección", node)
            return '?'
        base, args = split_generic(t)
        if base in MAPS:
            self.error(f"Un '{base}' no se puede recorrer directamente; usa keySet(), values() o entrySet()", node)
            return '?'
        if base in ITERABLES or 'Iterable' in self.supertypes(base):
            return args[0] if args else '?'
        if base in PRIMS or base == 'String' or self.is_known(base):
            self.error(f"El for-each solo puede recorrer arreglos o colecciones, no '{t}'", node)
            return '?'
        return '?'

    def s_Switch(self, n):
        st = self.expr(n.selector)
        su = UNBOX.get(st, st)
        enum_ci = self.classes.get(st) if st in self.classes and self.classes[st].kind == 'enum' else None
        if not (su in ('char', 'byte', 'short', 'int', '?') or st == 'String' or enum_ci):
            self.error(f"switch no admite expresiones de tipo '{st}'; usa int, char, String o un enum", n.selector)
        self.switches += 1
        self.scopes.append({})
        seen, has_default = set(), False
        results = []
        for c in n.cases:
            if c.default:
                if has_default:
                    self.error("El switch tiene más de un 'default'", c)
                has_default = True
            for lab in c.labels:
                key = self.case_label(lab, st, enum_ci)
                if key is not None:
                    if key in seen:
                        self.error(f"Etiqueta 'case' duplicada: {key[1]}", lab)
                    seen.add(key)
            completes, flagged = True, False
            for s in c.body:
                if not completes and not flagged:
                    self.error("Código inalcanzable: esta sentencia nunca se ejecuta", s)
                    flagged = True
                completes = self.stmt(s) and completes
            results.append(completes)
        self.scopes.pop()
        self.switches -= 1
        if not has_default or self.has_break([s for c in n.cases for s in c.body]):
            return True
        if n.cases and n.cases[0].arrow:
            return any(results)
        return results[-1] if results else True

    def case_label(self, lab, st, enum_ci):
        if enum_ci is not None and lab.kind == 'Name':
            if lab.name not in enum_ci.fields:
                self.missing(f"'{lab.name}' no es una constante del enum '{st}'", lab.name, set(enum_ci.fields), lab)
            return ('enum', lab.name)
        lt = self.expr(lab)
        if not self.is_constant(lab):
            self.error("Las etiquetas 'case' deben ser valores constantes", lab)
        if st != '?' and lt != '?':
            target = st if st == 'String' else UNBOX.get(st, st)
            if not self.assignable(target, lt, lab):
                self.error(f"La etiqueta de tipo '{lt}' no es compatible con el switch de tipo '{st}'", lab)
        if lab.kind == 'Literal':
            return (lab.lit_type, lab.value)
        val = self.const_int(lab)
        return ('int', str(val)) if val is not None else None

    def is_constant(self, e):
        if e.kind in ('Literal', 'FieldAccess'):
            return True
        if e.kind == 'Paren':
            return self.is_constant(e.expr)
        if e.kind == 'Unary':
            return self.is_constant(e.operand)
        if e.kind == 'Binary':
            return self.is_constant(e.left) and self.is_constant(e.right)
        if e.kind == 'Name':
            found = self.lookup(e.name)
            return found is None or found[0].final
        return False

    def s_Return(self, n):
        if self.lambdas:
            if n.expr is not None:
                self.expr(n.expr)
            return False
        mi = self.method
        if mi is None:
            self.error("'return' no está permitido en un inicializador", n)
            return False
        if mi.ctor or mi.ret == 'void':
            if n.expr is not None:
                self.expr(n.expr)
                what = 'un constructor' if mi.ctor and mi.ret is None else f"el método void '{mi.name}'"
                self.error(f"No se puede devolver un valor desde {what}", n.expr)
            return False
        if n.expr is None:
            self.error(f"Falta el valor de retorno: el método '{mi.name}' debe devolver '{mi.ret}'", n)
            return False
        if n.expr.kind == 'ArrayInit':
            self.error("Un inicializador {...} no puede devolverse directamente; usa new Tipo[]{...}", n.expr)
            return False
        t = self.expr(n.expr)
        self.check_assign(mi.ret, t, n.expr)
        return False

    def s_Break(self, n):
        if n.label is None and self.loops == 0 and self.switches == 0:
            self.error("'break' fuera de un ciclo o switch", n)
        return False

    def s_Continue(self, n):
        if self.loops == 0:
            self.error("'continue' fuera de un ciclo", n)
        return False

    def s_Throw(self, n):
        t = self.expr(n.expr)
        if t not in ('?', 'null') and not self.is_throwable(t):
            self.error(f"Solo se pueden lanzar excepciones (Throwable), no '{t}'", n.expr)
        return False

    def is_throwable(self, t):
        if t.startswith('class:'):
            return False
        b = base_of(t)
        if b == 'Throwable' or 'Throwable' in self.supertypes(b):
            return True
        return not self.is_known(b) and b not in PRIMS and not is_array(b)

    def s_Try(self, n):
        self.scopes.append({})
        for r in n.resources:
            self.stmt(r)
            if r.kind == 'LocalVarDecl':
                for v in r.vars:
                    sym = self.scopes[-1].get(v.name)
                    if sym:
                        sym.used = True
        completes = self.block(n.body)
        self.scopes.pop()
        caught = []
        for k in n.catches:
            types = []
            for ty in k.types:
                tt = self.resolve_type(ty)
                if tt != '?' and not self.is_throwable(tt):
                    self.error(f"'{tt}' no es una excepción y no puede usarse en catch", ty)
                for prev in caught:
                    if tt != '?' and prev != '?' and self.is_subtype(tt, prev):
                        self.error(f"La excepción '{tt}' ya fue capturada por un catch anterior de '{prev}'", ty)
                        break
                types.append(tt)
            caught += types
            self.scopes.append({})
            self.declare(k.name, types[0] if len(types) == 1 else 'Exception', k, 'parámetro')
            completes = self.block(k.body, new_scope=False) or completes
            self.scopes.pop()
        if n.finally_ is not None and not self.block(n.finally_):
            return False
        return completes

    def s_Labeled(self, n):
        return self.stmt(n.body)

    def s_Synchronized(self, n):
        t = self.expr(n.lock)
        if t in PRIMS:
            self.error("synchronized requiere un objeto, no un tipo primitivo", n.lock)
        return self.block(n.body)

    def s_Assert(self, n):
        self.condition(n.cond, 'assert')
        if n.message is not None:
            self.expr(n.message)
        return True

    def s_LocalClass(self, n):
        ci = self.declare_class(n.decl, self.cls)
        ci.outer_scopes = self.outer_scopes + self.scopes
        self.resolve_supers(ci)
        self.collect_members(ci)
        self.check_class_rules(ci)
        self.analyze_class(ci)
        return True

    def const_true(self, e):
        while e.kind == 'Paren':
            e = e.expr
        return e.kind == 'Literal' and e.value == 'true'

    def has_break(self, node):
        if isinstance(node, list):
            return any(self.has_break(x) for x in node)
        if not isinstance(node, Node):
            return False
        if node.kind == 'Break':
            return True
        if node.kind in ('While', 'DoWhile', 'For', 'ForEach', 'Switch', 'Lambda', 'New', 'LocalClass'):
            return self.has_labeled_break(node)
        return any(self.has_break(c) for c in node.children())

    def has_labeled_break(self, node):
        if not isinstance(node, Node):
            return False
        if node.kind == 'Break' and node.label is not None:
            return True
        return any(self.has_labeled_break(c) for c in node.children())

    def condition(self, e, context):
        t = self.expr(e)
        if t not in ('boolean', 'Boolean', '?'):
            if e.kind == 'Assign' and e.op == '=':
                self.error(f"La condición del {context} es una asignación ('='). ¿Quisiste comparar con '=='?", e, '==')
            else:
                self.error(f"La condición del {context} debe ser de tipo boolean, pero es '{t}'", e)

    def check_init(self, vt, init, node):
        if init.kind == 'ArrayInit':
            if vt != '?' and not is_array(vt):
                self.error(f"Un inicializador {{...}} solo puede asignarse a un arreglo, no a '{vt}'", init)
                return
            self.check_array_init(vt, init)
            return
        self.check_assign(vt, self.expr(init), init)

    def check_array_init(self, vt, init):
        et = vt[:-2] if is_array(vt) else '?'
        for e in init.elements:
            if e.kind == 'ArrayInit':
                if et != '?' and not is_array(et):
                    self.error(f"Inicializador anidado inválido: los elementos deben ser de tipo '{et}'", e)
                else:
                    self.check_array_init(et, e)
            else:
                self.check_assign(et, self.expr(e), e)

    def check_assign(self, target, source, node):
        if self.assignable(target, source, node):
            return True
        if source == 'void':
            self.error("Esta expresión es de tipo 'void' y no produce ningún valor", node)
            return False
        if source.startswith(('class:', 'pkg:')):
            self.error(f"'{source.split(':', 1)[1]}' es un tipo, no un valor", node)
            return False
        tu, su = UNBOX.get(target, target), UNBOX.get(source, source)
        hint = None
        if node.kind == 'Literal':
            inner = node.value[1:-1]
            if target == 'char' and source == 'String' and len(inner) == 1:
                hint = f"'{inner}'"
            elif target == 'String' and source == 'char':
                hint = f'"{inner}"'
        if tu in PARSERS and source == 'String':
            hint = f"{PARSERS[tu]}(...)"
        if target in UNBOX and source in PRIMS:
            msg = f"Tipos incompatibles: '{source}' no se convierte automáticamente a '{target}'"
            if node.kind == 'Literal' and target in ('Long', 'Float', 'Double') and source in ('int', 'long', 'float', 'double'):
                hint = node.value.rstrip('lLfFdD') + {'Long': 'L', 'Float': 'f', 'Double': '.0'}[target]
                if target == 'Double' and '.' in node.value:
                    hint = node.value.rstrip('fF')
                msg += f". Prueba con {hint}"
            self.error(msg, node, hint)
            return False
        if tu in NUMERIC and su in NUMERIC:
            self.error(f"Posible pérdida de precisión: no se puede convertir de '{source}' a '{target}' "
                       f"sin un cast explícito ({target})", node, f"({target})")
        else:
            msg = f"Tipos incompatibles: no se puede convertir '{source}' a '{target}'"
            if hint:
                msg += f". Prueba con {hint}"
            self.error(msg, node, hint)
        return False

    def assignable(self, t, s, node=None):
        if t == '?' or s == '?':
            return True
        if t == 'void' or s == 'void' or s.startswith(('class:', 'pkg:')):
            return False
        if t == s:
            return True
        if s == 'null':
            return t not in PRIMS
        if t in PRIMS:
            su = UNBOX.get(base_of(s), s)
            if su not in PRIMS:
                return False
            if t == 'boolean' or su == 'boolean' or t == su:
                return t == su
            if t in WIDEN.get(su, ()):
                return True
            if su in ('int', 'char', 'short', 'byte') and t in INT_RANGE and node is not None and s in PRIMS:
                value = self.const_int(node)
                if value is not None:
                    lo, hi = INT_RANGE[t]
                    return lo <= value <= hi
            return False
        tb = base_of(t)
        if s in PRIMS:
            if tb in ('Object', 'Serializable', 'Comparable') or BOX[s] == tb:
                return True
            if tb == 'Number' and s in NUMERIC:
                return True
            if tb in UNBOX and node is not None and s == 'int' and UNBOX[tb] in ('byte', 'short', 'char'):
                value = self.const_int(node)
                lo, hi = INT_RANGE[UNBOX[tb]]
                return value is not None and lo <= value <= hi
            return False
        if tb == 'Object':
            return True
        if is_array(t) or is_array(s):
            if not (is_array(t) and is_array(s)):
                return tb in ('Object', 'Cloneable', 'Serializable') and is_array(s)
            te, se = t[:-2], s[:-2]
            if te in PRIMS or se in PRIMS:
                return te == se
            return self.assignable(te, se)
        sb = base_of(s)
        if sb == tb or self.is_subtype(sb, tb):
            return True
        if not self.is_known(sb) or not self.is_known(tb):
            return True
        return False

    def const_int(self, e):
        if e.kind == 'Literal':
            if e.lit_type == 'int':
                return int_literal(e.value)
            if e.lit_type == 'char':
                return char_literal(e.value)
            return None
        if e.kind == 'Paren':
            return self.const_int(e.expr)
        if e.kind == 'Unary' and e.op in ('-', '+', '~'):
            v = self.const_int(e.operand)
            if v is None:
                return None
            return -v if e.op == '-' else (~v if e.op == '~' else v)
        if e.kind == 'Binary' and e.op in ('+', '-', '*', '/', '%'):
            a, b = self.const_int(e.left), self.const_int(e.right)
            if a is None or b is None:
                return None
            if e.op in ('/', '%') and b == 0:
                return None
            return {'+': a + b, '-': a - b, '*': a * b,
                    '/': int(a / b) if b else None, '%': a - b * int(a / b) if b else None}[e.op]
        return None

    def expr(self, node):
        handler = getattr(self, 'e_' + node.kind, None)
        return handler(node) if handler else '?'

    def e_Literal(self, n):
        return n.lit_type

    def e_Paren(self, n):
        return self.expr(n.expr)

    def e_This(self, n):
        if n.qualifier is not None:
            return self.expr(n.qualifier).replace('class:', '')
        if self.static:
            self.error("No se puede usar 'this' en un contexto estático", n)
        return self.cls.name if self.cls else '?'

    def e_Super(self, n):
        if self.static:
            self.error("No se puede usar 'super' en un contexto estático", n)
        return (self.cls.superclass if self.cls else None) or 'Object'

    def e_Name(self, n, as_target=False):
        found = self.lookup(n.name)
        if found is not None:
            sym, where = found
            if not as_target:
                sym.used = True
                if where == 'local' and not sym.initialized:
                    self.error(f"La variable '{n.name}' podría no haber sido inicializada", n)
                    sym.initialized = True
            if where == 'field' and not sym.static and self.static:
                self.error(f"No se puede usar el atributo no estático '{n.name}' desde un contexto estático "
                           f"(por ejemplo, desde main)", n)
            return sym.type
        if n.name in self.type_vars:
            return '?'
        if self.is_type_name(n.name):
            if n.name in J.PKG_OF and n.name not in self.classes:
                self.check_type_name(n.name, n)
            return 'class:' + n.name
        if n.name in ('java', 'javax'):
            return 'pkg:' + n.name
        candidates = self.visible_names() | set(self.classes) | J.KNOWN_TYPES | VALUE_WORDS
        sug = suggest(n.name, candidates)
        if sug:
            self.error(f"'{n.name}' no está declarado. ¿Quisiste decir '{sug}'?", n, sug)
        else:
            self.error(f"La variable '{n.name}' no está declarada", n)
        return '?'

    def e_FieldAccess(self, n):
        return self.member_field(self.expr(n.target), n.name, n)

    def member_field(self, t, name, n):
        if t == '?':
            return '?'
        if t.startswith('pkg:'):
            full = f"{t[4:]}.{name}"
            if full in J.FULL_NAMES:
                return 'class:' + name
            if any(f.startswith(full + '.') for f in J.FULL_NAMES):
                return 'pkg:' + full
            self.error(f"'{full}' no existe", n)
            return '?'
        static_ref = t.startswith('class:')
        b = t[6:] if static_ref else t
        if b == 'null':
            self.error("No se puede acceder a un atributo de null", n)
            return '?'
        if is_array(b):
            if name == 'length':
                return 'int'
            self.missing(f"Los arreglos no tienen el atributo '{name}'", name, {'length'}, n)
            return '?'
        if b in PRIMS:
            self.error(f"El tipo primitivo '{b}' no tiene atributos", n)
            return '?'
        base, _ = split_generic(b)
        if base == 'String' and name == 'length':
            self.error("En String, length() es un método: agrega los paréntesis", n, 'length()')
            return 'int'
        ci = self.classes.get(base)
        if ci is not None:
            found = self.find_field(ci, name, outer=False)
            if found:
                sym = found[0]
                sym.used = True
                if static_ref and not sym.static:
                    self.error(f"El atributo '{name}' no es estático; necesitas un objeto de '{base}'", n)
                return sym.type
            nested = self.classes.get(name)
            if nested is not None and nested.outer is ci:
                return 'class:' + name
            for sup in self.supertypes(base):
                ft = J.field(sup, name)
                if ft:
                    return ft
            self.missing(f"El atributo '{name}' no existe en '{base}'", name, self.member_names(base), n)
            return '?'
        for sup in [base] + self.supertypes(base):
            ft = J.field(sup, name)
            if ft:
                return ft
        if base in J.STRICT or self.is_throwable(base) and self.is_known(base):
            methods = self.member_names(base, fields=False)
            if name in methods:
                self.error(f"'{name}' es un método de '{base}': agrega los paréntesis", n, name + '()')
            else:
                self.missing(f"'{name}' no existe en '{base}'", name, self.member_names(base), n)
        return '?'

    def e_MethodCall(self, n):
        args = [self.expr(a) for a in n.args]
        if n.target is None:
            return self.unqualified_call(n, args)
        t = self.expr(n.target)
        return self.member_method(t, n.name, args, n)

    def unqualified_call(self, n, args):
        if self.cls is None:
            return '?'
        methods = self.collect_methods(self.cls, n.name, outer=True)
        if methods:
            m = self.pick(methods, args, n, n.name)
            if m is not None and not m.static and self.static and m.owner is not None \
                    and (m.owner is self.cls or m.owner.name in self.supertypes(self.cls.name)):
                self.error(f"No se puede llamar al método no estático '{n.name}' desde un contexto estático "
                           f"(por ejemplo, desde main)", n)
            return m.ret if m is not None and m.ret is not None else '?'
        if self.cls.kind == 'enum' and n.name in ('values', 'valueOf', 'ordinal', 'name'):
            return {'values': self.cls.name + '[]', 'valueOf': self.cls.name}.get(n.name, ENUM_METHODS.get(n.name, '?'))
        for sup in self.supertypes(self.cls.name):
            info = J.method(sup, n.name)
            if info:
                return self.builtin_call(sup, [], n.name, info, args, n, False)
        if any(not self.is_known(s) for s in self.supertypes(self.cls.name)):
            return '?'
        candidates = self.member_names(self.cls.name, fields=False) | CONTROL_WORDS
        c = self.cls.outer
        while c is not None:
            candidates |= self.member_names(c.name, fields=False)
            c = c.outer
        self.missing(f"El método '{n.name}' no está definido en '{self.cls.name}'", n.name, candidates, n)
        return '?'

    def member_method(self, t, name, args, n):
        if t == '?':
            return '?'
        if t.startswith('pkg:'):
            self.error(f"'{t[4:]}' es un paquete, no una clase", n)
            return '?'
        static_ref = t.startswith('class:')
        b = t[6:] if static_ref else t
        if b == 'null':
            self.error("No se puede invocar un método sobre null", n)
            return '?'
        if is_array(b):
            if name == 'length':
                self.error("En los arreglos 'length' es un atributo, no un método: quita los paréntesis", n, 'length')
                return 'int'
            if name == 'clone':
                return b
            info = J.method('Object', name)
            if info:
                return self.builtin_call('Object', [], name, info, args, n, False)
            self.missing(f"Los arreglos no tienen el método '{name}'", name, {'length', 'clone'} | set(J.METHODS['Object']), n)
            return '?'
        if b in PRIMS:
            self.error(f"No se pueden invocar métodos sobre el tipo primitivo '{b}'", n)
            return '?'
        base, targs = split_generic(b)
        ci = self.classes.get(base)
        if ci is not None:
            methods = self.collect_methods(ci, name, outer=False)
            if methods:
                m = self.pick(methods, args, n, name)
                if m is not None and static_ref and not m.static:
                    self.error(f"El método '{name}' no es estático; necesitas un objeto de '{base}'", n)
                return m.ret if m is not None and m.ret is not None else '?'
            if ci.kind == 'enum':
                if name == 'values':
                    return base + '[]'
                if name == 'valueOf':
                    return base
                if name in ENUM_METHODS:
                    return ENUM_METHODS[name]
            for sup in self.supertypes(base):
                info = J.method(sup, name)
                if info:
                    return self.builtin_call(sup, targs, name, info, args, n, static_ref)
            if any(not self.is_known(s) for s in self.supertypes(base)):
                return '?'
            self.missing(f"El método '{name}' no existe en '{base}'", name, self.member_names(base, fields=False), n)
            return '?'
        for sup in [base] + self.supertypes(base):
            info = J.method(sup, name)
            if info:
                return self.builtin_call(base, targs, name, info, args, n, static_ref)
        if base in J.STRICT or (self.is_known(base) and self.is_throwable(base)):
            fields = self.member_names(base, methods=False)
            if name in fields:
                self.error(f"'{name}' es un atributo de '{base}', no un método: quita los paréntesis", n, name)
            else:
                self.missing(f"El método '{name}' no existe en '{base}'", name, self.member_names(base, fields=False), n)
        return '?'

    def builtin_call(self, base, targs, name, info, args, n, static_ref):
        ret, lo, hi, static = info
        k = len(args)
        if k < lo or (hi is not None and k > hi):
            if lo == hi:
                expected = str(lo)
            elif hi is None:
                expected = f"al menos {lo}"
            else:
                expected = f"entre {lo} y {hi}"
            self.error(f"El método '{name}' de '{base}' espera {expected} argumento(s) pero recibió {k}", n)
        if static_ref and not static:
            self.error(f"El método '{name}' de '{base}' no es estático: debe llamarse sobre un objeto", n)
        if name.startswith('parse') and base in ('Integer', 'Double', 'Long', 'Float', 'Boolean', 'Short', 'Byte') \
                and args and args[0] not in ('String', '?'):
            self.error(f"{base}.{name} espera un String pero recibió '{args[0]}'", n)
        if base == 'Math':
            for a, node in zip(args, n.args):
                if a != '?' and UNBOX.get(a, a) not in NUMERIC:
                    self.error(f"Math.{name} requiere argumentos numéricos, no '{a}'", node)
        return self.subst(ret, base, targs, args)

    def subst(self, ret, base, targs, args):
        if ret == 'E':
            return targs[0] if targs else '?'
        if ret == 'K':
            return targs[0] if targs else '?'
        if ret == 'V':
            return targs[1] if len(targs) > 1 else '?'
        if ret == 'SELF':
            return f"{base}<{','.join(targs)}>" if targs else base
        if ret == 'NUM':
            nums = [UNBOX.get(a, a) for a in args]
            if not nums or any(a not in NUMERIC for a in nums):
                return '?'
            return self.promote(*nums)
        return ret

    def promote(self, *types):
        best = 'int'
        for t in types:
            if RANK.get(t, 0) > RANK[best]:
                best = t
        return best

    def pick(self, methods, args, n, name):
        fit = [m for m in methods if m.accepts(len(args))]
        if not fit:
            sigs = ', '.join(m.signature() for m in methods)
            self.error(f"Número incorrecto de argumentos para '{name}': se pasaron {len(args)}. "
                       f"Firmas disponibles: {sigs}", n)
            return methods[0]
        for m in fit:
            if all(self.assignable(p, a) for p, a in m.pairs(args)):
                return m
        m = fit[0]
        for i, (p, a) in enumerate(m.pairs(args)):
            if not self.assignable(p, a):
                target = n.args[i] if i < len(n.args) else n
                self.error(f"Argumento {i + 1} de '{name}': se esperaba '{p}' pero se recibió '{a}'", target)
                break
        return m

    def e_CtorCall(self, n):
        args = [self.expr(a) for a in n.args]
        mi = self.method
        if mi is None or not mi.ctor or mi.ret is not None:
            self.error(f"{n.which}(...) solo puede usarse como primera sentencia de un constructor", n)
            return 'void'
        if n.which == 'this':
            if self.cls.ctors:
                self.pick(self.cls.ctors, args, n, self.cls.name)
        else:
            sup = self.cls.superclass
            sc = self.classes.get(sup) if sup else None
            if sc is not None:
                if sc.ctors:
                    self.pick(sc.ctors, args, n, sc.name)
                elif args:
                    self.error(f"La superclase '{sc.name}' no tiene un constructor que reciba {len(args)} argumento(s)", n)
            elif sup in J.CTORS:
                lo, hi = J.CTORS[sup]
                if not lo <= len(args) <= hi:
                    self.error(f"El constructor de '{sup}' no acepta {len(args)} argumento(s)", n)
        return 'void'

    def e_New(self, n):
        t = self.resolve_type(n.type)
        args = [self.expr(a) for a in n.args]
        if t == '?':
            if n.body is not None:
                self.anonymous('?', n)
            return '?'
        base, _ = split_generic(t)
        ci = self.classes.get(base)
        if ci is not None:
            if ci.kind == 'interface' and n.body is None:
                self.error(f"No se puede instanciar la interfaz '{base}'", n)
            elif ci.kind == 'enum':
                self.error(f"No se pueden crear objetos de un enum con new ('{base}')", n)
            elif ci.abstract and ci.kind == 'class' and n.body is None:
                self.error(f"No se puede instanciar la clase abstracta '{base}'", n)
            elif ci.kind == 'class':
                if ci.ctors:
                    self.pick(ci.ctors, args, n, base)
                elif args:
                    self.error(f"La clase '{base}' no tiene un constructor que reciba {len(args)} argumento(s)", n)
        elif base in J.INTERFACES and n.body is None:
            self.error(f"No se puede instanciar la interfaz '{base}'", n)
        elif base in J.NON_INSTANTIABLE:
            self.error(f"No se pueden crear objetos de la clase '{base}'; usa sus métodos estáticos", n)
        elif base in J.CTORS and n.body is None:
            lo, hi = J.CTORS[base]
            if not lo <= len(args) <= hi:
                exp = str(lo) if lo == hi else f"entre {lo} y {hi}"
                self.error(f"El constructor de '{base}' espera {exp} argumento(s) pero recibió {len(args)}", n)
        if n.body is not None:
            return self.anonymous(base, n) or t
        return t

    def anonymous(self, base, n):
        self.anon_count += 1
        owner = self.cls.name if self.cls else 'Anonima'
        name = f"{owner}$Anonima{self.anon_count}"
        decl = Node('ClassDecl', None, name=name, decl_kind='class', modifiers=[], annotations=[],
                    type_params=[], extends=None, implements=[], members=n.body, constants=[])
        decl.line, decl.column = n.line, n.column
        ci = ClassInfo(name, decl, 'class', self.cls)
        sc = self.classes.get(base)
        if (sc is not None and sc.kind == 'interface') or base in J.INTERFACES:
            ci.interfaces = [base]
        elif base != '?':
            ci.superclass = base
        ci.outer_scopes = self.outer_scopes + self.scopes
        self.classes[name] = ci
        for m in n.body:
            if m.kind == 'ClassDecl':
                self.declare_class(m, ci)
        self.collect_members(ci)
        self.check_class_rules(ci)
        self.analyze_class(ci)
        return None

    def e_NewArray(self, n):
        et = self.resolve_type(n.type)
        for s in n.sizes:
            st = self.expr(s)
            if st != '?' and UNBOX.get(st, st) not in ('int', 'short', 'byte', 'char'):
                self.error(f"El tamaño de un arreglo debe ser un entero, no '{st}'", s)
        t = et + '[]' * n.dims
        if n.init is not None:
            self.check_array_init(t, n.init)
        return t

    def e_ArrayInit(self, n):
        self.error("Un inicializador {...} solo puede usarse al declarar un arreglo; usa new Tipo[]{...}", n)
        for e in n.elements:
            self.expr(e)
        return '?'

    def e_ArrayAccess(self, n):
        at = self.expr(n.array)
        it = self.expr(n.index)
        if it != '?' and UNBOX.get(it, it) not in ('int', 'short', 'byte', 'char'):
            self.error(f"El índice de un arreglo debe ser entero, no '{it}'", n.index)
        if at == '?':
            return '?'
        if not is_array(at):
            base = base_of(at)
            if base in ITERABLES or base == 'String':
                hint = 'charAt(i)' if base == 'String' else 'get(i)'
                self.error(f"'{at}' no es un arreglo; para acceder a un elemento usa {hint}", n, hint)
            else:
                self.error(f"Solo se puede usar [] con arreglos, pero la expresión es de tipo '{at}'", n)
            return '?'
        idx = self.const_int(n.index)
        if idx is not None and idx < 0:
            self.error("El índice de un arreglo no puede ser negativo", n.index)
        return at[:-2]

    def e_Unary(self, n):
        op = n.op
        if op in ('++', '--'):
            target = n.operand
            while target.kind == 'Paren':
                target = target.expr
            if target.kind not in ('Name', 'FieldAccess', 'ArrayAccess'):
                self.error(f"El operador '{op}' solo puede aplicarse a una variable", n)
            t = self.expr(n.operand)
            if target.kind == 'Name':
                found = self.lookup(target.name)
                if found and found[0].final:
                    self.error(f"No se puede modificar la variable final '{target.name}'", n)
            if t != '?' and UNBOX.get(t, t) not in NUMERIC:
                self.error(f"El operador '{op}' requiere un valor numérico, no '{t}'", n)
            return t
        t = self.expr(n.operand)
        if t == '?':
            return 'boolean' if op == '!' else '?'
        u = UNBOX.get(t, t)
        if op == '!':
            if u != 'boolean':
                self.error(f"El operador '!' requiere un boolean, no '{t}'", n)
            return 'boolean'
        if op == '~':
            if u not in INTEGRAL:
                self.error(f"El operador '~' requiere un entero, no '{t}'", n)
                return '?'
            return self.promote(u)
        if u not in NUMERIC:
            self.error(f"El operador '{op}' requiere un valor numérico, no '{t}'", n)
            return '?'
        return self.promote(u)

    def e_Binary(self, n):
        op = n.op
        l, r = self.expr(n.left), self.expr(n.right)
        if 'void' in (l, r):
            self.error(f"No se puede usar una expresión 'void' con el operador '{op}'", n)
            return '?'
        for side, node in ((l, n.left), (r, n.right)):
            if side.startswith(('class:', 'pkg:')):
                self.error(f"'{side.split(':', 1)[1]}' es un tipo, no un valor", node)
                return '?'
        lu, ru = UNBOX.get(l, l), UNBOX.get(r, r)
        if op == '+' and ('String' in (l, r)):
            return 'String'
        if '?' in (l, r):
            if op in ('==', '!=', '<', '>', '<=', '>=', '&&', '||'):
                return 'boolean'
            return '?'
        if op in ('+', '-', '*', '/', '%'):
            if lu not in NUMERIC or ru not in NUMERIC or 'boolean' in (lu, ru):
                self.error(f"El operador '{op}' no se puede aplicar a '{l}' y '{r}'", n)
                return '?'
            if op in ('/', '%') and lu in INTEGRAL and ru in INTEGRAL and self.const_int(n.right) == 0:
                self.warn("División entre cero: lanzará ArithmeticException al ejecutarse", n.right)
            return self.promote(lu, ru)
        if op in ('<<', '>>', '>>>'):
            if lu not in INTEGRAL or ru not in INTEGRAL:
                self.error(f"El operador '{op}' requiere enteros, no '{l}' y '{r}'", n)
                return '?'
            return self.promote(lu)
        if op in ('<', '>', '<=', '>='):
            if lu not in NUMERIC or ru not in NUMERIC:
                hint = None
                if l == 'String' and r == 'String':
                    hint = 'compareTo'
                msg = f"El operador '{op}' no se puede aplicar a '{l}' y '{r}'"
                if hint:
                    msg += "; para comparar cadenas usa compareTo()"
                self.error(msg, n, hint)
            return 'boolean'
        if op in ('==', '!='):
            if lu in NUMERIC and ru in NUMERIC:
                return 'boolean'
            if lu == 'boolean' and ru == 'boolean':
                return 'boolean'
            if l in PRIMS or r in PRIMS:
                self.error(f"No se pueden comparar '{l}' y '{r}' con '{op}'", n)
                return 'boolean'
            if l == 'String' and r == 'String':
                self.warn("Comparar cadenas con '==' compara referencias, no contenido; usa equals()", n, 'equals')
            elif 'null' not in (l, r) and not (self.assignable(l, r) or self.assignable(r, l)):
                self.error(f"Tipos incomparables: '{l}' y '{r}'", n)
            return 'boolean'
        if op in ('&&', '||'):
            if lu != 'boolean' or ru != 'boolean':
                self.error(f"El operador '{op}' requiere operandos boolean, no '{l}' y '{r}'", n)
            return 'boolean'
        if op in ('&', '|', '^'):
            if lu == 'boolean' and ru == 'boolean':
                return 'boolean'
            if lu in INTEGRAL and ru in INTEGRAL:
                return self.promote(lu, ru)
            self.error(f"El operador '{op}' no se puede aplicar a '{l}' y '{r}'", n)
            return '?'
        return '?'

    def e_Assign(self, n):
        target = n.target
        sym = None
        if target.kind == 'Name':
            tt = self.e_Name(target, as_target=(n.op == '='))
            found = self.lookup(target.name)
            sym = found[0] if found else None
        elif target.kind in ('FieldAccess', 'ArrayAccess'):
            tt = self.expr(target)
            if target.kind == 'FieldAccess' and target.target.kind == 'This' and self.cls:
                found = self.find_field(self.cls, target.name, outer=False)
                sym = found[0] if found else None
        else:
            tt = self.expr(target)
        if n.value.kind == 'ArrayInit':
            self.e_ArrayInit(n.value)
            vt = '?'
        else:
            vt = self.expr(n.value)
        if sym is not None and sym.final:
            if sym.category in ('atributo', 'constante enum'):
                in_ctor = self.method is not None and self.method.ctor and not sym.static
                in_init = self.method is None
                if not (in_ctor or in_init):
                    self.error(f"No se puede modificar el atributo final '{sym.name}'", n)
            elif sym.initialized or n.op != '=':
                self.error(f"No se puede asignar un valor a la variable final '{sym.name}'", n)
        if n.op == '=':
            self.check_assign(tt, vt, n.value)
            if sym is not None:
                sym.initialized = True
            return tt
        op = n.op[:-1]
        tu, vu = UNBOX.get(tt, tt), UNBOX.get(vt, vt)
        if '?' in (tt, vt):
            return tt
        if op == '+' and tt == 'String':
            return tt
        if op in ('&', '|', '^') and tu == 'boolean' and vu == 'boolean':
            return tt
        if op in ('<<', '>>', '>>>', '&', '|', '^'):
            if tu not in INTEGRAL or vu not in INTEGRAL:
                self.error(f"El operador '{n.op}' requiere enteros, no '{tt}' y '{vt}'", n)
            return tt
        if tu not in NUMERIC or vu not in NUMERIC:
            self.error(f"El operador '{n.op}' no se puede aplicar a '{tt}' y '{vt}'", n)
        return tt

    def e_Conditional(self, n):
        self.condition(n.cond, 'operador ternario')
        a, b = self.expr(n.then), self.expr(n.else_)
        if a == b:
            return a
        if a == '?' or b == '?':
            return '?'
        if a == 'null':
            return BOX.get(b, b)
        if b == 'null':
            return BOX.get(a, a)
        au, bu = UNBOX.get(a, a), UNBOX.get(b, b)
        if au in NUMERIC and bu in NUMERIC:
            return self.promote(au, bu)
        if self.assignable(a, b):
            return a
        if self.assignable(b, a):
            return b
        return 'Object'

    def e_Cast(self, n):
        t = self.resolve_type(n.type)
        s = self.expr(n.expr)
        if '?' in (t, s):
            return t
        if s.startswith(('class:', 'pkg:')):
            self.error(f"'{s.split(':', 1)[1]}' es un tipo, no un valor", n.expr)
            return t
        if t in PRIMS and s in PRIMS:
            if (t == 'boolean') != (s == 'boolean'):
                self.error(f"No se puede convertir '{s}' a '{t}'", n)
            return t
        if t in PRIMS:
            if s == 'String':
                fix = PARSERS.get(t)
                msg = f"No se puede convertir 'String' a '{t}' con un cast"
                if fix:
                    msg += f"; usa {fix}(...)"
                self.error(msg, n, fix)
            elif UNBOX.get(base_of(s)) is None and base_of(s) not in ('Object', 'Number', 'Comparable', 'Serializable'):
                self.error(f"No se puede convertir '{s}' a '{t}'", n)
            return t
        if s in PRIMS:
            if t == 'String':
                self.error(f"No se puede convertir '{s}' a 'String' con un cast; usa String.valueOf(...)", n,
                           'String.valueOf')
            elif not self.assignable(t, s):
                self.error(f"No se puede convertir '{s}' a '{t}'", n)
            return t
        tb, sb = base_of(t), base_of(s)
        if s != 'null' and not (self.assignable(t, s) or self.assignable(s, t)):
            t_iface = tb in J.INTERFACES or (tb in self.classes and self.classes[tb].kind == 'interface')
            s_iface = sb in J.INTERFACES or (sb in self.classes and self.classes[sb].kind == 'interface')
            if not (t_iface or s_iface):
                self.error(f"Cast inválido: '{s}' no se puede convertir a '{t}'", n)
        return t

    def e_InstanceOf(self, n):
        s = self.expr(n.expr)
        t = self.resolve_type(n.type)
        if s in PRIMS:
            self.error(f"instanceof no se aplica a tipos primitivos ('{s}')", n)
        if n.binding:
            sym = self.declare(n.binding, t, n, 'variable de patrón')
            sym.used = True
        return 'boolean'

    def e_Lambda(self, n):
        self.scopes.append({})
        for p in n.params:
            pt = self.resolve_type(p.type) if p.type is not None else '?'
            self.declare(p.name, pt, p, 'parámetro')
        saved = (self.loops, self.switches)
        self.loops = self.switches = 0
        self.lambdas += 1
        if n.body.kind == 'Block':
            self.block(n.body, new_scope=False)
        else:
            self.expr(n.body)
        self.lambdas -= 1
        self.loops, self.switches = saved
        self.scopes.pop()
        return '?'

    def e_MethodRef(self, n):
        self.expr(n.target)
        return '?'

    def e_ClassLit(self, n):
        return 'Class'
