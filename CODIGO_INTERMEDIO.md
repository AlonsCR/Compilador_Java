# Generación de código intermedio

Cuarta fase del compilador. Recibe el árbol sintáctico (AST) de un programa que pasó sin errores el análisis léxico, sintáctico y semántico, y lo traduce a **código de tres direcciones**, representado como **cuádruplos** (y como **triplos**).

Archivo: [`java_analyzer/intermediate.py`](java_analyzer/intermediate.py). No tiene dependencias externas.

## Uso

```python
from java_analyzer import analyze

r = analyze(codigo_java)
if r.ok:
    ci = r.intermediate          # IntermediateCode (None si hubo errores)
    print(ci.text())             # código de tres direcciones legible
    ci.quads                     # lista de Quad(op, arg1, arg2, result, line, type)
    ci.quadruples()              # lista de dicts con índice
    ci.triples()                 # lista de dicts {index, op, arg1, arg2}
    ci.table('cuadruplos')       # tabla de texto  ('triplos' también)
    ci.temporaries, ci.labels    # temporales y etiquetas usados
    ci.classes                   # tabla de clases (superclase y atributos)
    ci.to_dict()                 # todo lo anterior, listo para json.dumps
```

`r.to_dict()` incluye la clave `intermediate` (o `null` si el programa tiene errores).

También se puede generar desde un AST directamente:

```python
from java_analyzer import generate_intermediate
ci = generate_intermediate(ast)
```

Por consola:

```
python -m java_analyzer Archivo.java --ci           # código de tres direcciones
python -m java_analyzer Archivo.java --cuadruplos   # tabla de cuádruplos
python -m java_analyzer Archivo.java --triplos      # tabla de triplos
```

## Ejemplo

```java
static int sumaHasta(int n) {
    int suma = 0;
    int i = 1;
    while (i <= n && suma < 100) {
        suma = suma + i * 2;
        i++;
    }
    return suma;
}
```

Código de tres direcciones:

```
func Ejemplo.sumaHasta(n)
    suma = 0
    i = 1
L1:
    if i > n goto L2
    if suma >= 100 goto L2
    t1 = i * 2
    suma = suma + t1
    i = i + 1
    goto L1
L2:
    return suma
endfunc Ejemplo.sumaHasta
```

Cuádruplos:

| # | op | arg1 | arg2 | resultado |
|---|---|---|---|---|
| 0 | func | Ejemplo.sumaHasta | n | |
| 1 | = | 0 | | suma |
| 2 | = | 1 | | i |
| 3 | label | | | L1 |
| 4 | if> | i | n | L2 |
| 5 | if>= | suma | 100 | L2 |
| 6 | * | i | 2 | t1 |
| 7 | + | suma | t1 | suma |
| 8 | + | i | 1 | i |
| 9 | goto | | | L1 |
| 10 | label | | | L2 |
| 11 | return | suma | | |
| 12 | endfunc | Ejemplo.sumaHasta | | |

Triplos (los temporales se reemplazan por el número de la instrucción que los calcula, y las etiquetas por el número de instrucción destino):

| # | op | arg1 | arg2 |
|---|---|---|---|
| 0 | func | Ejemplo.sumaHasta | n |
| 1 | = | suma | 0 |
| 2 | = | i | 1 |
| 3 | > | i | n |
| 4 | if | (3) | (13) |
| 5 | >= | suma | 100 |
| 6 | if | (5) | (13) |
| 7 | * | i | 2 |
| 8 | + | suma | (7) |
| 9 | = | suma | (8) |
| 10 | + | i | 1 |
| 11 | = | i | (10) |
| 12 | goto | (3) | |
| 13 | return | suma | |
| 14 | endfunc | Ejemplo.sumaHasta | |

## Conjunto de instrucciones

Cada cuádruplo es `Quad(op, arg1, arg2, result, line, type)`. `line` es la línea del código fuente que lo originó; `type` es el tipo del resultado cuando se conoce (`int`, `long`, `double`, `boolean`, `String`, …), útil para elegir instrucciones en la generación de código final.

