# -*- mode: python ; coding: utf-8 -*-
"""PyInstaller specification for packaging NovelBox into a standalone Windows EXE."""

from PyInstaller.utils.hooks import collect_data_files, collect_submodules

block_cipher = None

# Collect pure-Python OpenCC dictionary files so Simplified/Traditional conversion works in EXE
datas = []
try:
    datas += collect_data_files("opencc")
except Exception:
    pass

hiddenimports = [
    "lxml.etree",
    "lxml._elementpath",
    "bs4",
    "ebooklib",
    "ebooklib.epub",
    "opencc",
    "sqlite3",
]
try:
    hiddenimports += collect_submodules("ebooklib")
except Exception:
    pass

# Exclude heavy unused Qt modules to keep the Windows EXE compact
excludes = [
    "PySide6.QtWebEngine",
    "PySide6.QtWebEngineCore",
    "PySide6.QtWebEngineWidgets",
    "PySide6.Qt3DCore",
    "PySide6.Qt3DRender",
    "PySide6.QtQuick",
    "PySide6.QtQml",
    "PySide6.QtMultimedia",
    "PySide6.QtSql",
    "PySide6.QtCharts",
    "PySide6.QtPdf",
    "PySide6.QtPdfWidgets",
    "playwright",
    "pytest",
    "tkinter",
]

a = Analysis(
    ["main.py"],
    pathex=[],
    binaries=[],
    datas=datas,
    hiddenimports=hiddenimports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=excludes,
    win_no_prefer_redirects=False,
    win_private_assemblies=False,
    cipher=block_cipher,
    noarchive=False,
)

pyz = PYZ(a.pure, a.zipped_data, cipher=block_cipher)

exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.zipfiles,
    a.datas,
    [],
    name="NovelBox",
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
)
