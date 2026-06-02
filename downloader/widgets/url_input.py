import customtkinter as ctk


class UrlInput(ctk.CTkFrame):
    def __init__(self, master, on_add: callable):
        super().__init__(master)
        self._on_add = on_add

        self.columnconfigure(0, weight=1)

        # URL 입력
        self.url_entry = ctk.CTkEntry(self, placeholder_text="YouTube URL을 입력하세요...")
        self.url_entry.grid(row=0, column=0, sticky="ew", padx=(0, 10))
        self.url_entry.bind("<Return>", lambda e: self._add())

        self.add_btn = ctk.CTkButton(self, text="대기열 추가", width=120, command=self._add)
        self.add_btn.grid(row=0, column=1)

        # 상태 표시
        self.status_label = ctk.CTkLabel(self, text="", anchor="w")
        self.status_label.grid(row=1, column=0, columnspan=2, sticky="ew", pady=(5, 0))

    def _add(self):
        url = self.url_entry.get().strip()
        if url:
            self.set_status("정보를 가져오는 중...", "gray")
            self.add_btn.configure(state="disabled")
            self._on_add(url)

    def get_url(self) -> str:
        return self.url_entry.get().strip()

    def clear_url(self):
        self.url_entry.delete(0, "end")

    def set_status(self, text: str, color: str = "white"):
        self.status_label.configure(text=text, text_color=color)

    def set_ready(self):
        self.add_btn.configure(state="normal")

    def set_error(self, msg: str):
        self.status_label.configure(text=f"오류: {msg}", text_color="red")
        self.add_btn.configure(state="normal")
