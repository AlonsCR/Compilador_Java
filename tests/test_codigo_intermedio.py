import glob
import json
import os
import sys
import unittest

AQUI = os.path.dirname(__file__)
sys.path.insert(0, os.path.join(AQUI, '..'))
sys.path.insert(0, AQUI)

from java_analyzer import analyze
from interprete_ci import ejecutar

PROGRAMAS = os.path.join(AQUI, 'programas_ci')
EJEMPLOS = os.path.join(AQUI, '..', 'ejemplos')


def leer(ruta):
    with open(ruta, encoding='utf-8') as f:
        return f.read()


def ci(src):
    r = analyze(src)
    assert r.ok, [str(d) for d in r.errors]
    return r.intermediate


def cuerpo(src_main, extra=''):
    """Código de tres direcciones de main, sin las líneas func/endfunc."""
    codigo = ci(f"public class T {{ {extra} public static void main(String[] args) {{ {src_main} }} }}")
    lineas, dentro = [], False
    for q in codigo:
        if q.op == 'func':
            dentro = q.arg1 == 'T.main'
        elif q.op == 'endfunc':
            dentro = False
        elif dentro:
            lineas.append(str(q))
    return lineas


class TestExpresiones(unittest.TestCase):
    def test_precedencia_y_temporales(self):
        self.assertEqual(cuerpo('int a = 1, b = 2, c = 3; int x = a + b * c - (a - c);')[3:],
                         ['t1 = b * c', 't2 = a + t1', 't3 = a - c', 'x = t2 - t3', 'return'])

    def test_asignaciones_compuestas_e_incrementos(self):
        lineas = cuerpo('int i = 0; int[] v = new int[3]; v[i++] = 5; i += 2; int y = i++ + ++i;')
        self.assertEqual(lineas, ['i = 0', 'v = new int[3]', 't1 = i', 'i = i + 1', 'v[t1] = 5',
                                  'i = i + 2', 't2 = i', 'i = i + 1', 'i = i + 1', 'y = t2 + i', 'return'])

    def test_conversion_implicita(self):
        lineas = cuerpo('int a = 3; double d = a / 2.0; long l = a; double e = 4;')
        self.assertIn('t1 = (double) a', lineas)
        self.assertIn('d = t1 / 2.0', lineas)
        self.assertIn('l = (long) a', lineas)
        self.assertIn('e = 4.0', lineas)

    def test_char_se_convierte_al_asignar(self):
        lineas = cuerpo("char c = 'a' + 1; int n = 'z'; c++;")
        self.assertIn("t1 = 'a' + 1", lineas)
        self.assertIn('c = (char) t1', lineas)
        self.assertIn('n = 122', lineas)

    def test_tipo_en_cuadruplos(self):
        codigo = ci('public class T { static long f(long a, int b) { return a * b; } }')
        mult = next(q for q in codigo if q.op == '*')
        self.assertEqual(mult.type, 'long')


class TestControl(unittest.TestCase):
    def test_if_else(self):
        self.assertEqual(cuerpo('int x = 1; if (x > 0) x = 2; else x = 3;'),
                         ['x = 1', 'if x <= 0 goto L1', 'x = 2', 'goto L2', 'L1:', 'x = 3', 'L2:', 'return'])

    def test_corto_circuito(self):
        lineas = cuerpo('int a = 1, b = 2; if (a > 0 && b > 0 || a == 5) a = 0;')
        self.assertEqual(lineas[2:7], ['if a <= 0 goto L1', 'if b > 0 goto L2', 'L1:', 'if a != 5 goto L3', 'L2:'])

    def test_while(self):
        self.assertEqual(cuerpo('int i = 0; while (i < 10) i++;'),
                         ['i = 0', 'L1:', 'if i >= 10 goto L2', 'i = i + 1', 'goto L1', 'L2:', 'return'])

    def test_for_con_break_y_continue(self):
        lineas = cuerpo('for (int i = 0; i < 5; i++) { if (i == 1) continue; if (i == 3) break; }')
        self.assertEqual(lineas, ['i = 0', 'L1:', 'if i >= 5 goto L2', 'if i == 1 goto L3',
                                  'if i == 3 goto L2', 'L3:', 'i = i + 1', 'goto L1', 'L2:', 'return'])

    def test_switch(self):
        lineas = cuerpo('int d = 2; switch (d) { case 1: d = 10; break; case 2: case 3: d = 20; break; default: d = 0; }')
        self.assertEqual(lineas, ['d = 2', 'if d == 1 goto L1', 'if d == 2 goto L2', 'if d == 3 goto L2',
                                  'goto L3', 'L1:', 'd = 10', 'goto L4', 'L2:', 'd = 20', 'goto L4',
                                  'L3:', 'd = 0', 'L4:', 'return'])

    def test_booleano_como_valor(self):
        lineas = cuerpo('int a = 1; boolean b = a > 0 && a < 5;')
        self.assertIn('t1 = true', lineas)
        self.assertIn('t1 = false', lineas)
        self.assertIn('b = t1', lineas)


