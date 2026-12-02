; Ensamblador x86 (NASM / Win32) generado por java_analyzer
bits 32

section .data
    _str_1: db "figura", 0
    _str_2: db " dice ", 0
    _str_3: db "guau", 0
    _str_4: db "arreglo vac", 195, 173, "o", 0
    _str_5: db "A", 0
    _str_6: db "B", 0
    _str_7: db "C", 0
    _str_8: db "Firulais", 0
    _str_9: db "Ana", 0
    _str_10: db "Hola", 0
    _str_11: db "rojo", 0
    _str_12: db "verde", 0
    _str_13: db "otro", 0
    _str_14: db "%.2f%n", 0
    _str_15: db "Error: ", 0
    _str_16: db "par", 0
    _str_17: db "impar", 0
    _str_18: db " ", 0
    _str_19: db "42", 0
    _str_20: db "lambda", 0
    _str_21: db "%d", 0
    _str_22: db "%s", 0
    _str_23: db 10, 0
    _stat_Animal_compareTo: dd 0
    _stat_Animal_contador: dd 0
    _stat_Animal_getContador: dd 0
    _stat_Animal_toString: dd 0
    _stat_Circulo_area: dd 0
    _stat_Color_AZUL: dd 0
    _stat_Color_ROJO: dd 0
    _stat_Color_VERDE: dd 0
    _stat_Correcto_1_run: dd 0
    _stat_Correcto_MAX: dd 0
    _stat_Correcto_clasificar: dd 0
    _stat_Correcto_factorial: dd 0
    _stat_Correcto_lambda_1: dd 0
    _stat_Correcto_main: dd 0
    _stat_Correcto_promedio: dd 0
    _stat_Figura_nombre: dd 0
    _stat_Perro_sonido: dd 0
    _rt_heap_ptr: dd _rt_heap_buf

section .bss
    resb 65536
_rt_heap_buf:

section .text
global _main
extern _printf
extern _atoi

_main:
    push ebp
    mov ebp, esp
    call fn_Animal__clinit_
    call fn_Color__clinit_
    call fn_Correcto__clinit_
    push 0
    call fn_Correcto_main
    add esp, 4
    xor eax, eax
    mov esp, ebp
    pop ebp
    ret

; --- helpers de runtime (cdecl Win32) ---
_rt_alloc:
    push ebp
    mov ebp, esp
    mov eax, [_rt_heap_ptr]
    mov ecx, [ebp + 8]
    add ecx, 15
    and ecx, -16
    mov edx, eax
    add edx, ecx
    mov [_rt_heap_ptr], edx
    mov esp, ebp
    pop ebp
    ret

_rt_new_array:
    push ebp
    mov ebp, esp
    mov ecx, [ebp + 8]
    cmp ecx, 0
    jge .ok_len
    xor ecx, ecx
.ok_len:
    mov eax, ecx
    shl eax, 2
    add eax, 8
    push ecx
    push eax
    call _rt_alloc
    add esp, 4
    pop ecx
    mov [eax], ecx
    add eax, 4
    mov esp, ebp
    pop ebp
    ret

_rt_max:
    push ebp
    mov ebp, esp
    mov eax, [ebp + 8]
    mov ecx, [ebp + 12]
    cmp eax, ecx
    jge .done_max
    mov eax, ecx
.done_max:
    mov esp, ebp
    pop ebp
    ret

_rt_min:
    push ebp
    mov ebp, esp
    mov eax, [ebp + 8]
    mov ecx, [ebp + 12]
    cmp eax, ecx
    jle .done_min
    mov eax, ecx
.done_min:
    mov esp, ebp
    pop ebp
    ret

_rt_atoi:
    push ebp
    mov ebp, esp
    push dword [ebp + 8]
    call _atoi
    add esp, 4
    mov esp, ebp
    pop ebp
    ret

_rt_print_int:
    push ebp
    mov ebp, esp
    push dword [ebp + 8]
    push dword _str_21
    call _printf
    add esp, 8
    mov esp, ebp
    pop ebp
    ret

_rt_print_str:
    push ebp
    mov ebp, esp
    push dword [ebp + 8]
    push dword _str_22
    call _printf
    add esp, 8
    mov esp, ebp
    pop ebp
    ret

