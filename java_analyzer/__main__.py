import json
import sys

from . import analyze, optimize_intermediate

USO = ("uso: python -m java_analyzer Archivo.java [--json] [--ci] [--cuadruplos] [--triplos] [--opt]\n"
       "  --json        resultado completo en JSON\n"
       "  --ci          código intermedio (código de tres direcciones)\n"
       "  --cuadruplos  código intermedio como tabla de cuádruplos\n"
       "  --triplos     código intermedio como tabla de triplos\n"
       "  --opt         optimizar código intermedio y mostrar métricas")


def main(argv):
    if len(argv) < 2:
        print(USO)
        return 2
    # utf-8-sig ignora el BOM que agregan algunos editores de Windows (Bloc de notas).
    with open(argv[1], encoding='utf-8-sig') as f:
        result = analyze(f.read())
    if '--json' in argv:
        payload = result.to_dict()
        if '--opt' in argv and result.intermediate is not None:
            payload['optimization'] = optimize_intermediate(result.intermediate).to_dict()
        print(json.dumps(payload, ensure_ascii=False, indent=2))
        return 0 if result.ok else 1
    for d in result.diagnostics:
        print(d)
    print('Sin errores' if result.ok else f"{len(result.errors)} error(es), {len(result.warnings)} advertencia(s)")
    wants = [flag for flag in ('--ci', '--cuadruplos', '--triplos', '--opt') if flag in argv]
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
        if '--opt' in wants:
            opt = optimize_intermediate(ci)
            print('\n=== Métricas de Optimización ===')
            print(opt.summary_text())
            print('\n=== Código de tres direcciones (Optimizado) ===')
            print(opt.optimized.text())
            print('\n=== Cuádruplos (Optimizados) ===')
            print(opt.optimized.table('cuadruplos'))
    return 0 if result.ok else 1


if __name__ == '__main__':
    sys.exit(main(sys.argv))