import whisper
import sys
import os
from pathlib import Path


def transcribe(audio_path: str, model_size: str = "medium") -> str:
    path = Path(audio_path)
    if not path.exists():
        print(f"오류: 파일을 찾을 수 없습니다 - {audio_path}")
        sys.exit(1)

    print(f"모델 로딩 중: {model_size}")
    model = whisper.load_model(model_size)

    print(f"변환 중: {path.name}")
    result = model.transcribe(str(path), language="ko", fp16=False)

    return result["text"]


def save_result(text: str, audio_path: str):
    output_path = Path(audio_path).with_suffix(".txt")
    output_path.write_text(text, encoding="utf-8")
    print(f"저장 완료: {output_path}")
    return output_path


def main():
    if len(sys.argv) < 2:
        print("사용법: python transcribe.py <mp3파일> [모델크기]")
        print("모델크기: tiny, base, small, medium(기본), large")
        print("예시: python transcribe.py lecture.mp3")
        print("예시: python transcribe.py lecture.mp3 large")
        sys.exit(1)

    audio_path = sys.argv[1]
    model_size = sys.argv[2] if len(sys.argv) > 2 else "medium"

    text = transcribe(audio_path, model_size)
    output_path = save_result(text, audio_path)

    print("\n--- 변환 결과 미리보기 (앞 500자) ---")
    print(text[:500])
    print(f"\n전체 텍스트: {output_path}")


if __name__ == "__main__":
    main()
