"""Interfaz gráfica del compilador de Java (Tkinter, sin dependencias externas).

Muestra el recorrido del código por las siete fases. Solo consume la API pública de
java_analyzer; no contiene lógica del compilador.

    python compilador_gui.py [Archivo.java]
"""
import glob
import os
import queue
import re
import subprocess
import sys
import threading
import tkinter as tk
from tkinter import filedialog, font as tkfont, messagebox, ttk

from java_analyzer import TokenType, analyze, build_exe
<<<<<<< HEAD
from java_analyzer.executable import find_linker, find_nasm
=======
from java_analyzer.executable import find_linker, find_nasm, tool_dirs
>>>>>>> ejecutables
from java_analyzer.nodes import Node
from java_analyzer.tokens import KEYWORDS

BASE = getattr(sys, '_MEIPASS', os.path.dirname(os.path.abspath(__file__)))

# Paleta: morados pastel
FONDO = '#F5EFFC'
PANEL = '#FFFCFF'
LAVANDA = '#E8DCF8'
LILA = '#D3C0F0'
MALVA = '#B79CE3'
ACENTO = '#8563BF'
TEXTO = '#3B2C5A'
TENUE = '#75658F'
ROSA = '#F6D3E6'
ROSA_FUERTE = '#A83A73'
CIRUELA = '#EBCDF3'
CIRUELA_FUERTE = '#87419B'

# estado -> (fondo, color del símbolo, símbolo)
ESTADOS = {
    'pendiente': (PANEL, TENUE, '○'),
    'ok': (LAVANDA, ACENTO, '✓'),
    'aviso': (CIRUELA, CIRUELA_FUERTE, '!'),
    'error': (ROSA, ROSA_FUERTE, '✕'),
    'omitida': ('#EFEAF4', TENUE, '–'),
}

FASES = [
    ('Léxico', 'Separa el código en tokens: palabras reservadas, identificadores, literales y símbolos.'),
    ('Sintáctico', 'Comprueba la gramática y construye el árbol sintáctico (AST).'),
    ('Semántico', 'Revisa tipos, ámbitos y declaraciones, y llena la tabla de símbolos.'),
    ('Intermedio', 'Traduce el AST a código de tres direcciones, cuádruplos y triplos.'),
    ('Optimización', 'Simplifica el código intermedio sin cambiar lo que hace el programa.'),
    ('Ensamblador', 'Convierte el código optimizado en ensamblador x86 de 32 bits (NASM).'),
    ('Ejecutable', 'Ensambla y enlaza el .asm para obtener un .exe de Windows.'),
]

RESALTADO = re.compile(
    r'(?P<comentario>//[^\n]*|/\*.*?(?:\*/|\Z))'
    r'|(?P<cadena>""".*?(?:"""|\Z)|"(?:\\.|[^"\\\n])*"?|\'(?:\\.|[^\'\\\n])*\'?)'
    r'|(?P<numero>\b\d[\w.]*)'
    r'|(?P<palabra>\b(?:' + '|'.join(sorted(KEYWORDS | {'true', 'false', 'null', 'var'})) + r')\b)',
    re.S)


def plural(n, singular, varios=None):
    return f'{n} {singular if n == 1 else varios or singular + "s"}'


def texto_nodo(node):
    """Resumen de un nodo del AST: su tipo y sus campos simples."""
    partes = []
    for campo, valor in node.fields().items():
        if isinstance(valor, list):
            if valor and not any(isinstance(v, Node) for v in valor):
                partes.append(f'{campo}=' + ' '.join(map(str, valor)))
        elif valor is True:
            partes.append(campo)
        elif isinstance(valor, Node) or valor is None or valor is False or valor == '':
            continue
        elif campo in ('name', 'op', 'value'):
            partes.append(str(valor))
        elif valor != 0:
            partes.append(f'{campo.rstrip("_")}={valor}')
    return node.kind + ('   ' + '  '.join(partes) if partes else '')


class Barra(ttk.Scrollbar):
    """Barra de desplazamiento que se oculta cuando todo el contenido cabe."""

    def set(self, primero, ultimo):
        if float(primero) <= 0 and float(ultimo) >= 1:
            self.grid_remove()
        else:
            self.grid()
        super().set(primero, ultimo)


class Tabla(ttk.Frame):
    """Treeview con barras de desplazamiento. `al_elegir(linea, columna)` ubica la fila en el editor."""

    def __init__(self, padre, columnas, al_elegir=None, arbol=False, alto=6):
        super().__init__(padre)
        self.posiciones = {}
        self.al_elegir = al_elegir
        self.tv = ttk.Treeview(self, columns=[c[0] for c in columnas], height=alto, selectmode='browse',
                               show='tree headings' if arbol else 'headings')
        escala = self.winfo_fpixels('1i') / 96
        for nombre, ancho, estira in columnas:
            self.tv.heading(nombre, text=nombre, anchor='w')
            self.tv.column(nombre, width=int(ancho * escala), minwidth=int(36 * escala),
                           stretch=estira, anchor='w')
        if arbol:
            self.tv.heading('#0', text='Nodo', anchor='w')
            self.tv.column('#0', width=int(380 * escala), stretch=True)
        sy = ttk.Scrollbar(self, orient='vertical', command=self.tv.yview)
        sx = Barra(self, orient='horizontal', command=self.tv.xview)
        self.tv.configure(yscrollcommand=sy.set, xscrollcommand=sx.set)
        self.rowconfigure(0, weight=1)
        self.columnconfigure(0, weight=1)
        self.tv.grid(row=0, column=0, sticky='nsew')
        sy.grid(row=0, column=1, sticky='ns')
        sx.grid(row=1, column=0, sticky='ew')
        self.tv.tag_configure('par', background='#F9F4FE')
        self.tv.tag_configure('error', foreground=ROSA_FUERTE)
        self.tv.tag_configure('advertencia', foreground=CIRUELA_FUERTE)
        self.tv.bind('<<TreeviewSelect>>', self._elegir)

    def _elegir(self, _evento):
        sel = self.tv.selection()
        if sel and self.al_elegir and self.posiciones.get(sel[0], (0, 0))[0]:
            self.al_elegir(*self.posiciones[sel[0]])

    def limpiar(self):
        self.tv.delete(*self.tv.get_children())
        self.posiciones.clear()

    def llenar(self, filas):
        """filas: (valores, linea, columna[, etiqueta])"""
        self.limpiar()
        for i, (valores, linea, columna, *etiqueta) in enumerate(filas):
            tags = (['par'] if i % 2 else []) + etiqueta
            iid = self.tv.insert('', 'end', values=['' if v is None else str(v) for v in valores], tags=tags)
            self.posiciones[iid] = (linea, columna)