| op | arg1 | arg2 | result | Texto |
|---|---|---|---|---|
| `=` | a | | x | `x = a` |
| `+ - * / %` | a | b | x | `x = a + b` |
| `& \| ^ << >> >>>` | a | b | x | `x = a << b` |
| `== != < > <= >=` | a | b | x | `x = a < b` (valor booleano) |
| `minus` | a | | x | `x = - a` |
| `!` `~` | a | | x | `x = ! a` |
| `cast` | a | tipo | x | `x = (double) a` |
| `label` | | | L | `L:` |
| `goto` | | | L | `goto L` |
| `if` | a | | L | `if a goto L` |
| `ifFalse` | a | | L | `ifFalse a goto L` |
| `if<` `if>=` … | a | b | L | `if a < b goto L` |
| `param` | a | | | `param a` |
| `call` | función | n | x (opcional) | `x = call f, n` |
| `return` | a (opcional) | | | `return a` |
| `func` / `endfunc` | nombre | parámetros | | `func Clase.metodo(a, b)` |
| `=[]` | arreglo | índice | x | `x = a[i]` |
| `[]=` | valor | índice | arreglo | `a[i] = v` |
| `.` | objeto | atributo | x | `x = obj.campo` |
| `.=` | valor | atributo | objeto | `obj.campo = v` |
| `new` | clase | | x | `x = new Clase` |
| `newarray` | tipo | tamaños | x | `x = new int[n]` |
| `instanceof` | a | tipo | x | `x = a instanceof T` |
| `throw` | a | | | `throw a` |
| `try_begin` | manejadores | | | `try_begin T -> L1, any -> L2` |
| `try_end` | | | | `try_end` |
| `catch` | tipo(s) | | e | `e = catch T` |
| `lambda` | función | n capturadas | x | `x = lambda Clase.lambda$1, 1` |
| `methodref` | objetivo | método | x | `x = ref System.out::println` |
| `lock` / `unlock` | a | | | `lock a` (synchronized) |

Temporales: `t1, t2, …` (si el programa ya usa variables con esos nombres se usa `tmp1, tmp2, …`). Etiquetas: `L1, L2, …`. Ambos se numeran en orden de aparición.

## Esquemas de traducción

**Expresiones.** Cada operación produce un temporal; la última operación de una asignación escribe directo en la variable (`x = a + t1` en lugar de `t2 = a + t1; x = t2`). Las constantes negativas se pliegan (`-5`), y el orden de evaluación es el de Java (izquierda a derecha, receptor antes que argumentos).

**Conversiones implícitas.** Se hacen explícitas con `cast`: `int` → `long`/`float`/`double` en operaciones mixtas, asignaciones, argumentos y `return` (`double d = a / 2.0` genera `t1 = (double) a`). Las constantes enteras se convierten directamente (`double e = 4` genera `e = 4.0`). En asignaciones también se explicitan `int` → `char` (`char c = 'a' + 1` genera `c = (char) t1`) y `char` → `int`. En `+=`, `++` y similares sobre `byte`/`short`/`char` se agrega la conversión de regreso que hace Java.

**Condiciones (corto circuito).** `&&`, `||` y `!` se traducen con saltos, con el esquema de "fall-through" (la condición verdadera continúa a la siguiente instrucción):

```
if (a > 0 && b > 0 || a == 5) S        if a <= 0 goto L1
                                       if b > 0 goto L2
                                    L1:
                                       if a != 5 goto L3
                                    L2:
                                       S
                                    L3:
```

Cuando una expresión booleana se usa como valor (`boolean b = x > 0 && y > 0;`) se generan los saltos y luego `t = true` / `t = false`.

**Sentencias.**

| Java | Código intermedio |
|---|---|
| `if (c) S1 else S2` | saltos de `c` a `Lelse`; `S1`; `goto Lfin`; `Lelse:` `S2`; `Lfin:` |
| `while (c) S` | `Linicio:` saltos de `c` a `Lfin`; `S`; `goto Linicio`; `Lfin:` |
| `do S while (c)` | `Linicio:` `S`; `if c goto Linicio` |
| `for (i; c; u) S` | `i`; `Lcond:` saltos de `c` a `Lfin`; `S`; `Lcont:` `u`; `goto Lcond`; `Lfin:` |
| `for (T x : arreglo)` | índice oculto `t = 0`, comparación contra `arreglo.length`, `x = arreglo[t]` |
| `for (T x : coleccion)` | `t = call coleccion.iterator`, `hasNext`, `x = call t.next` |
| `switch` | cadena de `if sel == valor goto Lcaso` (con `String` usa `equals`), luego los cuerpos en orden (respeta el *fall-through*); `break` es `goto Lfin`; los `case ->` no caen al siguiente |
| `break` / `continue` (con o sin etiqueta) | `goto` a la etiqueta de salida o de continuación del ciclo correspondiente |
| `return e` | `return e` (si hay `finally` pendientes, se copian antes) |

**Funciones.** Cada método es un bloque `func Clase.metodo(params) … endfunc`. Los parámetros se pasan con `param` y la llamada indica cuántos: `call f, n`. Los métodos `void` terminan con `return` aunque no lo tengan escrito.

- Métodos estáticos: `call Clase.metodo, n`.
- Métodos de instancia: el receptor va en el nombre: `call obj.metodo, n`, `call this.metodo, n`, `call super.metodo, n`.
- Constructores: `Clase.<init>`. `new P(4)` genera `t = new P`, `param 4`, `call t.<init>, 1`. Si el constructor no llama a `this(...)` ni a `super(...)` y la clase hereda de otra clase del programa, se agrega `call super.<init>, 0`. Los atributos con valor inicial se asignan al inicio de cada constructor.
- Atributos y bloques `static` van en `Clase.<clinit>`, igual que la creación de las constantes de un `enum`.
- Atributos: los de instancia se leen y escriben con `.` y `.=` sobre `this`; los estáticos se nombran como `Clase.campo`.

