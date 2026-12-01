import json
import sys

from . import analyze


def main(argv):
    if len(argv) < 2:
        print("uso: python -m java_analyzer Archivo.java [--json]")
        return 2
    with open(argv[1], encoding='utf-8') as f:
        result = analyze(f.read())
    if '--json' in argv:
        print(json.dumps(result.to_dict(), ensure_ascii=False, indent=2))
    else:
        for d in result.diagnostics:
            print(d)
        print('Sin errores' if result.ok else f"{len(result.errors)} error(es), {len(result.warnings)} advertencia(s)")
    return 0 if result.ok else 1


if __name__ == '__main__':
    sys.exit(main(sys.argv))