class Codigo(ttk.Frame):
    """Texto monoespaciado de solo lectura."""

    def __init__(self, padre, fuente, titulo=None):
        super().__init__(padre)
        self.rowconfigure(1, weight=1)
        self.columnconfigure(0, weight=1)
        self.titulo = ttk.Label(self, text=titulo or '', style='Sub.TLabel')
        if titulo:
            self.titulo.grid(row=0, column=0, sticky='w', pady=(0, 4))
        self.t = tk.Text(self, wrap='none', font=fuente, bg=PANEL, fg=TEXTO, relief='flat', padx=10, pady=8,
                         selectbackground=LILA, selectforeground=TEXTO, width=10, height=5, state='disabled',
                         highlightthickness=1, highlightbackground=LILA, highlightcolor=MALVA)
        sy = ttk.Scrollbar(self, orient='vertical', command=self.t.yview)
        sx = Barra(self, orient='horizontal', command=self.t.xview)
        self.t.configure(yscrollcommand=sy.set, xscrollcommand=sx.set)
        self.t.grid(row=1, column=0, sticky='nsew')
        sy.grid(row=1, column=1, sticky='ns')
        sx.grid(row=2, column=0, sticky='ew')
        self.t.tag_configure('etiqueta', foreground=ACENTO)
        self.t.tag_configure('comentario', foreground=TENUE)

    def poner(self, texto):
        self.t.configure(state='normal')
        self.t.delete('1.0', 'end')
        for linea in texto.split('\n'):
            limpia = linea.strip()
            if limpia.startswith(';'):
                tag = 'comentario'
            elif limpia.endswith(':') or limpia.startswith(('func ', 'endfunc ')):
                tag = 'etiqueta'
            else:
                tag = ''
            self.t.insert('end', linea + '\n', tag)
        self.t.configure(state='disabled')


class App:
    def __init__(self, raiz, ruta=None):
        self.raiz = raiz
        self.escala = raiz.winfo_fpixels('1i') / 96
        self.ruta = None
        self.sin_guardar = False
        self.resultado = None
        self.desactualizado = True
        self.exe = None
        self.construyendo = False
        self.fase = 0
        self.estados = [('pendiente', '')] * len(FASES)
        self.tareas = []
        self.tarea_resaltado = None
        self.cola = queue.Queue()

        raiz.configure(bg=FONDO)
        ancho = min(self.px(1320), raiz.winfo_screenwidth() - 40)
        alto = min(self.px(800), raiz.winfo_screenheight() - 100)
        raiz.geometry(f'{ancho}x{alto}+20+20')
        raiz.minsize(min(self.px(940), ancho), min(self.px(580), alto))
        try:
            raiz.iconbitmap(os.path.join(BASE, 'recursos', 'icono.ico'))
        except tk.TclError:
            pass

        self.mono = tkfont.Font(family='Consolas', size=11)
        self.mono_chica = tkfont.Font(family='Consolas', size=10)
        self.estilos()
        self.construir()
        raiz.protocol('WM_DELETE_WINDOW', self.salir)
        for tecla, accion in (('<F5>', self.compilar), ('<Control-s>', self.guardar), ('<Control-o>', self.abrir)):
            # También en el editor, para sustituir los atajos propios de Text (Ctrl+O inserta una línea).
            for destino in (raiz, self.editor):
                destino.bind(tecla, lambda _e, a=accion: (a(), 'break')[1])

        ejemplos = self.ejemplos()
        if ruta:
            self.cargar(ruta)
        elif ejemplos:
            inicial = next((e for e in ejemplos if e.endswith('Optimizacion.java')), ejemplos[0])
            self.cargar(inicial, ejemplo=True)

    def px(self, n):
        return int(n * self.escala)

    @staticmethod
    def ejemplos():
        return sorted(glob.glob(os.path.join(BASE, 'ejemplos', '*.java')))

    # ------------------------------------------------------------------ construcción

    def estilos(self):
        s = ttk.Style(self.raiz)
        s.theme_use('clam')
        s.configure('.', background=FONDO, foreground=TEXTO, font=('Segoe UI', 10), bordercolor=LILA,
                    lightcolor=LILA, darkcolor=LILA, troughcolor=FONDO, focuscolor=MALVA)
        s.configure('Titulo.TLabel', font=('Segoe UI Semibold', 17))
        s.configure('Fase.TLabel', font=('Segoe UI Semibold', 13))
        s.configure('Sub.TLabel', foreground=TENUE)
        s.configure('TButton', background=LAVANDA, padding=(12, 6), relief='flat')
        s.map('TButton', background=[('disabled', '#EFEAF4'), ('active', LILA)],
              foreground=[('disabled', '#A397B5')])
        s.configure('TMenubutton', background=LAVANDA, padding=(12, 6), relief='flat', arrowcolor=ACENTO)
        s.map('TMenubutton', background=[('active', LILA)])
        s.configure('Principal.TButton', background=ACENTO, foreground='white', font=('Segoe UI Semibold', 10))
