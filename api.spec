# -*- mode: python ; coding: utf-8 -*-
# Compilar con:  pyinstaller --clean api.spec
# Junto al dist/api.exe deben ir: .env (opcional) y sqlite/akralab_demo.sqlite (demo)
from PyInstaller.utils.hooks import collect_submodules

hiddenimports = (
    # passlib carga sus handlers (bcrypt) dinámicamente: PyInstaller no los detecta
    collect_submodules("passlib.handlers")
    + ["bcrypt"]
    # uvicorn elige loops/protocolos/lifespan por nombre en tiempo de ejecución
    + collect_submodules("uvicorn")
    # driver MySQL (prod = True en api/conexion.py); SQLAlchemy lo importa por nombre
    + collect_submodules("pymysql")
)

a = Analysis(
    ['run_api.py'],
    pathex=[],
    binaries=[],
    datas=[],
    hiddenimports=hiddenimports,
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
