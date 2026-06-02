import subprocess
import sys
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parents[1]

cmd = [
    sys.executable, "-m", "PyInstaller",
    "--noconfirm",
    "--onefile",
    "--windowed",          # 터미널 창 숨김
    "--manifest", str(BASE_DIR / "high_dpi.manifest"),
    "--name", "PDF_to_Text",
    "--hidden-import", "easyocr",
    "--hidden-import", "PIL",
    "--hidden-import", "numpy",
    "--hidden-import", "fitz",
    "--collect-data", "easyocr",
    "pdf_to_text.py",
]

subprocess.run(cmd, check=True)