<<<<<<< HEAD
        s.map('Principal.TButton', background=[('active', '#73519F')])
=======
        s.map('Principal.TButton', background=[('disabled', '#EFEAF4'), ('active', '#73519F')])
>>>>>>> ejecutables
        s.configure('Treeview', background=PANEL, fieldbackground=PANEL, foreground=TEXTO,
                    rowheight=self.px(25), borderwidth=0)
        s.map('Treeview', background=[('selected', LILA)], foreground=[('selected', TEXTO)])
        s.configure('Treeview.Heading', background=LAVANDA, foreground=TEXTO, relief='flat', padding=(6, 5),
                    font=('Segoe UI Semibold', 9))
        s.map('Treeview.Heading', background=[('active', LILA)])
        s.configure('TNotebook', background=FONDO, borderwidth=0)
        s.configure('TNotebook.Tab', background=FONDO, foreground=TENUE, padding=(12, 5))
        s.map('TNotebook.Tab', background=[('selected', LAVANDA)], foreground=[('selected', TEXTO)])
        s.configure('Sash', sashthickness=8)
        for orient in ('Vertical', 'Horizontal'):
            s.configure(f'{orient}.TScrollbar', background=LILA, troughcolor=FONDO, arrowcolor=ACENTO,
                        bordercolor=FONDO, relief='flat')
            s.map(f'{orient}.TScrollbar', background=[('disabled', FONDO), ('active', MALVA)])

    def construir(self):
        r = self.raiz
        barra = ttk.Frame(r, padding=(16, 12, 16, 4))
        barra.pack(fill='x')
        ttk.Label(barra, text='Compilador de Java', style='Titulo.TLabel').pack(side='left', padx=(0, 18))
        ttk.Button(barra, text='Abrir', command=self.abrir).pack(side='left', padx=3)
        ttk.Button(barra, text='Guardar', command=self.guardar).pack(side='left', padx=3)
        boton = ttk.Menubutton(barra, text='Ejemplos')
        menu = tk.Menu(boton, tearoff=False, bg=PANEL, fg=TEXTO, activebackground=LILA,
                       activeforeground=TEXTO, relief='flat')
        for e in self.ejemplos():
            menu.add_command(label=os.path.basename(e), command=lambda p=e: self.cargar(p, ejemplo=True))
        boton['menu'] = menu
        boton.pack(side='left', padx=3)
        ttk.Button(barra, text='Compilar  (F5)', style='Principal.TButton',
                   command=self.compilar).pack(side='right', padx=(3, 0))

        self.tuberia = tk.Canvas(r, bg=FONDO, height=self.px(92), highlightthickness=0)
        self.tuberia.pack(fill='x', padx=16, pady=(6, 4))
        self.tuberia.bind('<Configure>', lambda _e: self.dibujar_tuberia())

        self.estado = tk.StringVar(r)
        ttk.Label(r, textvariable=self.estado, style='Sub.TLabel',
                  padding=(16, 2, 16, 8)).pack(side='bottom', fill='x')

        vertical = ttk.PanedWindow(r, orient='vertical')
        vertical.pack(fill='both', expand=True, padx=16)
        horizontal = ttk.PanedWindow(vertical, orient='horizontal')
        vertical.add(horizontal, weight=1)
        horizontal.add(self.panel_editor(horizontal), weight=2)
        horizontal.add(self.panel_fases(horizontal), weight=3)

        inferior = ttk.Frame(vertical, padding=(0, 6, 0, 0))
        self.titulo_diag = ttk.Label(inferior, text='Errores y advertencias', style='Sub.TLabel')
        self.titulo_diag.pack(anchor='w', pady=(0, 4))
        self.tabla_diag = Tabla(inferior, [('Línea', 60, False), ('Fase', 95, False), ('Tipo', 100, False),
                                           ('Mensaje', 660, True), ('Sugerencia', 170, False)],
                                self.ir_a, alto=4)
        self.tabla_diag.pack(fill='both', expand=True)
        vertical.add(inferior, weight=0)

    def panel_editor(self, padre):
        f = ttk.Frame(padre, padding=(0, 4, 6, 0))
        f.rowconfigure(1, weight=1)
        f.columnconfigure(1, weight=1)
        self.nombre = ttk.Label(f, text='SinTitulo.java', style='Fase.TLabel')
        self.nombre.grid(row=0, column=0, columnspan=3, sticky='w', pady=(0, 6))
        self.numeros = tk.Canvas(f, width=self.px(46), height=10, bg=LAVANDA, highlightthickness=0)
        self.numeros.grid(row=1, column=0, sticky='ns')
        e = self.editor = tk.Text(f, wrap='none', undo=True, font=self.mono, bg=PANEL, fg=TEXTO, relief='flat',
                                  insertbackground=ACENTO, selectbackground=LILA, selectforeground=TEXTO,
                                  padx=8, pady=6, width=30, height=8, highlightthickness=0,
                                  tabs=self.mono.measure('    '))
        e.grid(row=1, column=1, sticky='nsew')
        sy = ttk.Scrollbar(f, orient='vertical', command=e.yview)
        sx = Barra(f, orient='horizontal', command=e.xview)
        sy.grid(row=1, column=2, sticky='ns')
        sx.grid(row=2, column=1, sticky='ew')

        def desplazar(a, b):
            sy.set(a, b)
            self.dibujar_numeros()
        e.configure(yscrollcommand=desplazar, xscrollcommand=sx.set)
        e.tag_configure('actual', background=LAVANDA)
        e.tag_configure('comentario', foreground=TENUE)
        e.tag_configure('cadena', foreground='#A04A86')
        e.tag_configure('numero', foreground='#5B62B5')
        e.tag_configure('palabra', foreground='#7440B8')
        e.tag_configure('advertencia', underline=True, underlinefg=CIRUELA_FUERTE)
        e.tag_configure('error', background=ROSA, underline=True, underlinefg=ROSA_FUERTE)
        e.tag_raise('sel')
        e.bind('<<Modified>>', self.modificado)
        e.bind('<Configure>', lambda _e: self.dibujar_numeros())
        e.bind('<Tab>', lambda _e: (e.insert('insert', '    '), 'break')[1])
        return f

    def panel_fases(self, padre):
        f = ttk.Frame(padre, padding=(6, 4, 0, 0))
        self.titulo_fase = ttk.Label(f, style='Fase.TLabel')
        self.titulo_fase.pack(anchor='w')
        self.desc_fase = ttk.Label(f, style='Sub.TLabel')
        self.desc_fase.pack(anchor='w', pady=(0, 6))
        cuerpo = ttk.Frame(f)
        cuerpo.pack(fill='both', expand=True)
        cuerpo.rowconfigure(0, weight=1)
        cuerpo.columnconfigure(0, weight=1)
        self.vistas = [ttk.Frame(cuerpo) for _ in FASES]
        for v in self.vistas:
            v.grid(row=0, column=0, sticky='nsew')
        lex, sin, sem, ci, opt, asm, exe = self.vistas

        self.tabla_tokens = Tabla(lex, [('#', 50, False), ('Lexema', 190, True), ('Tipo de token', 190, True),
                                        ('Línea', 60, False), ('Columna', 75, False)], self.ir_a)
        self.tabla_tokens.pack(fill='both', expand=True)

        fila = ttk.Frame(sin)
        fila.pack(fill='x', pady=(0, 6))
        ttk.Button(fila, text='Expandir todo', command=lambda: self.abrir_arbol(True)).pack(side='left')
        ttk.Button(fila, text='Contraer', command=lambda: self.abrir_arbol(False)).pack(side='left', padx=6)
        self.arbol = Tabla(sin, [('Línea', 60, False)], self.ir_a, arbol=True)
        self.arbol.pack(fill='both', expand=True)

        self.tabla_simbolos = Tabla(sem, [('Nombre', 120, True), ('Categoría', 120, True), ('Tipo', 160, True),
                                          ('Ámbito', 160, True), ('Línea', 60, False)], self.ir_a)
        self.tabla_simbolos.pack(fill='both', expand=True)

        cuaderno = ttk.Notebook(ci)
        cuaderno.pack(fill='both', expand=True)
        self.texto_ci = Codigo(cuaderno, self.mono_chica)
        self.tabla_cuad = Tabla(cuaderno, [('#', 50, False), ('op', 80, False), ('arg1', 170, True),
                                           ('arg2', 110, True), ('resultado', 100, True), ('tipo', 80, False)],
                                self.ir_a)
        self.tabla_trip = Tabla(cuaderno, [('#', 50, False), ('op', 90, False), ('arg1', 220, True),
                                           ('arg2', 180, True)])
        for vista, titulo in ((self.texto_ci, 'Tres direcciones'), (self.tabla_cuad, 'Cuádruplos'),
                              (self.tabla_trip, 'Triplos')):
            cuaderno.add(vista, text=titulo)

        opt.rowconfigure(0, weight=1)
        opt.columnconfigure((0, 1), weight=1, uniform='opt')
        self.texto_antes = Codigo(opt, self.mono_chica, 'Antes')
        self.texto_antes.grid(row=0, column=0, sticky='nsew', padx=(0, 6))
        self.texto_despues = Codigo(opt, self.mono_chica, 'Después')
        self.texto_despues.grid(row=0, column=1, sticky='nsew')
        self.tabla_opt = Tabla(opt, [('Optimización aplicada', 320, True), ('Veces', 80, False)], alto=4)
        self.tabla_opt.grid(row=1, column=0, columnspan=2, sticky='nsew', pady=(8, 0))

        fila = ttk.Frame(asm)
        fila.pack(fill='x', pady=(0, 6))
        self.boton_asm = ttk.Button(fila, text='Guardar .asm', command=self.guardar_asm, state='disabled')
        self.boton_asm.pack(side='left')
        self.aviso_asm = tk.Label(asm, bg=CIRUELA, fg=TEXTO, justify='left', anchor='w', padx=10, pady=8,
                                  font=('Segoe UI', 10))
        self.aviso_asm.bind('<Configure>', lambda e: self.aviso_asm.configure(wraplength=max(e.width - 24, 100)))
        self.texto_asm = Codigo(asm, self.mono_chica)
        self.texto_asm.pack(fill='both', expand=True)

        fila = ttk.Frame(exe)
        fila.pack(fill='x', pady=(0, 6))
