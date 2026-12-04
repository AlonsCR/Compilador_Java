# -*- mode: python ; coding: utf-8 -*-


a = Analysis(
    ['compilador_gui.py'],
    pathex=['.'],
    binaries=[],
<<<<<<< HEAD
    datas=[('ejemplos', 'ejemplos'), ('recursos', 'recursos')],
=======
    datas=[('ejemplos', 'ejemplos'), ('recursos', 'recursos'), ('herramientas', 'herramientas')],
>>>>>>> ejecutables
    hiddenimports=[],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[],
    noarchive=False,
    optimize=0,
)
pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.datas,
    [],
    name='CompiladorJava',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    upx_exclude=[],
    runtime_tmpdir=None,
    console=False,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    icon='recursos/icono.ico',
)
