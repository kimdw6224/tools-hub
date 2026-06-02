"""시스템 오디오 녹음 + Whisper STT 프로그램 (Windows WASAPI Loopback)"""

import threading
import datetime
import ctypes
import tkinter as tk
from tkinter import ttk, messagebox, scrolledtext
from pathlib import Path
from math import gcd

import numpy as np
from scipy.signal import resample_poly
import soundcard as sc
import soundfile as sf
import whisper

SCRIPT_DIR = Path(__file__).resolve().parent
SAVE_DIR = SCRIPT_DIR / "recordings"
NATIVE_RATE = 48000
OUTPUT_RATE = 16000
RPC_E_CHANGED_MODE = 0x80010106


def _co_initialize_for_thread():
    if not hasattr(ctypes, "windll"):
        return False

    hr = ctypes.windll.ole32.CoInitialize(None)
    code = hr & 0xFFFFFFFF
    if code in (0, 1):  # S_OK or S_FALSE
        return True
    if code == RPC_E_CHANGED_MODE:
        return False
    raise OSError(f"CoInitialize failed: 0x{code:08X}")


def _co_uninitialize_for_thread():
    if hasattr(ctypes, "windll"):
        ctypes.windll.ole32.CoUninitialize()


class AudioRecorder:
    def __init__(self):
        self.recording = False
        self.frames = []
        self.thread = None
        self.error = None

    def get_loopback_devices(self):
        return sc.all_speakers()

    def get_default_speaker(self):
        return sc.default_speaker()

    def start(self, speaker):
        self.recording = True
        self.frames = []
        self.error = None
        self.thread = threading.Thread(target=self._record, args=(speaker,), daemon=True)
        self.thread.start()

    def _record(self, speaker):
        com_initialized = False
        try:
            com_initialized = _co_initialize_for_thread()
            loopbacks = sc.all_microphones(include_loopback=True)
            mic = None
            for m in loopbacks:
                if m.isloopback and speaker.name in m.name:
                    mic = m
                    break
            if mic is None:
                mic = sc.get_microphone(id=str(speaker.name), include_loopback=True)
            with mic.recorder(samplerate=NATIVE_RATE) as recorder:
                while self.recording:
                    data = recorder.record(numframes=NATIVE_RATE // 10)
                    self.frames.append(data)
        except Exception as e:
            self.error = str(e)
        finally:
            if com_initialized:
                _co_uninitialize_for_thread()

    def stop(self):
        self.recording = False
        if self.thread:
            self.thread.join(timeout=2)

    def get_audio_16k(self):
        """16kHz 모노 float32 numpy 배열 반환 (Whisper 입력용)"""
        if not self.frames:
            return None
        audio_data = np.concatenate(self.frames, axis=0)
        if audio_data.ndim > 1:
            audio_data = audio_data[:, 0]
        g = gcd(NATIVE_RATE, OUTPUT_RATE)
        audio_data = resample_poly(audio_data, OUTPUT_RATE // g, NATIVE_RATE // g)
        return audio_data.astype(np.float32)

    def save(self, filepath):
        audio_data = self.get_audio_16k()
        if audio_data is None:
            return False
        sf.write(filepath, audio_data, OUTPUT_RATE, subtype="PCM_16")
        return True

    def get_duration(self):
        if not self.frames:
            return 0.0
        total_frames = sum(f.shape[0] for f in self.frames)
        return total_frames / NATIVE_RATE


class RecorderApp:
    def __init__(self, root):
        self.root = root
        if hasattr(self.root, "title"):
            self.root.title("시스템 오디오 녹음기 + Whisper STT")
        if hasattr(self.root, "geometry"):
            self.root.geometry("520x480")
        if hasattr(self.root, "resizable"):
            self.root.resizable(False, False)

        self.recorder = AudioRecorder()
        self.timer_running = False
        self.whisper_model = None
        self.transcribing = False

        SAVE_DIR.mkdir(exist_ok=True)

        self._build_ui()
        self._load_devices()

    def _build_ui(self):
        frame = ttk.Frame(self.root, padding=15)
        frame.pack(fill=tk.BOTH, expand=True)

        # 장치 선택
        ttk.Label(frame, text="출력 장치:").pack(anchor=tk.W)
        self.device_var = tk.StringVar()
        self.device_combo = ttk.Combobox(frame, textvariable=self.device_var, state="readonly", width=55)
        self.device_combo.pack(fill=tk.X, pady=(0, 8))

        # 저장 경로
        ttk.Label(frame, text=f"저장 경로: {SAVE_DIR}").pack(anchor=tk.W, pady=(0, 8))

        # STT 체크박스
        self.stt_var = tk.BooleanVar(value=False)
        self.stt_check = ttk.Checkbutton(frame, text="녹음 후 Whisper STT 변환", variable=self.stt_var, command=self._on_stt_toggle)
        self.stt_check.pack(anchor=tk.W, pady=(0, 8))

        # 타이머
        self.time_label = ttk.Label(frame, text="00:00:00", font=("Consolas", 28))
        self.time_label.pack(pady=(0, 8))

        # 상태
        self.status_label = ttk.Label(frame, text="준비 완료")
        self.status_label.pack(pady=(0, 8))

        # 버튼
        btn_frame = ttk.Frame(frame)
        btn_frame.pack(pady=(0, 10))
        self.record_btn = ttk.Button(btn_frame, text="녹음 시작", command=self._toggle_recording, width=15)
        self.record_btn.pack(side=tk.LEFT, padx=3)

        # 변환 결과
        ttk.Label(frame, text="변환 결과:").pack(anchor=tk.W)
        self.result_text = scrolledtext.ScrolledText(frame, height=10, wrap=tk.WORD, font=("맑은 고딕", 10))
        self.result_text.pack(fill=tk.BOTH, expand=True, pady=(3, 0))

    def _load_devices(self):
        speakers = self.recorder.get_loopback_devices()
        self.speakers = speakers
        names = [s.name for s in speakers]
        self.device_combo["values"] = names
        default = self.recorder.get_default_speaker()
        for i, s in enumerate(speakers):
            if s.name == default.name:
                self.device_combo.current(i)
                break
        else:
            if names:
                self.device_combo.current(0)

    def _load_whisper(self):
        def load():
            try:
                self.whisper_model = whisper.load_model("large")
                self.root.after(0, lambda: self.status_label.config(text="Whisper 모델 로딩 완료"))
                self.root.after(0, lambda: self.stt_check.config(state="normal"))
            except Exception as e:
                def on_fail(err=e):
                    self.status_label.config(text=f"Whisper 로딩 실패: {err}")
                    self.stt_var.set(False)
                    self.stt_check.config(state="normal")
                self.root.after(0, on_fail)
        threading.Thread(target=load, daemon=True).start()

    def _on_stt_toggle(self):
        if self.stt_var.get() and self.whisper_model is None:
            self.stt_check.config(state="disabled")
            self.status_label.config(text="Whisper large 모델 로딩 중...")
            self._load_whisper()

    def _toggle_recording(self):
        if not self.recorder.recording:
            self._start_recording()
        else:
            self._stop_recording()

    def _start_recording(self):
        idx = self.device_combo.current()
        if idx < 0:
            messagebox.showwarning("경고", "출력 장치를 선택하세요.")
            return
        speaker = self.speakers[idx]
        try:
            self.recorder.start(speaker)
        except Exception as e:
            messagebox.showerror("오류", f"녹음을 시작할 수 없습니다:\n{e}")
            return
        self.record_btn.config(text="녹음 중지")
        self.device_combo.config(state="disabled")
        self.status_label.config(text="녹음 중...")
        self.timer_running = True
        self._check_error()
        self._update_timer()

    def _stop_recording(self):
        self.recorder.stop()
        self.timer_running = False
        self.record_btn.config(text="녹음 시작")
        self.device_combo.config(state="readonly")

        # 저장
        timestamp = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
        wav_path = SAVE_DIR / f"recording_{timestamp}.wav"
        if not self.recorder.save(str(wav_path)):
            self.status_label.config(text="녹음된 데이터 없음")
            self.time_label.config(text="00:00:00")
            return

        duration = self.recorder.get_duration()

        if self.stt_var.get() and self.whisper_model is not None:
            self.status_label.config(text=f"저장 완료 ({duration:.1f}초) - Whisper 변환 중...")
            self.record_btn.config(state="disabled")
            txt_path = wav_path.with_suffix(".txt")
            threading.Thread(target=self._transcribe, args=(wav_path, txt_path), daemon=True).start()
        else:
            self.status_label.config(text=f"저장 완료: {wav_path.name} ({duration:.1f}초)")
            self.time_label.config(text="00:00:00")

    def _transcribe(self, wav_path, txt_path):
        try:
            audio = self.recorder.get_audio_16k()
            # Whisper는 -1~1 float32, 16kHz를 기대
            result = self.whisper_model.transcribe(audio, fp16=False)
            text = result["text"].strip()

            # 텍스트 파일 저장
            txt_path.write_text(text, encoding="utf-8")

            def update_ui():
                self.result_text.delete("1.0", tk.END)
                self.result_text.insert(tk.END, text)
                self.status_label.config(text=f"변환 완료 - {txt_path.name}")
                self.record_btn.config(state="normal")
                self.time_label.config(text="00:00:00")
            self.root.after(0, update_ui)
        except Exception as e:
            def show_error():
                self.status_label.config(text=f"변환 실패: {e}")
                self.record_btn.config(state="normal")
                self.time_label.config(text="00:00:00")
            self.root.after(0, show_error)

    def _check_error(self):
        if self.recorder.error:
            self.recorder.recording = False
            self.timer_running = False
            self.record_btn.config(text="녹음 시작")
            self.record_btn.config(state="normal")
            self.device_combo.config(state="readonly")
            messagebox.showerror("녹음 오류", self.recorder.error)
            return
        if self.recorder.recording:
            self.root.after(500, self._check_error)

    def _update_timer(self):
        if not self.timer_running:
            return
        duration = self.recorder.get_duration()
        h = int(duration // 3600)
        m = int((duration % 3600) // 60)
        s = int(duration % 60)
        self.time_label.config(text=f"{h:02d}:{m:02d}:{s:02d}")
        self.root.after(500, self._update_timer)


def main():
    root = tk.Tk()
    RecorderApp(root)
    root.mainloop()


if __name__ == "__main__":
    main()
