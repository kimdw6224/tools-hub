import tkinter as tk
from tkinter import ttk, filedialog, scrolledtext, messagebox
import tkinterdnd2
import threading
import sys
import re
import torch
import whisper
import whisper.audio as whisper_audio
from pathlib import Path

AUDIO_EXTS = {".mp3", ".wav", ".m4a", ".ogg", ".flac"}


STATUS_WAITING = "대기중"
STATUS_PROCESSING = "변환중..."
STATUS_DONE = "완료"
STATUS_ERROR = "오류"

_SEG_PATTERN = re.compile(r"\[(\d+):(\d+\.\d+)\s*-->")


class _StdoutProgressCapture:
    """sys.stdout을 가로채 whisper verbose 출력에서 진행률을 파싱한다."""

    def __init__(self, duration: float, on_progress):
        self._orig = sys.stdout
        self.duration = duration
        self.on_progress = on_progress

    def __enter__(self):
        sys.stdout = self
        return self

    def __exit__(self, *_):
        sys.stdout = self._orig

    def write(self, text: str):
        if self._orig is not None:
            self._orig.write(text)
        m = _SEG_PATTERN.search(text)
        if m and self.duration > 0:
            current = float(m.group(1)) * 60 + float(m.group(2))
            pct = min(current / self.duration * 100, 100)
            self.on_progress(pct)

    def flush(self):
        if self._orig is not None:
            self._orig.flush()


