
"""
CampusMind Offline Voice Assistant
Whisper Base Model Downloader
"""

from faster_whisper import WhisperModel
from huggingface_hub import snapshot_download
from config import (
    WHISPER_MODEL_PATH,
    WHISPER_DEVICE,
    WHISPER_COMPUTE_TYPE
)


def download_whisper_model():

    print("=" * 60)
    print("CampusMind - Whisper Base Model Setup")
    print("=" * 60)

    model_path = WHISPER_MODEL_PATH

    model_path.mkdir(parents=True, exist_ok=True)

    print(f"Model location : {model_path}")
    print("Model          : Whisper Base")
    print(f"Device         : {WHISPER_DEVICE}")
    print(f"Compute type   : {WHISPER_COMPUTE_TYPE}")

    try:

        print("\nDownloading Whisper Base model...")

        snapshot_download(
            repo_id="Systran/faster-whisper-base",
            local_dir=str(model_path),
            allow_patterns=[
                "config.json",
                "model.bin",
                "tokenizer.json",
                "vocabulary.*",
                "preprocessor_config.json"
            ]
        )

        print("\nDownload completed successfully!")

        print("\nTesting local model loading...")

        model = WhisperModel(
            str(model_path),
            device=WHISPER_DEVICE,
            compute_type=WHISPER_COMPUTE_TYPE,
            local_files_only=True
        )

        print("Local Whisper model loaded successfully!")

        total_size = sum(
            file.stat().st_size
            for file in model_path.rglob("*")
            if file.is_file()
        )

        print(f"\nModel storage: {total_size / (1024 ** 2):.2f} MB")

        print("=" * 60)
        print("Whisper Base model is ready for offline recognition!")
        print("=" * 60)

    except Exception as error:

        print("\nERROR:")
        print(error)
        raise


if __name__ == "__main__":
    download_whisper_model()