<<<<<<< HEAD
        self.boton_exe = ttk.Button(fila, text='Generar .exe', command=self.generar_exe, state='disabled')
=======
        self.boton_exe = ttk.Button(fila, text='Generar ejecutable (.exe)…', style='Principal.TButton',
                                    command=self.generar_exe, state='disabled')
>>>>>>> ejecutables
        self.boton_exe.pack(side='left')
        self.boton_correr = ttk.Button(fila, text='Ejecutar en consola', command=self.ejecutar, state='disabled')
        self.boton_correr.pack(side='left', padx=6)
        self.texto_exe = Codigo(exe, self.mono_chica)
        self.texto_exe.t.configure(wrap='word')
        self.texto_exe.pack(fill='both', expand=True)
        self.mostrar_fase(0)
        return f

    # ------------------------------------------------------------------ fases

    def dibujar_tuberia(self):
        c = self.tuberia
        c.delete('all')
        n, hueco = len(FASES), self.px(22)
        ancho = (c.winfo_width() - hueco * (n - 1) - 4) / n
        y0, y1 = self.px(4), self.px(86)
        if ancho < 20:
            return
        for i, (nombre, _desc) in enumerate(FASES):
            estado, detalle = self.estados[i]
            fondo, color, simbolo = ESTADOS[estado]
            x0 = 2 + i * (ancho + hueco)
            x1, medio, tag = x0 + ancho, x0 + ancho / 2, f'fase{i}'
            activa = i == self.fase
            self.rectangulo(x0, y0, x1, y1, self.px(12), fill=fondo, outline=ACENTO if activa else LILA,
                            width=self.px(3) if activa else 1, tags=tag)
            c.create_text(medio, self.px(22), text=simbolo, fill=color, tags=tag,
                          font=('Segoe UI Symbol', 12, 'bold'))
            c.create_text(medio, self.px(45), text=nombre, fill=TEXTO, tags=tag, font=('Segoe UI Semibold', 10))
            c.create_text(medio, self.px(66), text=detalle, fill=TENUE if estado == 'ok' else color, tags=tag,
                          font=('Segoe UI', 9))
            if i < n - 1:
                ym = (y0 + y1) / 2
                c.create_line(x1 + self.px(4), ym, x1 + hueco - self.px(4), ym, arrow='last', width=self.px(2),
                              fill=ACENTO if estado in ('ok', 'aviso') else LILA)
            c.tag_bind(tag, '<Button-1>', lambda _e, k=i: self.mostrar_fase(k))
            c.tag_bind(tag, '<Enter>', lambda _e: c.configure(cursor='hand2'))
            c.tag_bind(tag, '<Leave>', lambda _e: c.configure(cursor=''))

    def rectangulo(self, x0, y0, x1, y1, r, **kw):
        puntos = [x0 + r, y0, x0 + r, y0, x1 - r, y0, x1 - r, y0, x1, y0,
                  x1, y0 + r, x1, y0 + r, x1, y1 - r, x1, y1 - r, x1, y1,
                  x1 - r, y1, x1 - r, y1, x0 + r, y1, x0 + r, y1, x0, y1,
                  x0, y1 - r, x0, y1 - r, x0, y0 + r, x0, y0 + r, x0, y0]
        return self.tuberia.create_polygon(puntos, smooth=True, **kw)

    def mostrar_fase(self, i):
        self.fase = i
        self.titulo_fase.configure(text=f'{i + 1}. {FASES[i][0]}')
        self.desc_fase.configure(text=FASES[i][1])
        self.vistas[i].tkraise()
        self.dibujar_tuberia()

    def poner_estado(self, i, estado, detalle):
        self.estados[i] = (estado, detalle)
        self.dibujar_tuberia()

    def cancelar_animacion(self):
        for t in self.tareas:
            self.raiz.after_cancel(t)
        self.tareas.clear()

    def compilar(self, animar=True):
        """Analiza el código del editor, llena las vistas y enciende las fases una por una."""
        if self.construyendo:
            return
        self.cancelar_animacion()
        try:
            r = analyze(self.editor.get('1.0', 'end-1c'))
        except Exception as e:  # un fallo interno no debe cerrar la ventana
            self.desactualizado = True
            self.estado.set('El compilador falló; los resultados mostrados no corresponden a este código.')
            messagebox.showerror('Error interno del compilador', f'{type(e).__name__}: {e}', parent=self.raiz)
            return
        self.resultado, self.exe, self.desactualizado = r, None, False
        self.llenar(r)
        finales = self.calcular_estados(r)
        con_error = next((i for i, (e, _d) in enumerate(finales) if e == 'error'), None)

        def terminar():
            self.tareas.clear()
            if con_error is not None:
                self.mostrar_fase(con_error)
            if self.desactualizado:
                return
