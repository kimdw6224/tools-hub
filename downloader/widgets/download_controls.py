import os
import customtkinter as ctk
from tkinter import filedialog


class DownloadControls(ctk.CTkFrame):
    def __init__(self, master, on_download_all: callable):
        super().__init__(master)
        self._on_download_all = on_download_all
        self._download_dir = os.path.expanduser("~/Downloads")

        self.columnconfigure(1, weight=1)

        # 폴더 선택
        self.folder_btn = ctk.CTkButton(self, text="저장 위치", width=100, command=self._browse)
        self.folder_btn.grid(row=0, column=0, padx=(0, 10))

        self.folder_label = ctk.CTkLabel(self, text=self._download_dir, anchor="w")
        self.folder_label.grid(row=0, column=1, sticky="ew")

        # 전체 다운로드 버튼
        self.download_btn = ctk.CTkButton(
            self, text="전체 다운로드", width=130, fg_color="green", hover_color="darkgreen",
            command=self._download_all
        )
        self.download_btn.grid(row=0, column=2, padx=(10, 0))

        # 프로그레스 바
        self.progress_bar = ctk.CTkProgressBar(self)
        self.progress_bar.grid(row=1, column=0, columnspan=3, sticky="ew", pady=(10, 0))
        self.progress_bar.set(0)

        # 상태 텍스트
        self.status_label = ctk.CTkLabel(self, text="", anchor="w")
        self.status_label.grid(row=2, column=0, columnspan=3, sticky="ew", pady=(2, 0))

    def _browse(self):
        folder = filedialog.askdirectory(initialdir=self._download_dir)
        if folder:
            self._download_dir = folder
            self.folder_label.configure(text=folder)

    def _download_all(self):
        self._on_download_all()

    def get_download_dir(self) -> str:
        return self._download_dir

    def set_progress(self, value: float):
        self.progress_bar.set(value)

    def set_status(self, text: str, color: str = "white"):
        self.status_label.configure(text=text, text_color=color)

    def set_downloading(self, active: bool):
        if active:
            self.download_btn.configure(state="disabled", text="다운로드 중...")
        else:
            self.download_btn.configure(state="normal", text="전체 다운로드")