_rt_print_nl:
    push ebp
    mov ebp, esp
    push dword _str_23
    call _printf
    add esp, 4
    mov esp, ebp
    pop ebp
    ret

; --- función: Figura.nombre() ---
fn_Figura_nombre:
    push ebp
    mov ebp, esp
    mov eax, _str_1
    jmp fn_Figura_nombre_epilogue
fn_Figura_nombre_epilogue:
    mov esp, ebp
    pop ebp
    ret

; --- función: Animal.<clinit>() ---
fn_Animal__clinit_:
    push ebp
    mov ebp, esp
    mov eax, 0
    mov [_stat_Animal_contador], eax
    xor eax, eax
    jmp fn_Animal__clinit__epilogue
fn_Animal__clinit__epilogue:
    mov esp, ebp
    pop ebp
    ret

; --- función: Animal.<init>(nombre) ---
fn_Animal__init_:
    push ebp
    mov ebp, esp
    mov eax, [ebp + 12]
    mov ecx, eax
    mov eax, [ebp + 8]
    mov [eax], ecx
    mov eax, 1
    mov ecx, eax
    mov eax, [_stat_Animal_contador]
    add eax, ecx
    mov [_stat_Animal_contador], eax
    xor eax, eax
    jmp fn_Animal__init__epilogue
fn_Animal__init__epilogue:
    mov esp, ebp
    pop ebp
    ret

; --- función: Animal.getContador() ---
fn_Animal_getContador:
    push ebp
    mov ebp, esp
    mov eax, [_stat_Animal_contador]
    jmp fn_Animal_getContador_epilogue
fn_Animal_getContador_epilogue:
    mov esp, ebp
    pop ebp
    ret

; --- función: Animal.compareTo(otro) ---
fn_Animal_compareTo:
    push ebp
    mov ebp, esp
    sub esp, 16
    mov eax, [ebp + 8]
    mov eax, [eax]
    mov [ebp - 8], eax
    mov eax, [ebp + 12]
    mov eax, [eax]
    mov [ebp - 12], eax
    ; llamada dinámica/biblioteca omitida en x86: t1.compareTo(t2)
    xor eax, eax
    mov [ebp - 16], eax
    mov eax, [ebp - 16]
    jmp fn_Animal_compareTo_epilogue
fn_Animal_compareTo_epilogue:
    mov esp, ebp
    pop ebp
    ret

; --- función: Animal.toString() ---
fn_Animal_toString:
    push ebp
    mov ebp, esp
    sub esp, 32
    mov eax, [ebp + 8]
    mov eax, [eax]
    mov [ebp - 8], eax
    mov eax, _str_2
    mov ecx, eax
    mov eax, [ebp - 8]
    add eax, ecx
    mov [ebp - 12], eax
    call fn_this_sonido
    mov [ebp - 16], eax
    mov eax, [ebp - 16]
    mov ecx, eax
    mov eax, [ebp - 12]
    add eax, ecx
    mov [ebp - 20], eax
    mov eax, [ebp - 20]
    jmp fn_Animal_toString_epilogue
fn_Animal_toString_epilogue:
    mov esp, ebp
    pop ebp
    ret

; --- función: Perro.<init>(nombre) ---
fn_Perro__init_:
    push ebp
    mov ebp, esp
    mov eax, [ebp + 12]
    push eax
    call fn_Animal__init_
    add esp, 4
    xor eax, eax
    jmp fn_Perro__init__epilogue
fn_Perro__init__epilogue:
    mov esp, ebp
    pop ebp
    ret

; --- función: Perro.sonido() ---
fn_Perro_sonido:
    push ebp
    mov ebp, esp
    mov eax, _str_3
    jmp fn_Perro_sonido_epilogue
fn_Perro_sonido_epilogue:
    mov esp, ebp
    pop ebp
    ret

; --- función: Circulo.<init>(radio) ---
fn_Circulo__init_:
    push ebp
    mov ebp, esp
    mov eax, [ebp + 12]
    mov ecx, eax
    mov eax, [ebp + 8]
    mov [eax], ecx
    xor eax, eax
    jmp fn_Circulo__init__epilogue