<<<<<<< HEAD
            if r.ok:
=======
            if r.ok and r.assembly.ok:
                self.estado.set('Compilación terminada sin errores. En la fase Ejecutable puedes generar el .exe.')
            elif r.ok:
>>>>>>> ejecutables
                self.estado.set('Análisis terminado sin errores. Elige una fase para ver su resultado.')
            else:
                self.estado.set(f'Se encontraron {plural(len(r.errors), "error", "errores")}. '
                                'Selecciona uno en la lista para ubicarlo en el código.')
        if not animar:
            self.estados = finales
            self.dibujar_tuberia()
            terminar()
            return
        self.estado.set('Compilando…')
        self.estados = [('pendiente', '')] * len(FASES)
        self.dibujar_tuberia()
        for i, (estado, detalle) in enumerate(finales):
            self.tareas.append(self.raiz.after(
                160 * (i + 1), lambda i=i, e=estado, d=detalle: self.poner_estado(i, e, d)))
        self.tareas.append(self.raiz.after(160 * (len(FASES) + 1), terminar))

    def calcular_estados(self, r):
        resumen = r.summary()
        nodos = sum(1 for _ in self.recorrer(r.ast))
        detalles = {'léxico': plural(len(r.tokens) - 1, 'token'), 'sintáctico': plural(nodos, 'nodo'),
                    'semántico': plural(len(r.symbols), 'símbolo')}
        estados = []
        for fase, detalle in detalles.items():
            errores, avisos = resumen[fase]['errores'], resumen[fase]['advertencias']
            if errores:
                estados.append(('error', plural(errores, 'error', 'errores')))
            elif avisos:
                estados.append(('aviso', plural(avisos, 'advertencia')))
            else:
                estados.append(('ok', detalle))
        if r.intermediate is None:
            return estados + [('omitida', 'no se ejecutó')] * 4
        estados.append(('ok', plural(len(r.intermediate), 'cuádruplo')))
        estados.append(('ok', f'{r.optimized.original_size} → {len(r.optimized.quads)}'))
        if r.assembly.ok:
            estados.append(('ok', plural(r.assembly.instructions, 'instrucción', 'instrucciones')))
            estados.append(('pendiente', 'por generar'))
        else:
            estados.append(('aviso', 'soporte parcial' if r.assembly.errors else 'sin main'))
            estados.append(('omitida', 'no disponible'))
        return estados

    @staticmethod
    def recorrer(nodo):
        pila = [nodo] if nodo is not None else []
        while pila:
            n = pila.pop()
            yield n
            pila.extend(n.children())

    def llenar(self, r):
        self.tabla_tokens.llenar(
            ((i, t.value, t.type.value, t.line, t.column), t.line, t.column)
            for i, t in enumerate((t for t in r.tokens if t.type != TokenType.EOF), 1))
        self.arbol.limpiar()
        if r.ast is not None:
            self.insertar_nodo('', r.ast, '', 0)
        self.tabla_simbolos.llenar(((s.name, s.category, s.type, s.scope, s.line), s.line, s.column)
                                   for s in r.symbols)
        self.tabla_diag.llenar(((d.line, d.phase, d.severity, d.message, d.suggestion), d.line, d.column, d.severity)
                               for d in r.diagnostics)
        self.titulo_diag.configure(
            text=f'{plural(len(r.errors), "error", "errores")}, {plural(len(r.warnings), "advertencia")}')
        self.marcar_diagnosticos(r)
        self.aviso_asm.pack_forget()

        hay = r.intermediate is not None
