import shutil
import customtkinter as ctk
from tkinter import messagebox
from collections import deque

import downloader
from widgets import UrlInput, FormatOptions, DownloadControls, QueueDisplay


class DownloaderPanel(ctk.CTkFrame):
    def __init__(self, master):
        super().__init__(master)

        # 대기열 데이터: [{url, title, opts, queue_idx}, ...]
        self._queue = deque()
        self._is_downloading = False

        # 위젯 구성
        self.url_input = UrlInput(self, on_add=self._on_add)
        self.format_options = FormatOptions(self)
        self.download_controls = DownloadControls(self, on_download_all=self._on_download_all)
        self.queue_display = QueueDisplay(self, on_remove=self._on_remove)

        # 레이아웃
        self.url_input.pack(fill="x", padx=15, pady=(15, 5))
        self.format_options.pack(fill="x", padx=15, pady=5)
        self.download_controls.pack(fill="x", padx=15, pady=5)
        self.queue_display.pack(fill="both", expand=True, padx=15, pady=(5, 15))

        self._check_ffmpeg()

    def _check_ffmpeg(self):
        if not shutil.which("ffmpeg"):
            messagebox.showwarning(
                "FFmpeg 미설치",
                "FFmpeg가 설치되어 있지 않습니다.\n"
                "고해상도 영상 병합 및 오디오 추출에 FFmpeg가 필요합니다.\n"
                "https://ffmpeg.org/download.html 에서 설치해주세요."
            )

    # --- 대기열 추가 ---

    def _on_add(self, url: str):
        downloader.fetch_formats(
            url,
            on_done=lambda info: self.after(0, self._on_add_done, url, info),
            on_error=lambda err: self.after(0, self._on_add_error, err),
        )

    def _on_add_done(self, url: str, info: dict):
        title = info.get("title", "알 수 없음")
        download_dir = self.download_controls.get_download_dir()

        # 현재 포맷 설정 스냅샷
        if self.format_options.is_audio_only():
            audio_fmt = self.format_options.get_audio_format()
            opts = downloader.build_audio_opts(download_dir, audio_fmt)
            format_desc = f"오디오 ({audio_fmt})"
        else:
            resolution = self.format_options.get_resolution()
            container = self.format_options.get_container()
            opts = downloader.build_video_opts(download_dir, resolution, container)
            format_desc = f"{resolution}p {container}"

        # 큐 디스플레이에 추가
        queue_idx = self.queue_display.add_item(title, format_desc)

        # 대기열 데이터에 추가
        self._queue.append({
            "url": url,
            "title": title,
            "opts": opts,
            "queue_idx": queue_idx,
        })

        self.url_input.set_status(f"추가됨: {title}", "green")
        self.url_input.clear_url()
        self.url_input.set_ready()
        self._update_count()

    def _on_add_error(self, err: str):
        self.url_input.set_error(err)

    # --- 대기열 삭제 ---

    def _on_remove(self, queue_idx: int):
        if self._is_downloading:
            return
        # 대기열에서 해당 항목 제거
        self._queue = deque(item for item in self._queue if item["queue_idx"] != queue_idx)
        self.queue_display.mark_removed(queue_idx)
        self._update_count()

    # --- 전체 다운로드 ---

    def _on_download_all(self):
        if not self._queue:
            self.download_controls.set_status("대기열이 비어있습니다.", "red")
            return

        self._is_downloading = True
        self._total_count = len(self._queue)
        self._done_count = 0
        self.download_controls.set_downloading(True)
        self.queue_display.disable_remove_buttons()
        self._process_next()

    def _process_next(self):
        if not self._queue:
            self._on_all_complete()
            return

        item = self._queue.popleft()
        self._current_item = item
        idx = item["queue_idx"]

        self.queue_display.update_status(idx, "다운로드 중...", "yellow")
        self.download_controls.set_progress(0)
        self.download_controls.set_status(
            f"({self._done_count + 1}/{self._total_count}) {item['title']}", "white"
        )

        downloader.download(
            item["url"],
            item["opts"],
            on_progress=lambda p: self.after(0, self._on_progress, p),
            on_complete=lambda: self.after(0, self._on_item_complete),
            on_error=lambda e: self.after(0, self._on_item_error, e),
        )

    def _on_progress(self, fraction: float):
        self.download_controls.set_progress(fraction)

    def _on_item_complete(self):
        idx = self._current_item["queue_idx"]
        self.queue_display.update_status(idx, "완료", "green")
        self._done_count += 1
        self._process_next()

    def _on_item_error(self, err: str):
        idx = self._current_item["queue_idx"]
        self.queue_display.update_status(idx, "오류", "red")
        self._done_count += 1
        # 오류가 나도 다음 항목 계속 진행
        self._process_next()

    def _on_all_complete(self):
        self._is_downloading = False
        self.download_controls.set_downloading(False)
        self.download_controls.set_progress(1.0)
        self.download_controls.set_status(
            f"전체 완료 ({self._done_count}/{self._total_count})", "green"
        )
        self.queue_display.enable_remove_buttons()

    def _update_count(self):
        count = len(self._queue)
        if count > 0:
            self.download_controls.set_status(f"대기열: {count}개", "white")
        else:
            self.download_controls.set_status("", "white")


class App(ctk.CTk):
    def __init__(self):
        super().__init__()
        self.title("YT Downloader")
        self.geometry("800x600")
        self.minsize(650, 500)
        ctk.set_appearance_mode("dark")
        ctk.set_default_color_theme("blue")

        self.panel = DownloaderPanel(self)
        self.panel.pack(fill="both", expand=True)
