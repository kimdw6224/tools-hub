import customtkinter as ctk


class FormatOptions(ctk.CTkFrame):
    def __init__(self, master):
        super().__init__(master)

        self.columnconfigure((0, 1, 2, 3), weight=1)

        # 오디오 전용 토글
        self.audio_only_var = ctk.BooleanVar(value=False)
        self.audio_only_switch = ctk.CTkSwitch(
            self, text="오디오만 추출", variable=self.audio_only_var, command=self._toggle_audio_only
        )
        self.audio_only_switch.grid(row=0, column=0, padx=10, pady=10, sticky="w")

        # 비디오 컨테이너
        self.container_label = ctk.CTkLabel(self, text="포맷:")
        self.container_label.grid(row=0, column=1, padx=(10, 0), sticky="e")
        self.container_menu = ctk.CTkOptionMenu(self, values=["mp4", "webm", "mkv"], width=100)
        self.container_menu.grid(row=0, column=2, padx=(5, 10), sticky="w")
        self.container_menu.set("mp4")

        # 해상도
        self._all_resolutions = ["2160p", "1440p", "1080p", "720p", "480p", "360p"]
        self.resolution_label = ctk.CTkLabel(self, text="해상도:")
        self.resolution_label.grid(row=1, column=1, padx=(10, 0), sticky="e")
        self.resolution_menu = ctk.CTkOptionMenu(self, values=self._all_resolutions, width=100)
        self.resolution_menu.grid(row=1, column=2, padx=(5, 10), sticky="w")
        self.resolution_menu.set("1080p")

        # 오디오 포맷 (기본 숨김)
        self.audio_format_label = ctk.CTkLabel(self, text="오디오 포맷:")
        self.audio_format_menu = ctk.CTkOptionMenu(self, values=["mp3", "m4a", "opus", "flac"], width=100)
        self.audio_format_menu.set("mp3")

    def _toggle_audio_only(self):
        if self.audio_only_var.get():
            # 오디오 모드: 비디오 옵션 숨기고 오디오 옵션 표시
            self.container_label.grid_remove()
            self.container_menu.grid_remove()
            self.resolution_label.grid_remove()
            self.resolution_menu.grid_remove()
            self.audio_format_label.grid(row=1, column=1, padx=(10, 0), sticky="e")
            self.audio_format_menu.grid(row=1, column=2, padx=(5, 10), sticky="w")
        else:
            # 비디오 모드: 비디오 옵션 표시하고 오디오 옵션 숨기기
            self.audio_format_label.grid_remove()
            self.audio_format_menu.grid_remove()
            self.container_label.grid(row=0, column=1, padx=(10, 0), sticky="e")
            self.container_menu.grid(row=0, column=2, padx=(5, 10), sticky="w")
            self.resolution_label.grid(row=1, column=1, padx=(10, 0), sticky="e")
            self.resolution_menu.grid(row=1, column=2, padx=(5, 10), sticky="w")

    def is_audio_only(self) -> bool:
        return self.audio_only_var.get()

    def get_container(self) -> str:
        return self.container_menu.get()

    def get_resolution(self) -> int:
        return int(self.resolution_menu.get().replace("p", ""))

    def get_audio_format(self) -> str:
        return self.audio_format_menu.get()

    def set_resolutions(self, resolutions: list[str]):
        if resolutions:
            self.resolution_menu.configure(values=resolutions)
            self.resolution_menu.set(resolutions[0])
