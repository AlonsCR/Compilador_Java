import json
import sys

from . import analyze

USO = ("uso: python -m java_analyzer Archivo.java [--json] [--ci] [--cuadruplos] [--triplos]\n"
       "  --json        resultado completo en JSON\n"
       "  --ci          código intermedio (código de tres direcciones)\n"
       "  --cuadruplos  código intermedio como tabla de cuádruplos\n"
       "  --triplos     código intermedio como tabla de triplos")


def main(argv):
    if len(argv) < 2:
        print(USO)
        return 2
    # utf-8-sig ignora el BOM que agregan algunos editores de Windows (Bloc de notas).
    with open(argv[1], encoding='utf-8-sig') as f:
        result = analyze(f.read())
    if '--json' in argv:
        print(json.dumps(result.to_dict(), ensure_ascii=False, indent=2))
        return 0 if result.ok else 1
    for d in result.diagnostics:
        print(d)
    print('Sin errores' if result.ok else f"{len(result.errors)} error(es), {len(result.warnings)} advertencia(s)")
    wants = [flag for flag in ('--ci', '--cuadruplos', '--triplos') if flag in argv]
    if wants and result.intermediate is None:
        print('\nNo se genera código intermedio porque el programa tiene errores.')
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
    return 0 if result.ok else 1


if __name__ == '__main__':
    sys.exit(main(sys.argv))