fn_Circulo__init__epilogue:
    mov esp, ebp
    pop ebp
    ret

; --- función: Circulo.area() ---
fn_Circulo_area:
    push ebp
    mov ebp, esp
    sub esp, 32
    mov eax, [ebp + 8]
    mov eax, [eax]
    mov [ebp - 16], eax
    mov eax, [ebp - 16]
    mov ecx, eax
    mov eax, 3
    imul eax, ecx
    mov [ebp - 20], eax
    mov eax, [ebp + 8]
    mov eax, [eax]
    mov [ebp - 8], eax
    mov eax, [ebp - 8]
    mov ecx, eax
    mov eax, [ebp - 20]
    imul eax, ecx
    mov [ebp - 12], eax
    mov eax, [ebp - 12]
    jmp fn_Circulo_area_epilogue
fn_Circulo_area_epilogue:
    mov esp, ebp
    pop ebp
    ret

; --- función: Color.<clinit>() ---
fn_Color__clinit_:
    push ebp
    mov ebp, esp
    sub esp, 16
    push 64
    call _rt_alloc
    add esp, 4
    mov [ebp - 8], eax
    ; llamada dinámica/biblioteca omitida en x86: t12.<init>()
    xor eax, eax
    mov eax, [ebp - 8]
    mov [_stat_Color_ROJO], eax
    push 64
    call _rt_alloc
    add esp, 4
    mov [ebp - 12], eax
    ; llamada dinámica/biblioteca omitida en x86: t13.<init>()
    xor eax, eax
    mov eax, [ebp - 12]
    mov [_stat_Color_VERDE], eax
    push 64
    call _rt_alloc
    add esp, 4
    mov [ebp - 16], eax
    ; llamada dinámica/biblioteca omitida en x86: t14.<init>()
    xor eax, eax
    mov eax, [ebp - 16]
    mov [_stat_Color_AZUL], eax
    xor eax, eax
    jmp fn_Color__clinit__epilogue
fn_Color__clinit__epilogue:
    mov esp, ebp
    pop ebp
    ret

; --- función: MiError.<init>(msg) ---
fn_MiError__init_:
    push ebp
    mov ebp, esp
    mov eax, [ebp + 12]
    push eax
    call fn_Exception__init_
    add esp, 4
    xor eax, eax
    jmp fn_MiError__init__epilogue
fn_MiError__init__epilogue:
    mov esp, ebp
    pop ebp
    ret

; --- función: Correcto.<clinit>() ---
fn_Correcto__clinit_:
    push ebp
    mov ebp, esp
    mov eax, 10
    mov [_stat_Correcto_MAX], eax
    xor eax, eax
    jmp fn_Correcto__clinit__epilogue
fn_Correcto__clinit__epilogue:
    mov esp, ebp
    pop ebp
    ret

; --- función: Correcto.factorial(n) ---
fn_Correcto_factorial:
    push ebp
    mov ebp, esp
    sub esp, 16
    mov eax, 1
    mov ecx, eax
    mov eax, [ebp + 12]
    cmp eax, ecx
    jg fn_Correcto_factorial_L1
    mov eax, 1
    jmp fn_Correcto_factorial_epilogue
fn_Correcto_factorial_L1:
    mov eax, 1
    mov ecx, eax
    mov eax, [ebp + 12]
    sub eax, ecx
    mov [ebp - 8], eax
    mov eax, [ebp - 8]
    push eax
    call fn_Correcto_factorial
    add esp, 4
    mov [ebp - 12], eax
    mov eax, [ebp - 12]
    mov ecx, eax
    mov eax, [ebp + 12]
    imul eax, ecx
    mov [ebp - 16], eax
    mov eax, [ebp - 16]
    jmp fn_Correcto_factorial_epilogue
fn_Correcto_factorial_epilogue:
    mov esp, ebp
    pop ebp
    ret

; --- función: Correcto.promedio(datos) ---
fn_Correcto_promedio:
    push ebp
    mov ebp, esp
    sub esp, 64
    mov eax, [ebp + 12]
    mov eax, [eax - 4]
    mov [ebp - 36], eax
    mov eax, 0
    mov ecx, eax
    mov eax, [ebp - 36]
    cmp eax, ecx
    jne fn_Correcto_promedio_L2
    push 64
    call _rt_alloc
    add esp, 4
    mov [ebp - 40], eax
    ; llamada dinámica/biblioteca omitida en x86: t19.<init>("arreglo vacío")
    xor eax, eax
    mov eax, [ebp - 40]
    jmp fn_Correcto_promedio_epilogue
