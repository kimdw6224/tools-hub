# -*- mode: python ; coding: utf-8 -*-
import os
from PyInstaller.utils.hooks import collect_data_files

base_dir = os.path.abspath(os.path.join(SPECPATH, ".."))


datas = collect_data_files("easyocr")

a = Analysis(
    ["image_ocr.py"],
    pathex=[],
    binaries=[],
    datas=datas,
    hiddenimports=["easyocr", "PIL", "numpy", "torch"],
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
    name="Image_OCR",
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
    manifest=os.path.join(base_dir, "high_dpi.manifest"),
)
