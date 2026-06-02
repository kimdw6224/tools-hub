import tkinter as tk
from tkinter import ttk, filedialog, messagebox, scrolledtext
import threading
import os
import re
import json
import subprocess
from datetime import datetime
import fitz  # PyMuPDF
import easyocr
import numpy as np
from PIL import Image
import io

try:
    from tkinterdnd2 import DND_FILES, TkinterDnD
    DND_AVAILABLE = True
except ImportError:
    DND_AVAILABLE = False

OCR_THRESHOLD = 50
SETTINGS_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "settings.json")

EASYOCR_LANG_OPTIONS = [
    ("한국어", "ko"),
    ("영어",   "en"),
    ("일본어", "ja"),
    ("중국어(간체)", "ch_sim"),
    ("중국어(번체)", "ch_tra"),
]

DEFAULT_SETTINGS = {
    "use_ocr": True,
    "force_ocr": False,
    "use_gpu": True,
    "output_dir": "",
    "output_format": "txt",
    "notify_on_complete": True,
    "page_range_enabled": False,
    "page_start": "1",
    "page_end": "",
    "merge_output": False,
    "ocr_langs": ["ko", "en"],
    "ocr_confidence_filter": False,
    "ocr_confidence_threshold": 0.3,
}


class PDFConverterApp:
    def __init__(self, root):
        self.root = root
        if hasattr(self.root, "title"):
            self.root.title("PDF to Text 변환기")
        if hasattr(self.root, "geometry"):
            self.root.geometry("880x800")
        if hasattr(self.root, "resizable"):
            self.root.resizable(True, True)

        self.status = tk.StringVar(value="PDF 파일을 추가하세요.")
        self._is_running = False

        try:
            import torch
            self.gpu_available = torch.cuda.is_available()
        except ImportError:
            self.gpu_available = False

        self.reader = None
        self._init_vars()
        self._load_settings()
        self._build_ui()
        if hasattr(self.root, "protocol"):
            self.root.protocol("WM_DELETE_WINDOW", self._on_close)

    # ── 설정 저장/불러오기 ────────────────────────────────────

    def _init_vars(self):
        s = DEFAULT_SETTINGS
        self.use_ocr               = tk.BooleanVar(value=s["use_ocr"])
        self.force_ocr             = tk.BooleanVar(value=s["force_ocr"])
        self.use_gpu               = tk.BooleanVar(value=s["use_gpu"] and self.gpu_available)
        self.output_dir            = tk.StringVar(value=s["output_dir"])
        self.output_format         = tk.StringVar(value=s["output_format"])
        self.notify_on_complete    = tk.BooleanVar(value=s["notify_on_complete"])
        self.page_range_enabled    = tk.BooleanVar(value=s["page_range_enabled"])
        self.page_start            = tk.StringVar(value=s["page_start"])
        self.page_end              = tk.StringVar(value=s["page_end"])
        self.merge_output          = tk.BooleanVar(value=s["merge_output"])
        self.ocr_lang_vars         = {code: tk.BooleanVar(value=(code in s["ocr_langs"]))
                                      for _, code in EASYOCR_LANG_OPTIONS}
        self.ocr_confidence_filter    = tk.BooleanVar(value=s["ocr_confidence_filter"])
        self.ocr_confidence_threshold = tk.DoubleVar(value=s["ocr_confidence_threshold"])

    def _load_settings(self):
        if not os.path.exists(SETTINGS_FILE):
            return
        try:
            with open(SETTINGS_FILE, "r", encoding="utf-8") as f:
                s = json.load(f)
            self.use_ocr.set(s.get("use_ocr", DEFAULT_SETTINGS["use_ocr"]))
            self.force_ocr.set(s.get("force_ocr", DEFAULT_SETTINGS["force_ocr"]))
            self.use_gpu.set(s.get("use_gpu", DEFAULT_SETTINGS["use_gpu"]) and self.gpu_available)
            self.output_dir.set(s.get("output_dir", ""))
            self.output_format.set(s.get("output_format", "txt"))
            self.notify_on_complete.set(s.get("notify_on_complete", True))
            self.page_range_enabled.set(s.get("page_range_enabled", False))
            self.page_start.set(s.get("page_start", "1"))
            self.page_end.set(s.get("page_end", ""))
            self.merge_output.set(s.get("merge_output", False))
            langs = s.get("ocr_langs", ["ko", "en"])
            for code, var in self.ocr_lang_vars.items():
                var.set(code in langs)
            self.ocr_confidence_filter.set(s.get("ocr_confidence_filter", False))
            self.ocr_confidence_threshold.set(s.get("ocr_confidence_threshold", 0.3))
        except Exception:
            pass

    def _save_settings(self):
        s = {
            "use_ocr":                    self.use_ocr.get(),
            "force_ocr":                  self.force_ocr.get(),
            "use_gpu":                    self.use_gpu.get(),
            "output_dir":                 self.output_dir.get(),
            "output_format":              self.output_format.get(),
            "notify_on_complete":         self.notify_on_complete.get(),
            "page_range_enabled":         self.page_range_enabled.get(),
            "page_start":                 self.page_start.get(),
            "page_end":                   self.page_end.get(),
            "merge_output":               self.merge_output.get(),
            "ocr_langs":                  [c for c, v in self.ocr_lang_vars.items() if v.get()],
            "ocr_confidence_filter":      self.ocr_confidence_filter.get(),
            "ocr_confidence_threshold":   round(self.ocr_confidence_threshold.get(), 2),
        }
        try:
            with open(SETTINGS_FILE, "w", encoding="utf-8") as f:
                json.dump(s, f, ensure_ascii=False, indent=2)
        except Exception:
            pass

    def _on_close(self):
        self._save_settings()
        self.root.destroy()

    # ── UI 구성 ──────────────────────────────────────────────

    def _build_ui(self):
        pad = {"padx": 10, "pady": 5}

        # GPU 상태
        gpu_text  = "GPU (CUDA): 사용 가능" if self.gpu_available else "GPU (CUDA): 사용 불가 — CPU 모드"
        gpu_color = "green" if self.gpu_available else "red"
        ttk.Label(self.root, text=gpu_text, foreground=gpu_color).pack(anchor="w", padx=12, pady=(8, 0))

        # 파일 대기열
        queue_title = "파일 대기열  (드래그 앤 드롭 지원)" if DND_AVAILABLE else "파일 대기열"
        frame_queue = ttk.LabelFrame(self.root, text=queue_title)
        frame_queue.pack(fill="both", expand=True, **pad)

        cols = ("파일명", "경로", "상태")
        self.tree = ttk.Treeview(frame_queue, columns=cols, show="headings", height=7)
        self.tree.heading("파일명", text="파일명")
        self.tree.heading("경로",   text="경로")
        self.tree.heading("상태",   text="상태")
        self.tree.column("파일명", width=200, minwidth=120)
        self.tree.column("경로",   width=370, minwidth=150)
        self.tree.column("상태",   width=100, minwidth=80, anchor="center")

        vsb = ttk.Scrollbar(frame_queue, orient="vertical", command=self.tree.yview)
        self.tree.configure(yscrollcommand=vsb.set)
        self.tree.pack(side="left", fill="both", expand=True, padx=(5, 0), pady=5)
        vsb.pack(side="left", fill="y", pady=5)

        if DND_AVAILABLE:
            try:
                self.tree.drop_target_register(DND_FILES)
                self.tree.dnd_bind("<<Drop>>", self._on_drop)
            except tk.TclError:
                pass

        frame_qbtn = ttk.Frame(frame_queue)
        frame_qbtn.pack(side="left", fill="y", padx=5, pady=5)
        ttk.Button(frame_qbtn, text="파일 추가", command=self._add_files,       width=12).pack(pady=3)
        ttk.Button(frame_qbtn, text="선택 삭제", command=self._remove_selected, width=12).pack(pady=3)
        ttk.Button(frame_qbtn, text="전체 삭제", command=self._clear_queue,     width=12).pack(pady=3)

        # 옵션 2열
        frame_options = ttk.Frame(self.root)
        frame_options.pack(fill="x", padx=10, pady=3)
        frame_options.columnconfigure(0, weight=1)
        frame_options.columnconfigure(1, weight=1)

        # ── OCR 옵션 ──
        frame_ocr = ttk.LabelFrame(frame_options, text="OCR 옵션")
        frame_ocr.grid(row=0, column=0, sticky="nsew", padx=(0, 4))

        ttk.Checkbutton(frame_ocr, text="텍스트 부족 페이지 자동 OCR",    variable=self.use_ocr).grid(   row=0, column=0, columnspan=4, sticky="w", padx=5, pady=2)
        ttk.Checkbutton(frame_ocr, text="모든 페이지 강제 OCR (스캔 전용)", variable=self.force_ocr).grid( row=1, column=0, columnspan=4, sticky="w", padx=5, pady=2)

        gpu_cb = ttk.Checkbutton(frame_ocr, text="GPU 가속 (CUDA)", variable=self.use_gpu)
        gpu_cb.grid(row=2, column=0, columnspan=4, sticky="w", padx=5, pady=2)
        if not self.gpu_available:
            gpu_cb.config(state="disabled")

        ttk.Label(frame_ocr, text="인식 언어:").grid(row=3, column=0, sticky="w", padx=5, pady=(6, 2))
        lang_frame = ttk.Frame(frame_ocr)
        lang_frame.grid(row=4, column=0, columnspan=4, sticky="w", padx=8, pady=2)
        for i, (label, code) in enumerate(EASYOCR_LANG_OPTIONS):
            ttk.Checkbutton(lang_frame, text=label, variable=self.ocr_lang_vars[code]).grid(
                row=i // 3, column=i % 3, sticky="w", padx=4)

        ttk.Checkbutton(frame_ocr, text="신뢰도 낮은 텍스트 제외", variable=self.ocr_confidence_filter).grid(
            row=5, column=0, columnspan=4, sticky="w", padx=5, pady=(8, 2))
        conf_frame = ttk.Frame(frame_ocr)
        conf_frame.grid(row=6, column=0, columnspan=4, sticky="w", padx=8, pady=2)
        ttk.Label(conf_frame, text="임계값:").pack(side="left")
        ttk.Scale(conf_frame, from_=0.0, to=1.0, orient="horizontal",
                  variable=self.ocr_confidence_threshold, length=110).pack(side="left", padx=4)
        self.conf_label = ttk.Label(conf_frame, text=f"{self.ocr_confidence_threshold.get():.2f}", width=4)
        self.conf_label.pack(side="left")
        self.ocr_confidence_threshold.trace_add("write", self._update_conf_label)

        # ── 출력 옵션 ──
        frame_out_opt = ttk.LabelFrame(frame_options, text="출력 옵션")
        frame_out_opt.grid(row=0, column=1, sticky="nsew")

        ttk.Label(frame_out_opt, text="출력 형식:").grid(row=0, column=0, sticky="w", padx=5, pady=2)
        fmt_frame = ttk.Frame(frame_out_opt)
        fmt_frame.grid(row=0, column=1, sticky="w")
        ttk.Radiobutton(fmt_frame, text=".txt",         variable=self.output_format, value="txt").pack(side="left")
        ttk.Radiobutton(fmt_frame, text=".md (마크다운)", variable=self.output_format, value="md").pack(side="left", padx=6)

        ttk.Checkbutton(frame_out_opt, text="모든 PDF를 하나의 파일로 합치기", variable=self.merge_output).grid(
            row=1, column=0, columnspan=2, sticky="w", padx=5, pady=2)
        ttk.Checkbutton(frame_out_opt, text="변환 완료 시 Windows 알림",       variable=self.notify_on_complete).grid(
            row=2, column=0, columnspan=2, sticky="w", padx=5, pady=2)

        ttk.Checkbutton(frame_out_opt, text="페이지 범위 지정",
                        variable=self.page_range_enabled,
                        command=self._toggle_page_range).grid(row=3, column=0, columnspan=2, sticky="w", padx=5, pady=(10, 2))
        page_frame = ttk.Frame(frame_out_opt)
        page_frame.grid(row=4, column=0, columnspan=2, sticky="w", padx=8, pady=2)
        ttk.Label(page_frame, text="시작:").pack(side="left")
        self.entry_start = ttk.Entry(page_frame, textvariable=self.page_start, width=6)
        self.entry_start.pack(side="left", padx=3)
        ttk.Label(page_frame, text="끝:").pack(side="left")
        self.entry_end = ttk.Entry(page_frame, textvariable=self.page_end, width=6)
        self.entry_end.pack(side="left", padx=3)
        ttk.Label(page_frame, text="(비우면 끝까지)", foreground="gray").pack(side="left")
        self._toggle_page_range()

        # 저장 폴더
        frame_savedir = ttk.LabelFrame(self.root, text="저장 폴더  (비워두면 원본 파일과 같은 폴더)")
        frame_savedir.pack(fill="x", **pad)
        ttk.Entry(frame_savedir, textvariable=self.output_dir, width=65).pack(side="left", padx=5, pady=5, expand=True, fill="x")
        ttk.Button(frame_savedir, text="폴더 선택", command=self._browse_output_dir).pack(side="left", padx=5)

        # 진행바
        frame_prog = ttk.Frame(self.root)
        frame_prog.pack(fill="x", **pad)
        ttk.Label(frame_prog, text="현재 파일:").grid(row=0, column=0, sticky="w", padx=5)
        self.progress_file = ttk.Progressbar(frame_prog, mode="determinate")
        self.progress_file.grid(row=0, column=1, sticky="ew", padx=5, pady=2)
        self.pct_file = tk.StringVar(value="0%")
        ttk.Label(frame_prog, textvariable=self.pct_file, width=5, anchor="e").grid(row=0, column=2, padx=(0, 5))

        ttk.Label(frame_prog, text="전체 진행:").grid(row=1, column=0, sticky="w", padx=5)
        self.progress_total = ttk.Progressbar(frame_prog, mode="determinate")
        self.progress_total.grid(row=1, column=1, sticky="ew", padx=5, pady=2)
        self.pct_total = tk.StringVar(value="0%")
        ttk.Label(frame_prog, textvariable=self.pct_total, width=5, anchor="e").grid(row=1, column=2, padx=(0, 5))
        frame_prog.columnconfigure(1, weight=1)

        # 버튼 + 상태
        frame_btn = ttk.Frame(self.root)
        frame_btn.pack(fill="x", padx=10, pady=3)
        self.btn_convert = ttk.Button(frame_btn, text="변환 시작", command=self._start_conversion, width=12)
        self.btn_convert.pack(side="left", padx=5)
        self.btn_stop = ttk.Button(frame_btn, text="중지", command=self._stop_conversion, width=8, state="disabled")
        self.btn_stop.pack(side="left", padx=3)
        ttk.Label(frame_btn, textvariable=self.status, foreground="gray").pack(side="left", padx=10)

        # 로그
        frame_log = ttk.LabelFrame(self.root, text="변환 로그")
        frame_log.pack(fill="both", expand=True, **pad)
        self.log = scrolledtext.ScrolledText(frame_log, height=7, state="disabled", font=("Consolas", 9))
        self.log.pack(fill="both", expand=True, padx=5, pady=5)

    def _update_conf_label(self, *_):
        self.conf_label.config(text=f"{self.ocr_confidence_threshold.get():.2f}")

    def _toggle_page_range(self):
        state = "normal" if self.page_range_enabled.get() else "disabled"
        self.entry_start.config(state=state)
        self.entry_end.config(state=state)

    # ── 대기열 관리 ──────────────────────────────────────────

    def _add_files(self):
        paths = filedialog.askopenfilenames(filetypes=[("PDF 파일", "*.pdf")])
        self._enqueue(paths)

    def _on_drop(self, event):
        paths = self.tree.tk.splitlist(event.data)
        self._enqueue([p for p in paths if p.lower().endswith(".pdf")])

    def _enqueue(self, paths):
        existing = {self.tree.set(iid, "경로") for iid in self.tree.get_children()}
        added = 0
        for path in paths:
            if path not in existing:
                self.tree.insert("", "end", values=(os.path.basename(path), path, "대기"))
                added += 1
        if added:
            self.status.set(f"{added}개 추가됨. 총 {len(self.tree.get_children())}개 대기 중.")

    def _remove_selected(self):
        if not self._is_running:
            for iid in self.tree.selection():
                self.tree.delete(iid)

    def _clear_queue(self):
        if not self._is_running:
            self.tree.delete(*self.tree.get_children())
            self.status.set("대기열이 비워졌습니다.")

    def _browse_output_dir(self):
        path = filedialog.askdirectory()
        if path:
            self.output_dir.set(path)

    # ── 변환 제어 ────────────────────────────────────────────

    def _start_conversion(self):
        items = self.tree.get_children()
        if not items:
            messagebox.showwarning("경고", "변환할 PDF 파일을 추가하세요.")
            return

        langs = [code for code, var in self.ocr_lang_vars.items() if var.get()]
        if not langs and (self.use_ocr.get() or self.force_ocr.get()):
            messagebox.showwarning("경고", "OCR 사용 시 언어를 하나 이상 선택하세요.")
            return

        queue = []
        for iid in items:
            if self.tree.set(iid, "상태") in ("대기", "오류"):
                self.tree.set(iid, "상태", "대기")
                queue.append((iid, self.tree.set(iid, "경로")))

        if not queue:
            messagebox.showinfo("알림", "변환할 파일이 없습니다.\n(완료된 파일은 제외됩니다)")
            return

        settings = {
            "use_ocr": self.use_ocr.get(),
            "force_ocr": self.force_ocr.get(),
            "use_gpu": self.use_gpu.get(),
            "output_dir": self.output_dir.get().strip(),
            "output_format": self.output_format.get(),
            "notify_on_complete": self.notify_on_complete.get(),
            "page_range_enabled": self.page_range_enabled.get(),
            "page_start": self.page_start.get(),
            "page_end": self.page_end.get(),
            "merge_output": self.merge_output.get(),
            "ocr_langs": langs,
            "ocr_confidence_filter": self.ocr_confidence_filter.get(),
            "ocr_confidence_threshold": self.ocr_confidence_threshold.get(),
        }

        self._is_running = True
        self.reader = None
        self.btn_convert.config(state="disabled")
        self.btn_stop.config(state="normal")
        self.progress_file["value"] = 0
        self.progress_total["value"] = 0
        self.pct_file.set("0%")
        self.pct_total.set("0%")
        self.log.config(state="normal")
        self.log.delete("1.0", "end")
        self.log.config(state="disabled")

        threading.Thread(target=self._run_queue, args=(queue, settings), daemon=True).start()

    def _stop_conversion(self):
        self._is_running = False
        self.status.set("중지 요청됨... 현재 파일 완료 후 중단됩니다.")

    # ── 변환 실행 ────────────────────────────────────────────

    def _set_item_status(self, iid, status):
        self.root.after(0, self.tree.set, iid, "상태", status)

    def _set_status(self, msg):
        self.root.after(0, self.status.set, msg)

    def _set_progress(self, progressbar, pct_var, value):
        pct = f"{int(value)}%"
        self.root.after(0, lambda: (progressbar.config(value=value), pct_var.set(pct)))

    def _finish_conversion_ui(self, completed, total_files):
        self.status.set(f"완료: {completed}/{total_files}개 변환됨")
        self.btn_convert.config(state="normal")
        self.btn_stop.config(state="disabled")
        self.progress_file["value"] = 0
        self.pct_file.set("0%")

    def _run_queue(self, queue, settings):
        total_files = len(queue)
        done = 0
        completed = 0
        merged_parts = []

        try:
            for iid, pdf_path in queue:
                if not self._is_running:
                    self._set_item_status(iid, "취소")
                    continue

                self._set_item_status(iid, "처리 중")
                self._log(f"\n[{done + 1}/{total_files}] {os.path.basename(pdf_path)}")

                pages_data = self._convert(iid, pdf_path, settings)
                done += 1

                if pages_data is None:
                    self._set_item_status(iid, "오류")
                elif settings["merge_output"]:
                    merged_parts.append((iid, os.path.basename(pdf_path), pages_data))
                    self._set_item_status(iid, "대기(병합)")
                else:
                    out = self._resolve_output_path(pdf_path, settings)
                    try:
                        self._write_file(out, self._build_output(pdf_path, pages_data, settings))
                        self._log(f"  저장 완료: {out}")
                        self._set_item_status(iid, "완료")
                        completed += 1
                    except Exception as e:
                        self._log(f"  [저장 오류] {e}")
                        self._set_item_status(iid, "오류")

                self._set_progress(self.progress_total, self.pct_total, (done / total_files) * 100)

            if merged_parts:
                if self._save_merged(merged_parts, queue, settings):
                    completed += len(merged_parts)

        finally:
            self._is_running = False
            self.root.after(0, self._finish_conversion_ui, completed, total_files)
            if completed > 0:
                self._notify(
                    "PDF 변환 완료",
                    f"{completed}개 파일 변환이 완료되었습니다.",
                    settings["notify_on_complete"],
                )

    def _convert(self, iid, pdf_path, settings):
        """각 페이지 텍스트 추출. 반환: [(page_num, text), ...] 또는 실패 시 None."""
        try:
            doc = fitz.open(pdf_path)
            total = len(doc)
            self._log(f"  총 {total} 페이지")

            if settings["page_range_enabled"]:
                try:
                    start = max(0, int(settings["page_start"] or 1) - 1)
                except ValueError:
                    start = 0
                try:
                    end = min(total, int(settings["page_end"]))
                except (ValueError, TypeError):
                    end = total
            else:
                start, end = 0, total

            if start >= end:
                doc.close()
                self._log("  [오류] 처리할 페이지 범위가 비어 있습니다.")
                return None

            pages_data = []
            use_ocr   = settings["use_ocr"]
            force_ocr = settings["force_ocr"]

            for i in range(start, end):
                if not self._is_running:
                    doc.close()
                    return None

                page = doc[i]
                page_num = i + 1
                span = end - start
                self._set_status(f"{os.path.basename(pdf_path)} — {i - start + 1}/{span} 페이지")
                self._set_progress(self.progress_file, self.pct_file, ((i - start + 1) / span) * 100)

                if force_ocr:
                    text   = self._ocr_page(page, settings)
                    method = "OCR"
                else:
                    extracted = page.get_text("text").strip()
                    if use_ocr and len(extracted) < OCR_THRESHOLD:
                        ocr  = self._ocr_page(page, settings)
                        text = ocr if ocr.strip() else extracted
                        method = f"OCR (추출:{len(extracted)}자)"
                    else:
                        text   = extracted
                        method = f"추출 ({len(extracted)}자)"

                self._log(f"  p.{page_num}: {method}")
                pages_data.append((page_num, text))

            doc.close()
            return pages_data

        except Exception as e:
            self._log(f"  [오류] {e}")
            return None

    # ── 출력 파일 생성 ────────────────────────────────────────

    def _resolve_output_path(self, pdf_path, settings):
        fmt  = settings["output_format"]
        stem = os.path.splitext(os.path.basename(pdf_path))[0]
        out_dir = settings["output_dir"]
        if out_dir:
            os.makedirs(out_dir, exist_ok=True)
            return os.path.join(out_dir, f"{stem}.{fmt}")
        return os.path.join(os.path.dirname(pdf_path), f"{stem}.{fmt}")

    def _build_output(self, pdf_path, pages_data, settings):
        fmt      = settings["output_format"]
        filename = os.path.basename(pdf_path)
        now      = datetime.now().strftime("%Y-%m-%d %H:%M")
        total    = pages_data[-1][0] if pages_data else 0

        if fmt == "md":
            lines = [
                f"# {os.path.splitext(filename)[0]}\n",
                f"**파일:** {filename}  \n**총 페이지:** {total}  \n**처리일시:** {now}\n",
                "---",
            ]
            for page_num, text in pages_data:
                cleaned = self._clean_text(text)
                if cleaned:
                    lines.append(f"\n## p.{page_num}\n\n{cleaned}")
            return "\n".join(lines)
        else:
            header = (
                f"파일: {filename}\n"
                f"총 페이지: {total}\n"
                f"처리일시: {now}\n"
                f"{'─' * 60}\n\n"
            )
            body = "\n\n".join(
                f"[p.{page_num}]\n{self._clean_text(text)}"
                for page_num, text in pages_data
                if self._clean_text(text)
            )
            return header + body

    def _save_merged(self, merged_parts, queue, settings):
        fmt = settings["output_format"]
        now = datetime.now()
        merged_filename = f"merged_{now.strftime('%Y%m%d_%H%M%S')}.{fmt}"
        out_dir = settings["output_dir"]
        if out_dir:
            os.makedirs(out_dir, exist_ok=True)
            output_path = os.path.join(out_dir, merged_filename)
        else:
            output_path = os.path.join(os.path.dirname(queue[0][1]), merged_filename)

        try:
            if fmt == "md":
                lines = [
                    "# 병합 문서\n",
                    f"**처리일시:** {now.strftime('%Y-%m-%d %H:%M')}  \n**포함 파일:** {len(merged_parts)}개\n",
                    "---",
                ]
                for _, filename, pages_data in merged_parts:
                    lines.append(f"\n## {filename}\n")
                    for page_num, text in pages_data:
                        cleaned = self._clean_text(text)
                        if cleaned:
                            lines.append(f"\n### p.{page_num}\n\n{cleaned}")
                content = "\n".join(lines)
            else:
                parts = [
                    f"병합 문서\n처리일시: {now.strftime('%Y-%m-%d %H:%M')}\n포함 파일: {len(merged_parts)}개\n{'─' * 60}"
                ]
                for _, filename, pages_data in merged_parts:
                    parts.append(f"\n\n{'=' * 60}\n파일: {filename}\n{'=' * 60}")
                    for page_num, text in pages_data:
                        cleaned = self._clean_text(text)
                        if cleaned:
                            parts.append(f"\n[p.{page_num}]\n{cleaned}")
                content = "\n".join(parts)

            self._write_file(output_path, content)
            self._log(f"\n병합 저장 완료: {output_path}")
            for iid, _, _ in merged_parts:
                self._set_item_status(iid, "병합완료")
            return True
        except Exception as e:
            self._log(f"  [병합 저장 오류] {e}")
            return False

    def _write_file(self, path, content):
        with open(path, "w", encoding="utf-8") as f:
            f.write(content)

    # ── OCR ──────────────────────────────────────────────────

    def _get_reader(self, settings):
        use_gpu = settings["use_gpu"] and self.gpu_available
        langs   = settings["ocr_langs"] or ["en"]
        if self.reader is None:
            self._log(f"  EasyOCR 초기화 중... ({'GPU' if use_gpu else 'CPU'}, 언어: {', '.join(langs)})")
            self.reader = easyocr.Reader(langs, gpu=use_gpu)
            self._log("  EasyOCR 초기화 완료")
        return self.reader

    def _ocr_page(self, page, settings):
        mat     = fitz.Matrix(2, 2)
        pix     = page.get_pixmap(matrix=mat)
        img     = Image.open(io.BytesIO(pix.tobytes("png")))
        results = self._get_reader(settings).readtext(np.array(img))
        if settings["ocr_confidence_filter"]:
            threshold = settings["ocr_confidence_threshold"]
            lines = [text for (_, text, conf) in results if conf >= threshold]
        else:
            lines = [text for (_, text, _) in results]
        return "\n".join(lines)

    # ── 텍스트 정제 ──────────────────────────────────────────

    def _clean_text(self, text):
        lines  = [line.strip() for line in text.splitlines()]
        result = re.sub(r'\n{3,}', '\n\n', "\n".join(lines))
        result = re.sub(r'(\w)-\n(\w)', r'\1\2', result)
        return result.strip()

    # ── Windows 알림 ─────────────────────────────────────────

    def _notify(self, title, message, enabled=True):
        if not enabled:
            return
        try:
            script = (
                "Add-Type -AssemblyName System.Windows.Forms;"
                "$n = New-Object System.Windows.Forms.NotifyIcon;"
                "$n.Icon = [System.Drawing.SystemIcons]::Application;"
                "$n.Visible = $true;"
                f'$n.ShowBalloonTip(5000, "{title}", "{message}", [System.Windows.Forms.ToolTipIcon]::Info);'
                "Start-Sleep -Milliseconds 6000;"
                "$n.Dispose()"
            )
            subprocess.Popen(
                ["powershell", "-WindowStyle", "Hidden", "-Command", script],
                creationflags=subprocess.CREATE_NO_WINDOW
            )
        except Exception:
            pass

    def _log(self, msg):
        def append_log():
            self.log.config(state="normal")
            self.log.insert("end", msg + "\n")
            self.log.see("end")
            self.log.config(state="disabled")

        self.root.after(0, append_log)


if __name__ == "__main__":
    if DND_AVAILABLE:
        root = TkinterDnD.Tk()
    else:
        root = tk.Tk()
    app = PDFConverterApp(root)
    root.mainloop()