**Arreglos.** `new int[n]` genera `newarray`; los inicializadores `{1, 2, 3}` generan `newarray` + una asignación `[]=` por elemento; `a.length` es `t = a.length`.

**Excepciones.** `try_begin` y `try_end` delimitan la región protegida (como la tabla de excepciones de la JVM) y listan a qué etiqueta va cada tipo. El `finally` se traduce como lo hace `javac`: una copia en la salida normal, una copia antes de cada `return`/`break`/`continue` que salga del `try`, y un manejador `any` que ejecuta el `finally` y vuelve a lanzar la excepción:

```
try_begin any -> L1
try_begin MiError -> L2
    ... cuerpo ...
try_end
goto L3
L2:
    e = catch MiError
    ... catch ...
    goto L3
try_end
L1:
    t5 = catch any
    ... finally ...
    throw t5
L3:
    ... finally ...
```

**Lambdas y clases anónimas.** Cada lambda se vuelve una función aparte (`Clase.lambda$1`). Las variables locales que usa se pasan como primeros parámetros (conversión de clausura): `param k`, `g = lambda T.lambda$1, 1`, y la función es `func T.lambda$1(k, x)`. Las clases anónimas y locales se llaman `Clase$1`; las variables locales que usan se copian como atributos del objeto al crearlo (`t.texto = texto`), igual que hace `javac`.

## Limpieza del código generado

Después de generar se aplican transformaciones que no cambian el significado y dejan el código como se escribiría a mano:

1. Eliminar copias innecesarias: `t1 = a + b; x = t1` → `x = a + b`.
2. Eliminar código inalcanzable después de `goto`, `return` o `throw`.
3. Saltos encadenados: un salto a una etiqueta que solo contiene `goto L2` se redirige a `L2`.
4. Invertir saltos: `if c goto L1; goto L2; L1:` → `if not c goto L2; L1:`.
5. Quitar saltos a la instrucción siguiente.
6. Fusionar etiquetas consecutivas y quitar las que nadie usa.
7. Renumerar temporales y etiquetas en orden de aparición.

No es la fase de optimización (propagación de constantes, subexpresiones comunes, código muerto, etc.); esa es la siguiente fase y está en [OPTIMIZACION.md](OPTIMIZACION.md).

## Tabla de clases

`ci.classes` describe cada clase del programa, para la generación de código final (despacho dinámico, tamaño de objetos):

```json
"Perro": {"kind": "class", "superclass": "Animal", "fields": ["nombre"], "static_fields": [],
          "field_types": {"nombre": "String"}}
```

## Tabla de funciones

`ci.functions` tiene una entrada por cada `func`, en el mismo orden, con los tipos que necesitan la optimización y la generación de ensamblador (`ci.var_types(i)` junta parámetros y variables de la función *i*):

```json
{"name": "Intermedio.promedio", "params": [["a", "int"], ["b", "int"], ["c", "int"]],
 "vars": {"t9": "int", "t10": "int", "t11": "double", "t12": "double"},
 "ret": "double", "static": true, "class": "Intermedio"}
```

## Verificación

- [`tests/test_codigo_intermedio.py`](tests/test_codigo_intermedio.py): 22 pruebas del código generado (expresiones, saltos, funciones, objetos, lambdas, triplos, formato).
- [`tests/interprete_ci.py`](tests/interprete_ci.py): intérprete de código de tres direcciones. Las pruebas ejecutan el código intermedio de los programas de [`tests/programas_ci/`](tests/programas_ci/) y comparan lo que imprimen con la salida real de Java guardada en los archivos `.salida`. Esos programas cubren corto circuito con efectos secundarios, `i++` dentro de expresiones, `break`/`continue` con etiqueta, `switch` con *fall-through*, recursión, matrices, herencia y sobrescritura, `super(...)`, `this(...)`, excepciones con `finally`, lambdas que capturan variables, clases anónimas y locales, desbordamiento de `int` y `long`, y conversiones entre `char`, `int`, `long`, `float` y `double`.

```
python -m unittest discover -s tests -v
```

## Limitaciones

- **Sobrecarga:** cuando un método tiene varias versiones con el mismo número de parámetros, se elige la primera (igual que el análisis semántico) y las funciones comparten nombre (`Clase.metodo`); las distingue el número de parámetros.
- **Clases internas:** una clase interna no estática que lee atributos de instancia de la clase que la contiene los trata como si fueran de `this` (no se modela la referencia oculta `this$0`).
- **`synchronized`:** el `unlock` se genera en la salida normal y antes de `return`/`break`, pero no cuando hay una excepción.
- **`finally`:** si una excepción ocurre dentro de una copia del `finally` que se insertó antes de un `return`, esa copia queda dentro de la región protegida y el `finally` puede ejecutarse dos veces.
- **Biblioteca de Java:** las llamadas a la biblioteca se traducen como `call` normales; el tipo de retorno se obtiene de `javalib.py` cuando está modelado.
- **Sintaxis no soportada por el parser** (`record`, `switch` como expresión, `yield`) tampoco llega a esta fase.
