# Generación de ensamblador y del .exe

Sexta y séptima fase del compilador. El código intermedio **optimizado** se traduce a ensamblador x86 de 32 bits (sintaxis NASM, formato Win32) y después se ensambla y enlaza para obtener un ejecutable de Windows.

```
Archivo.java → léxico → sintáctico → semántico → código intermedio → optimización
             → ensamblador (.asm) → nasm (.obj) → enlazador MinGW (.exe)
```

Archivos:

- [`java_analyzer/assembler.py`](java_analyzer/assembler.py): traducción de cuádruplos a x86 y optimización de mirilla.
- [`java_analyzer/runtime_asm.py`](java_analyzer/runtime_asm.py): rutinas de apoyo escritas en ensamblador (concatenar cadenas, convertir números a texto, crear arreglos y objetos, excepciones, `Scanner`).
- [`java_analyzer/executable.py`](java_analyzer/executable.py): llama a `nasm` y al enlazador.

## Uso

```
python -m java_analyzer Archivo.java --asm                 # muestra el ensamblador
python -m java_analyzer Archivo.java --asm -o Archivo.asm  # lo guarda
python -m java_analyzer Archivo.java --exe                 # genera Archivo.exe (y Archivo.asm)
python -m java_analyzer Archivo.java --exe -o salida.exe
```

Desde Python:

```python
from java_analyzer import analyze, build_exe

r = analyze(codigo_java)
a = r.assembly
a.ok          # False si el programa usa algo que el generador no soporta o no tiene main
a.errors      # ['Clase.metodo: excepciones (try/catch/throw) (línea 12)', ...]
a.asm         # texto del .asm
b = build_exe(a.asm, 'programa.exe')
b.ok, b.exe, b.commands, b.messages
```

### Herramientas para generar el .exe

<<<<<<< HEAD
=======
Esta tabla solo hace falta en macOS y Linux, o si se prefieren herramientas propias en Windows.