fn_Correcto_promedio_L2:
    mov eax, 0
    mov [ebp - 32], eax
    mov eax, 0
    mov [ebp - 44], eax
fn_Correcto_promedio_L3:
    mov eax, [ebp + 12]
    mov eax, [eax - 4]
    mov [ebp - 48], eax
    mov eax, [ebp - 48]
    mov ecx, eax
    mov eax, [ebp - 44]
    cmp eax, ecx
    jge fn_Correcto_promedio_L4
    mov eax, [ebp - 44]
    mov ecx, eax
    mov eax, [ebp + 12]
    mov eax, [eax + ecx*4]
    mov [ebp - 20], eax
    mov eax, [ebp - 20]
    mov ecx, eax
    mov eax, [ebp - 32]
    add eax, ecx
    mov [ebp - 32], eax
    mov eax, 1
    mov ecx, eax
    mov eax, [ebp - 44]
    add eax, ecx
    mov [ebp - 44], eax
    jmp fn_Correcto_promedio_L3
fn_Correcto_promedio_L4:
    mov eax, [ebp - 32]
    mov [ebp - 52], eax
    mov eax, [ebp + 12]
    mov eax, [eax - 4]
    mov [ebp - 56], eax
    mov eax, [ebp - 56]
    mov [ebp - 60], eax
    mov eax, [ebp - 60]
    mov ecx, eax
    mov eax, [ebp - 52]
    cdq
    idiv ecx
    mov [ebp - 64], eax
    mov eax, [ebp - 64]
    jmp fn_Correcto_promedio_epilogue
fn_Correcto_promedio_epilogue:
    mov esp, ebp
    pop ebp
    ret

; --- función: Correcto.clasificar(nota) ---
fn_Correcto_clasificar:
    push ebp
    mov ebp, esp
    sub esp, 16
    mov eax, 10
    mov ecx, eax
    mov eax, [ebp + 12]
    cdq
    idiv ecx
    mov [ebp - 16], eax
    mov eax, 10
    mov ecx, eax
    mov eax, [ebp - 16]
    cmp eax, ecx
    je fn_Correcto_clasificar_L5
    mov eax, 9
    mov ecx, eax
    mov eax, [ebp - 16]
    cmp eax, ecx
    je fn_Correcto_clasificar_L5
    mov eax, 8
    mov ecx, eax
    mov eax, [ebp - 16]
    cmp eax, ecx
    je fn_Correcto_clasificar_L6
    jmp fn_Correcto_clasificar_L7
fn_Correcto_clasificar_L5:
    mov eax, _str_5
    jmp fn_Correcto_clasificar_epilogue
fn_Correcto_clasificar_L6:
    mov eax, _str_6
    jmp fn_Correcto_clasificar_epilogue
fn_Correcto_clasificar_L7:
    mov eax, _str_7
    jmp fn_Correcto_clasificar_epilogue
fn_Correcto_clasificar_epilogue:
    mov esp, ebp
    pop ebp
    ret

