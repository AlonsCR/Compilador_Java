"""Biblioteca de tiempo de ejecución en ensamblador x86 (NASM, Win32, cdecl).

La usa el código que genera assembler.py. Se apoya en la biblioteca de C de Windows
(msvcrt: printf, sprintf, calloc, strlen, strtod, ...), que el enlazador de MinGW agrega solo.

Representación de los datos en el .exe:
    int, char, boolean, short, byte  -> 32 bits (long también: ver ENSAMBLADOR.md)
    double, float                    -> 64 bits (SSE2)
    String                           -> puntero a una cadena de C terminada en 0 (UTF-8)
    arreglo                          -> puntero a [longitud][relleno][e0][e1]...  (8 bytes por casilla)
    objeto                           -> puntero a [descriptor de clase][relleno][campo0][campo1]...
    descriptor de clase              -> [nombre][superclase][método virtual 0][método virtual 1]...
"""

EXTERNS = ['printf', 'sprintf', 'calloc', 'exit', 'strlen', 'strcpy', 'strcat', 'strcmp', 'strstr',
           'strchr', 'strtod', 'atoi', 'scanf', 'getchar', 'memcpy', 'toupper', 'tolower', 'fmod',
           'sqrt', 'pow', 'floor', 'ceil', 'rand', 'srand', 'time', 'fflush',
           # libgcc: aritmética de 64 bits en x86 de 32 bits
           '__muldi3', '__divdi3', '__moddi3', '__ashldi3', '__ashrdi3', '__lshrdi3', '__cmpdi2',
           '__fixdfdi']

DATA = r'''
    _rt_fmt_exc:     db 'Exception in thread "main" %s', 10, 0
    _rt_fmt_int:     db '%d', 0
    _rt_fmt_str:     db '%s', 0
    _rt_fmt_lf:      db '%lf', 0
    _rt_fmt_word:    db '%255s', 0
    _rt_fmt_fixed:   db '%.*f', 0
    _rt_fmt_sci:     db '%.*E', 0
    _rt_fmt_sci2:    db '%sE%d', 0
    _rt_fmt_obj:     db '%s@%x', 0
    _rt_fmt_aioobe:  db 'java.lang.ArrayIndexOutOfBoundsException: Index %d out of bounds for length %d', 0
    _rt_fmt_sioobe:  db 'java.lang.StringIndexOutOfBoundsException: Index %d out of bounds for length %d', 0
    _rt_fmt_negsize: db 'java.lang.NegativeArraySizeException: %d', 0
    _rt_msg_div:     db 'java.lang.ArithmeticException: / by zero', 0
    _rt_msg_null:    db 'java.lang.NullPointerException', 0
    _rt_msg_abs:     db 'java.lang.AbstractMethodError', 0
    _rt_msg_oom:     db 'java.lang.OutOfMemoryError', 0
    _rt_msg_input:   db 'java.util.InputMismatchException', 0
    _rt_msg_unsup:   db 'java.lang.UnsupportedOperationException: instruccion no soportada por el compilador', 0
    _rt_s_null:      db 'null', 0
    _rt_s_true:      db 'true', 0
    _rt_s_false:     db 'false', 0
    _rt_s_nl:        db 10, 0
    _rt_s_nan:       db 'NaN', 0
    _rt_s_inf:       db 'Infinity', 0
    _rt_s_ninf:      db '-Infinity', 0
    _rt_s_dotzero:   db '.0', 0
    _rt_s_empty:     db 0
    align 8
    _rt_d_zero:      dq 0.0
    _rt_d_one:       dq 1.0
    _rt_d_half:      dq 0.5
    _rt_d_1em3:      dq 1.0e-3
    _rt_d_1e7:       dq 1.0e7
    _rt_d_inf:       dq 0x7FF0000000000000
    _rt_d_absmask:   dq 0x7FFFFFFFFFFFFFFF
    _rt_d_signmask:  dq 0x8000000000000000
    _rt_d_randmax:   dq 32768.0
    _rt_dtmp:        dq 0
    _rt_itmp:        dd 0
    _rt_fltmode:     dd 0
'''

