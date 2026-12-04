"""Última fase: ensamblar y enlazar el código generado para obtener un .exe de Windows.

    programa.asm  --nasm -f win32-->  programa.obj  --gcc (MinGW 32 bits)-->  programa.exe

<<<<<<< HEAD
Herramientas necesarias (se buscan en el PATH; también se pueden indicar con las variables de
entorno NASM y JAVA_CC):
=======
Herramientas necesarias. Se buscan, en este orden, en las variables de entorno NASM y JAVA_CC, en la
carpeta `herramientas` (incluida en el proyecto y dentro de CompiladorJava.exe) y en el PATH:
>>>>>>> ejecutables

    Windows   NASM (https://nasm.us o `winget install nasm`) y MinGW de 32 bits
              (MSYS2: `pacman -S mingw-w64-i686-gcc`, usar la terminal "MSYS2 MINGW32")
    macOS     `brew install nasm mingw-w64`      (genera el .exe para Windows)
    Linux     `sudo apt install nasm gcc-mingw-w64-i686`
"""
<<<<<<< HEAD
=======
import glob
>>>>>>> ejecutables
import os
import shutil
import subprocess
import sys
from dataclasses import dataclass, field
from typing import List, Optional

NASM_CANDIDATES = ['nasm', r'C:\Program Files\NASM\nasm.exe', r'C:\Program Files (x86)\NASM\nasm.exe']
CC_CANDIDATES = ['i686-w64-mingw32-gcc', 'gcc', r'C:\msys64\mingw32\bin\gcc.exe']

<<<<<<< HEAD
=======
# Sin esto, la interfaz (que no tiene consola) abre una ventana negra por cada herramienta.
SIN_VENTANA = getattr(subprocess, 'CREATE_NO_WINDOW', 0)

>>>>>>> ejecutables

@dataclass
class BuildResult:
    ok: bool
    exe: Optional[str] = None
    obj: Optional[str] = None
    asm: Optional[str] = None
    commands: List[str] = field(default_factory=list)
    messages: List[str] = field(default_factory=list)


def _which(cands):
    for c in cands:
        if os.path.isabs(c):
            if os.path.exists(c):
                return c
        else:
            p = shutil.which(c)
            if p:
                return p
    return None


<<<<<<< HEAD
def find_nasm():
    env = os.environ.get('NASM')
    return env if env else _which(NASM_CANDIDATES)
=======
def tool_dirs():
    """Carpetas `herramientas` posibles: la del proyecto, o la incluida en el .exe y la que está a su lado."""
    if getattr(sys, 'frozen', False):
        bases = [getattr(sys, '_MEIPASS', ''), os.path.dirname(os.path.abspath(sys.executable))]
    else:
        bases = [os.path.dirname(os.path.dirname(os.path.abspath(__file__)))]
    return [os.path.join(b, 'herramientas') for b in bases]


def _local(*patterns):
    return [p for d in tool_dirs() for pat in patterns
            for p in sorted(glob.glob(os.path.join(glob.escape(d), *pat.split('/'))))]


def _run(cmd, timeout):
    # El gcc de MSYS2 necesita su propia carpeta en el PATH para encontrar sus DLL.
    env = dict(os.environ)
    folder = os.path.dirname(cmd[0])
    if folder:
        env['PATH'] = folder + os.pathsep + env.get('PATH', '')
    return subprocess.run(cmd, capture_output=True, text=True, errors='replace', timeout=timeout,
                          stdin=subprocess.DEVNULL, env=env, creationflags=SIN_VENTANA)


def find_nasm():
    env = os.environ.get('NASM')
    return env if env else _which(_local('nasm.exe', 'nasm*/nasm.exe') + NASM_CANDIDATES)
>>>>>>> ejecutables


def _targets_win32(cc):
    try:
<<<<<<< HEAD
        out = subprocess.run([cc, '-dumpmachine'], capture_output=True, text=True, timeout=20)
=======
        out = _run([cc, '-dumpmachine'], 20)
>>>>>>> ejecutables
    except (OSError, subprocess.SubprocessError):
        return False
    machine = out.stdout.strip().lower()
    return machine.startswith(('i686', 'i386', 'i586')) and ('mingw' in machine or 'w64' in machine
                                                            or 'windows' in machine)


def find_linker():
    env = os.environ.get('JAVA_CC')
    if env:
        return env
<<<<<<< HEAD
    for c in CC_CANDIDATES:
=======
    for c in _local('*/bin/gcc.exe') + CC_CANDIDATES:
>>>>>>> ejecutables
        p = _which([c])
        if p and _targets_win32(p):
            return p
    return None


def _install_hint():
    if sys.platform == 'darwin':
        return 'Instala las herramientas con:  brew install nasm mingw-w64'
    if sys.platform.startswith('win'):
<<<<<<< HEAD
        return ('Instala NASM (winget install nasm) y MinGW de 32 bits con MSYS2 '
                '(pacman -S mingw-w64-i686-gcc), y ejecuta desde la terminal "MSYS2 MINGW32".')
=======
        return ('Revisa que la carpeta «herramientas» del proyecto esté completa '
                '(un antivirus pudo borrar archivos), o agrega NASM y MinGW de 32 bits al PATH.')
>>>>>>> ejecutables
    return 'Instala las herramientas con:  sudo apt install nasm gcc-mingw-w64-i686'


def build_exe(asm_text, exe_path, keep_obj=False):
    """Escribe el .asm junto al .exe, lo ensambla con NASM y lo enlaza con MinGW."""
    exe_path = os.path.abspath(exe_path)
    if not exe_path.lower().endswith('.exe'):
        exe_path += '.exe'
    base = exe_path[:-4]
    asm_path, obj_path = base + '.asm', base + '.obj'
    res = BuildResult(False, asm=asm_path)
    with open(asm_path, 'w', encoding='utf-8') as f:
        f.write(asm_text)

    nasm, cc = find_nasm(), find_linker()
    if nasm is None or cc is None:
        missing = [n for n, p in (('nasm', nasm), ('gcc de MinGW para 32 bits (i686)', cc)) if p is None]
        res.messages.append('No se encontró: ' + ', '.join(missing) + '.')
        res.messages.append(_install_hint())
        res.messages.append(f'El ensamblador quedó en {asm_path}')
        return res

    steps = [
        [nasm, '-f', 'win32', asm_path, '-o', obj_path],
        [cc, obj_path, '-o', exe_path, '-static-libgcc'],
    ]
    for cmd in steps:
        res.commands.append(' '.join(f'"{c}"' if ' ' in c else c for c in cmd))
        try:
<<<<<<< HEAD
            p = subprocess.run(cmd, capture_output=True, text=True, timeout=120)
=======
            p = _run(cmd, 120)
>>>>>>> ejecutables
        except (OSError, subprocess.SubprocessError) as e:
            res.messages.append(f'No se pudo ejecutar {cmd[0]}: {e}')
            return res
        if p.returncode != 0:
            res.messages.append(f'Falló: {res.commands[-1]}')
            res.messages.extend(l for l in (p.stdout + p.stderr).splitlines() if l.strip())
            return res
    if not keep_obj:
        try:
            os.remove(obj_path)
        except OSError:
            pass
    else:
        res.obj = obj_path
    res.ok = True
    res.exe = exe_path
    return res
