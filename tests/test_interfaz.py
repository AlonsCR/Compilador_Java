"""Pruebas de la interfaz gráfica. Se omiten si no hay pantalla disponible."""
import os
import sys
<<<<<<< HEAD
=======
import tempfile
import time
>>>>>>> ejecutables
import unittest
from unittest import mock

RAIZ = os.path.join(os.path.dirname(__file__), '..')
sys.path.insert(0, RAIZ)

try:
    import tkinter as tk
    import compilador_gui as gui
<<<<<<< HEAD
=======
    from java_analyzer import BuildResult
>>>>>>> ejecutables
except ImportError as e:
    raise unittest.SkipTest(f'tkinter no está disponible: {e}')


class TestInterfaz(unittest.TestCase):
    def setUp(self):
        try:
            self.raiz = tk.Tk()
        except tk.TclError as e:
            self.skipTest(f'sin pantalla: {e}')
        self.raiz.withdraw()
        self.app = gui.App(self.raiz)
        self.raiz.update()

    def tearDown(self):
        self.app.cerrar()

    def compilar(self, nombre):
        self.app.cargar(os.path.join(RAIZ, 'ejemplos', nombre), ejemplo=True)
        self.app.compilar(animar=False)
        self.raiz.update()
        return [e for e, _ in self.app.estados]

    def test_programa_correcto(self):
        self.assertEqual(self.compilar('Optimizacion.java'), ['ok'] * 6 + ['pendiente'])
        r = self.app.resultado
        self.assertEqual(len(self.app.tabla_tokens.tv.get_children()), len(r.tokens) - 1)
        self.assertEqual(len(self.app.tabla_cuad.tv.get_children()), len(r.intermediate))
        self.assertEqual(len(self.app.arbol.posiciones), sum(1 for _ in self.app.recorrer(r.ast)))
        self.assertEqual(self.app.texto_asm.t.get('1.0', 'end').strip(), r.assembly.asm.strip())

    def test_programa_con_errores(self):
        self.assertEqual(self.compilar('Errores.java'), ['error'] * 3 + ['omitida'] * 4)
        self.assertEqual(len(self.app.tabla_diag.tv.get_children()), len(self.app.resultado.diagnostics))
        self.assertTrue(self.app.editor.tag_ranges('error'))
        self.assertEqual(str(self.app.boton_exe.cget('state')), 'disabled')

    def test_programa_no_soportado_por_el_ensamblador(self):
        self.assertEqual(self.compilar('Correcto.java')[3:], ['ok', 'ok', 'aviso', 'omitida'])
        self.assertIn('ArrayList', self.app.aviso_asm.cget('text'))

    def test_todos_los_ejemplos(self):
        for ruta in self.app.ejemplos():
            with self.subTest(ejemplo=os.path.basename(ruta)):
                estados = self.compilar(os.path.basename(ruta))
                self.assertEqual(self.app.resultado.ok, 'error' not in estados)

    def test_seleccion_ubica_la_linea(self):
        self.compilar('Errores.java')
        tv = self.app.tabla_diag.tv
        fila = tv.get_children()[3]
        tv.selection_set(fila)
        self.raiz.update()
        self.assertEqual(self.app.editor.index('insert').split('.')[0], str(tv.item(fila, 'values')[0]))

    def test_editar_marca_el_resultado_como_desactualizado(self):
        self.compilar('Optimizacion.java')
        self.assertFalse(self.app.desactualizado or self.app.sin_guardar)
        self.app.editor.insert('end', '// cambio')
        self.raiz.update()
        self.assertTrue(self.app.desactualizado and self.app.sin_guardar)

    def test_sin_herramientas_avisa(self):
        self.compilar('Optimizacion.java')
        with mock.patch.object(gui, 'find_nasm', return_value=None):
            self.app.generar_exe()
        self.assertEqual(self.app.estados[6], ('aviso', 'faltan herramientas'))

<<<<<<< HEAD
=======
    def test_generar_pregunta_donde_guardar(self):
        # Las herramientas se simulan: aquí solo se prueba el recorrido de la interfaz.
        for nombre in ('Intermedio', 'Optimizacion'):
            with self.subTest(ejemplo=nombre), tempfile.TemporaryDirectory() as d:
                self.compilar(nombre + '.java')
                self.assertEqual(str(self.app.boton_exe.cget('state')), 'normal')
                destino = os.path.join(d, 'elegido.exe')
                with mock.patch.object(gui, 'find_nasm', return_value='nasm'), \
                        mock.patch.object(gui, 'find_linker', return_value='gcc'), \
                        mock.patch.object(gui.filedialog, 'asksaveasfilename', return_value=destino) as dialogo, \
                        mock.patch.object(gui, 'build_exe', return_value=gui_resultado(destino)) as construir:
                    self.app.generar_exe()
                    limite = time.time() + 5
                    while self.app.construyendo and time.time() < limite:
                        self.raiz.update()
                        time.sleep(0.01)
                self.assertEqual(dialogo.call_args.kwargs['initialfile'], nombre + '.exe')
                construir.assert_called_once_with(self.app.resultado.assembly.asm, destino)
                self.assertEqual(self.app.estados[6], ('ok', 'generado'))
                self.assertEqual(str(self.app.boton_correr.cget('state')), 'normal')

    def test_la_fase_ejecutable_explica_por_que_no_se_puede(self):
        self.compilar('Correcto.java')
        self.assertEqual(str(self.app.boton_exe.cget('state')), 'disabled')
        self.assertIn('ArrayList', self.app.texto_exe.t.get('1.0', 'end'))
        self.compilar('Errores.java')
        self.assertIn('tiene errores', self.app.texto_exe.t.get('1.0', 'end'))


def gui_resultado(exe):
    return BuildResult(True, exe=exe)

>>>>>>> ejecutables

if __name__ == '__main__':
    unittest.main()