BSS = r'''
    _rt_errbuf:      resb 256
'''

# Rutinas. Convención: cdecl; los argumentos que son double ocupan 8 bytes en la pila;
# las rutinas propias devuelven double en xmm0 y lo demás en eax.
TEXT = r'''
; Runtime (biblioteca de apoyo del programa)
; Errores (imprimen la excepción como Java y terminan con código 1)
_rt_fail:
    push ebp
    mov ebp, esp
    push dword [ebp + 8]
    push dword _rt_fmt_exc
    call _printf
    add esp, 8
    push 1
    call _exit

_rt_div_zero:
    push dword _rt_msg_div
    call _rt_fail

_rt_null:
    push dword _rt_msg_null
    call _rt_fail

_rt_abstract:
    push dword _rt_msg_abs
    call _rt_fail

_rt_unsupported:
    push dword _rt_msg_unsup
    call _rt_fail

_rt_bad_input:
    push dword _rt_msg_input
    call _rt_fail

_rt_aioobe:                     ; ecx = índice, edx = arreglo
    push dword [edx]
    push ecx
    push dword _rt_fmt_aioobe
    push dword _rt_errbuf
    call _sprintf
    add esp, 16
    push dword _rt_errbuf
    call _rt_fail

_rt_sioobe:                     ; ecx = índice, edx = longitud
    push edx
    push ecx
    push dword _rt_fmt_sioobe
    push dword _rt_errbuf
    call _sprintf
    add esp, 16
    push dword _rt_errbuf
    call _rt_fail

; Memoria
_rt_alloc:                      ; (bytes) -> puntero a memoria en ceros
    push ebp
    mov ebp, esp
    push dword [ebp + 8]
    push 1
    call _calloc
    add esp, 8
    test eax, eax
    jnz .ok
    push dword _rt_msg_oom
    call _rt_fail
.ok:
    leave
    ret

_rt_new_obj:                    ; (descriptor, bytes) -> objeto
    push ebp
    mov ebp, esp
    push dword [ebp + 12]
    call _rt_alloc
    add esp, 4
    mov ecx, [ebp + 8]
    mov [eax], ecx
    leave
    ret

_rt_newarray:                   ; (longitud) -> arreglo
    push ebp
    mov ebp, esp
    mov ecx, [ebp + 8]
    test ecx, ecx
    jns .ok
    push ecx
    push dword _rt_fmt_negsize
    push dword _rt_errbuf
    call _sprintf
    add esp, 12
    push dword _rt_errbuf
    call _rt_fail
.ok:
    lea eax, [ecx * 8 + 8]
    push eax
    call _rt_alloc
    add esp, 4
    mov ecx, [ebp + 8]
    mov [eax], ecx
    leave
    ret

_rt_newarray2:                  ; (n, m) -> arreglo de n arreglos de m casillas
    push ebp
    mov ebp, esp
    push ebx
    push esi
    push dword [ebp + 8]
    call _rt_newarray
    add esp, 4
    mov esi, eax
    xor ebx, ebx
.loop:
    cmp ebx, [esi]
    jge .done
    push dword [ebp + 12]
    call _rt_newarray
    add esp, 4
    mov [esi + ebx * 8 + 8], eax
    inc ebx
    jmp .loop
.done:
    mov eax, esi
    pop esi
    pop ebx
    leave
    ret

_rt_instanceof:                 ; (objeto, descriptor) -> 1/0
    push ebp
    mov ebp, esp
    mov eax, [ebp + 8]
    test eax, eax
    jz .no
    mov eax, [eax]
    mov ecx, [ebp + 12]
.loop:
    test eax, eax
    jz .no
    cmp eax, ecx
    je .yes
    mov eax, [eax + 4]
    jmp .loop
.yes:
    mov eax, 1
    leave
    ret
.no:
    xor eax, eax
    leave
    ret

; Cadenas
_rt_nonnull:                    ; (cadena) -> la cadena, o "null" si es 0
    mov eax, [esp + 4]
    test eax, eax
    jnz .ok
    mov eax, _rt_s_null
.ok:
    ret

_rt_concat:                     ; (a, b) -> a + b
    push ebp
    mov ebp, esp
    push ebx
    push esi
    push edi
    push dword [ebp + 8]
    call _rt_nonnull
    add esp, 4
    mov esi, eax
    push dword [ebp + 12]
    call _rt_nonnull
    add esp, 4
    mov edi, eax
    push esi
    call _strlen
    add esp, 4
    mov ebx, eax
    push edi
    call _strlen
    add esp, 4
    lea eax, [eax + ebx + 1]
    push eax
    call _rt_alloc
    add esp, 4
    mov ebx, eax
    push esi
    push ebx
    call _strcpy
    add esp, 8
    push edi
    push ebx
    call _strcat
    add esp, 8
    mov eax, ebx
    pop edi
    pop esi
    pop ebx
    leave
    ret

_rt_str_int:                    ; (int) -> cadena
    push ebp
    mov ebp, esp
    push 16
    call _rt_alloc
    add esp, 4
    push eax
    push dword [ebp + 8]
    push dword _rt_fmt_int
    push eax
    call _sprintf
    add esp, 12
    pop eax
    leave
    ret

_rt_str_char:                   ; (char) -> cadena de un carácter (UTF-8)
    push ebp
    mov ebp, esp
    push 4
    call _rt_alloc
    add esp, 4
    mov ecx, [ebp + 8]
    cmp ecx, 0x80
    jae .two
    mov [eax], cl
    leave
    ret
.two:
    cmp ecx, 0x800
    jae .three
    mov edx, ecx
    shr edx, 6
    or dl, 0xC0
    mov [eax], dl
    and cl, 0x3F
    or cl, 0x80
    mov [eax + 1], cl
    leave
    ret
.three:
    mov edx, ecx
    shr edx, 12
    or dl, 0xE0
    mov [eax], dl
    mov edx, ecx
    shr edx, 6
    and dl, 0x3F
    or dl, 0x80
    mov [eax + 1], dl
    and cl, 0x3F
    or cl, 0x80
    mov [eax + 2], cl
    leave
    ret

_rt_str_bool:                   ; (boolean) -> "true" / "false"
    mov eax, _rt_s_false
    cmp dword [esp + 4], 0
    je .f
    mov eax, _rt_s_true
.f:
    ret

_rt_roundtrip:                  ; (cadena, double) -> 1 si strtod(cadena) == double
    push ebp
    mov ebp, esp
    push 0
    push dword [ebp + 8]
    call _strtod
    add esp, 8
    fstp qword [_rt_dtmp]
    movsd xmm0, [_rt_dtmp]
    xor eax, eax
    cmp dword [_rt_fltmode], 0
    jne .float
    ucomisd xmm0, [ebp + 12]
    jne .no
    jp .no
    mov eax, 1
.no:
    leave
    ret
.float:                         ; para float basta con que coincidan en precisión simple
    cvtsd2ss xmm0, xmm0
    movsd xmm1, [ebp + 12]
    cvtsd2ss xmm1, xmm1
    ucomiss xmm0, xmm1
    jne .no
    jp .no
    mov eax, 1
    leave
    ret

_rt_str_flt:                    ; (double con valor float) -> cadena como Float.toString
    mov dword [_rt_fltmode], 1
    push dword [esp + 8]
    push dword [esp + 8]
    call _rt_str_dbl
    add esp, 8
    mov dword [_rt_fltmode], 0
    ret

_rt_str_long:                   ; (long) -> cadena
    push ebp
    mov ebp, esp
    push ebx
    push esi
    push edi
    sub esp, 8
    push 24
    call _rt_alloc
    add esp, 4
    mov edi, eax
    lea esi, [edi + 23]
    mov eax, [ebp + 8]
    mov edx, [ebp + 12]
    xor ebx, ebx
    test edx, edx
    jns .pos
    mov ebx, 1
    neg eax
    adc edx, 0
    neg edx
.pos:
    mov [ebp - 16], eax
    mov [ebp - 20], edx
    mov ecx, 10
.loop:                          ; divide el número de 64 bits entre 10 con dos div de 32
    mov eax, [ebp - 20]
    xor edx, edx
    div ecx
    mov [ebp - 20], eax
    mov eax, [ebp - 16]
    div ecx
    mov [ebp - 16], eax
    add dl, '0'
    dec esi
    mov [esi], dl
    or eax, [ebp - 20]
    jnz .loop
    test ebx, ebx
    jz .done
    dec esi
    mov byte [esi], '-'
.done:
    mov eax, esi
    add esp, 8
    pop edi
    pop esi
    pop ebx
    leave
    ret

_rt_str_dbl:                    ; (double) -> cadena con el formato de Double.toString
    push ebp
    mov ebp, esp
    push ebx
    push esi
    movsd xmm0, [ebp + 8]
    ucomisd xmm0, xmm0
    jp .nan
    movsd xmm1, xmm0
    movsd xmm2, [_rt_d_absmask]
    andpd xmm1, xmm2
    comisd xmm1, [_rt_d_inf]
    je .inf
    push 48
    call _rt_alloc
    add esp, 4
    mov esi, eax
    movsd xmm0, [ebp + 8]
    movsd xmm1, xmm0
    movsd xmm2, [_rt_d_absmask]
    andpd xmm1, xmm2
    comisd xmm1, [_rt_d_zero]
    je .fixed
    comisd xmm1, [_rt_d_1em3]
    jb .sci
    comisd xmm1, [_rt_d_1e7]
    jae .sci
.fixed:                         ; menor número de decimales que reproduce el valor
    mov ebx, 1
.floop:
    push dword [ebp + 12]
    push dword [ebp + 8]
    push ebx
    push dword _rt_fmt_fixed
    push esi
    call _sprintf
    add esp, 20
    push dword [ebp + 12]
    push dword [ebp + 8]
    push esi
    call _rt_roundtrip
    add esp, 12
    test eax, eax
    jnz .done
    inc ebx
    cmp ebx, 17
    jle .floop
    jmp .done
.sci:                           ; notación científica de Java: 1.0E7, 1.5E-5
    xor ebx, ebx
.sloop:
    push dword [ebp + 12]
    push dword [ebp + 8]
    push ebx
    push dword _rt_fmt_sci
    push esi
    call _sprintf
    add esp, 20
    push dword [ebp + 12]
    push dword [ebp + 8]
    push esi
    call _rt_roundtrip
    add esp, 12
    test eax, eax
    jnz .sfix
    inc ebx
    cmp ebx, 16
    jle .sloop
.sfix:
    push 'E'
    push esi
    call _strchr
    add esp, 8
    mov byte [eax], 0
    inc eax
    push eax
    call _atoi
    add esp, 4
    mov ebx, eax
    push '.'
    push esi
    call _strchr
    add esp, 8
    test eax, eax
    jnz .hasdot
    push dword _rt_s_dotzero
    push esi
    call _strcat
    add esp, 8
.hasdot:
    push 48
    call _rt_alloc
    add esp, 4
    push eax
    push ebx
    push esi
    push dword _rt_fmt_sci2
    push eax
    call _sprintf
    add esp, 16
    pop eax
    jmp .ret
.nan:
    mov eax, _rt_s_nan
    jmp .ret
.inf:
    mov eax, _rt_s_inf
    comisd xmm0, [_rt_d_zero]
    ja .ret
    mov eax, _rt_s_ninf
    jmp .ret
.done:
    mov eax, esi
.ret:
    pop esi
    pop ebx
    leave
    ret

_rt_str_obj:                    ; (objeto) -> toString() del objeto, o Clase@direccion
    push ebp
    mov ebp, esp
    mov eax, [ebp + 8]
    test eax, eax
    jnz .notnull
    mov eax, _rt_s_null
    leave
    ret
.notnull:
    mov ecx, [eax]
    mov edx, _RT_TOSTRING_SLOT
    test edx, edx
    js .default
    mov ecx, [ecx + edx * 4 + 8]
    test ecx, ecx
    jz .default
    sub esp, 8
    mov [esp], eax
    call ecx
    add esp, 8
    leave
    ret
.default:
    push 64
    call _rt_alloc
    add esp, 4
    push eax
    mov ecx, [ebp + 8]
    push ecx
    mov ecx, [ecx]
    push dword [ecx]
    push dword _rt_fmt_obj
    push eax
    call _sprintf
    add esp, 16
    pop eax
    leave
    ret

_rt_streq:                      ; (a, b) -> a.equals(b)
    push ebp
    mov ebp, esp
    mov eax, [ebp + 8]
    mov ecx, [ebp + 12]
    test eax, eax
    jz _rt_null
    cmp eax, ecx
    je .yes
    test ecx, ecx
    jz .no
    push ecx
    push eax
    call _strcmp
    add esp, 8
    test eax, eax
    jnz .no
.yes:
    mov eax, 1
    leave
    ret
.no:
    xor eax, eax
    leave
    ret

_rt_strcmp:                     ; (a, b) -> a.compareTo(b)
    push ebp
    mov ebp, esp
    push esi
    push edi
    mov esi, [ebp + 8]
    mov edi, [ebp + 12]
    test esi, esi
    jz _rt_null
    test edi, edi
    jz _rt_null
.loop:
    movzx eax, byte [esi]
    movzx ecx, byte [edi]
    cmp eax, ecx
    jne .diff
    test eax, eax
    jz .eq
    inc esi
    inc edi
    jmp .loop
.diff:
    test eax, eax
    jz .shorter
    test ecx, ecx
    jz .longer
    sub eax, ecx
    jmp .ret
.shorter:                       ; a es prefijo de b: diferencia de longitudes
    push edi
    call _strlen
    add esp, 4
    neg eax
    jmp .ret
.longer:
    push esi
    call _strlen
    add esp, 4
    jmp .ret
.eq:
    xor eax, eax
.ret:
    pop edi
    pop esi
    leave
    ret

_rt_strlen:                     ; (s) -> s.length()
    mov eax, [esp + 4]
    test eax, eax
    jz _rt_null
    push eax
    call _strlen
    add esp, 4
    ret

_rt_charat:                     ; (s, i) -> s.charAt(i)
    push ebp
    mov ebp, esp
    push dword [ebp + 8]
    call _rt_strlen
    add esp, 4
    mov ecx, [ebp + 12]
    mov edx, eax
    cmp ecx, edx
    jae _rt_sioobe
    mov eax, [ebp + 8]
    movzx eax, byte [eax + ecx]
    leave
    ret

_rt_substring:                  ; (s, inicio, fin o -1) -> s.substring(...)
    push ebp
    mov ebp, esp
    push ebx
    push esi
    push dword [ebp + 8]
    call _rt_strlen
    add esp, 4
    mov edx, eax
    mov ebx, [ebp + 16]
    cmp ebx, -1
    jne .hasend
    mov ebx, edx
.hasend:
    mov ecx, [ebp + 12]
    cmp ecx, 0
    jl .bad
    cmp ebx, edx
    jg .badend
    cmp ecx, ebx
    jg .bad
    sub ebx, ecx
    lea eax, [ebx + 1]
    push eax
    call _rt_alloc
    add esp, 4
    mov esi, eax
    push ebx
    mov eax, [ebp + 8]
    add eax, [ebp + 12]
    push eax
    push esi
    call _memcpy
    add esp, 12
    mov eax, esi
    pop esi
    pop ebx
    leave
    ret
.badend:
    mov ecx, ebx
.bad:
    jmp _rt_sioobe

_rt_indexof:                    ; (s, t) -> s.indexOf(t)
    push ebp
    mov ebp, esp
    mov eax, [ebp + 8]
    test eax, eax
    jz _rt_null
    push dword [ebp + 12]
    push eax
    call _strstr
    add esp, 8
    test eax, eax
    jz .no
    sub eax, [ebp + 8]
    leave
    ret
.no:
    mov eax, -1
    leave
    ret

_rt_case:                       ; (s, 1 = mayúsculas / 0 = minúsculas) -> copia convertida
    push ebp
    mov ebp, esp
    push ebx
    push esi
    push dword [ebp + 8]
    call _rt_strlen
    add esp, 4
    inc eax
    push eax
    call _rt_alloc
    add esp, 4
    mov esi, eax
    xor ebx, ebx
.loop:
    mov eax, [ebp + 8]
    movzx eax, byte [eax + ebx]
    test eax, eax
    jz .done
    push eax
    cmp dword [ebp + 12], 0
    je .lower
    call _toupper
    jmp .put
.lower:
    call _tolower
.put:
    add esp, 4
    mov [esi + ebx], al
    inc ebx
    jmp .loop
.done:
    mov eax, esi
    pop esi
    pop ebx
    leave
    ret

; Salida
_rt_print_str:                  ; (cadena)
    push ebp
    mov ebp, esp
    push dword [ebp + 8]
    call _rt_nonnull
    add esp, 4
    push eax
    push dword _rt_fmt_str
    call _printf
    add esp, 8
    leave
    ret

_rt_print_nl:
    push dword _rt_s_nl
    call _printf
    add esp, 4
    ret

; Entrada (java.util.Scanner)
_rt_read_int:
    push dword _rt_itmp
    push dword _rt_fmt_int
    call _scanf
    add esp, 8
    cmp eax, 1
    jne _rt_bad_input
    mov eax, [_rt_itmp]
    ret

_rt_read_double:
    push dword _rt_dtmp
    push dword _rt_fmt_lf
    call _scanf
    add esp, 8
    cmp eax, 1
    jne _rt_bad_input
    movsd xmm0, [_rt_dtmp]
    ret

_rt_read_word:
    push ebx
    push 256
    call _rt_alloc
    add esp, 4
    mov ebx, eax
    push ebx
    push dword _rt_fmt_word
    call _scanf
    add esp, 8
    mov eax, ebx
    pop ebx
    ret

_rt_read_line:
    push ebx
    push esi
    push 1024
    call _rt_alloc
    add esp, 4
    mov esi, eax
    xor ebx, ebx
.loop:
    call _getchar
    cmp eax, -1
    je .done
    cmp eax, 10
    je .done
    cmp eax, 13
    je .loop
    cmp ebx, 1023
    jge .loop
    mov [esi + ebx], al
    inc ebx
    jmp .loop
.done:
    mov eax, esi
    pop esi
    pop ebx
    ret

; Math
_rt_pow:                        ; (double, double) -> double en xmm0
    push ebp
    mov ebp, esp
    push dword [ebp + 20]
    push dword [ebp + 16]
    push dword [ebp + 12]
    push dword [ebp + 8]
    call _pow
    add esp, 16
    fstp qword [_rt_dtmp]
    movsd xmm0, [_rt_dtmp]
    leave
    ret

_rt_fmod:
    push ebp
    mov ebp, esp
    push dword [ebp + 20]
    push dword [ebp + 16]
    push dword [ebp + 12]
    push dword [ebp + 8]
    call _fmod
    add esp, 16
    fstp qword [_rt_dtmp]
    movsd xmm0, [_rt_dtmp]
    leave
    ret

_rt_math1:                      ; (función de C, double) -> double en xmm0
    push ebp
    mov ebp, esp
    push dword [ebp + 16]
    push dword [ebp + 12]
    call [ebp + 8]
    add esp, 8
    fstp qword [_rt_dtmp]
    movsd xmm0, [_rt_dtmp]
    leave
    ret

_rt_random:                     ; () -> double en [0, 1)
    call _rand
    and eax, 0x7FFF
    cvtsi2sd xmm0, eax
    divsd xmm0, [_rt_d_randmax]
    ret

_rt_parse_double:               ; (cadena) -> double en xmm0
    push ebp
    mov ebp, esp
    push 0
    push dword [ebp + 8]
    call _strtod
    add esp, 8
    fstp qword [_rt_dtmp]
    movsd xmm0, [_rt_dtmp]
    leave
    ret
'''
