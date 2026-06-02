import customtkinter as ctk


class QueueDisplay(ctk.CTkScrollableFrame):
    def __init__(self, master, on_remove: callable):
        super().__init__(master, label_text="다운로드 대기열")
        self._items = []
        self._on_remove = on_remove

    def add_item(self, title: str, format_desc: str) -> int:
        """항목을 추가하고 인덱스를 반환한다."""
        idx = len(self._items)

        frame = ctk.CTkFrame(self)
        frame.pack(fill="x", pady=2)
        frame.columnconfigure(1, weight=1)

        # 번호
        num_label = ctk.CTkLabel(frame, text=f"{idx + 1}.", width=30, anchor="w")
        num_label.grid(row=0, column=0, padx=(5, 0))

        # 제목
        display_title = title if len(title) <= 50 else title[:47] + "..."
        title_label = ctk.CTkLabel(frame, text=display_title, anchor="w")
        title_label.grid(row=0, column=1, sticky="ew", padx=5)

        # 포맷 정보
        fmt_label = ctk.CTkLabel(frame, text=format_desc, width=120, anchor="e", text_color="gray")
        fmt_label.grid(row=0, column=2, padx=5)

        # 상태
        status_label = ctk.CTkLabel(frame, text="대기 중", width=80, anchor="e")
        status_label.grid(row=0, column=3, padx=5)

        # 삭제 버튼
        remove_btn = ctk.CTkButton(
            frame, text="✕", width=30, height=24,
            fg_color="transparent", hover_color="darkred",
            command=lambda i=idx: self._on_remove(i),
        )
        remove_btn.grid(row=0, column=4, padx=(0, 5))

        self._items.append({
            "frame": frame, "num": num_label, "title": title_label,
            "fmt": fmt_label, "status": status_label, "remove_btn": remove_btn,
            "removed": False,
        })
        return idx

    def update_status(self, idx: int, status: str, color: str = "white"):
        if 0 <= idx < len(self._items) and not self._items[idx]["removed"]:
            self._items[idx]["status"].configure(text=status, text_color=color)

    def mark_removed(self, idx: int):
        if 0 <= idx < len(self._items):
            self._items[idx]["removed"] = True
            self._items[idx]["frame"].pack_forget()
            self._items[idx]["frame"].destroy()

    def disable_remove_buttons(self):
        for item in self._items:
            if not item["removed"]:
                item["remove_btn"].configure(state="disabled")

    def enable_remove_buttons(self):
        for item in self._items:
            if not item["removed"]:
                item["remove_btn"].configure(state="normal")

    def get_count(self) -> int:
        return sum(1 for item in self._items if not item["removed"])

    def clear_all(self):
        for item in self._items:
            if not item["removed"]:
                item["frame"].pack_forget()
                item["frame"].destroy()
        self._items.clear()
