import subprocess
import sys


subprocess.run(
    [sys.executable, "-m", "PyInstaller", "--noconfirm", "Tools_Hub.spec"],
    check=True,
)