<<<<<<< HEAD
=======
        motivo = 'No se puede generar el .exe: el programa tiene errores.\nCorrígelos y vuelve a compilar.'
>>>>>>> ejecutables
        if hay:
            ci, opt, asm = r.intermediate, r.optimized, r.assembly
            self.texto_ci.poner(ci.text())
            self.tabla_cuad.llenar(((q['index'], q['op'], q['arg1'], q['arg2'], q['result'], q['type']), q['line'], 1)
                                   for q in ci.quadruples())
            self.tabla_trip.llenar(((t['index'], t['op'], t['arg1'], t['arg2']), 0, 0) for t in ci.triples())
            self.texto_antes.poner(ci.text())
            self.texto_despues.poner(opt.text())
            self.texto_antes.titulo.configure(text=f'Antes: {plural(opt.original_size, "cuádruplo")}')
            self.texto_despues.titulo.configure(text=f'Después: {plural(len(opt.quads), "cuádruplo")}')
            filas = sorted(opt.report.items(), key=lambda kv: -kv[1])
            filas.append(('mirilla (sobre el ensamblador)', asm.peephole))
            self.tabla_opt.llenar((fila, 0, 0) for fila in filas)
            self.texto_asm.poner(asm.asm)
            if not asm.ok:
                motivos = asm.errors or ['El programa no tiene un método main.']
                extra = f'\n• … y {len(motivos) - 5} más' if len(motivos) > 5 else ''
<<<<<<< HEAD
                self.aviso_asm.configure(text='No se puede generar el .exe de este programa:\n• '
                                              + '\n• '.join(motivos[:5]) + extra)
=======
                motivo = 'No se puede generar el .exe de este programa:\n• ' + '\n• '.join(motivos[:5]) + extra
                self.aviso_asm.configure(text=motivo)
>>>>>>> ejecutables
                self.aviso_asm.pack(fill='x', pady=(0, 6), before=self.texto_asm)
        else:
            aviso = 'Esta fase no se ejecutó porque el programa tiene errores.\nCorrígelos y vuelve a compilar.'
            for c in (self.texto_ci, self.texto_antes, self.texto_despues, self.texto_asm):
                c.poner(aviso)
            self.texto_antes.titulo.configure(text='Antes')
            self.texto_despues.titulo.configure(text='Después')
            for t in (self.tabla_cuad, self.tabla_trip, self.tabla_opt):
                t.limpiar()
        puede = hay and r.assembly.ok
        self.boton_asm.configure(state='normal' if hay else 'disabled')
        self.boton_exe.configure(state='normal' if puede else 'disabled')
        self.boton_correr.configure(state='disabled')
