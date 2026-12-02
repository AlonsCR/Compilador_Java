import json
import sys

from . import analyze

USO = ("uso: python -m java_analyzer Archivo.java [--json] [--ci] [--cuadruplos] [--triplos] [--asm] [-o salida]\n"
       "  --json        resultado completo en JSON\n"
       "  --ci          código intermedio (código de tres direcciones)\n"
       "  --cuadruplos  código intermedio como tabla de cuádruplos\n"
       "  --triplos     código intermedio como tabla de triplos\n"
       "  --asm         código ensamblador x86 (NASM)\n"
       "  -o, --out     guardar el ensamblador (con --asm) o el JSON en un archivo")


def _extract_out_path(argv):
    for i, arg in enumerate(argv):
        if arg in ('-o', '--out') and i + 1 < len(argv):
            return argv[i + 1]
        if arg.startswith('--out='):
            return arg.split('=', 1)[1]
    return None


def main(argv):
    if len(argv) < 2:
        print(USO)
        return 2
    out_path = _extract_out_path(argv)
    with open(argv[1], encoding='utf-8-sig') as f:
        result = analyze(f.read())
    if '--json' in argv:
        payload = json.dumps(result.to_dict(), ensure_ascii=False, indent=2)
        if out_path:
            with open(out_path, 'w', encoding='utf-8') as out_f:
                out_f.write(payload)
        else:
            print(payload)
        return 0 if result.ok else 1
    for d in result.diagnostics:
        print(d)
    print('Sin errores' if result.ok else f"{len(result.errors)} error(es), {len(result.warnings)} advertencia(s)")
    wants = [flag for flag in ('--ci', '--cuadruplos', '--triplos', '--asm') if flag in argv]
    if wants and result.intermediate is None:
        print('\nNo se genera código intermedio ni ensamblador porque el programa tiene errores.')
    elif wants:
        ci = result.intermediate
        if '--ci' in wants:
            print('\n=== Código de tres direcciones ===')
            print(ci.text())
        if '--cuadruplos' in wants:
            print('\n=== Cuádruplos ===')
            print(ci.table('cuadruplos'))
        if '--triplos' in wants:
            print('\n=== Triplos ===')
            print(ci.table('triplos'))
        if '--asm' in wants and result.assembly is not None:
            if out_path:
                with open(out_path, 'w', encoding='utf-8') as out_f:
                    out_f.write(result.assembly.asm)
                print(f"\nEnsamblador guardado en: {out_path}")
            else:
                print('\n=== Ensamblador x86 (NASM) ===')
                print(result.assembly.asm)
    return 0 if result.ok else 1


if __name__ == '__main__':
    sys.exit(main(sys.argv))