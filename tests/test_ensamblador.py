"""Pruebas del generador de ensamblador y del .exe.

Si están instalados nasm y un gcc capaz de generar binarios de 32 bits para Linux
(gcc-multilib), el mismo .asm se ensambla como ELF de 32 bits, se renombran los símbolos de C
(en Win32 llevan '_' al inicio) y se ejecuta: así se compara lo que imprime contra la salida
real de Java (.salida) sin necesitar Windows. Si está MinGW (i686-w64-mingw32-gcc) también se
genera el .exe de Windows. Las pruebas que necesitan herramientas se omiten si no están.
"""
import glob
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
<<<<<<< HEAD
=======
from unittest import mock
>>>>>>> ejecutables

AQUI = os.path.dirname(__file__)
sys.path.insert(0, os.path.join(AQUI, '..'))

<<<<<<< HEAD
from java_analyzer import analyze, build_exe
=======
from java_analyzer import analyze, build_exe, executable
from java_analyzer.executable import find_linker, find_nasm
>>>>>>> ejecutables

PROGRAMAS = sorted(glob.glob(os.path.join(AQUI, 'programas_exe', '*.java')))
SOPORTADOS_CI = ['Control.java', 'Tipos.java', 'Arreglos.java']


def leer(ruta):
    with open(ruta, encoding='utf-8') as f:
        return f.read()


def puede_ejecutar_elf32():
    if not (shutil.which('nasm') and shutil.which('gcc') and shutil.which('objcopy')):
        return False
    if not sys.platform.startswith('linux'):
        return False
    with tempfile.TemporaryDirectory() as d:
        c = os.path.join(d, 'a.c')
        with open(c, 'w') as f:
            f.write('int main(void){return 0;}')
        p = subprocess.run(['gcc', '-m32', c, '-o', os.path.join(d, 'a')], capture_output=True)
        return p.returncode == 0


def ejecutar_como_elf32(asm, entrada=''):
    """Ensambla el .asm de Win32 como ELF de 32 bits y lo ejecuta. Devuelve la salida."""
    with tempfile.TemporaryDirectory() as d:
        src, obj, stub, exe = (os.path.join(d, n) for n in ('p.asm', 'p.o', 'stub.c', 'p'))
        with open(src, 'w', encoding='utf-8') as f:
            f.write(asm)
        subprocess.run(['nasm', '-f', 'elf32', src, '-o', obj], check=True, capture_output=True)
        renames = ['--redefine-sym', '_main=main',
                   '--redefine-sym', '_SetConsoleOutputCP@4=SetConsoleOutputCP_stub']
        for sym in re.findall(r'^extern (_\w+)$', asm, re.M):
            renames += ['--redefine-sym', f'{sym}={sym[1:]}']
        subprocess.run(['objcopy', *renames, obj], check=True, capture_output=True)
        with open(stub, 'w') as f:
            f.write('__attribute__((stdcall)) int SetConsoleOutputCP_stub(int c) { return 1; }\n')
        subprocess.run(['gcc', '-m32', '-no-pie', '-z', 'noexecstack', stub, obj, '-o', exe, '-lm'],
                       check=True, capture_output=True)
        p = subprocess.run([exe], input=entrada.encode('utf-8'), capture_output=True, timeout=20)
        return p.stdout.decode('utf-8')


class TestGeneracion(unittest.TestCase):
    def test_programas_soportados_sin_errores(self):
        for ruta in PROGRAMAS:
            with self.subTest(programa=os.path.basename(ruta)):
                a = analyze(leer(ruta)).assembly
                self.assertTrue(a.ok, a.errors)
                self.assertIn('global _main', a.asm)
                self.assertGreater(a.peephole, 0)

    def test_construcciones_no_soportadas_se_reportan(self):
        a = analyze(leer(os.path.join(AQUI, 'programas_ci', 'Objetos.java'))).assembly
        self.assertFalse(a.ok)
        self.assertTrue(any('ArrayList' in e for e in a.errors))
        a = analyze(leer(os.path.join(AQUI, 'programas_ci', 'Excepciones.java'))).assembly
        self.assertTrue(any('excepciones' in e for e in a.errors))

    def test_sin_main(self):
        a = analyze('public class T { static int f() { return 1; } }').assembly
        self.assertFalse(a.ok)

    def test_tabla_de_metodos_virtuales(self):
        asm = analyze(leer(os.path.join(AQUI, 'programas_exe', 'Figuras.java'))).assembly.asm
        self.assertIn('_cls_Circulo:', asm)
        self.assertRegex(asm, r'dd J_Circulo_area\s+; area/0')
        self.assertRegex(asm, r'dd 0\s+; area/0')          # Figura.area es abstracto

    def test_usa_el_codigo_optimizado(self):
        a = analyze('public class T { public static void main(String[] a) { int x = 2 * 21; '
                    'System.out.println(x); } }').assembly.asm
        self.assertIn('push 42', a)
        self.assertNotIn('imul', a.split('; punto de entrada')[1].split('; Runtime')[0])


