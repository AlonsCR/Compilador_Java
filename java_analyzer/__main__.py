import json
import os
import sys

from . import analyze
from .executable import build_exe

USO = """uso: python -m java_analyzer Archivo.java [opciones]
  --json        resultado completo en JSON
  --ci          código intermedio (código de tres direcciones)
  --cuadruplos  código intermedio como tabla de cuádruplos
  --triplos     código intermedio como tabla de triplos
  --opt         código intermedio optimizado y resumen de optimizaciones
  --asm         código ensamblador x86 (NASM, Win32)
  --exe         genera el ejecutable de Windows (necesita nasm y MinGW de 32 bits)
  -o, --out     archivo de salida: el .asm (con --asm), el .exe (con --exe) o el JSON"""

FLAGS = ('--ci', '--cuadruplos', '--triplos', '--opt', '--asm', '--exe')


def _extract_out_path(argv):
    for i, arg in enumerate(argv):
        if arg in ('-o', '--out') and i + 1 < len(argv):
            return argv[i + 1]
        if arg.startswith('--out='):
            return arg.split('=', 1)[1]
    return None


def _write(path, text):
    with open(path, 'w', encoding='utf-8') as f:
        f.write(text)


def main(argv):
    if len(argv) < 2 or argv[1] in ('-h', '--help'):
        print(USO)
        return 2
    out_path = _extract_out_path(argv)
    with open(argv[1], encoding='utf-8-sig') as f:
        result = analyze(f.read())
    if '--json' in argv:
        payload = json.dumps(result.to_dict(), ensure_ascii=False, indent=2)
        if out_path:
            _write(out_path, payload)
        else:
            print(payload)
        return 0 if result.ok else 1
    for d in result.diagnostics:
        print(d)
    print('Sin errores' if result.ok else f"{len(result.errors)} error(es), {len(result.warnings)} advertencia(s)")
    wants = [flag for flag in FLAGS if flag in argv]
    if not wants:
        return 0 if result.ok else 1
    if result.intermediate is None:
        print('\nNo se genera código porque el programa tiene errores.')
        return 1

    ci, opt, asm = result.intermediate, result.optimized, result.assembly
    if '--ci' in wants:
        print('\n=== Código de tres direcciones ===')
        print(ci.text())
    if '--cuadruplos' in wants:
        print('\n=== Cuádruplos ===')
        print(ci.table('cuadruplos'))
    if '--triplos' in wants:
        print('\n=== Triplos ===')
        print(ci.table('triplos'))
    if '--opt' in wants:
        print('\n=== Código intermedio optimizado ===')
        print(opt.text())
        print(f'\n=== Optimización: {opt.original_size} -> {len(opt.quads)} cuádruplos ===')
        for name, n in sorted(opt.report.items(), key=lambda kv: -kv[1]):
            print(f'  {name}: {n}')
        print(f'  mirilla (sobre el ensamblador): {asm.peephole}')

    if ('--asm' in wants or '--exe' in wants) and asm.errors:
        print('\nEl generador de ensamblador no soporta todo el programa:')
        for e in asm.errors:
            print(f'  - {e}')

    if '--asm' in wants:
        if out_path and '--exe' not in wants:
            _write(out_path, asm.asm)
            print(f'\nEnsamblador guardado en: {out_path}')
        else:
            print('\n=== Ensamblador x86 (NASM, Win32) ===')
            print(asm.asm)

    if '--exe' in wants:
        if not asm.ok:
            print('\nNo se genera el .exe.')
            return 1
        exe = out_path or os.path.splitext(argv[1])[0] + '.exe'
        b = build_exe(asm.asm, exe)
        print()
        for c in b.commands:
            print(f'$ {c}')
        for m in b.messages:
            print(m)
        if not b.ok:
            return 1
        print(f'Ejecutable generado: {b.exe}')
    return 0 if result.ok else 1


if __name__ == '__main__':
    sys.exit(main(sys.argv))