<<<<<<< HEAD
        self.texto_exe.poner(self.texto_herramientas() if puede else
                             'No se puede generar el .exe de este programa.\nRevisa las fases anteriores.')
=======
        self.texto_exe.poner(self.texto_herramientas() if puede else motivo)
>>>>>>> ejecutables

    @staticmethod
    def texto_herramientas():
        nasm, cc = find_nasm(), find_linker()
        lineas = ['Herramientas necesarias', '',
                  f'  NASM:             {nasm or "no encontrado"}',
                  f'  MinGW (32 bits):  {cc or "no encontrado"}', '']
        if nasm and cc:
<<<<<<< HEAD
            lineas.append('Todo listo. Pulsa «Generar .exe».')
        else:
            lineas.append('Faltan herramientas externas para crear el .exe del programa Java. '
                          'Consulta ENSAMBLADOR.md para instalarlas. Las demás fases funcionan sin ellas.')
=======
            lineas.append('Todo listo. Pulsa «Generar ejecutable» y elige dónde guardarlo.')
        else:
            lineas += ['El programa sí se puede convertir en .exe, pero faltan herramientas externas.',
                       'Revisa que la carpeta «herramientas» esté completa y vuelve a pulsar '
                       '«Generar ejecutable». Se buscan en el PATH y en:', '']
            lineas += [f'  {d}' for d in tool_dirs()]
