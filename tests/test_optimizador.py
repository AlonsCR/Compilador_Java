import glob
import json
import os
import sys
import unittest

AQUI = os.path.dirname(__file__)
sys.path.insert(0, os.path.join(AQUI, '..'))
sys.path.insert(0, AQUI)

from java_analyzer import analyze
from java_analyzer.optimizer import optimize_intermediate
from interprete_ci import ejecutar

PROGRAMAS = os.path.join(AQUI, 'programas_ci')
EJEMPLOS = os.path.join(AQUI, '..', 'ejemplos')


def leer(ruta):
    with open(ruta, encoding='utf-8') as f:
        return f.read()


def optimizar_main(src_main, extra=''):
    r = analyze(f"public class T {{ {extra} public static void main(String[] args) {{ {src_main} }} }}")
    assert r.ok, [str(d) for d in r.errors]
    return optimize_intermediate(r.intermediate)


class TestTecnicasOptimizacion(unittest.TestCase):
    def test_plegado_y_propagacion_de_constantes(self):
        res = optimizar_main('int a = 2 + 3; int b = a * 4 + 1; System.out.println(b);')
        texto = res.optimized.text()
        self.assertIn('param 21', texto)
        self.assertGreater(res.stats.constant_folding, 0)
        self.assertGreater(res.stats.constant_propagation, 0)
        self.assertLess(res.stats.quads_after, res.stats.quads_before)

    def test_simplificacion_algebraica_y_reduccion_de_fuerza(self):
        res = optimizar_main(
            'int x = args.length;'
            'int a = x + 0;'
            'int b = a * 1;'
            'int c = b * 2;'
            'int d = x * 8;'
            'int e = x * 0;'
            'System.out.println(c + d + e);'
        )
        texto = res.optimized.text()
        self.assertIn('x + x', texto)
        self.assertIn('x << 3', texto)
        self.assertGreater(res.stats.algebraic_simplification, 0)
        self.assertGreater(res.stats.strength_reduction, 0)

    def test_subexpresiones_comunes(self):
        res = optimizar_main(
            'int a = args.length, b = a + 3;'
            'int r1 = (a * b) + 1;'
            'int r2 = (b * a) + 2;'
            'System.out.println(r1 + r2);'
        )
        # La multiplicación a * b debe calcularse una sola vez
        mults = [q for q in res.optimized.quads if q.op == '*']
        self.assertEqual(len(mults), 1)
        self.assertGreater(res.stats.cse, 0)

    def test_eliminacion_codigo_muerto_y_saltos_constantes(self):
        res = optimizar_main(
            'int a = args.length;'
            'int muerta = a * 99 + 7;'
            'if (false) { System.out.println("nunca"); }'
            'System.out.println(a);'
        )
        texto = res.optimized.text()
        self.assertNotIn('99', texto)
        self.assertNotIn('"nunca"', texto)
        self.assertGreater(res.stats.dead_code, 0)

    def test_reporte_y_json(self):
        res = optimizar_main('int x = 10 + 20; System.out.println(x);')
        self.assertIn('Cuádruplos originales', res.summary_text())
        data = res.to_dict()
        json.dumps(data, ensure_ascii=False)
        self.assertIn('stats', data)
        self.assertIn('optimized', data)


class TestEjecucionOptimizada(unittest.TestCase):
    """Comprueba que todos los programas optimizados producen exactamente la misma salida."""

    def test_programas_ci_optimizados(self):
        programas = sorted(glob.glob(os.path.join(PROGRAMAS, '*.java')))
        self.assertTrue(programas)
        for ruta in programas:
            nombre = os.path.basename(ruta)
            with self.subTest(programa=nombre):
                r = analyze(leer(ruta))
                self.assertTrue(r.ok)
                opt = optimize_intermediate(r.intermediate)
                esperado = leer(ruta[:-5] + '.salida')
                self.assertEqual(ejecutar(opt.optimized), esperado)
                self.assertLessEqual(opt.stats.quads_after, opt.stats.quads_before)

    def test_ejemplo_intermedio_optimizado(self):
        r = analyze(leer(os.path.join(EJEMPLOS, 'Intermedio.java')))
        opt = optimize_intermediate(r.intermediate)
        self.assertEqual(ejecutar(opt.optimized), 'otro\n136.0menor\n')


if __name__ == '__main__':
    unittest.main()