>>>>>>> ejecutables
| Sistema | Instalación |
|---|---|
| Windows | NASM (`winget install nasm` o https://nasm.us) y MinGW de **32 bits**: instalar MSYS2 y en su terminal `pacman -S mingw-w64-i686-gcc`; ejecutar el compilador desde la terminal **MSYS2 MINGW32** (o agregar `C:\msys64\mingw32\bin` al PATH). |
| macOS | `brew install nasm mingw-w64` (genera el .exe para Windows; para probarlo en la Mac se puede usar Wine). |
| Linux | `sudo apt install nasm gcc-mingw-w64-i686` |

<<<<<<< HEAD
El compilador busca `nasm` y un `gcc` que genere código para `i686-w64-mingw32` (primero `i686-w64-mingw32-gcc`, luego `gcc`). Se pueden indicar rutas con las variables de entorno `NASM` y `JAVA_CC`. Los comandos que ejecuta son:
=======
En Windows no hace falta instalar nada: la carpeta `herramientas` del proyecto incluye versiones portátiles de ambos. Para usarlas desde el cmd, ver [GENERAR_EXE_DESDE_CMD.txt](GENERAR_EXE_DESDE_CMD.txt).

El compilador busca primero en `herramientas` y después en el PATH: `nasm` y un `gcc` que genere código para `i686-w64-mingw32` (primero `i686-w64-mingw32-gcc`, luego `gcc`). Se pueden indicar rutas con las variables de entorno `NASM` y `JAVA_CC`. Los comandos que ejecuta son:
>>>>>>> ejecutables

```
nasm -f win32 programa.asm -o programa.obj
i686-w64-mingw32-gcc programa.obj -o programa.exe -static-libgcc
```

El enlazador agrega la biblioteca de C de Windows (`msvcrt`: `printf`, `calloc`, `strtod`, ...) y `libgcc` (aritmética de 64 bits para `long`).

## Representación de los datos

| Java | En el .exe |
|---|---|
| `int`, `short`, `byte`, `char`, `boolean` | 32 bits, en `eax` |
| `long` | 64 bits, en `edx:eax`; multiplicación, división, corrimientos y comparación con las rutinas de `libgcc` (`__muldi3`, `__divdi3`, ...) |
| `double`, `float` | 64 bits con SSE2 (`xmm0`, `xmm1`); `float` se redondea a precisión simple al guardarse |
| `String` | puntero a una cadena de C terminada en 0 (UTF-8) |
| arreglo | puntero a `[longitud][relleno][e0][e1]...`, 8 bytes por casilla |
| objeto | puntero a `[descriptor][relleno][atributo0][atributo1]...`, 8 bytes por atributo; los heredados van primero |
| descriptor de clase | `[nombre][superclase][método virtual 0][método virtual 1]...` |

Las variables locales, temporales, parámetros y atributos ocupan 8 bytes cada uno, sin importar el tipo.

## Convención de llamada

- El llamador mete los argumentos de derecha a izquierda, 8 bytes cada uno. En métodos de instancia el primer argumento es `this`.
- El llamador saca los argumentos de la pila (como `cdecl`).
- El resultado regresa en `eax` (enteros, booleanos, referencias), `edx:eax` (`long`) o `xmm0` (`double`).
- Marco con `ebp`: parámetro *i* en `[ebp + 8 + 8*i]`, variable local *k* en `[ebp - 8*(k+1)]`.

Los métodos `static` se llaman directo. Los de instancia se llaman por la tabla de métodos virtuales del objeto (`mov eax, [objeto]` → descriptor → `call [eax + 8 + 4*ranura]`), así funciona la sobrescritura y las interfaces. `super.metodo()` y los constructores se llaman directo. Cuando hay sobrecarga con el mismo número de parámetros, se elige la versión según los tipos de los argumentos.

`_main` (el punto de entrada que llama la biblioteca de C) pone la consola en UTF-8, inicializa los atributos `static` (`<clinit>`), crea `args` como arreglo vacío y llama a `main`.

## Ejemplo

```java
static int cuadrado(int n) {
    return n * n;
}
```

```nasm
; int Optimizacion.cuadrado(int n)
J_Optimizacion_cuadrado:
    push ebp
    mov ebp, esp
    sub esp, 8
    ; t1 = n * n
    mov eax, dword [ebp + 8]
    imul eax, dword [ebp + 8]
    mov dword [ebp - 8], eax
    ; return t1
J_Optimizacion_cuadrado_fin:
    leave
    ret
```

Cada cuádruplo aparece como comentario antes de sus instrucciones. Aquí la mirilla quitó `mov eax, [ebp - 8]` (el valor ya estaba en `eax`) y el `jmp` al final de la función.

## Qué se puede compilar a .exe

- Tipos primitivos, `String`, arreglos de una y dos dimensiones (`new int[n][m]`, `{...}`, `.length`, `for-each`).
- Operadores aritméticos, lógicos, de bits, corrimientos, comparaciones, `?:`, `++`/`--`, asignaciones compuestas, conversiones (`(int)`, `(char)`, `(double)`, ...).
- `if`, `while`, `do-while`, `for`, `for-each` sobre arreglos, `switch` (también con `String` y con `->`), `break`/`continue` con etiqueta, recursión.
- Clases propias: atributos, constructores (`this(...)`, `super(...)`), herencia, clases abstractas, interfaces, clases anónimas, sobrescritura, `instanceof`, casts, atributos y métodos `static`, `toString()` implícito al concatenar o imprimir.
- `System.out.print` / `println`.
- `String`: `length`, `charAt`, `equals`, `compareTo`, `isEmpty`, `substring`, `indexOf(String)`, `contains`, `toUpperCase`, `toLowerCase`, concatenación con cualquier tipo.
- `Math`: `max`, `min`, `abs`, `sqrt`, `pow`, `floor`, `ceil`, `round`, `random`, `PI`, `E`. `Integer.parseInt`, `Double.parseDouble`, `String.valueOf`, `Integer.MAX_VALUE`, etc.
- Entrada con `Scanner`: `nextInt`, `nextDouble`, `next`, `nextLine`, `close`.
- Excepciones en tiempo de ejecución con el mismo mensaje que Java (el programa termina con código 1): división entre cero, índice fuera del arreglo o de la cadena, `null`, tamaño negativo.

## Qué no

Si el programa usa algo de esta lista, el compilador lo reporta (`a.errors`) y no genera el .exe; el `.asm` se puede ver de todos modos.

- `try`/`catch`/`throw`/`finally`.
- Colecciones y clases de la biblioteca (`ArrayList`, `HashMap`, `StringBuilder`, ...), salvo `String`, `Math`, `Scanner` y los métodos listados arriba.
- Lambdas, referencias a métodos, `enum`, `synchronized`.
- Arreglos de tres o más dimensiones.
- Métodos `default` de interfaces (solo se buscan implementaciones en la cadena de superclases) e `instanceof` con una interfaz.
- `String` con caracteres fuera de ASCII: `length()` y `charAt()` cuentan bytes UTF-8.
- `printf` / `String.format`.

## Verificación

[`tests/test_ensamblador.py`](tests/test_ensamblador.py):

- Comprueba que el ensamblador de cada programa de [`tests/programas_exe/`](tests/programas_exe/) se genera sin errores, que las construcciones no soportadas se reportan y que `nasm -f win32` lo acepta.
- **Ejecuta el código máquina generado** y compara lo que imprime contra la salida real de Java (`.salida`, generada con `java`; `.entrada` es lo que se teclea en los programas con `Scanner`). Para no depender de Windows, la prueba ensambla el mismo `.asm` como ELF de 32 bits para Linux, quita el `_` inicial de los símbolos de C y lo ejecuta; las instrucciones son las mismas que en el .exe. Necesita `nasm`, `objcopy` y `gcc -m32` (paquete `gcc-multilib`); si no están, la prueba se omite.
- Si está `i686-w64-mingw32-gcc`, genera el `.exe` y revisa que sea un ejecutable de Windows.

Los programas de prueba cubren recursión, desbordamiento de `int` y `long`, división y residuo con negativos, `char`, `float`, formato de `double` (`0.30000000000000004`, `1.0E10`, `1.5E-5`), arreglos y matrices, cadenas, herencia con métodos abstractos y sobrescritos, `super`, `this(...)`, interfaces, listas ligadas, `Scanner`, sobrecarga y excepciones en tiempo de ejecución.
