# -*- mode: python ; coding: utf-8 -*-
# Genera dist/Akralab/ (API + web + web móvil, demo SQLite): pyinstaller --clean --noconfirm akralab.spec
# Se distribuye la carpeta completa (comprimida en .zip); el ejecutable es dist/Akralab/Akralab.exe
from PyInstaller.utils.hooks import collect_all, collect_data_files, collect_submodules

datas = [
    ('sqlite/akralab_demo.sqlite', 'sqlite'),   # BD de demo; se copia junto al .exe en el primer arranque
    ('web/assets', 'web/assets'),
    ('web/app01.ico', 'web'),
    ('web/config.ini', 'web'),
]
binaries = []
hiddenimports = (
    collect_submodules('uvicorn')
    + collect_submodules('passlib.handlers')
    + collect_submodules('api')
    + collect_submodules('web')
    + collect_submodules('web_movil')
    + ['bcrypt', 'pymysql', 'run_api']
)

# NiceGUI necesita sus ficheros estáticos (JS, CSS, plantillas)
for paquete in ('nicegui',):
    d, b, h = collect_all(paquete)
    datas += d
    binaries += b
    hiddenimports += h
datas += collect_data_files('reportlab')   # fuentes para los PDF de partes

a = Analysis(
    ['akralab.py'],
    pathex=['.'],
    binaries=binaries,
    datas=datas,
    hiddenimports=hiddenimports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=['pyodbc', 'tkinter', 'pywebview', 'webview'],
    noarchive=False,
    optimize=0,
)
pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name='Akralab',
    icon='web/app01.ico',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    console=True,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
)
coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=False,
    name='Akralab',
)
