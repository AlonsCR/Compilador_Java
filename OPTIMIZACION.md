# Fase de Optimización de Código Intermedio

Este documento describe la arquitectura, técnicas implementadas, integración en el compilador y validación de la fase de optimización sobre el código intermedio de tres direcciones (cuádruplos) en `java_analyzer`.

---

## 1. Arquitectura y flujos de ejecución

La fase de optimización opera sobre objetos `IntermediateCode` (compuestos por listas de `Quad` y la tabla de clases) sin mutar el código intermedio original, devolviendo un `OptimizationResult` que contiene:

* `original`: copia/referencia del `IntermediateCode` sin optimizar.
* `optimized`: nuevo `IntermediateCode` con los cuádruplos optimizados.
* `stats`: instancia de `OptimizationStats` con el conteo de cuádruplos antes/después, porcentaje de reducción y desglose por técnica.

### Flujo por función y bloque básico

1. **Separación por funciones (`_split_functions`)**: divide el flujo de cuádruplos en secciones `func ... endfunc`, preservando encabezados, cierres y estructuras fuera de función.
2. **Partición en bloques básicos (`_split_basic_blocks`)**: identifica líderes en etiquetas (`label`), fronteras de `try/catch` (`try_begin`, `try_end`, `catch`) y puntos posteriores a saltos o terminadores (`goto`, `if`, `ifFalse`, `if<relop>`, `return`, `throw`).
3. **Pasadas iterativas locales (`_optimize_block`)**: repite hasta convergencia (o un máximo de iteraciones por bloque) la propagación de constantes/copias, la eliminación de subexpresiones comunes (CSE) y el plegado/simplificación/reducción de fuerza.
4. **Limpieza de flujo de control y DCE global**: elimina código inalcanzable y saltos/etiquetas redundantes, ejecuta análisis de variables vivas (*liveness analysis*) hacia atrás para eliminar asignaciones muertas y vuelve a limpiar el flujo resultante.

---

## 2. Técnicas de optimización implementadas

| Técnica | Clave en estadísticas | Descripción de la transformación |
| :--- | :--- | :--- |
| **Plegado de constantes** (*Constant Folding*) | `constant_folding` | Evalúa en tiempo de optimización operaciones unarias (`minus`, `!`, `~`), operaciones binarias aritméticas, bit a bit, relacionales y concatenaciones de cadenas sobre literales, así como saltos condicionales con condición constante. |
| **Propagación de constantes y copias** | `constant_propagation`, `copy_propagation` | Sustituye variables locales/temporales por su valor literal conocido o por la variable origen de una copia directa dentro del bloque básico, invalidando mapeos al redefinirse variables o invocarse operaciones que modifican estado. |
| **Simplificación algebraica** | `algebraic_simplification` | Simplifica identidades y elementos absorbentes (por ejemplo, sumar o restar `0`, multiplicar o dividir entre `1`, multiplicar por `0` en enteros o restar una variable entera consigo misma). |
| **Reducción de fuerza** (*Strength Reduction*) | `strength_reduction` | Reemplaza operaciones costosas por equivalentes más ligeras en enteros (por ejemplo, multiplicar por `2` como suma `x + x` o multiplicar por potencias de 2 mayores a 1 como desplazamiento a la izquierda `x << k`). |
| **Eliminación de subexpresiones comunes** (*CSE*) | `cse` | Detecta expresiones puras ya calculadas en el bloque básico (considerando conmutatividad en operadores aplicables como `*`, `==`, `!=`, `&`, `\|`, `^` y `+` no-`String`) y reutiliza el resultado previo mediante asignación (`=`). |
| **Eliminación de código muerto** (*DCE*) | `dead_code_elimination` | Calcula `use` y `def` por bloque básico y resuelve `live_in` / `live_out` hacia atrás considerando saltos y manejadores `try/catch`. Elimina definiciones puras cuyo resultado no está vivo después, conservando llamadas (`call`), accesos/escrituras a arreglos o campos, `new`, `throw` y divisiones/módulos con divisor no constante o cero. |
| **Código inalcanzable y limpieza de saltos** | `unreachable_code_elimination` | Elimina instrucciones tras `goto`, `return` o `throw` hasta la siguiente etiqueta o frontera de excepción, quita `goto` hacia la etiqueta inmediatamente siguiente y poda etiquetas sin referencias. |

---

## 3. Integración en el paquete y CLI

* **`java_analyzer/optimizer.py`**: implementa `OptimizationStats`, `OptimizationResult` y `optimize_intermediate`.
* **`java_analyzer/__init__.py`**: exporta `optimize_intermediate`, `OptimizationResult` y `OptimizationStats` en `__all__`.
* **`java_analyzer/__main__.py`**: añade la bandera `--opt` para mostrar el resumen de métricas (`summary_text()`), el código de tres direcciones optimizado y la tabla de cuádruplos optimizados (además de incluir `optimization` dentro de la salida `--json` cuando se combinan `--json --opt`).

---

## 4. Validación y pruebas

Las pruebas se encuentran en `tests/test_optimizador.py` (junto con `tests/__init__.py` para el descubrimiento en `unittest` y VS Code Testing):

* **Pruebas unitarias por técnica (`TestTecnicasOptimizacion`)**: verifican plegado y propagación de constantes, simplificación algebraica y reducción de fuerza, CSE (incluyendo operandos conmutativos), eliminación de código muerto y saltos constantes, y serialización de reportes/JSON.
* **Pruebas de equivalencia semántica (`TestEjecucionOptimizada`)**: ejecutan los programas de `tests/programas_ci/` y `ejemplos/Intermedio.java` tras optimizarlos y comprueban que la salida del intérprete coincide exactamente con la salida esperada sin aumentar el número de cuádruplos.