class TestFunciones(unittest.TestCase):
    def test_llamada_con_parametros(self):
        codigo = ci('public class T { static int suma(int a, int b) { return a + b; } '
                    'public static void main(String[] x) { int r = suma(1, 2 * 3); } }')
        self.assertEqual(codigo.lines(), [
            'func T.suma(a, b)', '    t1 = a + b', '    return t1', 'endfunc T.suma', '',
            'func T.main(x)', '    t2 = 2 * 3', '    param 1', '    param t2',
            '    r = call T.suma, 2', '    return', 'endfunc T.main'])

    def test_return_implicito_en_void(self):
        codigo = ci('public class T { static void f() { int x = 1; } }')
        self.assertEqual([str(q) for q in codigo], ['func T.f()', 'x = 1', 'return', 'endfunc T.f'])

    def test_objetos(self):
        codigo = ci('class P { int v; P(int v) { this.v = v; } int get() { return v; } } '
                    'public class T { public static void main(String[] a) { P p = new P(4); int x = p.get(); } }')
        texto = codigo.text()
        for esperado in ('func P.<init>(v)', 'this.v = v', 't1 = this.v', 't2 = new P',
                         'call t2.<init>, 1', 'x = call p.get, 0'):
            self.assertIn(esperado, texto)

    def test_lambda_captura_variables(self):
        texto = ci('interface F { int f(int x); } public class T { public static void main(String[] a) { '
                   'int k = 3; F g = x -> x * k; int r = g.f(2); } }').text()
        self.assertIn('func T.lambda$1(k, x)', texto)
        self.assertIn('param k', texto)
        self.assertIn('g = lambda T.lambda$1, 1', texto)


class TestFormatos(unittest.TestCase):
    def test_sin_codigo_si_hay_errores(self):
        r = analyze('public class T { void f() { int x = "a"; } }')
        self.assertFalse(r.ok)
        self.assertIsNone(r.intermediate)
        self.assertIsNone(r.to_dict()['intermediate'])

    def test_triplos(self):
        codigo = ci('public class T { static int f(int a, int b) { int x = a + b * 2; return x; } }')
        triplos = [(t['op'], t['arg1'], t['arg2']) for t in codigo.triples()]
        self.assertIn(('*', 'b', '2'), triplos)
        i = next(t['index'] for t in codigo.triples() if t['op'] == '*')
        self.assertIn(('+', 'a', f'({i})'), triplos)
        self.assertIn(('=', 'x', f'({i + 1})'), triplos)

    def test_saltos_en_triplos_apuntan_a_instrucciones(self):
        codigo = ci('public class T { static int f(int n) { while (n > 0) n--; return n; } }')
        for t in codigo.triples():
            if t['op'] in ('goto', 'if', 'ifFalse'):
                destino = t['arg1'] if t['op'] == 'goto' else t['arg2']
                self.assertRegex(destino, r'^\(\d+\)$')

    def test_to_dict_serializable(self):
        r = analyze(leer(os.path.join(EJEMPLOS, 'Correcto.java')))
        d = r.to_dict()['intermediate']
        json.dumps(d, ensure_ascii=False)
        self.assertTrue(d['text'] and d['quadruples'] and d['triples'])
        self.assertEqual(d['classes']['Perro']['superclass'], 'Animal')

    def test_temporales_no_chocan_con_variables(self):
        codigo = ci('public class T { static int f(int t1, int t2) { return t1 * t2 + t1; } }')
        self.assertEqual(codigo.temp_prefix, 'tmp')
        self.assertEqual(codigo.temporaries, ['tmp1', 'tmp2'])
        self.assertIn('tmp1 = t1 * t2', codigo.text())


class TestEjecucion(unittest.TestCase):
    """Ejecuta el código intermedio y compara con la salida real de Java (guardada en .salida)."""

    def test_programas(self):
        programas = sorted(glob.glob(os.path.join(PROGRAMAS, '*.java')))
        self.assertTrue(programas)
        for ruta in programas:
            with self.subTest(programa=os.path.basename(ruta)):
                esperado = leer(ruta[:-5] + '.salida')
                self.assertEqual(ejecutar(ci(leer(ruta))), esperado)

    def test_ejemplo_intermedio(self):
        salida = ejecutar(ci(leer(os.path.join(EJEMPLOS, 'Intermedio.java'))))
        self.assertEqual(salida, 'otro\n136.0menor\n')


if __name__ == '__main__':
    unittest.main()
