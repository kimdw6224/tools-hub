# HANDOFF

## 완료한 작업
- 2026-08-11: UI 다듬기 — 다운로더 탭(customtkinter)을 라이트 모드로 전환해 ttk 탭들과 톤 통일, ttk 기본 폰트 맑은 고딕 10 적용, 탭 패딩 확대, 로딩 문구 중앙 정렬 (f9757e4 이후 커밋)
- 2026-08-11: 이전 정리 커밋 f9757e4 푸시 완료
- 2026-08-11: 통합 앱 UI 단순화 — 헤더(제목·부제목) 제거, 탭 이름 축약(YouTube / PDF 변환 / 강의 변환 / 녹음 / 이미지 OCR)
- 2026-08-11: 통합 전 독립 앱 잔재 삭제 — 각 하위 폴더의 build/·dist/(exe 포함, 약 7.7GB), spec 파일, `downloader/main.py`, `ptt/build.py`, 하위별 requirements.txt, `__pycache__`
- 소스 모듈(downloader/app.py, ptt/pdf_to_text.py, lecture-transcriber/gui.py, recorder/recorder.py, image-ocr/image_ocr.py)은 통합 앱이 import하므로 유지
- README에서 개별 실행 안내 제거
- 검증: `python integrated_app.py --smoke-test` → SMOKE_OK

## 진행 중인 작업
- 없음

## 다음 할 일
- 없음 (필요 시 `python build_integrated.py`로 exe 재빌드)

## 주의사항
- `ptt/settings.json`(런타임 설정)과 `recorder/recordings/`(사용자 데이터)는 삭제 금지
- 루트 `dist/통합도구/`가 유일한 배포 산출물
- `auto-shutdown/`은 exe만 있고 소스가 없어 통합 대상에서 제외됨
- ffmpeg/ffprobe가 PATH에 있어야 다운로더 병합·Whisper 처리가 정상 동작
