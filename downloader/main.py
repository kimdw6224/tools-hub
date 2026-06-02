import sys
from pathlib import Path

TOOLS_ROOT = Path(__file__).resolve().parents[1]
if str(TOOLS_ROOT) not in sys.path:
    sys.path.insert(0, str(TOOLS_ROOT))

from dpi_awareness import enable_high_dpi_awareness
from app import App

if __name__ == "__main__":
    enable_high_dpi_awareness()
    app = App()
    app.mainloop()
