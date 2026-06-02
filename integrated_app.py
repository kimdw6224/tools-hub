import sys
import traceback
from pathlib import Path

from dpi_awareness import enable_high_dpi_awareness

enable_high_dpi_awareness()

import tkinter as tk
from tkinter import ttk

import customtkinter as ctk

try:
    from tkinterdnd2 import TkinterDnD
    ROOT_CLASS = TkinterDnD.Tk
except ImportError:
    ROOT_CLASS = tk.Tk


BASE_DIR = Path(__file__).resolve().parent
for subdir in ("downloader", "ptt", "lecture-transcriber", "recorder", "image-ocr"):
    path = BASE_DIR / subdir
    if path.exists():
        sys.path.insert(0, str(path))


class ToolsHub:
    def __init__(self, root):
        self.root = root
        self.root.title("통합 도구")
        self.root.geometry("1100x820")
        self.root.minsize(900, 680)

        ctk.set_appearance_mode("dark")
        ctk.set_default_color_theme("blue")

        self._loaded = {}
        self._apps = {}

        self._build_ui()
        self.root.after(100, self._load_current_tab)

    def _build_ui(self):
        style = ttk.Style(self.root)
        try:
            style.theme_use("clam")
        except tk.TclError:
            pass

        header = ttk.Frame(self.root)
        header.pack(fill="x", padx=12, pady=(10, 4))
        ttk.Label(header, text="통합 도구", font=("맑은 고딕", 16, "bold")).pack(side="left")
        ttk.Label(
            header,
            text="다운로더 · PDF 텍스트 변환 · 강의 녹음 변환 · 시스템 오디오 녹음 · 이미지 OCR",
            foreground="gray",
        ).pack(side="left", padx=(12, 0))

        self.notebook = ttk.Notebook(self.root)
        self.notebook.pack(fill="both", expand=True, padx=12, pady=(4, 12))

        self.tabs = {
            "downloader": self._create_tab("YouTube 다운로더"),
            "pdf": self._create_tab("PDF 텍스트 변환"),
            "lecture": self._create_tab("강의 녹음 변환"),
            "recorder": self._create_tab("시스템 오디오 녹음"),
            "image_ocr": self._create_tab("이미지 OCR"),
        }
        self.notebook.bind("<<NotebookTabChanged>>", lambda _event: self._load_current_tab())

    def _create_tab(self, title):
        tab = ttk.Frame(self.notebook)
        self.notebook.add(tab, text=title)
        ttk.Label(tab, text="도구를 불러오는 중입니다...", foreground="gray").pack(pady=24)
        return tab

    def _load_current_tab(self):
        selected = self.notebook.select()
        if not selected:
            return

        tab = self.root.nametowidget(selected)
        key = next((name for name, widget in self.tabs.items() if str(widget) == str(tab)), None)
        if key is None or self._loaded.get(key):
            return

        self._loaded[key] = True
        for child in tab.winfo_children():
            child.destroy()

        try:
            if key == "downloader":
                self._load_downloader(tab)
            elif key == "pdf":
                self._load_pdf_converter(tab)
            elif key == "lecture":
                self._load_lecture_transcriber(tab)
            elif key == "recorder":
                self._load_recorder(tab)
            elif key == "image_ocr":
                self._load_image_ocr(tab)
        except Exception as exc:
            self._show_load_error(tab, exc)

    def _load_downloader(self, tab):
        from app import DownloaderPanel

        panel = DownloaderPanel(tab)
        panel.pack(fill="both", expand=True, padx=8, pady=8)
        self._apps["downloader"] = panel

    def _load_pdf_converter(self, tab):
        import pdf_to_text

        app = pdf_to_text.PDFConverterApp(tab)
        self._apps["pdf"] = app

    def _load_lecture_transcriber(self, tab):
        from gui import TranscriberApp

        app = TranscriberApp(tab)
        self._apps["lecture"] = app

    def _load_recorder(self, tab):
        from recorder import RecorderApp

        app = RecorderApp(tab)
        self._apps["recorder"] = app

    def _load_image_ocr(self, tab):
        from image_ocr import ImageOCRApp

        app = ImageOCRApp(tab)
        self._apps["image_ocr"] = app

    def _show_load_error(self, tab, exc):
        frame = ttk.Frame(tab, padding=16)
        frame.pack(fill="both", expand=True)
        ttk.Label(frame, text="도구를 불러오지 못했습니다.", foreground="red").pack(anchor="w")
        ttk.Label(frame, text=str(exc), wraplength=900).pack(anchor="w", pady=(8, 0))

        details = tk.Text(frame, height=14, wrap="word")
        details.pack(fill="both", expand=True, pady=(12, 0))
        details.insert("1.0", traceback.format_exc())
        details.config(state="disabled")


def main():
    if "--smoke-test" in sys.argv:
        smoke_test()
        return

    root = ROOT_CLASS()
    ToolsHub(root)
    root.mainloop()


def smoke_test():
    root = ROOT_CLASS()
    root.withdraw()
    hub = ToolsHub(root)
    root.update()

    for key, tab in hub.tabs.items():
        hub.notebook.select(tab)
        root.update()
        hub._load_current_tab()
        root.update()
        if key not in hub._apps:
            raise RuntimeError(f"Failed to load tab: {key}")

    root.destroy()


if __name__ == "__main__":
    main()
