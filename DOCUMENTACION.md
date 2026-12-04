# Analizador léxico, sintáctico y semántico de Java

Analizador de código fuente Java escrito en Python 3.8+ puro, sin dependencias externas. Solo contiene la lógica: recibe el código como texto y devuelve tokens, árbol sintáctico (AST), tabla de símbolos y diagnósticos. El paquete `java_analyzer` no tiene interfaz gráfica; otra capa consume sus resultados. La interfaz incluida es [`compilador_gui.py`](compilador_gui.py) (ver [Interfaz gráfica](#interfaz-gráfica)).

## Estructura

```
analizador_java/
├── java_analyzer/
│   ├── __init__.py        API pública: analyze, tokenize
│   ├── __main__.py        Uso por consola (opcional, para pruebas)
│   ├── analyzer.py        Orquesta las fases y arma el resultado
│   ├── tokens.py          Tipos de token, palabras reservadas, operadores
│   ├── lexer.py           Análisis léxico
│   ├── parser.py          Análisis sintáctico (descenso recursivo) → AST
│   ├── nodes.py           Clase Node del AST
│   ├── semantic.py        Análisis semántico, tabla de símbolos, tipos
│   ├── javalib.py         Modelo de la biblioteca estándar de Java
│   ├── spelling.py        Detección de palabras mal escritas (Damerau-Levenshtein)
│   ├── diagnostics.py     Diagnóstico y colector de diagnósticos
│   ├── intermediate.py    Generación de código intermedio (ver CODIGO_INTERMEDIO.md)
│   ├── optimizer.py       Optimización del código intermedio (ver OPTIMIZACION.md)
│   ├── assembler.py       Generación de ensamblador x86 y mirilla (ver ENSAMBLADOR.md)
│   ├── runtime_asm.py     Rutinas de apoyo en ensamblador que usa el programa generado
│   └── executable.py      Ensamblado con NASM y enlazado con MinGW → .exe
├── ejemplos/              Programas Java de prueba
└── tests/                 Pruebas unitarias (programas_ci/ e interprete_ci.py: código intermedio;
                           programas_exe/: programas que se compilan a .exe y se ejecutan)
```

## Uso desde Python

```python
from java_analyzer import analyze

resultado = analyze(codigo_java)

resultado.ok            # True si no hay errores (las advertencias no cuentan)
resultado.errors        # lista de Diagnostic con severity == 'error'
resultado.warnings      # lista de Diagnostic con severity == 'advertencia'
resultado.diagnostics   # todos, ordenados por línea y columna
resultado.by_phase('léxico')   # 'léxico' | 'sintáctico' | 'semántico'
resultado.summary()     # conteo de errores y advertencias por fase
resultado.tokens        # lista de Token (incluye EOF al final)
resultado.symbols       # tabla de símbolos (lista de Symbol)
resultado.ast           # raíz del AST (Node 'CompilationUnit')
resultado.intermediate  # código intermedio (IntermediateCode), None si hay errores
resultado.to_dict()     # todo lo anterior como dict listo para json.dumps
```

Solo el análisis léxico:

```python
from java_analyzer import tokenize
tokens, diagnosticos = tokenize(codigo_java)
```

Desde consola:

```
python -m java_analyzer Archivo.java          # lista de diagnósticos
python -m java_analyzer Archivo.java --json   # resultado completo en JSON
python -m java_analyzer Archivo.java --ci     # código de tres direcciones (también --cuadruplos y --triplos)
```

Pruebas:

```
python -m unittest discover -s tests -v
```

## Formato de salida (`to_dict()`)

```json
{
  "ok": false,
  "summary": {"léxico": {"errores": 0, "advertencias": 0}, "sintáctico": {...}, "semántico": {...}},
  "diagnostics": [
    {"phase": "sintáctico", "severity": "error",
     "message": "Palabra reservada mal escrita: 'whiel'. ¿Quisiste decir 'while'?",
     "line": 12, "column": 9, "suggestion": "while"}
  ],
  "tokens": [{"type": "PALABRA_RESERVADA", "value": "public", "line": 1, "column": 1}],
  "symbols": [{"name": "edad", "category": "variable local", "type": "int",
               "scope": "Main.main", "line": 10, "column": 13, "modifiers": []}],
  "ast": {"kind": "CompilationUnit", "line": 1, "column": 1, "package": null, "imports": [], "types": [...]},
  "intermediate": {"text": [...], "quadruples": [...], "triples": [...], "classes": {...}, "functions": [...]},
  "optimized": {"text": [...], "quadruples": [...], "report": {"plegado de constantes": 6}, "original_size": 44, "size": 29},
  "assembly": {"ok": true, "entry": "Main.main", "errors": [], "peephole": 6, "instructions": 120, "asm": "..."}
}
```

### Diagnóstico

| Campo | Descripción |
|---|---|
| `phase` | `léxico`, `sintáctico` o `semántico` |
| `severity` | `error` o `advertencia` |
| `message` | Mensaje en español |
| `line`, `column` | Posición, ambas empiezan en 1 |
| `suggestion` | Corrección propuesta (palabra correcta, símbolo faltante, etc.) o `null` |

La UI puede usar `suggestion` para ofrecer un "corregir" automático.

### Tipos de token

`PALABRA_RESERVADA`, `IDENTIFICADOR`, `LITERAL_ENTERO`, `LITERAL_LONG`, `LITERAL_FLOAT`, `LITERAL_DOUBLE`, `LITERAL_CARACTER`, `LITERAL_CADENA`, `LITERAL_BOOLEANO`, `LITERAL_NULO`, `OPERADOR`, `SEPARADOR`, `FIN_DE_ARCHIVO`.

`to_dict()` omite el token de fin de archivo.

### Categorías de la tabla de símbolos

`clase`, `interfaz`, `enum`, `atributo`, `constante enum`, `método`, `constructor`, `parámetro`, `variable local`, `variable de patrón`.

En métodos y constructores, `type` contiene la firma, por ejemplo `int suma(int, int)`. El campo `scope` indica dónde vive el símbolo: `global`, `NombreClase` o `NombreClase.metodo`.

Los tipos se representan como texto: `int`, `String`, `int[]`, `List<String>`. El valor `?` significa tipo desconocido (por un error previo o una clase externa).

## Fase léxica

Convierte el texto en tokens. Reconoce todas las palabras reservadas de Java, identificadores con Unicode, literales decimales, hexadecimales (`0x`), binarios (`0b`), octales, con guion bajo (`1_000`), sufijos `L`, `f` y `d`, notación científica, caracteres con escapes (`\n`, `A`, octales), cadenas, bloques de texto `"""`, comentarios `//`, `/* */` y Javadoc, y todos los operadores y separadores.

Detecta:

- Cadenas, caracteres, bloques de texto y comentarios sin cerrar
- Literal de carácter vacío `''` o con varios caracteres `'ab'` (sugiere comillas dobles)
- Secuencias de escape inválidas (`\q`) o Unicode incompletas
- Números mal formados (`12abc`, `9x`), guiones bajos mal ubicados, exponentes sin dígitos
- Dígitos 8 o 9 en literales octales
- Enteros fuera de rango para `int` o `long` (sugiere el sufijo `L`)
- Caracteres no válidos (`#`, `` ` ``, comillas tipográficas “ ” con sugerencia)
- Operadores invertidos `=>` y `=<` (sugiere `>=` y `<=`)

## Fase sintáctica

Analizador de descenso recursivo que construye el AST. Cubre:

- `package`, `import` (incluye `static` y `*`), anotaciones
- Clases, interfaces, enums (con constructores y cuerpos), clases anidadas, locales y anónimas
- Genéricos en tipos y declaraciones (`Map<String, List<Integer>>`, `<T extends X>`, comodines `?`, diamante `<>`)
- Atributos, métodos, constructores, varargs, `throws`, bloques `static` e inicializadores
- Sentencias: bloques, variables locales (`var` incluido), `if/else`, `while`, `do-while`, `for`, `for-each`, `switch` clásico y con flechas `->`, `return`, `break`/`continue` con etiqueta, `throw`, `try/catch/finally`, try-with-resources, multi-catch, `synchronized`, `assert`, etiquetas
- Expresiones con la precedencia completa de Java: asignaciones compuestas, ternario, lógicos, bit a bit, relacionales, `instanceof` (con patrón), desplazamientos, aritméticos, unarios, casts, `new` de objetos y arreglos, inicializadores `{...}`, lambdas, referencias a método `::`, `Clase.class`

Detecta, entre otros:

- `;`, `)`, `]`, `}` o `(` faltantes, con posición precisa (el `;` faltante se reporta al final de la línea anterior)
- `else`, `case`, `catch` o `finally` sin su estructura
- Llaves sobrantes o sin cerrar (indica en qué línea se abrió el bloque)
- `for` con comas en lugar de punto y coma
- Expresiones que no son sentencias (`a + b;`)
- Lado izquierdo de asignación que no es variable
- Arreglos sin tamaño, `new` con primitivos
- Modificadores repetidos o incompatibles (`public private`, `abstract final`)
- `try` sin `catch` ni `finally`
- Advertencia por `;` justo después de `if`, `while` o `for`

**Recuperación de errores**: tras un error, el parser se sincroniza (en `;`, `}` o inicio de la siguiente línea) y continúa, por lo que reporta todos los errores del archivo, no solo el primero.

## Fase semántica

Recorre el AST con una tabla de símbolos por ámbitos (global → clase → método → bloque).

**Declaraciones y ámbitos**

- Variables, métodos, tipos y clases no declarados
- Variables, atributos, parámetros, métodos, constructores, clases y constantes duplicados
- Uso de variables locales sin inicializar
- Asignación a variables y atributos `final`
- Atributos o métodos no estáticos usados desde un contexto estático (`main`)
- `this` o `super` en contexto estático

**Tipos**

- Compatibilidad en asignaciones, inicializaciones, retornos y argumentos, con conversión de ampliación, boxing y unboxing, y constantes enteras que caben en `byte`, `short` o `char`
- Pérdida de precisión sin cast (`float f = 3.14;`)
- Operadores aplicados a tipos incorrectos (aritméticos, lógicos, relacionales, bit a bit, `!`, `++`)
- Condiciones de `if`, `while`, `for`, `do` y ternario que no son `boolean` (detecta `if (x = 5)` y sugiere `==`)
- Casts imposibles (`(int) "5"` sugiere `Integer.parseInt`)
- Índices y tamaños de arreglo no enteros, `[]` sobre lo que no es arreglo (sugiere `get(i)` o `charAt(i)`)
- `for-each` sobre algo no iterable o sobre un `Map`
- Genéricos con primitivos (`List<int>` sugiere `Integer`)
- Selector de `switch` inválido, etiquetas `case` duplicadas o incompatibles, más de un `default`
- `throw` y `catch` con tipos que no son excepciones, `catch` inalcanzable por uno previo más general

**Métodos y clases**

- Número y tipo de argumentos en llamadas a métodos y constructores (propios y de la biblioteca)
- Falta de `return` en métodos no `void` (con análisis de flujo: `if/else`, `while(true)`, `switch`, `try`)
- `return` con valor en `void` o constructores
- Código inalcanzable después de `return`, `break`, `continue` o `throw`
- `break` y `continue` fuera de ciclos o `switch`
- `this(...)` o `super(...)` fuera de la primera línea de un constructor
- Superclase sin constructor vacío
- Instanciar interfaces, clases abstractas, enums o clases utilitarias (`Math`)
- Clases concretas que no implementan métodos abstractos o de interfaces (incluye `Runnable`, `Comparable`, `Comparator`, `Iterable`)
- `extends` de interfaz o clase final, `implements` de clase, herencia cíclica
- Métodos sin cuerpo, métodos abstractos con cuerpo, clase no abstracta con métodos abstractos
- `@Override` que no sobrescribe nada
- Más de una clase pública por archivo

**Imports**

- Paquetes y clases inexistentes en `java.*`
- Uso de clases que requieren import (`Scanner`, `ArrayList`, etc.), indicando el import exacto

**Advertencias**

- Variables locales declaradas y nunca usadas
- Comparar `String` con `==`
- División entera entre cero

## Código intermedio

Si las tres fases anteriores no reportan errores, `analyze` genera código de tres direcciones (cuádruplos y triplos) en `resultado.intermediate`. El formato, los esquemas de traducción y las limitaciones están en [CODIGO_INTERMEDIO.md](CODIGO_INTERMEDIO.md).

## Optimización, ensamblador y .exe

Después del código intermedio, `analyze` también llena:

- `resultado.optimized`: código intermedio optimizado y el resumen de optimizaciones aplicadas. Ver [OPTIMIZACION.md](OPTIMIZACION.md).
- `resultado.assembly`: ensamblador x86 de 32 bits (NASM, Win32) generado a partir del código optimizado, con la lista de construcciones no soportadas en `errors`. Ver [ENSAMBLADOR.md](ENSAMBLADOR.md).

<<<<<<< HEAD
El `.exe` se genera con `python -m java_analyzer Archivo.java --exe` (necesita `nasm` y MinGW de 32 bits) o con `build_exe(resultado.assembly.asm, 'programa.exe')`.
=======
El `.exe` se genera con `python -m java_analyzer Archivo.java --exe` (usa `nasm` y MinGW de 32 bits, incluidos en `herramientas`) o con `build_exe(resultado.assembly.asm, 'programa.exe')`.
>>>>>>> ejecutables

## Palabras mal escritas

Se detectan en las tres capas, siempre con la palabra correcta en `suggestion`:

1. **Palabras reservadas (parser).** Cuando un identificador se parece a una palabra reservada y su contexto sintáctico corresponde a ella, se reporta y se corrige internamente para seguir analizando como si estuviera bien escrita. Así un error de dedo no provoca una avalancha de errores en cascada.
   Cubre: `import`, `package`, modificadores (`pubic`, `privte`, `statc`, `fianl`…), `class`, `interface`, `enum`, `extends`, `implements`, `throws`, `void` y primitivos (`viod`, `itn`, `Int`, `Char`), `if`, `else`, `while`, `for`, `do`, `switch`, `case`, `default`, `return`, `break`, `continue`, `throw`, `try`, `catch`, `finally`, `synchronized`, `new` e `instanceof`. También avisa cuando una palabra reservada tiene mayúsculas (`Public`).
2. **Tipos (semántico).** `Strng`, `Sting`, `string`, `Interger`, `Excepton`… se comparan contra las clases del archivo y de la biblioteca de Java.
3. **Nombres (semántico).** Variables, métodos y atributos se comparan contra los visibles en ese punto: `contdor` → `contador`, `Sytem` → `System`, `prinln` → `println`, `System.ot` → `out`, `nexInt` → `nextInt`, `lenght` → `length`, `getMesage` → `getMessage`, `ture` → `true`. En métodos sin declarar también se sugieren palabras de control (`retrun(x)` → `return`).
4. **Imports y herencia.** `java.utill` → `java.util`, `java.util.Scaner` → `Scanner`, `@Override toStrng` → `toString`, métodos de interfaz mal escritos (`volr` en lugar de `volar`), `mian` en lugar de `main`.

La similitud usa distancia de Damerau-Levenshtein, que cuenta las transposiciones como un solo error. La tolerancia depende del largo de la palabra: 1 error hasta 4 letras, 2 hasta 8 y 3 a partir de 9. Las diferencias solo de mayúsculas tienen prioridad.

Para evitar falsos positivos, un identificador nunca se trata como palabra reservada si es una clase declarada en el archivo o de la biblioteca, ni si el contexto no encaja. Por ejemplo, `ir(x);` es una llamada a método válida, no un `if` mal escrito, y `clase` como variable es válida.

## Biblioteca estándar modelada (`javalib.py`)

Incluye `java.lang` completo para uso común y los paquetes `java.util`, `java.io`, `java.util.function`, `java.util.stream`, `java.time`, `java.math`, `java.text` y `java.nio.file`.

Con métodos, aridad y tipo de retorno: `Object`, `String`, `StringBuilder`, `StringBuffer`, `System`, `PrintStream` (`System.out`), `Math`, wrappers (`Integer`, `Double`, `Long`, `Float`, `Short`, `Byte`, `Boolean`, `Character`), `Scanner`, `Random`, colecciones (`List`, `ArrayList`, `LinkedList`, `Set`, `HashSet`, `TreeSet`, `Map`, `HashMap`, `TreeMap`, `Queue`, `Deque`, `ArrayDeque`, `Stack`, `Iterator`), `Arrays`, `Collections`, `Objects`, `Throwable` y toda su jerarquía de excepciones, y `Thread`.

En esas clases un método inexistente es un error con sugerencia. En clases conocidas pero no modeladas a detalle (`Stream`, `LocalDate`, etc.) el análisis es tolerante y no inventa errores.

Para agregar una clase, añade su nombre al paquete en `PACKAGES` y sus métodos en `_SPECS` con el formato `nombre retorno aridad`:

```python
'MiClase': "metodo int 1; otro String 0-2; *estatico void 1+",
```

`*` marca estático, la aridad puede ser `N`, `N-M` o `N+`, y el retorno puede ser `E`, `K` o `V` (genéricos), `NUM` (tipo numérico de los argumentos) o `SELF`.

## AST

Cada nodo es un `Node` con `kind`, `line`, `column` y campos propios. `to_dict()` lo convierte recursivamente. Los campos `else_` y `finally_` se exportan como `else` y `finally`.

| kind | Campos |
|---|---|
| CompilationUnit | package, imports, types |
| Import | name, static, wildcard |
| ClassDecl | name, decl_kind (`class`/`interface`/`enum`), modifiers, annotations, type_params, extends, implements, members, constants |
| EnumConstant | name, args, body |
| FieldDecl | modifiers, annotations, type, vars |
| MethodDecl / ConstructorDecl | name, modifiers, annotations, type_params, return_type, params, throws, body |
| Param | name, type, final, varargs |
| Initializer | static, body |
| Type | name, args, dims |
| VarDeclarator | name, dims, init, recovered |
| Block | statements |
| LocalVarDecl | modifiers, type, vars |
| LocalClass | decl |
| ExprStmt | expr |
| If | cond, then, else |
| While / DoWhile | cond, body |
| For | init, cond, update, body |
| ForEach | modifiers, type, name, iterable, body |
| Switch | selector, cases |
| Case | labels, default, body, arrow |
| Return / Throw | expr |
| Break / Continue | label |
| Try | resources, body, catches, finally |
| Catch | types, name, body |
| Labeled | label, body |
| Synchronized | lock, body |
| Assert | cond, message |
| Empty | — |
| Literal | lit_type, value |
| Name | name |
| FieldAccess | target, name |
| MethodCall | target (null si no tiene), name, args |
| New | type, args, body (clase anónima) |
| NewArray | type, sizes, dims, init |
| ArrayInit | elements |
| ArrayAccess | array, index |
| Unary | op, operand, prefix |
| Binary | op, left, right |
| Assign | op, target, value |
| Conditional | cond, then, else |
| Cast | type, expr |
| InstanceOf | expr, type, binding |
| Lambda | params, body |
| MethodRef | target, name |
| CtorCall | which (`this`/`super`), args |
| This / Super / ClassLit / Paren | qualifier / — / target / expr |

## Interfaz gráfica

`compilador_gui.py` (Tkinter) muestra las siete fases como una línea de proceso, con el resultado de cada una, y ubica en el código los errores, tokens, símbolos y nodos que se seleccionan.

```
python compilador_gui.py [Archivo.java]     # abrir desde Python
pip install pyinstaller
pyinstaller compilador_gui.spec             # genera dist/CompiladorJava.exe
```

<<<<<<< HEAD
`CompiladorJava.exe` no necesita Python. La última fase (crear el `.exe` del programa Java) sí necesita NASM y MinGW de 32 bits; ver [ENSAMBLADOR.md](ENSAMBLADOR.md).
=======
`CompiladorJava.exe` no necesita Python. La última fase (crear el `.exe` del programa Java) usa NASM y MinGW de 32 bits, que ya van incluidos (carpeta `herramientas`). La forma de hacerlo desde el cmd está en [GENERAR_EXE_DESDE_CMD.txt](GENERAR_EXE_DESDE_CMD.txt).
>>>>>>> ejecutables

## Integración con la UI

- Subrayar errores: usar `line` y `column` de cada diagnóstico. Para el largo del subrayado, buscar en `tokens` el token que empieza en esa posición.
- Corrección rápida: si `suggestion` no es `null`, reemplazar el token en esa posición por la sugerencia.
- Panel por fase: `resultado.by_phase(...)` o filtrar `diagnostics` por `phase`.
- Tabla de tokens, tabla de símbolos y árbol: `tokens`, `symbols` y `ast` de `to_dict()`.
- El análisis de un archivo de 5,000 líneas tarda alrededor de medio segundo, así que se puede ejecutar al guardar o con un pequeño retraso al escribir.

## Limitaciones conocidas

- No resuelve sobrecarga con la precisión exacta del compilador. Elige la primera firma compatible.
- La inferencia de genéricos es básica: sigue `List<String>.get()` → `String`, pero los métodos genéricos propios devuelven tipo desconocido.
- La asignación definitiva es lineal: una variable asignada en cualquier rama previa se considera inicializada.
- No verifica excepciones verificadas (`checked`) no capturadas ni `throws` faltantes.
- Clases de paquetes no modelados o de otros archivos del proyecto se aceptan si hay un import, sin validar sus miembros.
- Sintaxis no soportada: `record`, `sealed`, expresiones `switch` con `yield`, módulos.