class TranscriberApp:
    def __init__(self, root):
        self.root = root
        if hasattr(self.root, "title"):
            self.root.title("강의 녹음 변환기")
        if hasattr(self.root, "geometry"):
            self.root.geometry("750x700")
        if hasattr(self.root, "resizable"):
            self.root.resizable(False, False)

        self.is_running = False
        self._stop_requested = False
        self._result_text = ""
        self._out_dir = tk.StringVar()
        self._device = "cuda" if torch.cuda.is_available() else "cpu"
        device_label = f"GPU ({torch.cuda.get_device_name(0)})" if self._device == "cuda" else "CPU"
        if hasattr(self.root, "title"):
            self.root.title(f"강의 녹음 변환기 — {device_label}")

        self._build_ui()

    def _build_ui(self):
        pad = {"padx": 12, "pady": 6}

        # 대기열
        queue_frame = ttk.LabelFrame(self.root, text="변환 대기열")
        queue_frame.pack(fill="x", **pad)

        columns = ("file", "status")
        self.tree = ttk.Treeview(
            queue_frame, columns=columns, show="headings", height=7, selectmode="extended"
        )
        self.tree.heading("file", text="파일명")
        self.tree.heading("status", text="상태")
        self.tree.column("file", width=560)
        self.tree.column("status", width=100, anchor="center")

        scrollbar = ttk.Scrollbar(queue_frame, orient="vertical", command=self.tree.yview)
        self.tree.configure(yscrollcommand=scrollbar.set)
        self.tree.pack(side="left", fill="x", expand=True, padx=(8, 0), pady=8)
        scrollbar.pack(side="left", fill="y", padx=(0, 8), pady=8)

        try:
            self.tree.drop_target_register(tkinterdnd2.DND_FILES)
            self.tree.dnd_bind("<<Drop>>", self._on_drop)
        except tk.TclError:
            pass

        btn_frame = ttk.Frame(self.root)
        btn_frame.pack(fill="x", padx=12, pady=(0, 4))
        ttk.Button(btn_frame, text="파일 추가", command=self._add_files).pack(side="left", padx=(0, 6))
        ttk.Button(btn_frame, text="선택 제거", command=self._remove_selected).pack(side="left", padx=(0, 6))
        ttk.Button(btn_frame, text="전체 제거", command=self._clear_queue).pack(side="left")

        # 출력 폴더
        out_frame = ttk.LabelFrame(self.root, text="출력 폴더")
        out_frame.pack(fill="x", **pad)

        out_row = ttk.Frame(out_frame)
        out_row.pack(fill="x", padx=8, pady=(8, 2))
        ttk.Entry(out_row, textvariable=self._out_dir, width=58).pack(side="left")
        ttk.Button(out_row, text="찾아보기", command=self._browse_out_dir).pack(side="left", padx=(6, 4))
        ttk.Button(out_row, text="초기화", command=lambda: self._out_dir.set("")).pack(side="left")

        ttk.Label(out_frame, text="비워두면 원본 파일과 같은 위치에 저장됩니다.", foreground="gray").pack(
            anchor="w", padx=8, pady=(0, 6)
        )

        # 모델 선택
        model_frame = ttk.LabelFrame(self.root, text="Whisper 모델")
        model_frame.pack(fill="x", **pad)

        model_options = [
            "tiny  — 매우 빠름 / 낮은 정확도",
            "small  — 빠름 / 보통 정확도",
            "medium  — 권장 / 좋은 정확도",
            "large  — 느림 / 최고 정확도",
        ]
        self._model_keys = ["tiny", "small", "medium", "large"]
        self._model_combo = ttk.Combobox(
            model_frame, values=model_options, state="readonly", width=40
        )
        self._model_combo.current(2)
        self._model_combo.pack(padx=12, pady=8, anchor="w")

        # 필터 설정
        filter_frame = ttk.LabelFrame(self.root, text="필터 설정 (이상한 말 방지)")
        filter_frame.pack(fill="x", **pad)

        filter_grid = ttk.Frame(filter_frame)
        filter_grid.pack(fill="x", padx=12, pady=8)

        def _make_spin(parent, row, label, var, from_, to, increment, tooltip):
            ttk.Label(parent, text=label).grid(row=row, column=0, sticky="w", pady=3)
            spin = ttk.Spinbox(parent, textvariable=var, from_=from_, to=to,
                               increment=increment, width=8, format="%.2f")
            spin.grid(row=row, column=1, padx=(8, 0), sticky="w")
            ttk.Label(parent, text=tooltip, foreground="gray").grid(
                row=row, column=2, padx=(12, 0), sticky="w")

        self._no_speech_threshold = tk.DoubleVar(value=0.6)
        self._compression_ratio_threshold = tk.DoubleVar(value=2.4)
        self._seg_no_speech_prob = tk.DoubleVar(value=0.6)
        self._seg_avg_logprob = tk.DoubleVar(value=-1.0)
        self._condition_on_prev = tk.BooleanVar(value=False)

        _make_spin(filter_grid, 0, "무음 감지 임계값",
                   self._no_speech_threshold, 0.0, 1.0, 0.05,
                   "높을수록 무음 구간을 더 적극적으로 제거  (기본: 0.60)")
        _make_spin(filter_grid, 1, "압축률 임계값",
                   self._compression_ratio_threshold, 1.0, 5.0, 0.1,
                   "낮출수록 반복/이상한 텍스트를 더 적극적으로 제거  (기본: 2.40)")
        _make_spin(filter_grid, 2, "세그먼트 무음 확률 필터",
                   self._seg_no_speech_prob, 0.0, 1.0, 0.05,
                   "이 값보다 높은 무음 확률의 세그먼트 제거  (기본: 0.60)")
        _make_spin(filter_grid, 3, "세그먼트 로그확률 필터",
                   self._seg_avg_logprob, -3.0, 0.0, 0.1,
                   "이 값보다 낮은 신뢰도의 세그먼트 제거  (기본: -1.00)")

        ttk.Checkbutton(
            filter_grid, text="이전 텍스트 참조 (condition_on_previous_text)",
            variable=self._condition_on_prev
        ).grid(row=4, column=0, columnspan=3, sticky="w", pady=(6, 0))

        ttk.Button(filter_frame, text="기본값으로 초기화", command=self._reset_filters).pack(
            anchor="e", padx=12, pady=(0, 8)
        )

        # 변환 버튼
        ctrl_frame = ttk.Frame(self.root)
        ctrl_frame.pack(pady=6)
        self.start_btn = ttk.Button(ctrl_frame, text="변환 시작", command=self._start, width=16)
        self.start_btn.pack(side="left", padx=6)
        self.stop_btn = ttk.Button(ctrl_frame, text="중단", command=self._stop, width=10, state="disabled")
        self.stop_btn.pack(side="left", padx=6)

        # 진행 상태
        status_frame = ttk.Frame(self.root)
        status_frame.pack(fill="x", padx=12)

        self.status_var = tk.StringVar(value="파일을 추가하고 변환을 시작하세요.")
        ttk.Label(status_frame, textvariable=self.status_var, foreground="gray").pack(side="left")

        self.pct_var = tk.StringVar(value="")
        ttk.Label(status_frame, textvariable=self.pct_var, foreground="gray").pack(side="right")

        self.progress = ttk.Progressbar(self.root, mode="determinate", maximum=100, length=726)
        self.progress.pack(pady=(4, 8))

        # 결과 미리보기
        result_frame = ttk.LabelFrame(self.root, text="현재 변환 결과 미리보기")
        result_frame.pack(fill="both", expand=True, **pad)

        self.result_box = scrolledtext.ScrolledText(
            result_frame, wrap="word", height=8, font=("맑은 고딕", 10)
        )
        self.result_box.pack(fill="both", expand=True, padx=8, pady=8)

        # 저장 버튼
        self.save_btn = ttk.Button(
            self.root, text="현재 결과 TXT로 저장", command=self._save, state="disabled"
        )
        self.save_btn.pack(pady=(0, 10))

    def _reset_filters(self):
        self._no_speech_threshold.set(0.6)
        self._compression_ratio_threshold.set(2.4)
        self._seg_no_speech_prob.set(0.6)
        self._seg_avg_logprob.set(-1.0)
        self._condition_on_prev.set(False)

    # ── 대기열 관리 ──────────────────────────────────────────────

    def _on_drop(self, event):
        raw = event.data
        # Windows에서 공백 포함 경로는 {중괄호}로 감싸서 전달됨
        paths = []
        i = 0
        while i < len(raw):
            if raw[i] == '{':
                end = raw.index('}', i)
                paths.append(raw[i + 1:end])
                i = end + 2
            elif raw[i] == ' ':
                i += 1
            else:
                end = raw.find(' ', i)
                if end == -1:
                    end = len(raw)
                paths.append(raw[i:end])
                i = end + 1

        existing = {self.tree.set(iid, "file") for iid in self.tree.get_children()}
        for path in paths:
            if Path(path).suffix.lower() in AUDIO_EXTS and path not in existing:
                self.tree.insert("", "end", values=(path, STATUS_WAITING))

    def _add_files(self):
        paths = filedialog.askopenfilenames(
            title="오디오 파일 선택",
            filetypes=[("오디오 파일", "*.mp3 *.wav *.m4a *.ogg *.flac"), ("모든 파일", "*.*")],
        )
        existing = {self.tree.set(iid, "file") for iid in self.tree.get_children()}
        for path in paths:
            if path not in existing:
                self.tree.insert("", "end", values=(path, STATUS_WAITING))

    def _browse_out_dir(self):
        d = filedialog.askdirectory(title="출력 폴더 선택")
        if d:
            self._out_dir.set(d)

    def _remove_selected(self):
        if self.is_running:
            return
        for iid in self.tree.selection():
            self.tree.delete(iid)

    def _clear_queue(self):
        if self.is_running:
            return
        for iid in self.tree.get_children():
            self.tree.delete(iid)

    def _pending_items(self):
        return [
            iid for iid in self.tree.get_children()
            if self.tree.set(iid, "status") == STATUS_WAITING
        ]

    # ── 변환 제어 ────────────────────────────────────────────────

    def _start(self):
        pending_iids = self._pending_items()
        if not pending_iids:
            messagebox.showwarning("알림", "대기중인 파일이 없습니다.")
            return

        pending = [(iid, self.tree.set(iid, "file")) for iid in pending_iids]
        model_size = self._model_keys[self._model_combo.current()]
        options = {
            "output_dir": self._out_dir.get().strip(),
            "condition_on_previous_text": self._condition_on_prev.get(),
            "no_speech_threshold": self._no_speech_threshold.get(),
            "compression_ratio_threshold": self._compression_ratio_threshold.get(),
            "seg_no_speech_prob": self._seg_no_speech_prob.get(),
            "seg_avg_logprob": self._seg_avg_logprob.get(),
        }

        self.is_running = True
        self._stop_requested = False
        self.start_btn.config(state="disabled")
        self.stop_btn.config(state="normal")
        self.save_btn.config(state="disabled")
        self._set_progress(0)
        self.pct_var.set("")

        thread = threading.Thread(target=self._run_queue, args=(pending, model_size, options), daemon=True)
        thread.start()

    def _stop(self):
        self._stop_requested = True
        self._set_status("중단 요청됨 — 현재 파일 완료 후 중단합니다.")

    def _run_queue(self, pending, model_size, options):
        self._set_status(f"모델 로딩 중: {model_size}...")

        try:
            model = whisper.load_model(model_size, device=self._device)
        except Exception as e:
            self.root.after(0, self._on_queue_error, f"모델 로드 실패: {e}")
            return

        total = len(pending)

        for idx, (iid, path) in enumerate(pending, 1):
            if self._stop_requested:
                break

            self.root.after(0, self.tree.set, iid, "status", STATUS_PROCESSING)
            self._set_progress(0)
            self.root.after(0, self.pct_var.set, "")

            try:
                # 오디오 길이 측정
                audio = whisper_audio.load_audio(path)
                duration = len(audio) / whisper_audio.SAMPLE_RATE

                file_label = f"[{idx}/{total}] {Path(path).name}"
                self._set_status(f"변환 중: {file_label}")

                def on_progress(pct, iid=iid, label=file_label):
                    self.root.after(0, self._set_progress, pct)
                    self.root.after(0, self.pct_var.set, f"{pct:.0f}%")
                    self.root.after(0, self.tree.set, iid, "status", f"{pct:.0f}%")

                with _StdoutProgressCapture(duration, on_progress):
                    result = model.transcribe(
                        str(path), language="ko",
                        fp16=(self._device == "cuda"), verbose=True,
                        condition_on_previous_text=options["condition_on_previous_text"],
                        no_speech_threshold=options["no_speech_threshold"],
                        compression_ratio_threshold=options["compression_ratio_threshold"],
                    )

                nsp_limit = options["seg_no_speech_prob"]
                logprob_limit = options["seg_avg_logprob"]
                text = "".join(
                    seg["text"] for seg in result["segments"]
                    if seg["no_speech_prob"] < nsp_limit and seg["avg_logprob"] > logprob_limit
                )

                # 출력 경로 결정
                out_dir = options["output_dir"]
                if out_dir:
                    out_path = Path(out_dir) / Path(path).with_suffix(".txt").name
                else:
                    out_path = Path(path).with_suffix(".txt")
                out_path.write_text(text, encoding="utf-8")

                self.root.after(0, self._on_file_done, iid, text)

            except Exception as e:
                self.root.after(0, self._on_file_error, iid, str(e))

        self.root.after(0, self._on_queue_done)

    def _on_file_done(self, iid, text):
        self.tree.set(iid, "status", STATUS_DONE)
        self._set_progress(100)
        self.pct_var.set("100%")
        self.result_box.delete("1.0", "end")
        self.result_box.insert("1.0", text)
        self._result_text = text
        self.save_btn.config(state="normal")

    def _on_file_error(self, iid, msg):
        self.tree.set(iid, "status", STATUS_ERROR)
        self._set_progress(0)
        self.pct_var.set("")
        messagebox.showerror("오류", f"변환 실패:\n{msg}")

    def _on_queue_done(self):
        self.is_running = False
        self.start_btn.config(state="normal")
        self.stop_btn.config(state="disabled")
        remaining = len(self._pending_items())
        if remaining:
            self._set_status(f"중단됨 — {remaining}개 파일 미처리.")
            self.pct_var.set("")
        else:
            self._set_status("모든 파일 변환 완료!")

    def _on_queue_error(self, msg):
        self.is_running = False
        self.start_btn.config(state="normal")
        self.stop_btn.config(state="disabled")
        messagebox.showerror("오류", msg)
        self._set_status("오류 발생")

    # ── 저장 ────────────────────────────────────────────────────

    def _save(self):
        save_path = filedialog.asksaveasfilename(
            defaultextension=".txt",
            initialfile="result.txt",
            filetypes=[("텍스트 파일", "*.txt")],
        )
        if save_path:
            Path(save_path).write_text(self._result_text, encoding="utf-8")
            messagebox.showinfo("저장 완료", f"저장되었습니다:\n{save_path}")

    def _set_status(self, msg):
        self.root.after(0, self.status_var.set, msg)

    def _set_progress(self, value):
        self.root.after(0, self.progress.config, {"value": value})


if __name__ == "__main__":
    root = tkinterdnd2.TkinterDnD.Tk()
    app = TranscriberApp(root)
    root.mainloop()