; --- función: Correcto.main(args) ---
fn_Correcto_main:
    push ebp
    mov ebp, esp
    sub esp, 464
    push 64
    call _rt_alloc
    add esp, 4
    mov [ebp - 252], eax
    ; llamada dinámica/biblioteca omitida en x86: t27.<init>(System.in)
    xor eax, eax
    mov eax, [ebp - 252]
    mov [ebp - 248], eax
    push 64
    call _rt_alloc
    add esp, 4
    mov [ebp - 256], eax
    ; llamada dinámica/biblioteca omitida en x86: t28.<init>()
    xor eax, eax
    mov eax, [ebp - 256]
    mov [ebp - 144], eax
    push 64
    call _rt_alloc
    add esp, 4
    mov [ebp - 260], eax
    ; llamada dinámica/biblioteca omitida en x86: t29.<init>("Firulais")
    xor eax, eax
    ; llamada dinámica/biblioteca omitida en x86: animales.add(t29)
    xor eax, eax
    push 64
    call _rt_alloc
    add esp, 4
    mov [ebp - 264], eax
    ; llamada dinámica/biblioteca omitida en x86: t30.<init>()
    xor eax, eax
    mov eax, [ebp - 264]
    mov [ebp - 180], eax
    ; llamada dinámica/biblioteca omitida en x86: edades.put("Ana", 20)
    xor eax, eax
    ; llamada dinámica/biblioteca omitida en x86: edades.get("Ana")
    xor eax, eax
    mov [ebp - 176], eax
    mov eax, 100
    mov [ebp - 192], eax
    mov eax, 2
    mov [ebp - 184], eax
    mov eax, 1
    mov ecx, eax
    mov eax, 97
    add eax, ecx
    mov [ebp - 268], eax
    mov eax, [ebp - 268]
    movzx eax, ax
    mov [ebp - 212], eax
    mov eax, 10
    mov [ebp - 160], eax
    mov eax, 3
    push eax
    call _rt_new_array
    add esp, 4
    mov [ebp - 216], eax
    mov eax, 4
    push eax
    call _rt_new_array
    add esp, 4
    mov [ebp - 272], eax
    mov eax, 0
    mov ecx, eax
    mov eax, 1
    mov edx, eax
    mov eax, [ebp - 272]
    mov [eax + ecx*4], edx
    mov eax, 1
    mov ecx, eax
    mov eax, 2
    mov edx, eax
    mov eax, [ebp - 272]
    mov [eax + ecx*4], edx
    mov eax, 2
    mov ecx, eax
    mov eax, 3
    mov edx, eax
    mov eax, [ebp - 272]
    mov [eax + ecx*4], edx
    mov eax, 3
    mov ecx, eax
    mov eax, 4
    mov edx, eax
    mov eax, [ebp - 272]
    mov [eax + ecx*4], edx
    mov eax, [ebp - 272]
    mov [ebp - 220], eax
    mov eax, _str_10
    mov [ebp - 452], eax
    push 64
    call _rt_alloc
    add esp, 4
    mov [ebp - 276], eax
    ; llamada dinámica/biblioteca omitida en x86: t33.<init>()
    xor eax, eax
    mov eax, [ebp - 276]
    mov [ebp - 244], eax
    mov eax, 0
    mov [ebp - 196], eax
fn_Correcto_main_L8:
    mov eax, [ebp - 220]
    mov eax, [eax - 4]
    mov [ebp - 280], eax
    mov eax, [ebp - 280]
    mov ecx, eax
    mov eax, [ebp - 196]
    cmp eax, ecx
    jge fn_Correcto_main_L9
    mov eax, 3
    mov ecx, eax
    mov eax, [ebp - 196]
    cdq
    idiv ecx
    mov eax, edx
    mov [ebp - 284], eax
    mov eax, [ebp - 284]
    mov ecx, eax
    mov eax, [ebp - 216]
    mov eax, [eax + ecx*4]
    mov [ebp - 288], eax
    mov eax, [ebp - 196]
    mov ecx, eax
    mov eax, [ebp - 220]
    mov eax, [eax + ecx*4]
    mov [ebp - 292], eax
    mov eax, 0
    mov ecx, eax
    mov eax, [ebp - 292]
    mov edx, eax
    mov eax, [ebp - 288]
    mov [eax + ecx*4], edx
    mov eax, [ebp - 196]
    mov ecx, eax
    mov eax, [ebp - 220]
    mov eax, [eax + ecx*4]
    mov [ebp - 296], eax
    ; llamada dinámica/biblioteca omitida en x86: sb.append(t38)
    xor eax, eax
    mov [ebp - 300], eax
    ; llamada dinámica/biblioteca omitida en x86: t39.append(',')
    xor eax, eax
    mov eax, 1
    mov ecx, eax
    mov eax, [ebp - 196]
    add eax, ecx
    mov [ebp - 196], eax
    jmp fn_Correcto_main_L8
fn_Correcto_main_L9:
    ; llamada dinámica/biblioteca omitida en x86: animales.iterator()
    xor eax, eax
    mov [ebp - 304], eax
