# Tools Hub

Windows용 개인 도구 모음입니다. 여러 도구를 하나의 탭 기반 앱으로 통합했습니다.

## 포함된 도구

- YouTube 다운로더
- PDF 텍스트 변환기
- 강의 녹음 변환기
- 시스템 오디오 녹음기 + Whisper STT
- 이미지 OCR

## 실행

Python 3.14 환경에서 확인했습니다.

```powershell
pip install -r requirements.txt
python integrated_app.py
```

개별 도구도 기존 진입점으로 실행할 수 있습니다.

```powershell
python downloader/main.py
python ptt/pdf_to_text.py
python lecture-transcriber/gui.py
python recorder/recorder.py
python image-ocr/image_ocr.py
```

## 빌드

PyInstaller로 통합 앱 번들을 생성합니다.

```powershell
python build_integrated.py
```

빌드 결과는 `dist/통합도구/통합도구.exe`에 생성됩니다.

## 외부 의존성

- `ffmpeg`와 `ffprobe`가 PATH에 있어야 YouTube 고해상도 병합, 오디오 추출, Whisper 오디오 처리 기능이 안정적으로 동작합니다.
- Whisper, Torch, EasyOCR 의존성이 커서 빌드 산출물은 GitHub 저장소에 포함하지 않습니다.

## 저장소 구성

```text
integrated_app.py          통합 앱 진입점
Tools_Hub.spec             통합 앱 PyInstaller 설정
build_integrated.py        통합 앱 빌드 스크립트
downloader/                YouTube 다운로더
ptt/                       PDF 텍스트 변환기
lecture-transcriber/       강의 녹음 변환기
recorder/                  시스템 오디오 녹음기
image-ocr/                 이미지 OCR
```

## 검증

```powershell
python integrated_app.py --smoke-test
python -m compileall -q integrated_app.py downloader ptt lecture-transcriber recorder image-ocr
python -m pip check
```
