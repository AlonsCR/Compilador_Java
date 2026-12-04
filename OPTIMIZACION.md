# Optimización

Quinta fase del compilador. Recibe el código intermedio (cuádruplos) y devuelve uno equivalente con menos instrucciones. El código original no se modifica: `analyze` guarda los dos.

Archivo: [`java_analyzer/optimizer.py`](java_analyzer/optimizer.py). Además hay una optimización de mirilla sobre el ensamblador en [`assembler.py`](java_analyzer/assembler.py).

## Uso

```python
from java_analyzer import analyze

r = analyze(codigo_java)
r.intermediate          # código intermedio sin optimizar
r.optimized             # código intermedio optimizado (IntermediateCode)
r.optimized.text()      # código de tres direcciones optimizado
r.optimized.report      # {'plegado de constantes': 6, 'código muerto': 10, ...}
r.optimized.original_size, len(r.optimized.quads)   # cuádruplos antes y después
r.assembly.peephole     # cambios hechos por la optimización de mirilla
```

También se puede optimizar un `IntermediateCode` directamente: `optimize_intermediate(ci)`.

Por consola:

```
python -m java_analyzer Archivo.java --opt
```

## Ejemplo

[`ejemplos/Optimizacion.java`](ejemplos/Optimizacion.java):

```java
int base = 4;
int altura = base * 2 + 1;
int[] v = new int[10];
int suma = 0;
for (int i = 0; i < v.length; i++) {
    v[i] = i * 8;
    suma = suma + v[i] * 1 + 0;
}
if (base > 10) {
    System.out.println("nunca se imprime");
}
double radio = 2.5;
double area = 3.14159 * radio * radio;
System.out.println("altura: " + altura + ", suma: " + suma);
```

| Antes (44 cuádruplos en el programa) | Después (29) |
|---|---|
| `base = 4`<br>`t2 = base * 2`<br>`altura = t2 + 1`<br>`v = new int[10]`<br>`suma = 0`<br>`i = 0`<br>`L1:`<br>`t3 = v.length`<br>`if i >= t3 goto L2`<br>`t4 = i * 8`<br>`v[i] = t4`<br>`t5 = v[i]`<br>`t6 = t5 * 1`<br>`t7 = suma + t6`<br>`suma = t7 + 0`<br>`i = i + 1`<br>`goto L1`<br>`L2:`<br>`if base <= 10 goto L3`<br>`param "nunca se imprime"`<br>`call System.out.println, 1`<br>`L3:`<br>`radio = 2.5`<br>`t8 = 3.14159 * radio`<br>`area = t8 * radio`<br>`t9 = "altura: " + altura`<br>`t10 = t9 + ", suma: "`<br>`t11 = t10 + suma` | `v = new int[10]`<br>`suma = 0`<br>`i = 0`<br>`L1:`<br>`t3 = v.length`<br>`if i >= t3 goto L2`<br>`t4 = i << 3`<br>`v[i] = t4`<br>`suma = suma + t4`<br>`i = i + 1`<br>`goto L1`<br>`L2:`<br>`t11 = "altura: 9, suma: " + suma` |

Qué pasó: `base` y `altura` son constantes y se propagan (`altura` vale 9); `if 4 <= 10` siempre salta, así que el `println("nunca...")` queda inalcanzable y se borra; `i * 8` se vuelve `i << 3`; `v[i]` se acaba de guardar, así que se reutiliza `t4`; `* 1` y `+ 0` desaparecen; `3.14159 * 2.5 * 2.5` se calcula al compilar; las cadenas constantes se unen; y las variables que ya nadie lee (`base`, `altura`, `radio`, `area`) se eliminan.

## Optimizaciones

Se aplican función por función y se repiten hasta que ninguna cambia nada.

### Locales (dentro de un bloque básico)

Un bloque básico empieza en una etiqueta y termina en un salto. Después de un salto condicional el bloque continúa si la siguiente instrucción no es etiqueta (solo se llega ahí desde el salto), lo que se conoce como bloque básico extendido.