>>>>>>> ejecutables
        return '\n'.join(lineas)

    def insertar_nodo(self, padre, nodo, campo, nivel):
        texto = (f'{campo}: ' if campo else '') + texto_nodo(nodo)
        iid = self.arbol.tv.insert(padre, 'end', text=texto, values=(nodo.line or '',), open=nivel < 4)
        self.arbol.posiciones[iid] = (nodo.line, nodo.column)
        for nombre, valor in nodo.fields().items():
            for hijo in valor if isinstance(valor, list) else [valor]:
                if isinstance(hijo, Node):
                    self.insertar_nodo(iid, hijo, nombre.rstrip('_'), nivel + 1)

    def abrir_arbol(self, abierto):
        tv = self.arbol.tv
        raices = tv.get_children()
        pila = list(raices)
        while pila:
            iid = pila.pop()
            tv.item(iid, open=abierto or iid in raices)
            pila.extend(tv.get_children(iid))

    # ------------------------------------------------------------------ editor

    def marcar_diagnosticos(self, r):
        e = self.editor
        largos = {(t.line, t.column): len(t.value) for t in r.tokens if '\n' not in t.value}
        for tag in ('error', 'advertencia', 'actual'):
            e.tag_remove(tag, '1.0', 'end')
        for d in r.diagnostics:
            inicio = f'{d.line}.{max(d.column - 1, 0)}'
            largo = max(largos.get((d.line, d.column), 1), 1)
            e.tag_add(d.severity, inicio, f'{inicio}+{largo}c')
            e.tag_remove(d.severity, f'{d.line}.end')  # no pintar el salto de línea

    def ir_a(self, linea, columna):
        e = self.editor
        e.tag_remove('actual', '1.0', 'end')
        e.tag_add('actual', f'{linea}.0', f'{linea + 1}.0')
        pos = f'{linea}.{max(columna - 1, 0)}'
        e.mark_set('insert', pos)
        e.see(pos)

    def dibujar_numeros(self):
        c, e = self.numeros, self.editor
        c.delete('all')
        indice = e.index('@0,0')
        while True:
            info = e.dlineinfo(indice)
            if info is None:
                break
            c.create_text(self.px(38), info[1], anchor='ne', text=indice.split('.')[0], fill=TENUE, font=self.mono)
            siguiente = e.index(f'{indice}+1line linestart')
            if siguiente == indice:
                break
            indice = siguiente

    def modificado(self, _evento=None):
        if not self.editor.edit_modified():
            return
        self.editor.edit_modified(False)
        self.sin_guardar = True
        if not self.desactualizado:
            self.desactualizado = True
            self.estado.set('El código cambió: pulsa Compilar (F5) para actualizar las fases.')
        if self.tarea_resaltado:
            self.raiz.after_cancel(self.tarea_resaltado)
        self.tarea_resaltado = self.raiz.after(150, self.resaltar)
        self.raiz.after_idle(self.dibujar_numeros)

    def resaltar(self):
        self.tarea_resaltado = None
        e, texto = self.editor, self.editor.get('1.0', 'end-1c')
        for tag in ('comentario', 'cadena', 'numero', 'palabra'):
            e.tag_remove(tag, '1.0', 'end')
        linea, inicio_linea, previo = 1, 0, 0

        def indice(pos):
            nonlocal linea, inicio_linea, previo
            saltos = texto.count('\n', previo, pos)
            if saltos:
                linea += saltos
                inicio_linea = texto.rfind('\n', previo, pos) + 1
            previo = pos
            return f'{linea}.{pos - inicio_linea}'
        for m in RESALTADO.finditer(texto):
            inicio = indice(m.start())
            e.tag_add(m.lastgroup, inicio, indice(m.end()))

    # ------------------------------------------------------------------ archivos

    def confirmar_descarte(self):
        return not self.sin_guardar or messagebox.askyesno(
            'Cambios sin guardar', 'Hay cambios sin guardar en el código. ¿Quieres descartarlos?', parent=self.raiz)

    def cargar(self, ruta, ejemplo=False):
        if self.construyendo or not self.confirmar_descarte():
            return
        try:
            with open(ruta, encoding='utf-8-sig') as f:
                texto = f.read()
        except (OSError, UnicodeDecodeError) as e:
            messagebox.showerror('No se pudo abrir el archivo', f'{ruta}\n\n{e}', parent=self.raiz)
            return
        e = self.editor
        e.delete('1.0', 'end')
        e.insert('1.0', texto)
        e.edit_reset()
        e.mark_set('insert', '1.0')
        e.see('1.0')
        # <<Modified>> llega después; al bajar la bandera aquí, `modificado` lo ignora.
        e.edit_modified(False)
        # Los ejemplos van dentro del ejecutable: al guardar se pide una ruta nueva.
        self.ruta = None if ejemplo else ruta
        self.sin_guardar = False
        self.nombre.configure(text=os.path.basename(ruta))
        self.resaltar()
        self.compilar()

    def abrir(self):
        ruta = filedialog.askopenfilename(parent=self.raiz, filetypes=[('Código Java', '*.java'), ('Todos', '*.*')])
        if ruta:
            self.cargar(ruta)

    def escribir(self, ruta, texto):
        try:
            with open(ruta, 'w', encoding='utf-8') as f:
                f.write(texto)
        except OSError as e:
            messagebox.showerror('No se pudo guardar', str(e), parent=self.raiz)
            return False
        self.estado.set(f'Guardado en {ruta}')
        return True

    def guardar(self):
        ruta = self.ruta or filedialog.asksaveasfilename(
            parent=self.raiz, defaultextension='.java', initialfile=self.nombre.cget('text'),
            filetypes=[('Código Java', '*.java')])
        if ruta and self.escribir(ruta, self.editor.get('1.0', 'end-1c')):
            self.ruta, self.sin_guardar = ruta, False
            self.nombre.configure(text=os.path.basename(ruta))

    def nombre_base(self):
        return os.path.splitext(self.nombre.cget('text'))[0]

    def actualizado(self):
        """Las salidas deben corresponder al código que está en pantalla."""
        if self.desactualizado:
            self.compilar(animar=False)
        return not self.desactualizado and self.resultado.assembly is not None

    def guardar_asm(self):
        if not self.actualizado():
            return
        ruta = filedialog.asksaveasfilename(parent=self.raiz, defaultextension='.asm',
                                            initialfile=self.nombre_base() + '.asm',
                                            filetypes=[('Ensamblador', '*.asm')])
        if ruta:
            self.escribir(ruta, self.resultado.assembly.asm)

    # ------------------------------------------------------------------ ejecutable

    def generar_exe(self):
        if self.construyendo or not self.actualizado() or not self.resultado.assembly.ok:
            return
        if not (find_nasm() and find_linker()):
            self.poner_estado(6, 'aviso', 'faltan herramientas')
            self.texto_exe.poner(self.texto_herramientas())
            return
        ruta = filedialog.asksaveasfilename(parent=self.raiz, defaultextension='.exe',
                                            initialfile=self.nombre_base() + '.exe',
                                            filetypes=[('Ejecutable de Windows', '*.exe')])
        if not ruta:
            return
        self.cancelar_animacion()
        self.construyendo = True
        self.boton_exe.configure(state='disabled')
        self.poner_estado(6, 'pendiente', 'generando…')
        asm = self.resultado.assembly.asm

        def trabajo():
            try:
                self.cola.put(build_exe(asm, ruta))
            except Exception as e:
                self.cola.put(e)
        threading.Thread(target=trabajo, daemon=True).start()
        self.raiz.after(100, self.revisar_exe)

    def revisar_exe(self):
        try:
            b = self.cola.get_nowait()
        except queue.Empty:
            self.raiz.after(100, self.revisar_exe)
            return
        self.construyendo = False
        self.boton_exe.configure(state='normal')
        if isinstance(b, Exception):
            self.poner_estado(6, 'error', 'falló')
            self.texto_exe.poner(f'No se pudo generar el ejecutable:\n{b}')
            return
        lineas = [f'$ {c}' for c in b.commands] + b.messages
        if b.ok:
            self.exe = b.exe
            lineas += ['', f'Ejecutable generado: {b.exe}']
            self.boton_correr.configure(state='normal')
        self.poner_estado(6, 'ok' if b.ok else 'error', 'generado' if b.ok else 'falló')
        self.texto_exe.poner('\n'.join(lineas))

    def ejecutar(self):
        if self.exe and os.path.exists(self.exe):
            # /k deja abierta la consola para poder leer la salida del programa
            subprocess.Popen(f'cmd /k ""{self.exe}""', cwd=os.path.dirname(self.exe),
                             creationflags=getattr(subprocess, 'CREATE_NEW_CONSOLE', 0))

    def cerrar(self):
        self.cancelar_animacion()
        if self.tarea_resaltado:
            self.raiz.after_cancel(self.tarea_resaltado)
        self.raiz.destroy()

    def salir(self):
        if self.confirmar_descarte():
            self.cerrar()


def main():
    if sys.platform.startswith('win'):
        import ctypes
        try:
            ctypes.windll.shcore.SetProcessDpiAwareness(1)
        except (AttributeError, OSError):
            pass
    raiz = tk.Tk()
    raiz.title('Compilador de Java')
    App(raiz, sys.argv[1] if len(sys.argv) > 1 else None)
    raiz.mainloop()


if __name__ == '__main__':
    main()
