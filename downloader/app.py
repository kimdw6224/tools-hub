import os
import shutil
import tkinter as tk
from tkinter import ttk, filedialog, messagebox
from collections import deque

import downloader


class DownloaderPanel(ttk.Frame):
    def __init__(self, master):
        super().__init__(master, padding=12)

        self._queue = deque()
        self._is_downloading = False
        self._next_id = 0
        self._current_item = None

        self.url_var = tk.StringVar()
        self.audio_only_var = tk.BooleanVar(value=False)
        self.container_var = tk.StringVar(value="mp4")
        self.resolution_var = tk.StringVar(value="1080p")
        self.audio_format_var = tk.StringVar(value="mp3")
        self.download_dir_var = tk.StringVar(value=os.path.expanduser("~/Downloads"))
        self.status_var = tk.StringVar(value="")

        self._build_ui()
        self._check_ffmpeg()

    def _build_ui(self):
        self.columnconfigure(0, weight=1)
        self.rowconfigure(3, weight=1)

        self._build_url_section()
        self._build_options_section()
        self._build_download_section()
        self._build_queue_section()

    def _build_url_section(self):
        frame = ttk.LabelFrame(self, text="URL 입력")
        frame.grid(row=0, column=0, sticky="ew", pady=(0, 8))
        frame.columnconfigure(0, weight=1)

        self.url_entry = ttk.Entry(frame, textvariable=self.url_var)
        self.url_entry.grid(row=0, column=0, sticky="ew", padx=8, pady=8)
        self.url_entry.bind("<Return>", lambda _event: self._on_add())

        self.add_btn = ttk.Button(frame, text="대기열 추가", command=self._on_add, width=14)
        self.add_btn.grid(row=0, column=1, padx=(0, 8), pady=8)

        self.fetch_status = ttk.Label(frame, text="", foreground="gray")
        self.fetch_status.grid(row=1, column=0, columnspan=2, sticky="w", padx=8, pady=(0, 8))

    def _build_options_section(self):
        frame = ttk.LabelFrame(self, text="다운로드 옵션")
        frame.grid(row=1, column=0, sticky="ew", pady=(0, 8))
        for col in range(7):
            frame.columnconfigure(col, weight=1 if col in (1, 3, 5) else 0)

        self.audio_check = ttk.Checkbutton(
            frame,
            text="오디오만 추출",
            variable=self.audio_only_var,
            command=self._toggle_format_controls,
        )
        self.audio_check.grid(row=0, column=0, sticky="w", padx=8, pady=8)

        ttk.Label(frame, text="컨테이너").grid(row=0, column=1, sticky="e", padx=(8, 4), pady=8)
        self.container_combo = ttk.Combobox(
            frame,
            textvariable=self.container_var,
            values=("mp4", "webm", "mkv"),
            state="readonly",
            width=10,
        )
        self.container_combo.grid(row=0, column=2, sticky="w", padx=(0, 8), pady=8)

        ttk.Label(frame, text="해상도").grid(row=0, column=3, sticky="e", padx=(8, 4), pady=8)
        self.resolution_combo = ttk.Combobox(
            frame,
            textvariable=self.resolution_var,
            values=("2160p", "1440p", "1080p", "720p", "480p", "360p"),
            state="readonly",
            width=10,
        )
        self.resolution_combo.grid(row=0, column=4, sticky="w", padx=(0, 8), pady=8)

        ttk.Label(frame, text="오디오 포맷").grid(row=0, column=5, sticky="e", padx=(8, 4), pady=8)
        self.audio_combo = ttk.Combobox(
            frame,
            textvariable=self.audio_format_var,
            values=("mp3", "m4a", "opus", "flac"),
            state="disabled",
            width=10,
        )
        self.audio_combo.grid(row=0, column=6, sticky="w", padx=(0, 8), pady=8)

    def _build_download_section(self):
        frame = ttk.LabelFrame(self, text="저장 및 실행")
        frame.grid(row=2, column=0, sticky="ew", pady=(0, 8))
        frame.columnconfigure(1, weight=1)

        ttk.Button(frame, text="저장 위치", command=self._browse_download_dir, width=12).grid(
            row=0, column=0, sticky="w", padx=8, pady=8
        )

        self.dir_entry = ttk.Entry(frame, textvariable=self.download_dir_var, state="readonly")
        self.dir_entry.grid(row=0, column=1, sticky="ew", padx=(0, 8), pady=8)

        self.download_btn = ttk.Button(frame, text="전체 다운로드", command=self._on_download_all, width=14)
        self.download_btn.grid(row=0, column=2, padx=(0, 8), pady=8)

        self.progress = ttk.Progressbar(frame, mode="determinate", maximum=100)
        self.progress.grid(row=1, column=0, columnspan=3, sticky="ew", padx=8, pady=(0, 4))

        self.status_label = ttk.Label(frame, textvariable=self.status_var, foreground="gray")
        self.status_label.grid(row=2, column=0, columnspan=3, sticky="w", padx=8, pady=(0, 8))

    def _build_queue_section(self):
        frame = ttk.LabelFrame(self, text="다운로드 대기열")
        frame.grid(row=3, column=0, sticky="nsew")
        frame.columnconfigure(0, weight=1)
        frame.rowconfigure(0, weight=1)

        columns = ("title", "format", "status")
        self.queue_tree = ttk.Treeview(frame, columns=columns, show="headings", selectmode="extended")
        self.queue_tree.heading("title", text="제목")
        self.queue_tree.heading("format", text="형식")
        self.queue_tree.heading("status", text="상태")
        self.queue_tree.column("title", width=520, minwidth=260)
        self.queue_tree.column("format", width=140, minwidth=100, anchor="center")
        self.queue_tree.column("status", width=120, minwidth=90, anchor="center")
        self.queue_tree.grid(row=0, column=0, sticky="nsew", padx=(8, 0), pady=8)

        scrollbar = ttk.Scrollbar(frame, orient="vertical", command=self.queue_tree.yview)
        self.queue_tree.configure(yscrollcommand=scrollbar.set)
        scrollbar.grid(row=0, column=1, sticky="ns", padx=(0, 8), pady=8)

        controls = ttk.Frame(frame)
        controls.grid(row=1, column=0, columnspan=2, sticky="ew", padx=8, pady=(0, 8))
        ttk.Button(controls, text="선택 제거", command=self._remove_selected).pack(side="left", padx=(0, 6))
        ttk.Button(controls, text="전체 제거", command=self._clear_queue).pack(side="left")

    def _check_ffmpeg(self):
        if not shutil.which("ffmpeg"):
            messagebox.showwarning(
                "FFmpeg 미설치",
                "FFmpeg가 설치되어 있지 않습니다.\n"
                "고해상도 영상 병합 및 오디오 추출에 FFmpeg가 필요합니다.\n"
                "https://ffmpeg.org/download.html 에서 설치해주세요.",
            )

    def _toggle_format_controls(self):
        audio_only = self.audio_only_var.get()
        video_state = "disabled" if audio_only else "readonly"
        audio_state = "readonly" if audio_only else "disabled"
        self.container_combo.configure(state=video_state)
        self.resolution_combo.configure(state=video_state)
        self.audio_combo.configure(state=audio_state)

    def _browse_download_dir(self):
        folder = filedialog.askdirectory(initialdir=self.download_dir_var.get())
        if folder:
            self.download_dir_var.set(folder)

    def _on_add(self):
        url = self.url_var.get().strip()
        if not url:
            self.fetch_status.configure(text="URL을 입력하세요.", foreground="red")
            return

        self.add_btn.config(state="disabled")
        self.fetch_status.configure(text="정보를 가져오는 중...", foreground="gray")
        downloader.fetch_formats(
            url,
            on_done=lambda info: self.after(0, self._on_add_done, url, info),
            on_error=lambda err: self.after(0, self._on_add_error, err),
        )

    def _on_add_done(self, url, info):
        title = info.get("title", "알 수 없음")
        opts, format_desc = self._build_opts_snapshot()
        item_id = f"item{self._next_id}"
        self._next_id += 1

        self.queue_tree.insert("", "end", iid=item_id, values=(title, format_desc, "대기 중"))
        self._queue.append({
            "id": item_id,
            "url": url,
            "title": title,
            "opts": opts,
        })

        self.url_var.set("")
        self.fetch_status.configure(text=f"추가됨: {title}", foreground="green")
        self.add_btn.config(state="normal")
        self._update_count()

    def _on_add_error(self, err):
        self.fetch_status.configure(text=f"오류: {err}", foreground="red")
        self.add_btn.config(state="normal")

    def _build_opts_snapshot(self):
        download_dir = self.download_dir_var.get().strip() or os.path.expanduser("~/Downloads")
        if self.audio_only_var.get():
            audio_fmt = self.audio_format_var.get()
            return downloader.build_audio_opts(download_dir, audio_fmt), f"오디오 ({audio_fmt})"

        resolution = int(self.resolution_var.get().replace("p", ""))
        container = self.container_var.get()
        return downloader.build_video_opts(download_dir, resolution, container), f"{resolution}p {container}"

    def _remove_selected(self):
        if self._is_downloading:
            return
        selected = set(self.queue_tree.selection())
        if not selected:
            return
        self._queue = deque(item for item in self._queue if item["id"] not in selected)
        for item_id in selected:
            if self.queue_tree.exists(item_id):
                self.queue_tree.delete(item_id)
        self._update_count()

    def _clear_queue(self):
        if self._is_downloading:
            return
        self._queue.clear()
        for item_id in self.queue_tree.get_children():
            self.queue_tree.delete(item_id)
        self._update_count()

    def _on_download_all(self):
        if not self._queue:
            self._set_status("대기열이 비어 있습니다.", "red")
            return

        self._is_downloading = True
        self._total_count = len(self._queue)
        self._done_count = 0
        self.download_btn.config(state="disabled", text="다운로드 중...")
        self._set_queue_controls_enabled(False)
        self._process_next()

    def _process_next(self):
        if not self._queue:
            self._on_all_complete()
            return

        item = self._queue.popleft()
        self._current_item = item
        self._set_item_status(item["id"], "다운로드 중")
        self._set_progress(0)
        self._set_status(f"({self._done_count + 1}/{self._total_count}) {item['title']}", "gray")

        downloader.download(
            item["url"],
            item["opts"],
            on_progress=lambda p: self.after(0, self._on_progress, p),
            on_complete=lambda: self.after(0, self._on_item_complete),
            on_error=lambda e: self.after(0, self._on_item_error, e),
        )

    def _on_progress(self, fraction):
        self._set_progress(fraction * 100)

    def _on_item_complete(self):
        self._set_item_status(self._current_item["id"], "완료")
        self._done_count += 1
        self._process_next()

    def _on_item_error(self, err):
        self._set_item_status(self._current_item["id"], "오류")
        self._done_count += 1
        self._set_status(f"오류: {err}", "red")
        self._process_next()

    def _on_all_complete(self):
        self._is_downloading = False
        self.download_btn.config(state="normal", text="전체 다운로드")
        self._set_queue_controls_enabled(True)
        self._set_progress(100)
        self._set_status(f"전체 완료 ({self._done_count}/{self._total_count})", "green")

    def _set_item_status(self, item_id, status):
        if not self.queue_tree.exists(item_id):
            return
        values = list(self.queue_tree.item(item_id, "values"))
        if len(values) >= 3:
            values[2] = status
            self.queue_tree.item(item_id, values=values)

    def _set_progress(self, value):
        self.progress.configure(value=max(0, min(value, 100)))

    def _set_status(self, text, color="gray"):
        self.status_var.set(text)
        self.status_label.configure(foreground=color)

    def _set_queue_controls_enabled(self, enabled):
        state = "normal" if enabled else "disabled"
        for child in self.queue_tree.master.winfo_children():
            if isinstance(child, ttk.Frame):
                for button in child.winfo_children():
                    if isinstance(button, ttk.Button):
                        button.config(state=state)

    def _update_count(self):
        count = len(self._queue)
        self._set_status(f"대기열: {count}개" if count else "", "gray")


class App(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("YT Downloader")
        self.geometry("900x650")
        self.minsize(760, 540)

        style = ttk.Style(self)
        try:
            style.theme_use("clam")
        except tk.TclError:
            pass

        self.panel = DownloaderPanel(self)
        self.panel.pack(fill="both", expand=True)