fn_Correcto_main_L10:
    ; llamada dinámica/biblioteca omitida en x86: t40.hasNext()
    xor eax, eax
    mov [ebp - 308], eax
    mov eax, [ebp - 308]
    cmp eax, 0
    je fn_Correcto_main_L11
    ; llamada dinámica/biblioteca omitida en x86: t40.next()
    xor eax, eax
    mov [ebp - 140], eax
    mov eax, [ebp - 140]
    push eax
    call _rt_print_int
    add esp, 4
    call _rt_print_nl
    xor eax, eax
    jmp fn_Correcto_main_L10
fn_Correcto_main_L11:
    mov eax, [_stat_Color_ROJO]
    mov [ebp - 164], eax
    mov eax, [_stat_Color_ROJO]
    mov ecx, eax
    mov eax, [ebp - 164]
    cmp eax, ecx
    je fn_Correcto_main_L12
    mov eax, [_stat_Color_VERDE]
    mov ecx, eax
    mov eax, [ebp - 164]
    cmp eax, ecx
    je fn_Correcto_main_L13
    jmp fn_Correcto_main_L14
fn_Correcto_main_L12:
    push _str_11
    call _rt_print_str
    add esp, 4
    call _rt_print_nl
    xor eax, eax
    jmp fn_Correcto_main_L15
fn_Correcto_main_L13:
    push _str_12
    call _rt_print_str
    add esp, 4
    call _rt_print_nl
    xor eax, eax
    jmp fn_Correcto_main_L15
fn_Correcto_main_L14:
    push _str_13
    call _rt_print_str
    add esp, 4
    call _rt_print_nl
    xor eax, eax
fn_Correcto_main_L15:
    push 64
    call _rt_alloc
    add esp, 4
    mov [ebp - 312], eax
    ; llamada dinámica/biblioteca omitida en x86: t42.<init>(2.0)
    xor eax, eax
    mov eax, [ebp - 312]
    mov [ebp - 188], eax
    ; llamada dinámica/biblioteca omitida en x86: fig.area()
    xor eax, eax
    mov [ebp - 316], eax
    mov eax, [ebp - 316]
    push eax
    mov eax, _str_14
    push eax
    call fn_System_out_printf
    add esp, 8
    ; cuádruplo no soportado directamente en x86: try_begin any -> L16
    ; cuádruplo no soportado directamente en x86: try_begin MiError -> L17
    mov eax, [ebp - 220]
    push eax
    call fn_Correcto_promedio
    add esp, 4
    mov [ebp - 320], eax
    mov eax, [ebp - 320]
    push eax
    call _rt_print_int
    add esp, 4
    call _rt_print_nl
    xor eax, eax
    ; cuádruplo no soportado directamente en x86: try_end
    jmp fn_Correcto_main_L18
fn_Correcto_main_L17:
    ; cuádruplo no soportado directamente en x86: e = catch MiError
    ; llamada dinámica/biblioteca omitida en x86: e.getMessage()
    xor eax, eax
    mov [ebp - 324], eax
    mov eax, [ebp - 324]
    mov ecx, eax
    mov eax, _str_15
    add eax, ecx
    mov [ebp - 328], eax
    mov eax, [ebp - 328]
    push eax
    call _rt_print_int
    add esp, 4
    call _rt_print_nl
    xor eax, eax
    jmp fn_Correcto_main_L18
    ; cuádruplo no soportado directamente en x86: try_end
fn_Correcto_main_L16:
    ; cuádruplo no soportado directamente en x86: t47 = catch any
    ; llamada dinámica/biblioteca omitida en x86: sc.close()
    xor eax, eax
    mov eax, [ebp - 332]
    jmp fn_Correcto_main_epilogue
fn_Correcto_main_L18:
    ; llamada dinámica/biblioteca omitida en x86: sc.close()
    xor eax, eax
    mov eax, 5
    mov [ebp - 456], eax
fn_Correcto_main_L19:
    mov eax, 0
    mov ecx, eax
    mov eax, [ebp - 456]
    cmp eax, ecx
    jle fn_Correcto_main_L20
    mov eax, 1
    mov ecx, eax
    mov eax, [ebp - 456]
    sub eax, ecx
    mov [ebp - 456], eax
    jmp fn_Correcto_main_L19
