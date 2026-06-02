import threading
import tkinter as tk
from tkinter import ttk, filedialog, messagebox, scrolledtext
from pathlib import Path

import easyocr
import numpy as np
from PIL import Image, ImageGrab, ImageTk


IMAGE_EXTS = {".png", ".jpg", ".jpeg", ".bmp", ".gif", ".webp", ".tif", ".tiff"}


class ImageOCRApp:
    def __init__(self, root):
        self.root = root
        if hasattr(self.root, "title"):
            self.root.title("이미지 OCR")
        if hasattr(self.root, "geometry"):
            self.root.geometry("980x620")
        if hasattr(self.root, "resizable"):
            self.root.resizable(True, True)

        self._image = None
        self._preview = None
        self._reader = None
        self._is_running = False

        self._build_ui()
        self._bind_shortcuts()

    def _build_ui(self):
        outer = ttk.Frame(self.root, padding=12)
        outer.pack(fill="both", expand=True)
        outer.columnconfigure(0, weight=1, uniform="panes")
        outer.columnconfigure(1, weight=1, uniform="panes")
        outer.rowconfigure(1, weight=1)

        toolbar = ttk.Frame(outer)
        toolbar.grid(row=0, column=0, columnspan=2, sticky="ew", pady=(0, 8))

        self.paste_btn = ttk.Button(toolbar, text="붙여넣기", command=self.paste_from_clipboard)
        self.paste_btn.pack(side="left", padx=(0, 6))
        self.open_btn = ttk.Button(toolbar, text="이미지 선택", command=self.open_image)
        self.open_btn.pack(side="left", padx=(0, 6))
        self.run_btn = ttk.Button(toolbar, text="OCR 실행", command=self.run_ocr)
        self.run_btn.pack(side="left", padx=(0, 6))
        self.copy_btn = ttk.Button(toolbar, text="결과 복사", command=self.copy_result)
        self.copy_btn.pack(side="left")

        self.status_var = tk.StringVar(value="이미지를 붙여넣거나 선택하세요.")
        ttk.Label(toolbar, textvariable=self.status_var, foreground="gray").pack(side="left", padx=(12, 0))

        self.progress = ttk.Progressbar(toolbar, mode="indeterminate", length=120)
        self.progress.pack(side="right")

        image_frame = ttk.LabelFrame(outer, text="이미지 입력")
        image_frame.grid(row=1, column=0, sticky="nsew", padx=(0, 6))
        image_frame.rowconfigure(0, weight=1)
        image_frame.columnconfigure(0, weight=1)

        self.image_label = ttk.Label(
            image_frame,
            text="Ctrl+V로 이미지를 붙여넣거나\n상단의 이미지 선택 버튼을 누르세요.",
            anchor="center",
            justify="center",
            foreground="gray",
        )
        self.image_label.grid(row=0, column=0, sticky="nsew", padx=8, pady=8)
        self.image_label.bind("<Configure>", lambda _event: self._refresh_preview())

        result_frame = ttk.LabelFrame(outer, text="결과 텍스트")
        result_frame.grid(row=1, column=1, sticky="nsew", padx=(6, 0))
        result_frame.rowconfigure(0, weight=1)
        result_frame.columnconfigure(0, weight=1)

        self.result_text = scrolledtext.ScrolledText(result_frame, wrap="word", font=("맑은 고딕", 10))
        self.result_text.grid(row=0, column=0, sticky="nsew", padx=8, pady=8)

        self.root.after(100, self._refresh_preview)

    def _bind_shortcuts(self):
        self.root.bind_all("<Control-v>", self._handle_paste_shortcut)
        self.root.bind_all("<Control-V>", self._handle_paste_shortcut)

    def _handle_paste_shortcut(self, event):
        if str(event.widget).startswith(str(self.root)):
            self.paste_from_clipboard()
            return "break"
        return None

    def open_image(self):
        filetypes = [
            ("이미지 파일", "*.png *.jpg *.jpeg *.bmp *.gif *.webp *.tif *.tiff"),
            ("모든 파일", "*.*"),
        ]
        path = filedialog.askopenfilename(title="OCR할 이미지 선택", filetypes=filetypes)
        if not path:
            return
        self._load_image_path(path)

    def paste_from_clipboard(self):
        try:
            data = ImageGrab.grabclipboard()
        except Exception as exc:
            messagebox.showerror("붙여넣기 실패", str(exc))
            return

        if isinstance(data, Image.Image):
            self._set_image(data, "클립보드 이미지")
            return

        if isinstance(data, list):
            image_paths = [Path(item) for item in data if Path(item).suffix.lower() in IMAGE_EXTS]
            if image_paths:
                self._load_image_path(str(image_paths[0]))
                return

        self.status_var.set("클립보드에 이미지가 없습니다.")

    def _load_image_path(self, path):
        try:
            with Image.open(path) as img:
                self._set_image(img.copy(), Path(path).name)
        except Exception as exc:
            messagebox.showerror("이미지 열기 실패", str(exc))

    def _set_image(self, image, label):
        self._image = image.convert("RGB")
        self.result_text.delete("1.0", "end")
        self.status_var.set(f"이미지 준비됨: {label}")
        self._refresh_preview()

    def _refresh_preview(self):
        if self._image is None:
            return

        width = max(self.image_label.winfo_width() - 24, 240)
        height = max(self.image_label.winfo_height() - 24, 240)
        img = self._image.copy()
        img.thumbnail((width, height), Image.Resampling.LANCZOS)
        self._preview = ImageTk.PhotoImage(img)
        self.image_label.configure(image=self._preview, text="")

    def run_ocr(self):
        if self._image is None:
            messagebox.showwarning("이미지 없음", "OCR할 이미지를 먼저 입력하세요.")
            return
        if self._is_running:
            return

        image = self._image.copy()
        self._is_running = True
        self._set_controls_enabled(False)
        self.progress.start(10)
        self.status_var.set("OCR 실행 중...")
        self.result_text.delete("1.0", "end")

        threading.Thread(target=self._run_ocr_worker, args=(image,), daemon=True).start()

    def _run_ocr_worker(self, image):
        try:
            reader = self._get_reader()
            results = reader.readtext(np.array(image), detail=0, paragraph=True)
            text = "\n".join(str(item).strip() for item in results if str(item).strip())
            self.root.after(0, self._on_ocr_done, text)
        except Exception as exc:
            self.root.after(0, self._on_ocr_error, str(exc))

    def _get_reader(self):
        if self._reader is None:
            self._reader = easyocr.Reader(["ko", "en"], gpu=False)
        return self._reader

    def _on_ocr_done(self, text):
        self._is_running = False
        self.progress.stop()
        self._set_controls_enabled(True)
        self.result_text.delete("1.0", "end")
        self.result_text.insert("1.0", text)
        self.status_var.set("OCR 완료" if text else "OCR 완료: 인식된 텍스트가 없습니다.")

    def _on_ocr_error(self, msg):
        self._is_running = False
        self.progress.stop()
        self._set_controls_enabled(True)
        self.status_var.set("OCR 오류")
        messagebox.showerror("OCR 실패", msg)

    def copy_result(self):
        text = self.result_text.get("1.0", "end").strip()
        if not text:
            self.status_var.set("복사할 결과가 없습니다.")
            return
        self.root.clipboard_clear()
        self.root.clipboard_append(text)
        self.root.update()
        self.status_var.set("결과 텍스트를 복사했습니다.")

    def _set_controls_enabled(self, enabled):
        state = "normal" if enabled else "disabled"
        for button in (self.paste_btn, self.open_btn, self.run_btn, self.copy_btn):
            button.config(state=state)


def main():
    root = tk.Tk()
    ImageOCRApp(root)
    root.mainloop()


if __name__ == "__main__":
    main()