| Optimización | Ejemplo |
|---|---|
| Plegado de constantes | `t1 = 2 * 3` → `t1 = 6`. Respeta la aritmética de Java: desbordamiento de `int` (32 bits) y `long` (64 bits), división entera truncada, `%` con el signo del dividendo, corrimientos con `& 31` / `& 63`, `char` como número, `double` de IEEE 754. También une cadenas constantes: `"a" + 1 + 'b' + true` → `"a1btrue"`. |
| Propagación de constantes | `x = 5 ; t1 = x + 1` → `t1 = 5 + 1` (y luego se pliega). |
| Propagación de copias | `y = x ; t1 = y * 2` → `t1 = x * 2`. |
| Subexpresiones comunes | `t5 = a[i] ; ... ; t7 = a[i]` → `t7 = t5`. Las lecturas de arreglos y atributos se invalidan si hay una escritura en memoria o una llamada; las operaciones se invalidan si cambia un operando. Lo que se acaba de guardar en `a[i]` o `x.f` se reutiliza al volver a leerlo. |
| Simplificación algebraica | `x + 0`, `x - 0`, `x * 1`, `x / 1`, `x | 0`, `x ^ 0`, `x << 0` → `x`; `x * 0`, `x & 0`, `x - x`, `x ^ x`, `x % 1` → `0`; `x = x` se borra. Para `double` solo `x * 1.0` y `x / 1.0` (por `-0.0` y `NaN`). |
| Reducción de fuerza | `x * 2^k` → `x << k` en enteros; `x * 2.0` → `x + x` en `double`. |
| Saltos con condición constante | `if 3 > 1 goto L1` → `goto L1`; `if 1 > 3 goto L1` se borra. |

### Globales (en toda la función)

| Optimización | Descripción |
|---|---|
| Propagación global de constantes | Si una variable local tiene una sola asignación en todo el método y es una constante, se reemplaza en todos lados. Es correcto porque Java exige asignación definitiva: ninguna lectura puede ver otro valor. Así `int lim = 3; for (...; i < lim; ...)` queda `if i >= 3`. |
| Código muerto | Se borra la asignación a una variable o temporal que nunca se lee, si la instrucción no tiene efectos (no se borran llamadas, accesos a arreglos que podrían lanzar excepción, ni divisiones entre algo que podría ser cero). |
| Fusión de copias | `t = a op b ; x = t` → `x = a op b` cuando `t` no se usa en otro lugar. |
| Código inalcanzable | Se recorre el grafo de flujo desde el inicio de la función; los bloques a los que no llega ningún camino se borran. |
| Optimización de saltos | Saltos a saltos se redirigen al destino final, saltos a la siguiente instrucción se borran, `if c goto L1; goto L2; L1:` → `if not c goto L2`, etiquetas seguidas se fusionan y las que nadie usa se borran. |

### Mirilla (sobre el ensamblador)

Ventana de dos instrucciones, ignorando los comentarios:

```
mov [x], eax / mov eax, [x]        ->  mov [x], eax
mov [x], eax / mov ecx, [x]        ->  mov [x], eax / mov ecx, eax
movsd [x], xmm0 / movsd xmm0, [x]  ->  movsd [x], xmm0
jmp L / L:                         ->  L:
mov eax, eax / add esp, 0          ->  (se borran)
```

No se aplica a través de una etiqueta (ahí pueden llegar saltos con otros valores en los registros).

## Lo que no hace

- No hay movimiento de código invariante fuera de ciclos ni análisis de flujo de datos completo (la propagación de copias y las subexpresiones comunes son locales; la propagación global solo cubre variables con una asignación).
- No pliega operaciones con `float` (cambiaría el redondeo) ni `cadena + double` (el formato de `Double.toString` se hace en tiempo de ejecución).
- No elimina llamadas a métodos aunque su resultado no se use.

## Verificación

[`tests/test_optimizacion.py`](tests/test_optimizacion.py) prueba cada optimización y, con el intérprete de código intermedio, comprueba que el código optimizado de todos los programas de `tests/programas_ci/` y `tests/programas_exe/` imprime exactamente lo mismo que el original (y que la salida real de Java).
