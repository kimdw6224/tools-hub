# -*- mode: python ; coding: utf-8 -*-
import os
import sys

base_dir = os.path.abspath(os.path.join(SPECPATH, ".."))
site_packages = os.path.join(
    os.path.dirname(os.__file__), '..', 'Lib', 'site-packages'
)
# Resolve to absolute
site_packages = os.path.normpath(
    os.path.join(sys.prefix, 'Lib', 'site-packages')
)

a = Analysis(
    ['gui.py'],
    pathex=[],
    binaries=[],
    datas=[
        # whisper assets (mel filters, tokenizer)
        (os.path.join(site_packages, 'whisper', 'assets'), os.path.join('whisper', 'assets')),
        # tkinterdnd2 native tkdnd library
        (os.path.join(site_packages, 'tkinterdnd2', 'tkdnd'), os.path.join('tkinterdnd2', 'tkdnd')),
        (os.path.join(site_packages, 'tkinterdnd2', 'TkinterDnD.py'), 'tkinterdnd2'),
        (os.path.join(site_packages, 'tkinterdnd2', '__init__.py'), 'tkinterdnd2'),
    ],
    hiddenimports=[
        'tkinterdnd2',
        'tkinterdnd2.TkinterDnD',
        'whisper',
        'whisper.audio',
        'whisper.model',
        'whisper.transcribe',
        'whisper.tokenizer',
        'whisper.utils',
        'torch',
        'torch.cuda',
    ],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[],
    noarchive=False,
)

pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name='강의녹음변환기',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    console=False,          # 터미널 창 안 뜨게
    icon=None,
    manifest=os.path.join(base_dir, 'high_dpi.manifest'),
)

coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=False,
    name='강의녹음변환기',
)
