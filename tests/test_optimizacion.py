import glob
import os
import sys
import unittest

AQUI = os.path.dirname(__file__)
sys.path.insert(0, os.path.join(AQUI, '..'))
sys.path.insert(0, AQUI)

from java_analyzer import analyze
from interprete_ci import ejecutar


def optimizado(src_main, extra=''):
    """Código optimizado de main, sin las líneas func/endfunc."""
    r = analyze(f"public class T {{ {extra} public static void main(String[] args) {{ {src_main} }} }}")
    assert r.ok, [str(d) for d in r.errors]
    lineas, dentro = [], False
    for q in r.optimized:
        if q.op == 'func':
            dentro = q.arg1 == 'T.main'
        elif q.op == 'endfunc':
            dentro = False
        elif dentro:
            lineas.append(str(q))
    return lineas, r.optimized.report


def leer(ruta):
    with open(ruta, encoding='utf-8') as f:
        return f.read()


class TestOptimizacionesLocales(unittest.TestCase):
    def test_plegado_y_propagacion_de_constantes(self):
        lineas, rep = optimizado('int x = 2 * 3 + 4; int y = x * 10; System.out.println(y);')
        self.assertEqual(lineas, ['param 100', 'call System.out.println, 1', 'return'])
        self.assertIn('plegado de constantes', rep)
        self.assertIn('propagación de constantes', rep)
        self.assertIn('código muerto', rep)

    def test_desbordamiento_de_int_al_plegar(self):
        lineas, _ = optimizado('int x = 2147483647 + 1; System.out.println(x);')
        self.assertEqual(lineas[0], 'param -2147483648')

    def test_division_entera_de_java(self):
        lineas, _ = optimizado('System.out.println(-7 / 2); System.out.println(-7 % 2);')
        self.assertEqual([l for l in lineas if l.startswith('param')], ['param -3', 'param -1'])

    def test_no_pliega_division_entre_cero(self):
        lineas, _ = optimizado('int x = 5 / 0; System.out.println(x);')
        self.assertIn('x = 5 / 0', lineas)

    def test_cadenas_constantes(self):
        lineas, _ = optimizado('String s = "a" + 1 + \'b\' + true; System.out.println(s);')
        self.assertEqual(lineas[0], 'param "a1btrue"')

    def test_simplificacion_algebraica(self):
        r = analyze('public class T { static int f(int a) { return (a * 1 + 0) - (a - a); } '
                    'public static void main(String[] x) {} }')
        cuerpo = [str(q) for q in r.optimized.quads[1:r.optimized.quads.index(
            next(q for q in r.optimized.quads if q.op == 'endfunc'))]]
        self.assertEqual(cuerpo, ['return a'])

    def test_reduccion_de_fuerza(self):
        r = analyze('public class T { static int f(int a) { return a * 8; } '
                    'public static void main(String[] x) {} }')
        self.assertIn('t1 = a << 3', r.optimized.text())
        self.assertEqual(r.optimized.report.get('reducción de fuerza'), 1)

    def test_subexpresiones_comunes(self):
        r = analyze('public class T { static int f(int[] v, int i) { return v[i] * v[i] + (i + 1) * (i + 1); } '
                    'public static void main(String[] x) {} }')
        texto = r.optimized.text()
        self.assertEqual(texto.count('v[i]'), 1)
        self.assertEqual(texto.count('i + 1'), 1)
        self.assertIn('subexpresiones comunes', r.optimized.report)

    def test_escritura_en_arreglo_invalida_y_reenvia(self):
        r = analyze('public class T { static int f(int[] v, int k) { int a = v[0]; v[0] = k; return a + v[0]; } '
                    'public static void main(String[] x) {} }')
        texto = r.optimized.text()
        self.assertIn('a + k', texto)          # v[0] se leyó después de guardar k
        self.assertNotIn('a + a', texto)       # no se reutiliza la lectura anterior

    def test_llamada_invalida_lecturas_de_memoria(self):
        r = analyze('public class T { static int[] g = new int[2]; static void h() { g[0] = 5; } '
                    'static int f(int[] v) { int a = v[0]; h(); return a + v[0]; } '
                    'public static void main(String[] x) {} }')
        cuerpo = r.optimized.text().split('func T.f')[1].split('endfunc')[0]
        self.assertEqual(cuerpo.count('v[0]'), 2)

    def test_campos_static_y_alias_de_arreglos(self):
        src = ('public class T { static int c = 1; static void inc() { c++; } '
               'public static void main(String[] args) { int a = c + 1; inc(); int b = c + 1; '
               'System.out.println(a + " " + b); int[] v = {1, 2}; int[] w = v; int x = v[0]; '
               'w[0] = 7; int y = v[0]; System.out.println(x + " " + y); } }')
        r = analyze(src)
        self.assertEqual(ejecutar(r.optimized), '2 3\n1 7\n')

    def test_fusiona_temporal_y_copia(self):
        lineas, _ = optimizado('int s = 0; for (int i = 0; i < 3; i++) s = s + i * 2; System.out.println(s);')
        self.assertIn('s = s + t1', lineas)

    def test_salto_con_condicion_constante(self):
        lineas, rep = optimizado('int n = 3; if (n > 5) { System.out.println("no"); } else { System.out.println("si"); }')
        self.assertEqual(lineas, ['param "si"', 'call System.out.println, 1', 'return'])
        self.assertIn('saltos con condición constante', rep)
        self.assertIn('código inalcanzable', rep)

    def test_propagacion_global_en_ciclo(self):
        lineas, _ = optimizado('int lim = 3; int s = 0; for (int i = 0; i < lim; i++) s += i; System.out.println(s);')
        self.assertIn('if i >= 3 goto L2', lineas)

    def test_no_propaga_variables_reasignadas_en_ciclo(self):
        lineas, _ = optimizado('int s = 0; for (int i = 0; i < 3; i++) s += i; System.out.println(s);')
        self.assertIn('param s', lineas)

    def test_no_elimina_llamadas(self):
        lineas, _ = optimizado('int x = f();', 'static int f() { System.out.println("f"); return 1; }')
        self.assertIn('x = call T.f, 0', lineas)


class TestEquivalencia(unittest.TestCase):
    """El código optimizado debe imprimir exactamente lo mismo que el original."""

    def test_programas(self):
        rutas = sorted(glob.glob(os.path.join(AQUI, 'programas_ci', '*.java'))
                       + glob.glob(os.path.join(AQUI, 'programas_exe', '*.java')))
        for ruta in rutas:
            with self.subTest(programa=os.path.basename(ruta)):
                r = analyze(leer(ruta))
                self.assertTrue(r.ok)
                self.assertLess(len(r.optimized.quads), len(r.intermediate.quads))
                try:
                    antes = ejecutar(r.intermediate)
                except Exception:      # el intérprete no modela esa parte de la biblioteca
                    continue
                self.assertEqual(ejecutar(r.optimized), antes)
                if 'programas_ci' in ruta:
                    self.assertEqual(antes, leer(ruta[:-5] + '.salida'))

    def test_no_modifica_el_codigo_intermedio_original(self):
        src = leer(os.path.join(AQUI, 'programas_ci', 'Control.java'))
        r = analyze(src)
        self.assertEqual(r.intermediate.text(), analyze(src).intermediate.text())
        self.assertNotEqual(r.intermediate.text(), r.optimized.text())


if __name__ == '__main__':
    unittest.main()
