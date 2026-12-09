# -*- mode: python ; coding: utf-8 -*-
# Genera dist/api.exe (demo SQLite): pyinstaller --clean api.spec
from PyInstaller.utils.hooks import collect_submodules

hiddenimports = (
    collect_submodules("uvicorn")          # uvicorn carga loops/protocolos de forma dinámica
    + collect_submodules("passlib.handlers")  # passlib carga el handler bcrypt de forma dinámica
    + ["bcrypt", "pymysql"]
)

a = Analysis(
    ['run_api.py'],
    pathex=['.'],
    binaries=[],
    # BD de demo empaquetada; se copia junto al .exe en el primer arranque
    datas=[('sqlite/akralab_demo.sqlite', 'sqlite')],
    hiddenimports=hiddenimports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=['nicegui', 'reportlab', 'pyodbc', 'tkinter'],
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
    name='api',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    upx_exclude=[],
    runtime_tmpdir=None,
    console=True,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
)
