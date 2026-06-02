# -*- mode: python ; coding: utf-8 -*-
import os
from PyInstaller.utils.hooks import collect_data_files


base_dir = os.path.abspath(SPECPATH)
site_packages = os.path.normpath(os.path.join(os.path.dirname(os.__file__), "..", "Lib", "site-packages"))

datas = []
datas += collect_data_files("customtkinter")
datas += collect_data_files("easyocr")
datas += collect_data_files("tkinterdnd2")

whisper_assets = os.path.join(site_packages, "whisper", "assets")
if os.path.isdir(whisper_assets):
    datas.append((whisper_assets, os.path.join("whisper", "assets")))


a = Analysis(
    ["integrated_app.py"],
    pathex=[
        base_dir,
        os.path.join(base_dir, "downloader"),
        os.path.join(base_dir, "ptt"),
        os.path.join(base_dir, "lecture-transcriber"),
        os.path.join(base_dir, "recorder"),
        os.path.join(base_dir, "image-ocr"),
    ],
    binaries=[],
    datas=datas,
    hiddenimports=[
        "app",
        "downloader",
        "widgets",
        "widgets.url_input",
        "widgets.format_options",
        "widgets.download_controls",
        "widgets.queue_display",
        "pdf_to_text",
        "gui",
        "recorder",
        "image_ocr",
        "tkinterdnd2",
        "tkinterdnd2.TkinterDnD",
        "customtkinter",
        "yt_dlp",
        "fitz",
        "easyocr",
        "PIL",
        "numpy",
        "torch",
        "whisper",
        "whisper.audio",
        "whisper.model",
        "whisper.transcribe",
        "whisper.tokenizer",
        "whisper.utils",
        "soundcard",
        "soundfile",
        "scipy",
    ],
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
    [],
    exclude_binaries=True,
    name="통합도구",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    console=False,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    manifest=os.path.join(base_dir, "high_dpi.manifest"),
)

coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=False,
    name="통합도구",
)