<<<<<<< HEAD
@unittest.skipUnless(shutil.which('nasm'), 'nasm no está instalado')
=======
@unittest.skipUnless(find_nasm(), 'nasm no está instalado')
>>>>>>> ejecutables
class TestNasm(unittest.TestCase):
    def test_ensambla_para_win32(self):
        for ruta in PROGRAMAS + [os.path.join(AQUI, 'programas_ci', n) for n in SOPORTADOS_CI]:
            with self.subTest(programa=os.path.basename(ruta)):
                with tempfile.TemporaryDirectory() as d:
                    src = os.path.join(d, 'p.asm')
                    with open(src, 'w', encoding='utf-8') as f:
                        f.write(analyze(leer(ruta)).assembly.asm)
<<<<<<< HEAD
                    p = subprocess.run(['nasm', '-f', 'win32', src, '-o', os.path.join(d, 'p.obj')],
=======
                    p = subprocess.run([find_nasm(), '-f', 'win32', src, '-o', os.path.join(d, 'p.obj')],
>>>>>>> ejecutables
                                       capture_output=True, text=True)
                    self.assertEqual(p.returncode, 0, p.stderr)


@unittest.skipUnless(puede_ejecutar_elf32(), 'se necesita nasm, objcopy y gcc -m32 en Linux')
class TestEjecucion(unittest.TestCase):
    """Ejecuta el código máquina generado y compara con la salida real de Java."""

    def test_salida_igual_a_java(self):
        rutas = PROGRAMAS + [os.path.join(AQUI, 'programas_ci', n) for n in SOPORTADOS_CI]
        for ruta in rutas:
            with self.subTest(programa=os.path.basename(ruta)):
                asm = analyze(leer(ruta)).assembly.asm
                entrada = ruta[:-5] + '.entrada'
                entrada = leer(entrada) if os.path.exists(entrada) else ''
                self.assertEqual(ejecutar_como_elf32(asm, entrada), leer(ruta[:-5] + '.salida'))


<<<<<<< HEAD
@unittest.skipUnless(shutil.which('nasm') and shutil.which('i686-w64-mingw32-gcc'),
                     'se necesita nasm y MinGW (i686-w64-mingw32-gcc)')
=======
class TestHerramientas(unittest.TestCase):
    def test_se_buscan_en_la_carpeta_herramientas(self):
        with tempfile.TemporaryDirectory() as d:
            nasm = os.path.join(d, 'nasm-2.16.03', 'nasm.exe')
            gcc = os.path.join(d, 'w64devkit', 'bin', 'gcc.exe')
            for ruta in (nasm, gcc):
                os.makedirs(os.path.dirname(ruta))
                open(ruta, 'w').close()
            with mock.patch.object(executable, 'tool_dirs', return_value=[d]), \
                    mock.patch.object(executable, '_targets_win32', side_effect=lambda cc: cc == gcc), \
                    mock.patch.dict(os.environ, {'NASM': '', 'JAVA_CC': ''}):
                self.assertEqual(find_nasm(), nasm)
                self.assertEqual(find_linker(), gcc)

    def test_sin_herramientas_conserva_el_asm(self):
        with tempfile.TemporaryDirectory() as d, \
                mock.patch.object(executable, 'find_nasm', return_value=None), \
                mock.patch.object(executable, 'find_linker', return_value=None):
            r = build_exe('; prueba', os.path.join(d, 'p.exe'))
            self.assertFalse(r.ok)
            self.assertTrue(os.path.exists(r.asm))


@unittest.skipUnless(find_nasm() and find_linker(), 'se necesita nasm y MinGW de 32 bits')
>>>>>>> ejecutables
class TestExe(unittest.TestCase):
    def test_genera_exe_de_windows(self):
        with tempfile.TemporaryDirectory() as d:
            asm = analyze(leer(PROGRAMAS[0])).assembly.asm
            r = build_exe(asm, os.path.join(d, 'programa.exe'))
            self.assertTrue(r.ok, r.messages)
            with open(r.exe, 'rb') as f:
                cabecera = f.read(2)
            self.assertEqual(cabecera, b'MZ')
            self.assertTrue(os.path.exists(os.path.join(d, 'programa.asm')))

<<<<<<< HEAD
=======
    @unittest.skipUnless(sys.platform.startswith('win'), 'el .exe solo se ejecuta en Windows')
    def test_salida_del_exe_igual_a_java(self):
        for ruta in PROGRAMAS + [os.path.join(AQUI, 'programas_ci', n) for n in SOPORTADOS_CI]:
            with self.subTest(programa=os.path.basename(ruta)), tempfile.TemporaryDirectory() as d:
                r = build_exe(analyze(leer(ruta)).assembly.asm, os.path.join(d, 'programa.exe'))
                self.assertTrue(r.ok, r.messages)
                entrada = ruta[:-5] + '.entrada'
                entrada = leer(entrada) if os.path.exists(entrada) else ''
                p = subprocess.run([r.exe], input=entrada.encode('utf-8'), capture_output=True, timeout=20)
                self.assertEqual(p.stdout.decode('utf-8').replace('\r\n', '\n'), leer(ruta[:-5] + '.salida'))

    def test_ejemplos_compilables(self):
        for nombre in ('Intermedio.java', 'Optimizacion.java'):
            with self.subTest(ejemplo=nombre), tempfile.TemporaryDirectory() as d:
                a = analyze(leer(os.path.join(AQUI, '..', 'ejemplos', nombre))).assembly
                r = build_exe(a.asm, os.path.join(d, 'programa.exe'))
                self.assertTrue(r.ok, r.messages)

>>>>>>> ejecutables

if __name__ == '__main__':
    unittest.main()
