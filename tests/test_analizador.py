import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))

from java_analyzer import analyze, tokenize, TokenType

EJEMPLOS = os.path.join(os.path.dirname(__file__), '..', 'ejemplos')


def leer(nombre):
    with open(os.path.join(EJEMPLOS, nombre), encoding='utf-8') as f:
        return f.read()


def mensajes(src, fase=None, severidad='error'):
    r = analyze(src)
    return [d.message for d in r.diagnostics
            if (fase is None or d.phase == fase) and d.severity == severidad]


def envolver(cuerpo, extra=''):
    return f"public class T {{ {extra} public static void main(String[] args) {{ {cuerpo} }} }}"


class TestLexico(unittest.TestCase):
    def test_tokens_basicos(self):
        tokens, diags = tokenize('int x = 0x1F + 3.5e2f; // comentario')
        tipos = [t.type for t in tokens]
        self.assertEqual(diags, [])
        self.assertIn(TokenType.KEYWORD, tipos)
        self.assertIn(TokenType.INT, tipos)
        self.assertIn(TokenType.FLOAT, tipos)
        self.assertEqual(tokens[-1].type, TokenType.EOF)

    def test_errores_lexicos(self):
        casos = {
            'String s = "abc;': 'Cadena sin cerrar',
            "char c = '';": 'carácter vacío',
            "char c = 'ab';": 'más de un carácter',
            'int n = 12abc;': 'Número mal formado',
            'int x = 3 # 2;': 'Carácter no válido',
            'String s = "a\\q";': 'escape inválida',
            'int g = 99999999999;': 'fuera de rango',
            '/* sin cerrar': 'Comentario de bloque sin cerrar',
            'int o = 09;': 'octal',
        }
        for src, esperado in casos.items():
            _, diags = tokenize(src)
            self.assertTrue(any(esperado in d.message for d in diags), f"{src!r} -> {diags}")

    def test_operador_invertido(self):
        _, diags = tokenize('if (a => b) {}')
        self.assertEqual(diags[0].suggestion, '>=')


class TestPalabrasMalEscritas(unittest.TestCase):
    def test_archivo_mal_escrito(self):
        r = analyze(leer('MalEscrito.java'))
        sugerencias = {d.suggestion for d in r.diagnostics}
        for esperada in ('import', 'public', 'class', 'extends', 'private', 'String', 'int', 'void',
                         'new', 'nextInt', 'final', 'while', 'for', 'System', 'println', 'out', 'true',
                         'contador', 'else', 'return', 'switch', 'case', 'break', 'default', 'sqrt',
                         'Integer', 'try', 'catch', 'Exception', 'finally', 'toString', 'main'):
            self.assertIn(esperada, sugerencias, esperada)

    def test_metodos_y_atributos(self):
        src = envolver('String n = "a"; int x = n.lenght(); int[] v = new int[1]; '
                       'x = v.lenght; try { x++; } catch (Exception e) { e.getMesage(); } '
                       'Math.sqrtt(x);')
        msgs = ' '.join(mensajes(src))
        for s in ("'length'", "'getMessage'", "'sqrt'"):
            self.assertIn(s, msgs)

    def test_override_mal_escrito(self):
        src = 'public class T { @Override public String toStrng() { return ""; } }'
        self.assertTrue(any("toString" in m for m in mensajes(src)))

    def test_implementacion_mal_escrita(self):
        src = 'interface I { void volar(); } class P implements I { public void volr() {} }'
        self.assertTrue(any("'volr' está mal escrito" in m for m in mensajes(src)))

    def test_no_marca_identificadores_validos(self):
        src = envolver('int fi = 1; int ir = fi; int classe = ir; String clase = "x"; '
                       'System.out.println(classe + clase);')
        self.assertEqual(mensajes(src), [])


