import subprocess
import sys

cmd = [
    sys.executable, "-m", "PyInstaller",
    "--noconfirm",
    "--onefile",
    "--windowed",          # 터미널 창 숨김
    "--name", "PDF_to_Text",
    "--hidden-import", "easyocr",
    "--hidden-import", "PIL",
    "--hidden-import", "numpy",
    "--hidden-import", "fitz",
    "--collect-data", "easyocr",
    "pdf_to_text.py",
]

subprocess.run(cmd, check=True)