fn_Correcto_main_L20:
    mov eax, 2
    mov ecx, eax
    mov eax, [ebp - 456]
    cdq
    idiv ecx
    mov eax, edx
    mov [ebp - 336], eax
    mov eax, 0
    mov ecx, eax
    mov eax, [ebp - 336]
    cmp eax, ecx
    jne fn_Correcto_main_L21
    ; llamada dinámica/biblioteca omitida en x86: texto.length()
    xor eax, eax
    mov [ebp - 340], eax
    mov eax, 2
    mov ecx, eax
    mov eax, [ebp - 340]
    cmp eax, ecx
    jg fn_Correcto_main_L22
fn_Correcto_main_L21:
    ; llamada dinámica/biblioteca omitida en x86: texto.isEmpty()
    xor eax, eax
    mov [ebp - 344], eax
    mov eax, [ebp - 344]
    cmp eax, 0
    jne fn_Correcto_main_L23
fn_Correcto_main_L22:
    mov eax, 1
    mov [ebp - 348], eax
    jmp fn_Correcto_main_L24
fn_Correcto_main_L23:
    xor eax, eax
    mov [ebp - 348], eax
fn_Correcto_main_L24:
    mov eax, [ebp - 348]
    mov [ebp - 228], eax
    mov eax, [ebp - 228]
    cmp eax, 0
    je fn_Correcto_main_L25
    mov eax, _str_16
    mov [ebp - 352], eax
    jmp fn_Correcto_main_L26
fn_Correcto_main_L25:
    mov eax, _str_17
    mov [ebp - 352], eax
fn_Correcto_main_L26:
    mov eax, [ebp - 352]
    mov [ebp - 236], eax
    xor eax, eax
    mov [ebp - 232], eax
    ; llamada dinámica/biblioteca omitida en x86: r.run()
    xor eax, eax
    push 64
    call _rt_alloc
    add esp, 4
    mov [ebp - 356], eax
    mov eax, [ebp - 452]
    mov ecx, eax
    mov eax, [ebp - 356]
    mov [eax], ecx
    ; llamada dinámica/biblioteca omitida en x86: t53.<init>()
    xor eax, eax
    mov eax, [ebp - 356]
    mov [ebp - 148], eax
    ; llamada dinámica/biblioteca omitida en x86: anon.run()
    xor eax, eax
    mov eax, [_stat_Correcto_MAX]
    push eax
    call fn_Correcto_factorial
    add esp, 4
    mov [ebp - 360], eax
    mov eax, _str_18
    mov ecx, eax
    mov eax, [ebp - 360]
    add eax, ecx
    mov [ebp - 364], eax
    mov eax, 95
    push eax
    call fn_Correcto_clasificar
    add esp, 4
    mov [ebp - 368], eax
    mov eax, [ebp - 368]
    mov ecx, eax
    mov eax, [ebp - 364]
    add eax, ecx
    mov [ebp - 372], eax
    mov eax, [ebp - 236]
    mov ecx, eax
    mov eax, [ebp - 372]
    add eax, ecx
    mov [ebp - 376], eax
    mov eax, [ebp - 192]
    mov ecx, eax
    mov eax, [ebp - 376]
    add eax, ecx
    mov [ebp - 380], eax
    mov eax, [ebp - 184]
    mov ecx, eax
    mov eax, [ebp - 380]
    add eax, ecx
    mov [ebp - 384], eax
    mov eax, [ebp - 212]
    mov ecx, eax
    mov eax, [ebp - 384]
    add eax, ecx
    mov [ebp - 388], eax
    mov eax, [ebp - 160]
    mov ecx, eax
    mov eax, [ebp - 388]
    add eax, ecx
    mov [ebp - 392], eax
    mov eax, [ebp - 176]
    mov ecx, eax
    mov eax, [ebp - 392]
    add eax, ecx
    mov [ebp - 396], eax
    ; llamada dinámica/biblioteca omitida en x86: sb.toString()
    xor eax, eax
    mov [ebp - 400], eax
    mov eax, [ebp - 400]
    mov ecx, eax
    mov eax, [ebp - 396]
    add eax, ecx
    mov [ebp - 404], eax
    call fn_Animal_getContador
    mov [ebp - 408], eax
    mov eax, [ebp - 408]
    mov ecx, eax
    mov eax, [ebp - 404]
    add eax, ecx
    mov [ebp - 412], eax
    mov eax, 4
    push eax
    mov eax, 3
    push eax
    call _rt_max
    add esp, 8
    mov [ebp - 416], eax
    mov eax, [ebp - 416]
    mov ecx, eax
    mov eax, [ebp - 412]
    add eax, ecx
    mov [ebp - 420], eax
    mov eax, _str_19
    push eax
    call _rt_atoi
    add esp, 4
    mov [ebp - 424], eax
    mov eax, [ebp - 424]
    mov ecx, eax
    mov eax, [ebp - 420]
    add eax, ecx
    mov [ebp - 428], eax
    mov eax, [ebp - 428]
    push eax
    call _rt_print_int
    add esp, 4
    call _rt_print_nl
    xor eax, eax
    ; llamada dinámica/biblioteca omitida en x86: texto.equals("Hola")
    xor eax, eax
    mov [ebp - 432], eax
    mov eax, [ebp - 432]
    cmp eax, 0
    je fn_Correcto_main_L27
    ; llamada dinámica/biblioteca omitida en x86: texto.charAt(0)
    xor eax, eax
    mov [ebp - 436], eax
    mov eax, [ebp - 436]
    push eax
    call _rt_print_int
    add esp, 4
    call _rt_print_nl
    xor eax, eax
    jmp fn_Correcto_main_L28