class TestSintactico(unittest.TestCase):
    def test_errores_de_estructura(self):
        msgs = ' '.join(mensajes(leer('Sintaxis.java'), 'sintáctico'))
        for esperado in ("Se esperaba ';'", "Falta ')'", "'else' sin un 'if'", "no con ','",
                         "Se esperaba '('", "no es una sentencia", "Falta '}'", "sobrante"):
            self.assertIn(esperado, msgs)

    def test_recupera_y_sigue(self):
        src = envolver('int a = 5\n int b = a;\n System.out.println(b);')
        r = analyze(src)
        self.assertEqual(len(r.errors), 1)

    def test_ast(self):
        r = analyze(leer('Correcto.java'))
        clases = [t.name for t in r.ast.types]
        self.assertIn('Correcto', clases)
        self.assertEqual(r.ast.to_dict()['kind'], 'CompilationUnit')


class TestSemantico(unittest.TestCase):
    def test_programa_correcto(self):
        r = analyze(leer('Correcto.java'))
        self.assertEqual(r.errors, [], [str(d) for d in r.errors])

    def test_errores_semanticos(self):
        msgs = ' '.join(mensajes(leer('Errores.java'), 'semántico'))
        for esperado in ("Falta una sentencia 'return'", "No se puede devolver un valor",
                         "contexto estático", "Integer.parseInt", "pérdida de precisión",
                         "podría no haber sido inicializada", "variable final", "ya está definida",
                         "¿Quisiste comparar con '=='?", "debe ser de tipo boolean", "'break' fuera",
                         "Código inalcanzable", "length() es un método", "'length' es un atributo",
                         "Número incorrecto de argumentos", "Argumento 1", "no está importado",
                         "no aceptan tipos primitivos"):
            self.assertIn(esperado, msgs)

    def test_herencia_e_interfaces(self):
        src = ('interface V { void volar(); } abstract class A { abstract void comer(); } '
               'class P extends A implements V { } '
               'public class T { void f() { A a = new A(); V v = new V(); } }')
        msgs = ' '.join(mensajes(src))
        self.assertIn("'comer'", msgs)
        self.assertIn("'volar'", msgs)
        self.assertIn("clase abstracta", msgs)
        self.assertIn("interfaz 'V'", msgs)

    def test_tabla_de_simbolos(self):
        r = analyze(leer('Correcto.java'))
        nombres = {(s.name, s.category) for s in r.symbols}
        self.assertIn(('Correcto', 'clase'), nombres)
        self.assertIn(('factorial', 'método'), nombres)
        self.assertIn(('animales', 'variable local'), nombres)
        self.assertIn(('ROJO', 'constante enum'), nombres)

    def test_tipos(self):
        casos = {
            'int x = "a";': 'Tipos incompatibles',
            'Long l = 5;': 'Prueba con 5L',
            'boolean b = 1;': 'Tipos incompatibles',
            'byte b = 300;': 'pérdida de precisión',
            'int x = (int) "5";': 'Integer.parseInt',
            'String s = (String) 5;': 'String.valueOf',
            'int[] a = new int[2.5];': 'debe ser un entero',
            'String s = "a"; s[0] = 1;': "charAt",
            'int y = 1; y.toString();': 'tipo primitivo',
            'Object o = new Math();': 'métodos estáticos',
        }
        for cuerpo, esperado in casos.items():
            msgs = ' '.join(mensajes(envolver(cuerpo)))
            self.assertIn(esperado, msgs, cuerpo)

    def test_import_mal_escrito(self):
        src = 'import java.utill.*; import java.util.Scaner; public class T {}'
        sugerencias = {d.suggestion for d in analyze(src).diagnostics}
        self.assertIn('java.util', sugerencias)
        self.assertIn('java.util.Scanner', sugerencias)

    def test_json_serializable(self):
        import json
        r = analyze(leer('Errores.java'))
        json.dumps(r.to_dict(), ensure_ascii=False)


if __name__ == '__main__':
    unittest.main()
