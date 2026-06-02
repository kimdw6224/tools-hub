import threading
import yt_dlp
import os


def fetch_formats(url: str, on_done: callable, on_error: callable):
    """URL에서 사용 가능한 포맷 정보를 백그라운드 스레드로 가져온다."""

    def _worker():
        try:
            ydl_opts = {"quiet": True, "no_warnings": True, "noplaylist": True}
            with yt_dlp.YoutubeDL(ydl_opts) as ydl:
                info = ydl.extract_info(url, download=False)
            on_done(info)
        except Exception as e:
            on_error(str(e))

    threading.Thread(target=_worker, daemon=True).start()


def download(url: str, ydl_opts: dict, on_progress: callable, on_complete: callable, on_error: callable):
    """백그라운드 스레드에서 다운로드를 수행한다."""

    def _progress_hook(d):
        if d["status"] == "downloading":
            total = d.get("total_bytes") or d.get("total_bytes_estimate") or 0
            downloaded = d.get("downloaded_bytes", 0)
            if total > 0:
                on_progress(downloaded / total)
        elif d["status"] == "finished":
            on_progress(1.0)

    def _worker():
        try:
            opts = {**ydl_opts, "progress_hooks": [_progress_hook], "noplaylist": True}
            with yt_dlp.YoutubeDL(opts) as ydl:
                ydl.download([url])
            on_complete()
        except Exception as e:
            on_error(str(e))

    threading.Thread(target=_worker, daemon=True).start()


def build_video_opts(download_dir: str, resolution: int, container: str) -> dict:
    """비디오 다운로드용 yt-dlp 옵션을 생성한다."""
    return {
        "format": f"bestvideo[height<={resolution}]+bestaudio/best[height<={resolution}]",
        "merge_output_format": container,
        "outtmpl": os.path.join(download_dir, "%(title)s.%(ext)s"),
        "quiet": True,
        "no_warnings": True,
    }


def build_audio_opts(download_dir: str, audio_format: str) -> dict:
    """오디오 추출용 yt-dlp 옵션을 생성한다."""
    return {
        "format": "bestaudio/best",
        "outtmpl": os.path.join(download_dir, "%(title)s.%(ext)s"),
        "postprocessors": [
            {
                "key": "FFmpegExtractAudio",
                "preferredcodec": audio_format,
                "preferredquality": "192",
            }
        ],
        "quiet": True,
        "no_warnings": True,
    }