fn_Correcto_main_L27:
    ; llamada dinámica/biblioteca omitida en x86: texto.substring(1)
    xor eax, eax
    mov [ebp - 440], eax
    mov eax, [ebp - 440]
    push eax
    call _rt_print_int
    add esp, 4
    call _rt_print_nl
    xor eax, eax
fn_Correcto_main_L28:
    mov eax, 1
    mov ecx, eax
    mov eax, [ebp - 456]
    add eax, ecx
    mov [ebp - 456], eax
    mov eax, 3
    mov ecx, eax
    mov eax, [ebp - 456]
    cmp eax, ecx
    jl fn_Correcto_main_L28
    mov eax, [ebp - 452]
    mov [ebp - 224], eax
    xor eax, eax
    mov [ebp - 444], eax
    mov eax, [ebp - 444]
    cmp eax, 0
    je fn_Correcto_main_L29
    mov eax, [ebp - 224]
    mov [ebp - 240], eax
fn_Correcto_main_L29:
    mov eax, [ebp - 444]
    cmp eax, 0
    je fn_Correcto_main_L30
    ; llamada dinámica/biblioteca omitida en x86: s2.length()
    xor eax, eax
    mov [ebp - 448], eax
    mov eax, [ebp - 448]
    push eax
    call _rt_print_int
    add esp, 4
    call _rt_print_nl
    xor eax, eax
fn_Correcto_main_L30:
    xor eax, eax
    jmp fn_Correcto_main_epilogue
fn_Correcto_main_epilogue:
    mov esp, ebp
    pop ebp
    ret

; --- función: Correcto.lambda$1() ---
fn_Correcto_lambda_1:
    push ebp
    mov ebp, esp
    push _str_20
    call _rt_print_str
    add esp, 4
    call _rt_print_nl
    xor eax, eax
    xor eax, eax
    jmp fn_Correcto_lambda_1_epilogue
fn_Correcto_lambda_1_epilogue:
    mov esp, ebp
    pop ebp
    ret

; --- función: Correcto$1.run() ---
fn_Correcto_1_run:
    push ebp
    mov ebp, esp
    sub esp, 16
    mov eax, [ebp + 8]
    mov eax, [eax]
    mov [ebp - 4], eax
    ; llamada dinámica/biblioteca omitida en x86: t77.toUpperCase()
    xor eax, eax
    mov [ebp - 8], eax
    mov eax, [ebp - 8]
    push eax
    call _rt_print_int
    add esp, 4
    call _rt_print_nl
    xor eax, eax
    xor eax, eax
    jmp fn_Correcto_1_run_epilogue
fn_Correcto_1_run_epilogue:
    mov esp, ebp
    pop ebp
    ret
